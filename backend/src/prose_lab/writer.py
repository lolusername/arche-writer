from __future__ import annotations

import importlib.util
import json
import os
import platform
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx

from .cited_prose import edit_cited_sections, writing_sections
from .compact_prose import compact_document, edit_flagged_document
from .core import (
    HEMMINGWAY_API,
    LICENSE_NOTICE,
    MAX_INPUT_WORDS,
    MODEL_BYTES,
    MODEL_REPO,
    MODEL_REVISION,
    protected_literals,
    words,
)
from .fidelity import mlx_review, review_prompt
from .text_sections import chunks as chunks

STYLES = {
    "case_first": "If there is a suitable concrete example already in the passage, move it to the opening and explain the argument from that example. Keep citations with their claims. Preserve the substance if there is no suitable example.",
    "natural": "Write clear, natural prose with varied sentence lengths and concrete explanations. Avoid ornamental transitions and generic conclusions.",
    "direct": "Use direct, economical sentences and a straightforward sequence. Explain each point where it is needed without adding claims.",
    "explanatory": "Make the explanation easy to follow through concrete relationships and sensible paragraph breaks. Preserve every qualification and technical distinction.",
}


def system_prompt(style: str, instructions: str, source: str = "") -> str:
    if style == "concise":
        return (
            "Write a shorter, conversational version that keeps the argument, examples, qualifications, "
            "numbers, citations and Markdown structure. Use only source details. Return only the revised passage. "
            + instructions
        )
    if style == "copyedit":
        return (
            "Lightly rephrase the supplied sentence in the author's voice. Return a single replacement "
            "sentence on one line, without a title, introduction or explanation. Keep the same meaning, "
            "qualifications, technical terms, names and citations. Use approximately the same number of words."
        )
    if style == "simple":
        return "Humanize the following text:"
    return (
        "You are a careful prose editor. Rewrite the supplied excerpt without adding, omitting, or changing its claims. "
        "Preserve every number, name, URL, citation, Markdown heading, list order, and code fragment exactly. "
        "Keep Markdown formatting and link targets. Aim for the same length. Preserve hypothetical or proposed statements as hypothetical or proposed, and observed statements as observed. Do not introduce new actions or examples. Do not invent personal experience or evidence. Return only the rewritten excerpt, "
        "without an introduction, commentary, quotation wrapper, or reasoning tags. "
        + STYLES[style]
        + (" Additional editing preferences: " + instructions if instructions else "")
        + (
            " Preserve these exact source literals within their original claims: "
            + json.dumps(sorted(x for x in protected_literals(source) if len(x) < 300), ensure_ascii=False)
            + ". Do not append a separate list of literals."
            if source
            else ""
        )
    )


def worker_command(mode: str, source: Path, output: Path, python_path: str = "") -> list[str]:
    if python_path:
        return [python_path, "-m", "prose_lab", mode, str(source), str(output)]
    if getattr(sys, "frozen", False):
        return [sys.executable, mode, str(source), str(output)]
    return [sys.executable, "-m", "prose_lab", mode, str(source), str(output)]


def _local_model_ready(path: Path) -> bool:
    try:
        if not (path / "config.json").is_file() or not any(path.glob("*.safetensors")):
            return False
        try:
            index = (path / "model.safetensors.index.json").read_text()
        except FileNotFoundError:
            pass  # A single-file model does not require an index.
        else:
            names = set(json.loads(index)["weight_map"].values())
            if not names or not all((path / name).is_file() for name in names):
                return False
        try:
            (path / ".cache/prose-lab-installing").stat()
        except FileNotFoundError:
            return True
        return False
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return False


