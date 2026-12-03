from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path


def emit(value):
    print(json.dumps(value), flush=True)


def main():
    arguments = sys.argv[1:]
    if arguments and arguments[0] == "--doctor":
        result = {"ok": False, "python": sys.version.split()[0], "frozen": bool(getattr(sys, "frozen", False))}
        try:
            import mlx.core as mx
            import mlx_lm
            import transformers

            mx.eval(mx.array([1, 2]) + 1)
            result.update(
                ok=True,
                mlx_operation=[2, 3],
                transformers=transformers.__version__,
                mlx_lm=getattr(mlx_lm, "__version__", "available"),
            )
        except Exception as exc:
            result["error"] = type(exc).__name__ + ": MLX runtime is unavailable or incomplete."
        emit(result)
        return
    if arguments and arguments[0] in {"--worker", "--download"}:
        if len(arguments) != 3:
            raise SystemExit("Worker requires input and output JSON paths.")
        source, output = Path(arguments[1]), Path(arguments[2])
        try:
            payload = json.loads(source.read_text())
            if arguments[0] == "--worker":
                from .writer import mlx_worker

                result = mlx_worker(payload, emit)
            else:
                from .installer import download_worker

                result = download_worker(payload, emit)
        except Exception as exc:
            # No upstream messages: worker errors must never accidentally echo document or credential text.
            result = {
                "error": f"{type(exc).__name__}: local worker failed. Check model integrity, available memory, runtime compatibility, and network for downloads."
            }
        output.write_text(json.dumps(result))
        output.chmod(0o600)
        if result.get("error"):
            raise SystemExit(1)
        return
    if arguments and arguments != ["--serve"]:
        raise SystemExit("Use --serve, --doctor, --worker, or --download.")
    import uvicorn

    from .app import create_app

    token = os.environ.get("PROSELAB_AUTH_TOKEN") or os.environ.get("PROSELAB_TOKEN") or secrets.token_urlsafe(32)
    port = int(os.environ.get("PROSELAB_PORT", "8787"))
    app = create_app(token=token)
    if not os.environ.get("PROSELAB_AUTH_TOKEN") and not os.environ.get("PROSELAB_TOKEN"):
        print(f"Open http://127.0.0.1:{port}/#token={token}", flush=True)
    # Never bind to LAN interfaces. Keys remain in this process's memory only.
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
