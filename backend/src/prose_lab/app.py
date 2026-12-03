from __future__ import annotations

import hmac
import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlparse

import httpx
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from . import __version__
from .core import (
    HEMMINGWAY_API,
    HEMMINGWAY_MODEL,
    MAX_UPLOAD,
    Configuration,
    JobRequest,
    Settings,
    StartRequest,
    digest,
    validate_endpoint,
    words,
)
from .documents import docx_export, editor_document, import_document, markdown_document, markdown_export, sanitize
from .drafts import PROVIDER_NAMES, DraftInput, DraftProviderError, generate_draft
from .frontier import REVIEW_MODELS, ReviewCredential, validate_review_key
from .installer import ModelInstaller
from .jobs import Jobs
from .pangram import Pangram
from .store import DraftRequestConflict, Store
from .writer import Writer, status


class DocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="Untitled document", max_length=180)
    html: str


class VersionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    html: str


class PlainPaste(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str


class EditInput(VersionInput):
    parent_id: str | None = None


class CredentialsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pangram_key: SecretStr | None = None
    writer_key: SecretStr | None = None
    writer_base_url: str | None = None


class HemmingwaySetup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    writer_key: SecretStr


class InstallInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    acknowledge_noncommercial: bool = False


def create_app(directory: Path | None = None, token: str | None = None, provider_factory=Pangram, writer=None):
    directory = directory or Path(os.environ.get("PROSELAB_DATA_DIR", str(Path.home() / ".local/share/prose-lab")))
    token = (
        token or os.environ.get("PROSELAB_AUTH_TOKEN") or os.environ.get("PROSELAB_TOKEN") or secrets.token_urlsafe(32)
    )
    config = Configuration(directory)
    store = Store(config.directory)
    writer = writer or Writer(config.directory)
    jobs = Jobs(store, config, writer, provider_factory)
    installer = ModelInstaller(config, writer)

    @asynccontextmanager
    async def lifespan(app):
        yield
        installer.cancel()
        jobs.shutdown()
        config.secrets.clear()

    app = FastAPI(
        title="arche-writer", version=__version__, docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan
    )
    app.state.config = config
    app.state.store = store
    app.state.jobs = jobs
    app.state.token = token

    @app.middleware("http")
    async def local_auth(request: Request, call_next):
        host = request.headers.get("host", "").split(":")[0].lower()
        if host not in {"127.0.0.1", "localhost"}:
            return JSONResponse({"detail": "This service accepts loopback hosts only."}, status_code=403)
        origin = request.headers.get("origin")
        if origin:
            parsed = urlparse(origin)
            if (
                parsed.scheme != "http"
                or parsed.hostname not in {"127.0.0.1", "localhost"}
                or parsed.username
                or parsed.password
            ):
                return JSONResponse({"detail": "This origin is not allowed."}, status_code=403)
        if request.method == "OPTIONS" and origin:
            response = Response(status_code=204)
        elif request.url.path.startswith("/api") and not hmac.compare_digest(
            request.headers.get("x-prose-token", ""), token
        ):
            response = JSONResponse(
                {"detail": "Local session authentication required. Reopen the app launch link."}, status_code=401
            )
        else:
            content_length = request.headers.get("content-length")
            if content_length and (not content_length.isdigit() or int(content_length) > MAX_UPLOAD + 2 * 1024 * 1024):
                return JSONResponse({"detail": "Request exceeds the 20 MB upload limit."}, status_code=413)
            response = await call_next(request)
        if origin:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "X-Prose-Token, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        fields = ", ".join(".".join(str(x) for x in e["loc"]) for e in exc.errors())
        return JSONResponse(
            {"detail": "Invalid request fields: " + fields + ". Check the form values."}, status_code=422
        )

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        message = str(exc)
        for name in ("pangram", "writer", "review_openai", "review_anthropic"):
            key = config.secrets.get(name)
            if key:
                message = message.replace(key, "[redacted]")
        return JSONResponse({"detail": message}, status_code=400)

    @app.exception_handler(KeyError)
    async def missing_error(request, exc):
        return JSONResponse({"detail": str(exc).strip("'")}, status_code=404)

    @app.get("/health")
    def health():
        return {"ok": True, "version": __version__, "instance_id": digest(token)}

    def account_state():
        return {"configured": bool(config.secrets.get("pangram")), "models": config.models, "balance": config.balance}

    @app.get("/api/review-providers")
    def review_providers():
        return {
            "providers": {
                provider: {"configured": bool(config.secrets.get("review_" + provider)), "models": models}
                for provider, models in REVIEW_MODELS.items()
            }
        }

    @app.put("/api/review-credentials")
    def set_review_credentials(value: ReviewCredential):
        key = value.api_key.get_secret_value()
        if key:
            validate_review_key(value.provider, key)
        with jobs.lock:
            if jobs.controls:
                raise ValueError("Stop or finish active jobs before changing review credentials.")
            config.secrets.put("review_" + value.provider, key)
        return review_providers()

    @app.get("/api/bootstrap")
    def bootstrap():
        settings = config.snapshot()
        return {
            "name": "arche-writer",
            "version": __version__,
            "pangram": account_state(),
            "frontier_review": review_providers(),
            "writer": status(settings, has_writer_key=bool(config.secrets.writer_for(settings["base_url"]))),
            "settings": settings,
        }

    @app.put("/api/settings")
    def settings(value: Settings):
        with jobs.lock:
            if jobs.controls:
                raise ValueError("Stop or finish active jobs before changing writer settings.")
            config.update(value)
        return bootstrap()

    @app.post("/api/hemmingway-setup")
    def hemmingway_setup(value: HemmingwaySetup):
        key = value.writer_key.get_secret_value()
        if not key:
            raise ValueError("Enter your Hemmingway API key.")
        config.secrets.validate(key)
        with jobs.lock:
            if jobs.controls:
                raise ValueError("Stop or finish active jobs before changing the writer.")
            config.update_fields(provider="openai_compatible", base_url=HEMMINGWAY_API, model_name=HEMMINGWAY_MODEL)
            config.secrets.put_writer(HEMMINGWAY_API, key)
            return bootstrap()

    @app.post("/api/credentials")
    def credentials(value: CredentialsInput):
        with jobs.lock:
            if jobs.controls:
                raise ValueError("Stop or finish active jobs before changing credentials.")
            writer_key = value.writer_key.get_secret_value() if value.writer_key is not None else None
            pangram_key = value.pangram_key.get_secret_value() if value.pangram_key is not None else None
            for key in (writer_key, pangram_key):
                if key is None:
                    continue
                config.secrets.validate(key)
            if value.writer_base_url is not None and writer_key is None:
                raise ValueError("A writer endpoint must accompany a writing key.")
            writer_endpoint = (
                validate_endpoint(value.writer_base_url)
                if value.writer_base_url is not None
                else config.snapshot()["base_url"]
            )
            models, balance = [], None
            if pangram_key:
                # Verify before replacing any working credential or account state.
                # A failed combined update also leaves the writing key unchanged.
                try:
                    provider = provider_factory(pangram_key)
                    try:
                        models, balance = provider.account()
                    finally:
                        provider.close()
                except Exception:
                    raise ValueError(
                        "Could not verify this Pangram key. Check the key and connection. Existing connections were left unchanged; no paid scan was sent."
                    ) from None
            if writer_key is not None:
                config.secrets.put_writer(writer_endpoint, writer_key)
            if pangram_key is not None:
                config.secrets.put("pangram", pangram_key)
                config.models = models
                config.balance = balance
            return account_state()

    @app.delete("/api/credentials")
    def clear_credentials():
        with jobs.lock:
            if jobs.controls:
                raise ValueError("Stop or finish active jobs before forgetting credentials.")
            config.secrets.clear()
            config.models = []
            config.balance = None
            return account_state()

    @app.post("/api/generated-drafts")
    def create_generated_draft(value: DraftInput):
        rid = str(value.request_id)
        try:
            existing = store.reserve_draft_request(rid, value.fingerprint())
        except DraftRequestConflict as exc:
            raise HTTPException(409, str(exc)) from None
        if existing:
            return store.document(existing)
        try:
            with httpx.Client(timeout=httpx.Timeout(180, connect=10), trust_env=False) as client:
                text, provenance = generate_draft(value, client)
            title = value.title.strip() or (PROVIDER_NAMES[value.provider] + " draft")
            try:
                markup, plain = markdown_document(text)
            except ValueError as exc:
                raise DraftProviderError(
                    "The writer returned no usable document text. Check your provider usage."
                ) from exc
            return store.create_document(
                title,
                markup,
                plain,
                provenance={**provenance, "text_format": "plain"},
                draft_request_id=rid,
                data=text.encode() if plain != text else None,
            )
        except DraftProviderError as exc:
            store.close_failed_draft(rid)
            raise HTTPException(502, str(exc)) from None

    @app.get("/api/documents")
    def documents():
        return store.documents()

    @app.post("/api/paste")
    def paste(value: PlainPaste | VersionInput):
        markup, text = markdown_document(value.text) if isinstance(value, PlainPaste) else editor_document(value.html)
        return {"html": markup, "text": text}

    @app.post("/api/word-count")
    def word_count(value: VersionInput):
        _, text = editor_document(value.html)
        return {"word_count": words(text)}

    @app.post("/api/documents")
    def create_document(value: DocumentInput):
        markup, text = editor_document(value.html)
        _, original = sanitize(value.html)
        return store.create_document(
            value.title,
            markup,
            text,
            provenance={"text_format": "plain"},
            data=original.encode() if original != text else None,
        )

    @app.post("/api/imports")
    async def imports(file: Annotated[UploadFile, File()]):
        data = await file.read(MAX_UPLOAD + 1)
        await file.close()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "Files must be no larger than 20 MB.")
        filename = Path((file.filename or "upload.txt").replace("\\", "/")).name
        markup, text, warnings = await run_in_threadpool(import_document, filename, data)
        return store.create_document(
            Path(filename).stem,
            markup,
            text,
            warnings,
            filename,
            data,
            provenance={"original_filename": filename, "text_format": "plain"},
        )

    @app.get("/api/documents/{did}")
    def document(did: str):
        doc = store.document(did)
        for v in doc["versions"]:
            if v["provenance"].get("text_format") != "plain":
                try:
                    v["requires_plain_text"] = markdown_document(v["text"])[1] != v["text"]
                except ValueError:
                    v["requires_plain_text"] = True
        return doc

    @app.post("/api/documents/{did}/versions")
    def version(did: str, value: EditInput):
        parent = store.version(value.parent_id) if value.parent_id else store.document(did)["versions"][-1]
        if parent["document_id"] != did:
            raise ValueError("The selected version belongs to another document.")
        markup, text = editor_document(value.html)
        return store.add_version(did, "edit", parent["id"], markup, text, provenance={"text_format": "plain"})

    def attachment(data, filename, media):
        return Response(
            data, media_type=media, headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)}
        )

    @app.get("/api/documents/{did}/original")
    def original(did: str):
        data, filename = store.original(did)
        return attachment(data, filename, "application/octet-stream")

    @app.get("/api/versions/{vid}/export")
    def export(vid: str, format: str = "txt"):
        version = store.version(vid)
        title = re.sub(r"[^\w -]", "", store.document(version["document_id"])["title"])[:100] or "document"
        if format == "txt":
            return attachment(version["text"].encode(), title + ".txt", "text/plain; charset=utf-8")
        if format == "md":
            return attachment(markdown_export(version["html"]).encode(), title + ".md", "text/markdown; charset=utf-8")
        if format == "docx":
            return attachment(
                docx_export(version["html"]),
                title + ".docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        raise ValueError("Export format must be txt, md, or docx.")

    @app.post("/api/jobs/preview")
    def preview(request: JobRequest):
        return jobs.preview(request)

    @app.post("/api/jobs")
    def start(request: StartRequest):
        return jobs.start(request)

    @app.get("/api/jobs")
    def all_jobs():
        return store.jobs()

    @app.get("/api/jobs/{jid}")
    def job(jid: str):
        return store.job(jid)

    @app.post("/api/jobs/{jid}/cancel")
    def cancel(jid: str):
        return jobs.cancel(jid)

    @app.post("/api/jobs/{jid}/resume")
    def resume(jid: str):
        return jobs.resume(jid)

    @app.get("/api/model-install")
    def model_install():
        return installer.snapshot()

    @app.post("/api/model-install")
    def install(value: InstallInput):
        return installer.start(value.acknowledge_noncommercial)

    @app.post("/api/model-install/cancel")
    def cancel_install():
        return installer.cancel()

    dist = Path(os.environ.get("PROSELAB_FRONTEND_DIR", str(Path(__file__).resolve().parents[3] / "frontend/dist")))
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    else:

        @app.get("/")
        def home():
            return {
                "name": "arche-writer",
                "message": "Frontend build is missing. Build frontend/dist, then restart this service.",
            }

    return app