def status(settings: dict, *, has_writer_key: bool = False) -> dict:
    supported = platform.system() == "Darwin" and platform.machine() == "arm64"
    if settings["provider"] == "openai_compatible":
        needs_key = settings["base_url"] == HEMMINGWAY_API and not has_writer_key
        return {
            "provider": settings["provider"],
            "available": bool(settings["base_url"] and settings["model_name"]) and not needs_key,
            "status": (
                "Enter your Hemmingway API key for this session."
                if needs_key
                else "Configured endpoint; availability is checked when a rewrite starts."
            ),
            "model_name": settings["model_name"],
            "model_path": "",
            "license_notice": "Provider terms and inference charges apply; hosted generation is not free.",
            "download_bytes": MODEL_BYTES,
            "platform_supported": supported,
            "can_install": False,
            "max_input_words": MAX_INPUT_WORDS,
        }
    path = Path(settings["model_path"]) if settings["model_path"] else Path("/__missing__")
    model_ready = _local_model_ready(path)
    try:
        runtime = (
            Path(settings["python_path"]).is_file()
            if settings["python_path"]
            else importlib.util.find_spec("mlx_lm") is not None
        )
    except OSError:
        runtime = False
    available = supported and model_ready and runtime
    description = (
        "Ready for local inference."
        if available
        else (
            "Local MLX requires Apple Silicon."
            if not supported
            else "Select or download the local model."
            if not model_ready
            else "The MLX runtime is unavailable in this build."
        )
    )
    return {
        "provider": "mlx",
        "available": available,
        "status": description,
        "model_name": "Hemmingway-1.5 MLX 4-bit",
        "model_path": str(path),
        "license_notice": LICENSE_NOTICE,
        "download_bytes": MODEL_BYTES,
        "platform_supported": supported,
        "can_install": supported and runtime,
        "max_input_words": MAX_INPUT_WORDS,
    }


class Cancelled(Exception):
    pass


def _completion_status(reason):
    if reason in ("stop", "end_turn", "stop_sequence"):
        return "stop"
    if reason in ("length", "max_tokens", "max_output_tokens"):
        return "length"
    return "incomplete"


