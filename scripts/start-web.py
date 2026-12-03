#!/usr/bin/env python3
"""Run Arche-writing in a local browser, without exposing the service to the network."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser


ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Print the private launch URL instead of opening a browser",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="Loopback port; default is an available port",
    )
    parser.add_argument(
        "--data-dir", type=Path, help="Optional separate local workspace"
    )
    parser.add_argument(
        "--with-mlx",
        action="store_true",
        help="Use uv's optional Apple Silicon inference dependencies",
    )
    args = parser.parse_args()
    uv = shutil.which("uv")
    if not uv:
        parser.error(
            "Install uv first: https://docs.astral.sh/uv/getting-started/installation/"
        )
    if not (ROOT / "frontend/dist/index.html").is_file():
        parser.error(
            "Build the interface first: cd frontend && npm ci && npm run build"
        )
    if args.port < 0 or args.port > 65535:
        parser.error("Port must be between 1 and 65535, or 0 for an available port.")
    port, token = args.port or free_port(), secrets.token_urlsafe(32)
    env = dict(os.environ)
    env.update(
        PROSELAB_AUTH_TOKEN=token,
        PROSELAB_PORT=str(port),
        PROSELAB_FRONTEND_DIR=str(ROOT / "frontend/dist"),
    )
    if args.data_dir:
        env["PROSELAB_DATA_DIR"] = str(args.data_dir.expanduser().resolve())
    command = [uv, "run", "--project", str(ROOT / "backend")]
    if args.with_mlx:
        command += ["--extra", "mlx"]
    command += ["python", "-m", "prose_lab", "--serve"]
    child = subprocess.Popen(
        command, cwd=ROOT, env=env, start_new_session=os.name != "nt"
    )
    stopping = False

    def stop(_signum=None, _frame=None):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 120
        while child.poll() is None and time.monotonic() < deadline and not stopping:
            try:
                with urllib.request.urlopen(base + "/health", timeout=1) as response:
                    health = json.load(response)
                    if (
                        health.get("ok")
                        and health.get("instance_id")
                        == hashlib.sha256(token.encode()).hexdigest()
                    ):
                        break
            except (OSError, ValueError, urllib.error.URLError):
                pass
            time.sleep(0.25)
        else:
            if not stopping:
                print(
                    "The local service did not start. See the error above.",
                    file=sys.stderr,
                )
            return 1
        launch_url = base + "/#token=" + token
        if args.no_open or not webbrowser.open(launch_url):
            print("Private launch URL (do not share):\n" + launch_url, flush=True)
        else:
            print(
                f"Arche-writing is running at {base}. Keep this terminal open; Ctrl+C stops it.",
                flush=True,
            )
        while child.poll() is None and not stopping:
            time.sleep(0.25)
        return child.returncode or 0
    finally:
        if child.poll() is None:
            if os.name == "nt":
                child.terminate()
            else:
                os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    child.kill()
                else:
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
