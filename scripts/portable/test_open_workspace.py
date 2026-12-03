"""An isolated end-to-end check for the portable launcher's shared lifecycle."""

import hashlib
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest


@pytest.mark.parametrize("previous_name", [
    None,
    "Arche-writing" if os.name == "nt" else "arche-writing",
    "Text Rewrite" if os.name == "nt" else "text-rewrite",
], ids=["fresh", "upgrade-0.1.6", "upgrade-0.1.5"])
def test_double_launch_reuses_private_workspace_and_restarts_with_new_key(tmp_path, previous_name):
    application = tmp_path / "arche-writer"
    (application / "frontend").mkdir(parents=True)
    (application / "frontend/index.html").write_text("<h1>Portable workspace</h1>")
    script = application / "open_workspace.py"
    shutil.copyfile(Path(__file__).with_name("open_workspace.py"), script)
    env = {**os.environ, "XDG_DATA_HOME": str(tmp_path / "user"), "LOCALAPPDATA": str(tmp_path / "user"),
           "PYTHONUNBUFFERED": "1"}
    expected = tmp_path / "user" / (previous_name or "arche-writer") / "data"
    if previous_name:
        expected.mkdir(parents=True)
    command = [sys.executable, str(script), "--no-browser"]
    http = build_opener(ProxyHandler({}))

    def start():
        child = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        urls = queue.Queue()

        def collect():
            for line in child.stdout:
                if line.startswith("http://127.0.0.1:"):
                    urls.put(line.strip())

        threading.Thread(target=collect, daemon=True).start()
        return child, urls

    def stop(child):
        if os.name == "nt":
            child.terminate()
        else:
            child.send_signal(signal.SIGINT)
        try:
            child.wait(timeout=10)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)

    child, urls = start()
    try:
        first = urls.get(timeout=12)
        assert (expected / "browser.lock").is_file()
        base, token = first.split("/#token=")
        with http.open(base, timeout=3) as response:
            assert response.read() == b"<h1>Portable workspace</h1>"
        with http.open(base + "/health", timeout=3) as response:
            assert json.load(response)["instance_id"] == hashlib.sha256(token.encode()).hexdigest()
        with pytest.raises(HTTPError) as denial:
            http.open(base + "/api/bootstrap", timeout=3)
        assert denial.value.code == 401
        request = Request(base + "/api/bootstrap", headers={"X-Prose-Token": token})
        with http.open(request, timeout=3) as response:
            assert response.status == 200
        again = subprocess.run(command, env=env, capture_output=True, text=True, timeout=6, check=True)
        assert "existing arche-writer session" in again.stdout
        assert urls.get(timeout=6) == first
    finally:
        stop(child)
    child, urls = start()
    try:
        second = urls.get(timeout=12)
        assert second.split("/#token=")[1] != token
    finally:
        stop(child)
