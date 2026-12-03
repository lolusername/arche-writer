from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from markdown_it import MarkdownIt
from pydantic import BaseModel, ConfigDict, Field, model_validator

HEMMINGWAY_API = "https://hemmingway.io/v1"
HEMMINGWAY_MODEL = "hemmingway-1.5"
MODEL_REPO = "cowWhySo/Hemmingway-1.5-MLX-4bit"
MODEL_REVISION = "d3b274563b7d1c82ccfcbe2a02d109906566901b"
MODEL_BYTES = 15_153_266_845
LICENSE_NOTICE = "Hemmingway-1.5 uses CC BY-NC 4.0. This model is for noncommercial use; paid hosting or commercial distribution requires separate rights."
MAX_UPLOAD = 20 * 1024 * 1024
MAX_TEXT = 300_000
MAX_INPUT_WORDS = 6000
CHUNK_WORDS = 700


def now() -> str:
    return datetime.now(UTC).isoformat()


def digest(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def compact(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def words(text: str) -> int:
    return max(len(text.split()), len(re.findall(r"\w+(?:['’-]\w+)*", text, re.UNICODE)))


def normalized(text: str) -> str:
    return " ".join(text.split())


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["mlx", "openai_compatible"] = "mlx"
    model_path: str = ""
    python_path: str = ""
    base_url: str = "http://127.0.0.1:1234/v1"
    model_name: str = "Hemmingway-1.5"


class JobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: str
    version_id: str
    action: Literal["scan", "rewrite", "rewrite_scan", "review_scan"]
    scan_original: bool = False
    max_attempts: int = Field(default=1, ge=1, le=5)
    budget_cents: int = Field(default=100, ge=0, le=100_000)
    model_selector: str = ""
    style: Literal["natural", "direct", "explanatory"] = "natural"
    instructions: str = Field(default="", max_length=4000)
    seed: int = Field(default=41, ge=0, le=2**31 - 1)

    review_provider: Literal["openai", "anthropic"] | None = None
    review_model: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def check_optional_reviewer(self):
        if self.action == "review_scan":
            if not self.review_provider or not self.review_model:
                raise ValueError("Choose a review provider and model for this factual review.")
            if self.scan_original or self.max_attempts != 1 or self.instructions:
                raise ValueError("The separate factual review operates on one saved, previously scored version.")
        elif self.review_provider or self.review_model:
            raise ValueError("Reviewer settings apply only when you select the optional factual review.")
        return self


class StartRequest(JobRequest):
    preview_id: str
    approved_cents: int = Field(ge=0, le=100_000)
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


def validate_endpoint(value: str) -> str:
    u = urlparse(value)
    if not u.hostname or u.username or u.password or u.query or u.fragment or u.scheme not in {"https", "http"}:
        raise ValueError(
            "Use an explicit HTTPS inference API URL, or an HTTP loopback endpoint, without credentials or query parameters."
        )
    if u.scheme == "http" and u.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("HTTP inference endpoints must be on this computer. Use HTTPS for a hosted provider.")
    return value.rstrip("/")


class Secrets:
    def __init__(self):
        self._lock = threading.RLock()
        self._values: dict[str, str] = {}
        self._writer_endpoint = ""

    @staticmethod
    def validate(value: str):
        if len(value) > 4096 or any(c.isspace() or not c.isprintable() for c in value):
            raise ValueError("A credential must be a single value without whitespace or control characters.")

    def put(self, name: str, value: str):
        self.validate(value)
        with self._lock:
            if value:
                self._values[name] = value
            else:
                self._values.pop(name, None)

    def get(self, name: str) -> str:
        with self._lock:
            return self._values.get(name, "")

    def put_writer(self, endpoint: str, key: str):
        with self._lock:
            self.put("writer", key)
            self._writer_endpoint = endpoint

    def writer_for(self, endpoint: str) -> str:
        with self._lock:
            return self.get("writer") if self._writer_endpoint == endpoint else ""

    def clear(self):
        with self._lock:
            self._values.clear()


class Configuration:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.directory.chmod(0o700)
        self.path = self.directory / "settings.json"
        self._lock = threading.RLock()
        self.secrets = Secrets()
        self.models: list[str] = []
        self.balance: dict | None = None
        self.settings = Settings(model_path=str(self.directory / "models/hemmingway-1.5-mlx-4bit"))
        if self.path.is_file():
            self.settings = Settings.model_validate_json(self.path.read_text())

    def update(self, settings: Settings):
        settings.base_url = validate_endpoint(settings.base_url)
        for name in ("model_path", "python_path"):
            value = getattr(settings, name)
            if value:
                path = Path(value).expanduser()
                if not path.is_absolute():
                    raise ValueError(f"{name} must be an absolute local path.")
                # A virtual environment is identified by the invoked Python path.
                # Following its interpreter symlink would discard its installed packages.
                setattr(settings, name, str(path if name == "python_path" else path.resolve()))
        with self._lock:
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(settings.model_dump_json(indent=2))
            temporary.chmod(0o600)
            temporary.replace(self.path)
            self.settings = settings

    def update_fields(self, **changes):
        with self._lock:
            self.update(self.settings.model_copy(update=changes))

    def snapshot(self) -> dict:
        with self._lock:
            return self.settings.model_dump()


_URL = re.compile(r"""https?://[^\s<>"'`\[\]]+""", re.IGNORECASE)
_NUMBER = re.compile(r"(?<!\w)[+-]?\d+(?:[.,:/-]\d+)*(?:%|\b)")


def _bare_urls(text: str):
    for match in _URL.finditer(text):
        url = match.group().rstrip(".,;:!?")
        unmatched_closers = max(0, url.count(")") - url.count("("))
        if unmatched_closers:
            trailing_closers = len(url) - len(url.rstrip(")"))
            url = url[: len(url) - min(trailing_closers, unmatched_closers)]
        yield url


def citation_targets(text: str) -> Counter[str]:
    """Count link destinations and visible bare URLs independently of Markdown styling."""
    targets: Counter[str] = Counter()
    if "http" not in text.lower():
        return targets
    env = {}
    for block in MarkdownIt("commonmark").parse(text, env):
        if block.type != "inline":
            targets.update(_bare_urls(block.content))
            continue
        in_link = False
        for token in block.children or ():
            if token.type in {"link_open", "image"}:
                destination = token.attrGet("href" if token.type == "link_open" else "src") or ""
                if _URL.match(destination):
                    targets[destination] += 1
                if token.type == "link_open":
                    in_link = True
            elif token.type == "link_close":
                in_link = False
            elif not in_link:
                # Text tokens have decoded Markdown escapes, including pasted \://
                # links. Formatting delimiters and explicit line breaks are separate.
                targets.update(_bare_urls(token.content))

    # A source may include reference definitions that nobody linked from the body.
    definitions = (ref["href"] for ref in env.get("references", {}).values())
    return targets | Counter(url for url in definitions if _URL.match(url))


def numeric_url_literals(text: str) -> set[str]:
    return set(citation_targets(text)) | set(_NUMBER.findall(text))


def _markup_literals(text: str) -> set[str]:
    patterns = [
        r"`([^`\n]+)`",
        r"(?ms)^```[^\n]*\n.*?^```[ \t]*$",
        r"(?m)^#{1,6} .+$",
    ]
    found = set()
    for pattern in patterns:
        found.update(re.findall(pattern, text))
    return found


def protected_literals(text: str) -> set[str]:
    return numeric_url_literals(text) | _markup_literals(text)


def quality_check(original: str, result: str, finish_reason: str | None, maximum_words: int) -> dict:
    original_urls, result_urls = citation_targets(original), citation_targets(result)
    original_numbers, result_numbers = set(_NUMBER.findall(original)), set(_NUMBER.findall(result))
    missing = sorted(
        (original_urls - result_urls).keys()
        | (original_numbers - result_numbers)
        | (_markup_literals(original) - _markup_literals(result))
    )
    added = sorted((result_urls.keys() - original_urls.keys()) | (result_numbers - original_numbers))
    warnings = ["Literal checks are not semantic verification. Review the complete rewrite and diff."]
    blockers = []
    if not result.strip():
        blockers.append("The writer returned empty text.")
    if finish_reason in {"length", "max_tokens", "max_output_tokens"}:
        blockers.append("The writer reached its output-token limit; the candidate may be truncated.")
    elif finish_reason != "stop":
        blockers.append("The writer did not confirm a complete draft.")
    if "<think>" in result or "</think>" in result:
        blockers.append("The writer returned reasoning markup instead of a clean draft.")
    if words(result) > maximum_words:
        blockers.append("The candidate exceeds the preview's frozen maximum word allowance.")
    if original and words(result) < max(1, int(words(original) * 0.55)):
        blockers.append("The candidate is substantially shorter and may omit meaning.")
    if missing:
        blockers.append("Required numbers, URLs, headings, or code are missing or changed.")
    if added:
        blockers.append(
            "The rewrite introduces numbers or URLs absent from the source: "
            + ", ".join(added[:8])
            + (" …" if len(added) > 8 else "")
            + ". Review the draft for invented claims."
        )
    return {"warnings": warnings + blockers, "missing_literals": missing, "added_literals": added, "blockers": blockers}