class Writer:
    def __init__(self, directory: Path):
        self.directory = directory / "workers"
        self.directory.mkdir(mode=0o700, exist_ok=True)
        self.processes: set[subprocess.Popen] = set()
        self.lock = threading.RLock()

    def stop(self):
        with self.lock:
            for process in list(self.processes):
                self._terminate(process)

    @staticmethod
    def _terminate(process):
        if process.poll() is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGTERM)
            else:
                process.terminate()
            process.wait(timeout=3)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            try:
                process.kill()
            except ProcessLookupError:
                pass

    def run_process(self, mode, payload, settings, cancel, progress):
        with tempfile.TemporaryDirectory(dir=self.directory) as folder:
            source, output = Path(folder) / "input.json", Path(folder) / "output.json"
            source.write_text(json.dumps(payload))
            source.chmod(0o600)
            env = os.environ.copy()
            # Child models never inherit API credentials or local HTTP bearer token.
            for key in list(env):
                if any(s in key.upper() for s in ("API_KEY", "TOKEN", "SECRET", "PASSWORD")):
                    env.pop(key, None)
            env["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
            env["HF_HUB_DISABLE_TELEMETRY"] = "1"
            env["DO_NOT_TRACK"] = "1"
            env["HF_HUB_OFFLINE"] = "1" if mode == "--worker" else "0"
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
            process = subprocess.Popen(
                worker_command(mode, source, output, settings.get("python_path", "")),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                env=env,
                start_new_session=os.name == "posix",
            )
            with self.lock:
                self.processes.add(process)

            def read_progress():
                for line in process.stdout:
                    try:
                        event = json.loads(line)
                        if isinstance(event, dict):
                            progress(event)
                    except (ValueError, TypeError):
                        pass

            reader = threading.Thread(target=read_progress, daemon=True)
            reader.start()
            try:
                deadline = time.monotonic() + (7200 if mode == "--download" else 3600)
                while process.poll() is None:
                    if cancel.wait(0.2):
                        self._terminate(process)
                        raise Cancelled("Stopped locally; partial model downloads can be resumed.")
                    if time.monotonic() > deadline:
                        self._terminate(process)
                        raise ValueError("The local worker exceeded its time limit.")
                reader.join(timeout=1)
                if cancel.is_set():
                    raise Cancelled("Stopped before the local worker result was saved.")
                if not output.is_file():
                    raise ValueError(
                        "The local worker exited without a result. Check the model path, available memory, and runtime compatibility."
                    )
                result = json.loads(output.read_text())
                if result.get("error"):
                    raise ValueError(result["error"])
                if process.returncode:
                    raise ValueError("The local worker failed; no scan was submitted.")
                return result
            finally:
                with self.lock:
                    self.processes.discard(process)
                self._terminate(process)

    def review(self, source, draft, settings, cancel, progress, writer_key="", *, verify=False, grounding=""):
        if cancel.is_set():
            raise Cancelled("Stopped before the factual review.")
        message = (
            "Verifying the draft against your original." if verify else "Checking this draft against your original."
        )
        if grounding:
            message = "Checking changed passages for supporting evidence in your original."
        progress({"phase": "reviewing", "message": message})
        prompt = review_prompt(source, draft, verify=verify, grounding=grounding)
        if settings["provider"] == "mlx":
            payload = {"operation": "review", "prompt": prompt, "model_path": settings["model_path"]}
            return self.run_process("--worker", payload, settings, cancel, progress)
        try:
            with httpx.Client(timeout=httpx.Timeout(300, connect=15), follow_redirects=False) as client:
                response = client.post(
                    settings["base_url"].rstrip("/") + "/chat/completions",
                    headers={"Authorization": "Bearer " + writer_key} if writer_key else {},
                    json={
                        "model": settings["model_name"],
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0,
                        "max_tokens": 2048,
                        "enable_thinking": False,
                        "stream": False,
                    },
                )
                response.raise_for_status()
                data = response.json()
                choice = data["choices"][0]
                if cancel.is_set():
                    raise Cancelled("Stopped during the factual review.")
                return {
                    "text": choice["message"]["content"],
                    "finish_reason": _completion_status(choice.get("finish_reason")),
                    "model": settings["model_name"],
                    "usage": data.get("usage"),
                }
        except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError) as exc:
            raise ValueError(
                "The configured writer could not complete the factual review; a hosted writing fee may apply."
            ) from exc

    def generate(
        self,
        text,
        settings,
        style,
        instructions,
        seed,
        cancel,
        progress,
        writer_key="",
        *,
        maximum_words=None,
        editorial_spans=(),
        reference_text=None,
    ):
        payload = {
            "text": text,
            "model_path": settings["model_path"],
            "style": style,
            "instructions": instructions,
            "seed": seed,
        }
        if maximum_words is not None:
            payload["maximum_words"] = maximum_words
        if settings["provider"] == "mlx":
            if editorial_spans:
                payload.update(editorial_spans=editorial_spans, reference_text=reference_text)
            return self.run_process("--worker", payload, settings, cancel, progress)
        with httpx.Client(timeout=httpx.Timeout(300, connect=15), follow_redirects=False) as client:

            def generate_section(source, prompt, cap, section_seed):
                messages = (
                    [{"role": "user", "content": prompt + "\n\n" + source}]
                    if style == "simple"
                    else [{"role": "system", "content": prompt}, {"role": "user", "content": source}]
                )
                try:
                    response = client.post(
                        settings["base_url"].rstrip("/") + "/chat/completions",
                        headers={"Authorization": "Bearer " + writer_key} if writer_key else {},
                        json={
                            "model": settings["model_name"],
                            "messages": messages,
                            "temperature": 1.0,
                            "max_tokens": cap,
                            "seed": section_seed,
                            "enable_thinking": False,
                            "stream": False,
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                    choice = data["choices"][0]
                    content = choice["message"]["content"]
                    if not isinstance(content, str):
                        raise ValueError()
                    return content, {
                        "finish_reason": choice.get("finish_reason"),
                        "usage": data.get("usage"),
                        "request_id": response.headers.get("x-request-id"),
                        "prompt_strategy": "single_user_instruction_and_text"
                        if style == "simple"
                        else "system_instructions_user_source",
                    }
                except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError) as exc:
                    raise ValueError(
                        "The configured writing endpoint failed. Check its connection, model name, and credentials. A hosted request may have incurred writing charges."
                    ) from exc

            return _write_sections(
                writing_sections(text, style),
                payload,
                generate_section,
                progress,
                cancel,
                {"provider": "openai_compatible", "model": settings["model_name"], "base_url": settings["base_url"]},
            )


def _write_sections(sections, payload, generate, progress, cancel, provenance):
    output, records = [], []
    finish = "stop"
    for index, section in enumerate(sections):
        if cancel is not None and cancel.is_set():
            raise Cancelled("Rewrite cancelled.")
        source = section["text"]
        suffix = section.get("suffix", "")
        if section["protected"]:
            output.append(source + suffix)
            records.append(
                {
                    "source": source,
                    **({"suffix": suffix} if suffix else {}),
                    "protected": True,
                    "reason": section.get("reason", "whitespace"),
                    "finish_reason": "passthrough",
                }
            )
            continue
        seed = payload["seed"] + index
        prompt = system_prompt(payload["style"], payload["instructions"], source)
        cap = max(768, min(4096, words(source) * 4 + 256))
        progress(
            {
                "phase": "generating",
                "message": f"Rewriting chunk {index + 1} of {len(sections)}.",
                "chunk": index + 1,
                "chunks": len(sections),
            }
        )
        content, metadata = generate(source, prompt, cap, seed)
        if cancel is not None and cancel.is_set():
            raise Cancelled("Rewrite cancelled.")
        record = {"source": source, "prompt": prompt, "seed": seed, "max_tokens": cap, **metadata}
        if suffix:
            record["suffix"] = suffix
        records.append(record)
        # Keep paragraph/line/space separators from the source at each cut.
        # A word-limit fallback in one paragraph must not create a new paragraph.
        leading = source[: len(source) - len(source.lstrip())]
        trailing = source[len(source.rstrip()) :]
        output.append(leading + content.strip() + trailing + suffix)
        finish = _completion_status(record["finish_reason"])
        if finish == "stop" and not content.strip():
            finish = "incomplete"
        if finish != "stop":
            break
    return {
        "text": "".join(output),
        "finish_reason": finish,
        "provenance": {**provenance, "chunks": records, "seed": payload["seed"], "style": payload["style"]},
    }


def mlx_worker(payload, progress):
    if payload.get("operation") == "review":
        return mlx_review(payload)

    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    sections = writing_sections(payload["text"], payload["style"])
    progress({"phase": "loading", "message": "Loading the local model once for all chunks."})
    model, tokenizer = load(payload["model_path"])
    local_cited = payload["style"] == "simple" and any("http" in part.get("suffix", "").lower() for part in sections)
    sampler = make_sampler(temp=0.55 if local_cited else 1.0, top_p=0.9 if local_cited else 0.95, top_k=20)

    def generate_section(source, prompt, cap, seed):
        mx.random.seed(seed)
        separator = "\n\n" if payload["style"] == "simple" else "\n\nSource text:\n\n"
        message = prompt + separator + source
        messages = (
            [{"role": "system", "content": prompt}, {"role": "user", "content": source}]
            if local_cited
            else [{"role": "user", "content": message}]
        )
        formatted = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        pieces, last = [], None
        started = time.monotonic()
        for part in stream_generate(model, tokenizer, prompt=formatted, max_tokens=cap, sampler=sampler):
            pieces.append(part.text)
            last = part
        return "".join(pieces), {
            "prompt": prompt if local_cited else message,
            "prompt_strategy": "system_instructions_user_source"
            if local_cited
            else "single_user_instructions_then_source",
            "finish_reason": getattr(last, "finish_reason", None),
            "generation_tokens": getattr(last, "generation_tokens", None),
            "seconds": round(time.monotonic() - started, 3),
        }

    provenance = {
        "provider": "mlx",
        "model": MODEL_REPO,
        "revision": None,
        "recommended_revision": MODEL_REVISION,
        "checkpoint_verified": False,
        "selected_path": payload["model_path"],
        "identity_note": "Selected local bytes have not been verified by this generation process. The recommended revision is not an assertion about this path.",
        "preservation_note": "Headings and code blocks pass through unchanged. Prose, including cited paragraphs, is rewritten with literal-preservation constraints; factual review is still required.",
    }

    if payload["style"] in {"concise", "case_first"}:

        def write_json(prompt, prefix, seed, cap):
            mx.random.seed(seed)
            context = (
                tokenizer.apply_chat_template(
                    [{"role": "user", "content": prompt}],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
                + prefix
            )
            pieces, last = [], None
            for last in stream_generate(
                model,
                tokenizer,
                prompt=context,
                max_tokens=cap,
                sampler=make_sampler(temp=0 if seed == 0 else 0.7, top_p=0.9, top_k=20),
            ):
                pieces.append(last.text)
            return "".join(pieces), {"finish_reason": getattr(last, "finish_reason", None)}

        if payload.get("editorial_spans"):
            edited = edit_flagged_document(
                payload["text"],
                payload["editorial_spans"],
                payload["seed"],
                write_json,
                progress,
                reference_text=payload.get("reference_text"),
            )
            text, details = edited or (payload["text"], {"editorial_skipped": True})
        else:
            maximum = payload.get("maximum_words") or words(payload["text"])
            text, details = compact_document(
                payload["text"], maximum, payload["seed"], write_json, progress, shorten=payload["style"] == "concise"
            )
        return {
            "text": text,
            "finish_reason": "stop",
            "provenance": {**provenance, "style": payload["style"], "seed": payload["seed"], **details},
        }

    if local_cited:
        text, records = edit_cited_sections(sections, payload["seed"], generate_section, progress)
        return {
            "text": text,
            "finish_reason": "stop",
            "provenance": {
                **provenance,
                "chunks": records,
                "style": payload["style"],
                "seed": payload["seed"],
                "prompt_strategy": "cited_sentence_pairs",
            },
        }
    return _write_sections(sections, payload, generate_section, progress, None, provenance)
