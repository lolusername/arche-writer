"""Open the packaged arche-writer workspace in the user's default browser."""

from __future__ import annotations

import argparse
import asyncio
import errno
import os
import secrets
import socket
import sqlite3
import sys
import webbrowser
from contextlib import contextmanager
from pathlib import Path

APPLICATION = Path(__file__).resolve().parent


def data_directory() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
        names = ("arche-writer", "Arche-writing", "Text Rewrite")
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        names = ("arche-writer", "arche-writing", "text-rewrite")
    # Reopen the same documents and share the lock with an older running launcher.
    for name in names:
        location = root / name / "data"
        if location.is_dir():
            return location
    return root / names[0] / "data"


def try_lock(fd: int) -> bool:
    if os.name == "nt":
        import ctypes
        import msvcrt
        from ctypes import wintypes

        # LockFile preserves the Windows contention code; the C runtime can return errno 0.
        lock_file = ctypes.WinDLL("kernel32", use_last_error=True).LockFile
        lock_file.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
        lock_file.restype = wintypes.BOOL
        if lock_file(msvcrt.get_osfhandle(fd), 0, 0, 1, 0):
            return True
        code = ctypes.get_last_error()
        if code == 33:  # ERROR_LOCK_VIOLATION
            return False
        raise ctypes.WinError(code)
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            raise
        return False
    return True


@contextmanager
def workspace_lock(directory: Path):
    # The kernel releases the lock even if the window is closed or the machine restarts.
    with (directory / "browser.lock").open("a+b") as handle:
        if not handle.seek(0, os.SEEK_END):
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        yield try_lock(handle.fileno())


def open_browser(url: str, no_browser: bool) -> None:
    if not no_browser:
        try:
            if webbrowser.open(url, new=2):
                return
        except (OSError, webbrowser.Error):
            pass
    print("Open this private address in a browser on this computer:", flush=True)
    print(url, flush=True)


async def serve(directory: Path, no_browser: bool) -> None:
    import uvicorn
    from prose_lab.app import create_app

    frontend = APPLICATION / "frontend"
    if not (frontend / "index.html").is_file():
        raise FileNotFoundError("Extract the entire application folder before opening arche-writer.")
    os.environ["PROSELAB_FRONTEND_DIR"] = str(frontend)
    token = secrets.token_urlsafe(32)
    activation = directory / "open-browser.request"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        if os.name == "nt":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}/#token={token}"
        config = uvicorn.Config(create_app(directory=directory, token=token), access_log=False, log_level="warning")
        server = uvicorn.Server(config)
        serving = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            while not server.started and not serving.done():
                await asyncio.sleep(0.05)
            if serving.done():
                await serving
                raise RuntimeError("The local workspace could not start.")
            activation.unlink(missing_ok=True)
            print("arche-writer is ready. Keep this window open while you work.", flush=True)
            print("Close this window or press Ctrl+C to end the session and clear its keys.", flush=True)
            await asyncio.to_thread(open_browser, url, no_browser)
            while not serving.done():
                if activation.exists():
                    activation.unlink(missing_ok=True)
                    await asyncio.to_thread(open_browser, url, no_browser)
                await asyncio.wait({serving}, timeout=0.4)
            await serving
        finally:
            server.should_exit = True
            if not serving.done():
                await serving


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Print the private local launch address.")
    args = parser.parse_args()
    directory = data_directory()
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    with workspace_lock(directory) as first:
        if not first:
            (directory / "open-browser.request").touch(mode=0o600)
            print("Opening your existing arche-writer session.", flush=True)
            return 0
        print("Opening arche-writer…", flush=True)
        try:
            asyncio.run(serve(directory, args.no_browser))
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ImportError, RuntimeError, ValueError, sqlite3.Error) as error:
        print(f"arche-writer could not open ({type(error).__name__}).", file=sys.stderr, flush=True)
        print("Extract the entire ZIP in a writable folder and open arche-writer again.", file=sys.stderr, flush=True)
        raise SystemExit(1)
