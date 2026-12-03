import hashlib
from pathlib import Path

import pytest

from prose_lab.core import MODEL_REPO, MODEL_REVISION
from prose_lab.installer import download_worker
from prose_lab.writer import status


def fake_snapshot(target: Path, corrupt=False):
    for name in (
        "config.json",
        "model-00001-of-00003.safetensors",
        "model-00002-of-00003.safetensors",
        "model-00003-of-00003.safetensors",
    ):
        data = b'{"model_type":"fixture"}' if name == "config.json" else b"fixture bytes, not a model"
        path = target / name
        path.write_bytes(data)
        receipt = target / ".cache/huggingface/download" / (name + ".metadata")
        receipt.parent.mkdir(parents=True, exist_ok=True)
        expected = "0" * 64 if corrupt else hashlib.sha256(data).hexdigest()
        receipt.write_text(MODEL_REVISION + "\n" + expected + "\n0\n")


def test_download_pinned_checksum_and_resume_existing_manifest(tmp_path, monkeypatch):
    calls = []

    def download(repo, revision, local_dir, max_workers, token):
        calls.append((repo, revision, max_workers, token))
        fake_snapshot(local_dir)

    monkeypatch.setattr("huggingface_hub.snapshot_download", download)
    progress = []
    result = download_worker({"model_path": str(tmp_path)}, progress.append)
    assert calls == [(MODEL_REPO, MODEL_REVISION, 2, False)]
    assert result["revision"] == MODEL_REVISION
    assert (tmp_path / "prose-lab-verification.json").is_file()
    # Existing app-generated manifest is not mistaken for a downloaded file lacking a receipt.
    second = download_worker({"model_path": str(tmp_path)}, progress.append)
    assert second["bytes"] == result["bytes"]
    assert any(event["phase"] == "verifying" for event in progress)


def test_download_rejects_changed_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "huggingface_hub.snapshot_download", lambda *args, **kwargs: fake_snapshot(kwargs["local_dir"], True)
    )
    with pytest.raises(ValueError, match="checksum"):
        download_worker({"model_path": str(tmp_path)}, lambda event: None)
    assert not (tmp_path / "prose-lab-verification.json").exists()


def test_partial_sharded_model_not_reported_ready(tmp_path, monkeypatch):
    monkeypatch.setattr("platform.system", lambda: "Darwin")
    monkeypatch.setattr("platform.machine", lambda: "arm64")
    (tmp_path / "config.json").write_text("{}")
    (tmp_path / "model-1.safetensors").write_bytes(b"partial")
    (tmp_path / "model.safetensors.index.json").write_text(
        '{"weight_map":{"a":"model-1.safetensors","b":"missing-2.safetensors"}}'
    )
    result = status({"provider": "mlx", "model_path": str(tmp_path), "python_path": "", "model_name": "fixture"})
    assert not result["available"]


@pytest.mark.parametrize("mode,offline", [("--worker", "1"), ("--download", "0")])
def test_worker_scrubs_credentials_and_sets_explicit_hub_privacy(tmp_path, monkeypatch, mode, offline):
    import io
    import json
    import threading

    from prose_lab.writer import Writer

    captured = {}
    monkeypatch.setenv("PANGRAM_API_KEY", "private-test-key")
    monkeypatch.setenv("HF_TOKEN", "private-test-hf-key")
    monkeypatch.setenv("PROSELAB_AUTH_TOKEN", "private-test-session")
    monkeypatch.setenv("HF_HUB_DISABLE_IMPLICIT_TOKEN", "0")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")

    class Process:
        stdout = io.StringIO("")
        returncode = 0

        def __init__(self, command, **kwargs):
            captured.update(kwargs["env"])
            Path(command[-1]).write_text(json.dumps({"text": "fixture output"}))

        def poll(self):
            return 0

    monkeypatch.setattr("subprocess.Popen", Process)
    result = Writer(tmp_path).run_process(mode, {"text": "fixture source"}, {}, threading.Event(), lambda event: None)
    assert result["text"] == "fixture output"
    assert not {"PANGRAM_API_KEY", "HF_TOKEN", "PROSELAB_AUTH_TOKEN"} & captured.keys()
    assert captured["HF_HUB_DISABLE_IMPLICIT_TOKEN"] == "1"
    assert captured["HF_HUB_DISABLE_TELEMETRY"] == "1"
    assert captured["DO_NOT_TRACK"] == "1"
    assert captured["HF_HUB_OFFLINE"] == offline


def test_interrupted_managed_download_stays_unavailable_until_verified(tmp_path, monkeypatch):
    from prose_lab.core import Settings
    from prose_lab.writer import status

    settings = Settings(model_path=str(tmp_path), python_path=__file__).model_dump()
    monkeypatch.setattr("platform.system", lambda: "Darwin")
    monkeypatch.setattr("platform.machine", lambda: "arm64")

    def interrupted(repo, revision, local_dir, **kwargs):
        fake_snapshot(local_dir)
        assert not status(settings)["available"]
        raise InterruptedError()

    monkeypatch.setattr("huggingface_hub.snapshot_download", interrupted)
    with pytest.raises(InterruptedError):
        download_worker({"model_path": str(tmp_path)}, lambda _: None)
    assert not status(settings)["available"]
    monkeypatch.setattr(
        "huggingface_hub.snapshot_download", lambda repo, revision, local_dir, **kw: fake_snapshot(local_dir)
    )
    download_worker({"model_path": str(tmp_path)}, lambda _: None)
    assert status(settings)["available"]


def test_finishing_download_retains_new_hosted_setting(tmp_path):
    import threading

    from prose_lab.core import HEMMINGWAY_API, HEMMINGWAY_MODEL, Configuration
    from prose_lab.installer import ModelInstaller

    config = Configuration(tmp_path)
    started, resume = threading.Event(), threading.Event()

    class Worker:
        def run_process(self, *args):
            started.set()
            assert resume.wait(2)
            return {"model_path": str(tmp_path / "local-model"), "bytes": 42}

    installer = ModelInstaller(config, Worker())
    thread = threading.Thread(target=installer._run, args=(config.snapshot(), tmp_path / "local-model"))
    thread.start()
    try:
        assert started.wait(2)
        config.update_fields(provider="openai_compatible", base_url=HEMMINGWAY_API, model_name=HEMMINGWAY_MODEL)
    finally:
        resume.set()
        thread.join(2)
    settings = config.snapshot()
    assert settings["model_path"] == str(tmp_path / "local-model")
    assert settings["provider"] == "openai_compatible" and settings["base_url"] == HEMMINGWAY_API


def test_config_keeps_the_virtual_environment_interpreter_symlink(tmp_path):
    import sys

    from prose_lab.core import Configuration, Settings

    python = tmp_path / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    config = Configuration(tmp_path / "workspace")
    config.update(Settings(python_path=str(python)))
    assert Configuration(config.directory).snapshot()["python_path"] == str(python)
