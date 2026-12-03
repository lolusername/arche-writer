from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from .core import MODEL_BYTES, MODEL_REPO, MODEL_REVISION
from .writer import Cancelled, status


class ModelInstaller:
    def __init__(self, config, writer):
        self.config, self.writer = config, writer
        self.cancel_event = threading.Event()
        self.lock = threading.RLock()
        self.state = {
            "status": "idle",
            "phase": "idle",
            "progress": None,
            "downloaded_bytes": 0,
            "total_bytes": MODEL_BYTES,
            "model_path": config.settings.model_path,
        }
        self.thread = None

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def start(self, acknowledge: bool):
        if not acknowledge:
            raise ValueError("Acknowledge the noncommercial model license before downloading.")
        settings = self.config.snapshot()
        if not status(settings)["can_install"]:
            raise ValueError("This model download requires an Apple Silicon build with the MLX runtime.")
        with self.lock:
            if self.thread and self.thread.is_alive():
                return dict(self.state)
            # Install only in the application-owned directory, never overwrite an arbitrary user-selected model.
            target = self.config.directory / "models/hemmingway-1.5-mlx-4bit"
            self.state.update(
                status="running", phase="starting", progress=0, downloaded_bytes=0, model_path=str(target)
            )
            self.state.pop("error", None)
            self.cancel_event.clear()
            self.thread = threading.Thread(target=self._run, args=(settings, target), daemon=True)
            self.thread.start()
            return dict(self.state)

    def _progress(self, event):
        with self.lock:
            for key in ("phase", "progress", "downloaded_bytes", "total_bytes"):
                if key in event:
                    self.state[key] = event[key]

    def _run(self, settings, target):
        try:
            result = self.writer.run_process(
                "--download", {"model_path": str(target)}, settings, self.cancel_event, self._progress
            )
            self.config.update_fields(model_path=result["model_path"])
            with self.lock:
                self.state.update(status="completed", phase="verified", progress=1, downloaded_bytes=result["bytes"])
        except Cancelled:
            with self.lock:
                self.state.update(status="cancelled", phase="cancelled")
        except Exception:
            with self.lock:
                self.state.update(
                    status="failed",
                    phase="failed",
                    error="The pinned model download or integrity verification failed. Check disk space and internet access, then retry to resume.",
                )

    def cancel(self):
        self.cancel_event.set()
        return self.snapshot()


def download_worker(payload, progress):
    from huggingface_hub import snapshot_download

    target = Path(payload["model_path"])
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Resumable/partial downloads must stay unavailable across restarts until their hashes pass.
    marker = target / ".cache/prose-lab-installing"
    marker.parent.mkdir(exist_ok=True)
    marker.touch()
    done = threading.Event()

    def track():
        while not done.wait(2):
            size = sum(p.stat().st_size for p in target.rglob("*") if p.is_file() and not p.name.endswith(".lock"))
            progress(
                {
                    "phase": "downloading",
                    "downloaded_bytes": size,
                    "total_bytes": MODEL_BYTES,
                    "progress": min(0.99, size / MODEL_BYTES),
                }
            )

    thread = threading.Thread(target=track, daemon=True)
    thread.start()
    try:
        snapshot_download(MODEL_REPO, revision=MODEL_REVISION, local_dir=target, max_workers=2, token=False)
        progress({"phase": "verifying", "progress": 0.99})
        receipts = []
        for path in target.rglob("*"):
            if not path.is_file() or ".cache" in path.parts or path.name == "prose-lab-verification.json":
                continue
            relative = path.relative_to(target)
            receipt = target / ".cache/huggingface/download" / Path(str(relative) + ".metadata")
            if not receipt.is_file():
                raise ValueError("Missing integrity receipt")
            lines = receipt.read_text().splitlines()
            if len(lines) < 2 or lines[0] != MODEL_REVISION:
                raise ValueError("Model revision mismatch")
            etag = lines[1]
            h = hashlib.sha256() if len(etag) == 64 else hashlib.sha1()
            if len(etag) != 64:
                h.update(f"blob {path.stat().st_size}\0".encode())
            with path.open("rb") as stream:
                while block := stream.read(8 * 1024 * 1024):
                    h.update(block)
            if h.hexdigest() != etag:
                raise ValueError("Downloaded file checksum mismatch")
            receipts.append({"path": str(relative), "checksum": etag, "bytes": path.stat().st_size})
        if not (target / "config.json").is_file() or len(list(target.glob("*.safetensors"))) != 3:
            raise ValueError("Model is incomplete")
        manifest = {"repo": MODEL_REPO, "revision": MODEL_REVISION, "files": receipts, "verified_at": time.time()}
        (target / "prose-lab-verification.json").write_text(json.dumps(manifest, indent=2))
        marker.unlink()
        return {"model_path": str(target), "bytes": sum(f["bytes"] for f in receipts), "revision": MODEL_REVISION}
    finally:
        done.set()
