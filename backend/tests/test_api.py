import json
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from prose_lab.app import create_app
from prose_lab.core import quality_check
from prose_lab.pangram import Pangram, PendingScan, UncertainScan, price
from prose_lab.writer import chunks, worker_command


class FakeWriter:
    def review(self, source, draft, settings, cancel, progress, writer_key="", *, verify=False, grounding=False):
        record = {"comparison": "Fixture accepts this draft.", "issues" if verify else "edits": []}
        if grounding:
            import re

            ids = [int(i) for i in re.findall(r"^\[(\d+)\]", draft, re.MULTILINE)]
            record = {
                "comparison": "Fixture source check.",
                "checks": [{"id": i, "source_id": 1, "reason": "Fixture evidence.", "supported": True} for i in ids],
            }
        return {"text": json.dumps(record), "finish_reason": "stop"}

    def stop(self):
        pass

    def generate(self, text, settings, style, instructions, seed, cancel, progress, writer_key=""):
        progress({"message": "Test writer running."})
        return {
            "text": text.replace("draft", "revised"),
            "finish_reason": "stop",
            "provenance": {"seed": seed, "style": style},
        }


class FakeProvider:
    submitted = []
    polled = []
    uncertain = False
    pending = False
    label = "Human"

    def __init__(self, key):
        self.key = key

    def close(self):
        pass

    def account(self):
        return ["default", "pangram-4"], {"available_balance_usd": "10.00"}

    def submit(self, text, selector):
        self.submitted.append((text, selector))
        if self.uncertain:
            raise UncertainScan("Submission uncertain.")
        return "task_" + str(len(self.submitted))

    def poll(self, task, text, cancel):
        self.polled.append(task)
        if self.pending:
            raise PendingScan("GET timed out.")
        return {
            "stage": "STAGE_SUCCESS",
            "text": text,
            "version": "4.1",
            "prediction_short": self.label,
            "fraction_ai": 0 if self.label == "Human" else 0.8,
            "fraction_human": 1 if self.label == "Human" else 0.2,
            "fraction_ai_assisted": 0,
            "windows": [{"text": text, "start_index": 0, "end_index": len(text), "label": self.label}],
        }


@pytest.fixture
def api(tmp_path):
    FakeProvider.submitted = []
    FakeProvider.polled = []
    FakeProvider.uncertain = False
    FakeProvider.pending = False
    FakeProvider.label = "Human"
    app = create_app(tmp_path, token="test-token", provider_factory=FakeProvider, writer=FakeWriter())
    with TestClient(app, base_url="http://127.0.0.1", headers={"X-Prose-Token": "test-token"}) as client:
        client.put(
            "/api/settings",
            json={"provider": "openai_compatible", "base_url": "http://127.0.0.1:1234/v1", "model_name": "fixture"},
        )
        yield client, app, tmp_path


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<p>" + "art/design " * 3001 + "</p>", 6002),
        ('<p>Read <a href="https://library.example.org/notes">this</a>.</p>', 2),
        ("<p>本/文 · l’année's-end</p>", 3),
    ],
)
def test_unsaved_word_count_agrees_with_saved_scannable_text(api, html, expected):
    client, _, _ = api
    count = client.post("/api/word-count", json={"html": html})
    assert count.status_code == 200
    assert client.get("/api/documents").json() == []
    saved = client.post("/api/documents", json={"html": html}).json()["versions"][0]
    assert count.json()["word_count"] == saved["word_count"] == expected


def document(client, text="This draft explains ticket 1001 and its history. Read the records carefully."):
    result = client.post("/api/documents", json={"title": "Lesson", "html": "<p>" + text + "</p>"})
    assert result.status_code == 200, result.text
    return result.json()


def job_request(client, doc, action="rewrite", **overrides):
    body = {
        "document_id": doc["id"],
        "version_id": doc["versions"][0]["id"],
        "action": action,
        "budget_cents": 100,
        "max_attempts": 1,
        "model_selector": "pangram-4" if action != "rewrite" else "",
        **overrides,
    }
    preview = client.post("/api/jobs/preview", json=body)
    assert preview.status_code == 200, preview.text
    body.update(
        preview_id=preview.json()["preview_id"],
        approved_cents=preview.json()["reserve_cents"],
        idempotency_key="test-job-12345",
    )
    return body, preview.json()


def terminal(client, jid):
    for _ in range(100):
        job = client.get("/api/jobs/" + jid).json()
        if job["status"] not in {"queued", "running"}:
            return job
        time.sleep(0.01)
    pytest.fail("Job did not finish")


def connect(client):
    assert client.post("/api/credentials", json={"pangram_key": "pangram-secret-value"}).status_code == 200


def test_auth_host_origin_and_sanitized_validation(api):
    client, app, path = api
    assert client.get("/health", headers={"X-Prose-Token": ""}).status_code == 200
    assert client.get("/api/documents", headers={"X-Prose-Token": ""}).status_code == 401
    assert client.get("/api/bootstrap", headers={"Host": "evil.example"}).status_code == 403
    assert client.get("/api/bootstrap", headers={"Origin": "https://evil.example"}).status_code == 403
    key = "do-not-echo-secret"
    response = client.post("/api/credentials", json={"pangram_key": {"key": key}})
    assert response.status_code == 422 and key not in response.text
    response = client.post("/api/credentials", json={"pangram_key": key + "\n"})
    assert response.status_code == 400 and key not in response.text


def test_invalid_local_model_index_leaves_the_workspace_accessible(api):
    client, _, directory = api
    model = directory / "incomplete-model"
    model.mkdir()
    (model / "config.json").write_text("{}")
    (model / "part.safetensors").touch()
    (model / "model.safetensors.index.json").write_text('{"weight_map":null}')
    response = client.put("/api/settings", json={"model_path": str(model)})
    assert response.status_code == 200
    assert not response.json()["writer"]["available"]
    assert client.get("/api/bootstrap").status_code == 200


@pytest.mark.parametrize("denied", ["config.json", ".cache/prose-lab-installing", "custom-python"])
def test_inaccessible_writer_files_leave_the_workspace_accessible(api, monkeypatch, denied):
    client, _, directory = api
    model = directory / "model"
    model.mkdir()
    (model / "config.json").write_text("{}")
    (model / "part.safetensors").touch()
    python = model / "custom-python"
    python.touch()
    # A root test runner can read chmod(0) fixtures. Raise the OS error on
    # the one affected operation so this check also covers those environments.
    method = "stat" if denied.startswith(".cache/") else "is_file"
    original = getattr(Path, method)

    def controlled(path, *args, **kwargs):
        if path == model / denied:
            raise PermissionError("Access denied")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, method, controlled)
    monkeypatch.setattr("platform.system", lambda: "Darwin")
    monkeypatch.setattr("platform.machine", lambda: "arm64")
    saved = client.put("/api/settings", json={"model_path": str(model), "python_path": str(python)})
    assert saved.status_code == 200
    boot = client.get("/api/bootstrap")
    assert boot.status_code == 200
    assert not boot.json()["writer"]["available"]


def test_credentials_memory_only_and_connection_no_paid_calls(api):
    client, app, path = api
    connect(client)
    assert FakeProvider.submitted == []
    assert "pangram-secret-value" not in client.get("/api/bootstrap").text
    assert "pangram-secret-value" not in client.get("/api/jobs").text
    for file in path.rglob("*"):
        if file.is_file():
            assert b"pangram-secret-value" not in file.read_bytes()
    client.delete("/api/credentials")
    assert not client.get("/api/bootstrap").json()["pangram"]["configured"]


def test_failed_key_replacement_keeps_both_working_connections(api, monkeypatch):
    client, app, path = api
    connect(client)
    assert client.post("/api/credentials", json={"writer_key": "previous-writer-key"}).status_code == 200
    before = client.get("/api/bootstrap").json()["pangram"]
    attempted_key = "invalid-replacement-secret"

    def failed_account(provider):
        raise ValueError("Upstream accidentally echoed " + provider.key)

    monkeypatch.setattr(FakeProvider, "account", failed_account)
    response = client.post(
        "/api/credentials",
        json={"pangram_key": attempted_key, "writer_key": "replacement-writer-key"},
    )
    assert response.status_code == 400 and "left unchanged" in response.text
    assert attempted_key not in response.text and "replacement-writer-key" not in response.text
    assert client.get("/api/bootstrap").json()["pangram"] == before
    assert app.state.config.secrets.get("pangram") == "pangram-secret-value"
    assert app.state.config.secrets.get("writer") == "previous-writer-key"
    assert FakeProvider.submitted == []


def test_invalid_combined_credentials_are_validated_before_account_reads(api, monkeypatch):
    client, app, path = api
    connect(client)
    client.post("/api/credentials", json={"writer_key": "previous-writer-key"})
    reads = []

    def account(provider):
        reads.append(provider.key)
        return ["pangram-4"], {"available_balance_usd": "1.00"}

    monkeypatch.setattr(FakeProvider, "account", account)
    response = client.post(
        "/api/credentials", json={"pangram_key": "replacement-key", "writer_key": "invalid writer secret"}
    )
    assert response.status_code == 400 and "invalid writer secret" not in response.text
    assert reads == []
    assert app.state.config.secrets.get("pangram") == "pangram-secret-value"
    assert app.state.config.secrets.get("writer") == "previous-writer-key"


def test_verified_replacement_updates_both_connections_without_paid_calls(api, monkeypatch):
    client, app, path = api
    connect(client)
    reads = []

    def account(provider):
        reads.append(provider.key)
        return ["pangram-4"], {"available_balance_usd": "2.00"}

    monkeypatch.setattr(FakeProvider, "account", account)
    response = client.post(
        "/api/credentials", json={"pangram_key": "replacement-key", "writer_key": "replacement-writer-key"}
    )
    assert response.status_code == 200
    assert reads == ["replacement-key"]
    assert response.json() == {
        "configured": True,
        "models": ["pangram-4"],
        "balance": {"available_balance_usd": "2.00"},
    }
    assert app.state.config.secrets.get("pangram") == "replacement-key"
    assert app.state.config.secrets.get("writer") == "replacement-writer-key"
    assert "replacement-key" not in response.text and FakeProvider.submitted == []
    response = client.post("/api/credentials", json={"pangram_key": ""})
    assert response.json() == {"configured": False, "models": [], "balance": None}
    assert app.state.config.secrets.get("writer") == "replacement-writer-key"


def test_original_is_immutable_edits_have_no_inherited_score(api):
    client, app, path = api
    doc = document(client)
    source = doc["versions"][0]
    edited = client.post(
        "/api/documents/" + doc["id"] + "/versions", json={"html": "<h1>Revised</h1><p>New material</p>"}
    ).json()
    loaded = client.get("/api/documents/" + doc["id"]).json()
    assert loaded["versions"][0] == source
    assert edited["kind"] == "edit" and edited["scans"] == []
    assert client.get("/api/documents/" + doc["id"] + "/original").content == source["text"].encode()


def test_original_download_after_moving_an_existing_profile(tmp_path):
    directory = tmp_path / "profile"
    app = create_app(directory, token="test-token")
    options = {"base_url": "http://127.0.0.1", "headers": {"X-Prose-Token": "test-token"}}
    raw = b"# Notes\r\nFriday at nine.\r\n"
    with TestClient(app, **options) as client:
        doc = client.post("/api/imports", files={"file": ("notes.md", raw)}).json()
    moved = directory.rename(tmp_path / "restored")
    with TestClient(create_app(moved, token="test-token"), **options) as client:
        response = client.get(doc["original_download_url"])
        assert response.status_code == 200
        assert response.content == raw
        assert "notes.md" in response.headers["Content-Disposition"]


def test_paste_previews_the_same_text_before_a_version_is_saved(api):
    client, _, _ = api
    for body in ({"text": "See **blue**."}, {"html": "<p>See <b>blue</b>.</p>"}):
        r = client.post("/api/paste", json=body)
        assert r.status_code == 200 and r.json()["text"] == "See blue."
        assert "blue" in r.json()["html"]
    assert client.get("/api/documents").json() == []
    saved = client.post("/api/documents", json={"html": r.json()["html"]}).json()
    assert saved["versions"][0]["text"] == r.json()["text"]


def test_edit_keeps_selected_parent_on_a_branch(api):
    client, _, _ = api
    doc = document(client)
    original = doc["versions"][0]["id"]
    url = f"/api/documents/{doc['id']}/versions"
    first = client.post(url, json={"html": "<p>First branch.</p>"}).json()
    sibling = client.post(url, json={"html": "<p>Another branch.</p>", "parent_id": original}).json()
    assert first["parent_id"] == sibling["parent_id"] == original
    foreign = document(client)["versions"][0]["id"]
    assert client.post(url, json={"html": "<p>Third.</p>", "parent_id": foreign}).status_code == 400


def test_import_original_bytes_sanitized_markup_and_links(api):
    client, app, path = api
    raw = b"# Lesson\n\nRead [the source](https://example.com/a).\n\n```sql\nSELECT 1001;\n```\n"
    response = client.post("/api/imports", files={"file": ("../../lesson.md", raw, "text/markdown")})
    assert response.status_code == 200, response.text
    doc = response.json()
    version = doc["versions"][0]
    assert client.get(doc["original_download_url"]).content == raw
    assert version["text"].rstrip() == "Lesson\n\nRead the source.\n\nSELECT 1001;"
    assert 'href="https://example.com/a"' in version["html"]
    assert doc["original_filename"] == "lesson.md"
    doc = client.post(
        "/api/documents",
        json={"html": '<p onclick="evil()">Safe<script>secret()</script><a href="javascript:evil()">link</a></p>'},
    ).json()
    assert "script" not in doc["versions"][0]["html"] and "onclick" not in doc["versions"][0]["html"]


def test_rewrite_zero_detector_calls_and_exact_provenance(api):
    client, app, path = api
    doc = document(client)
    request, preview = job_request(client, doc)
    assert preview["reserve_cents"] == 0
    created = client.post("/api/jobs", json=request)
    assert created.status_code == 200, created.text
    job = terminal(client, created.json()["id"])
    assert job["status"] == "completed" and FakeProvider.submitted == []
    versions = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert len(versions) == 2 and versions[0] == doc["versions"][0]
    assert versions[1]["provenance"]["source_sha256"] == versions[0]["text_sha256"]
    assert versions[1]["scans"] == [] and "revised" in versions[1]["text"]


@pytest.mark.parametrize(("action", "credential"), [("scan", "pangram_key"), ("rewrite", "writer_key")])
def test_changing_billing_credentials_invalidates_existing_preview(api, action, credential):
    client, _, _ = api
    assert client.post("/api/credentials", json={credential: "first-fixture-key"}).status_code == 200
    doc = document(client)
    request, _ = job_request(client, doc, action)
    assert client.post("/api/credentials", json={credential: "replacement-fixture-key"}).status_code == 200

    stale = client.post("/api/jobs", json=request)
    assert stale.status_code == 400 and "fresh preview" in stale.text
    assert not FakeProvider.submitted
    assert len(client.get(f"/api/documents/{doc['id']}").json()["versions"]) == 1

    fresh, _ = job_request(client, doc, action)
    started = client.post("/api/jobs", json=fresh)
    assert started.status_code == 200
    assert terminal(client, started.json()["id"])["status"] == "completed"


def test_paid_request_needs_frozen_sufficient_budget_and_one_approval(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    request, preview = job_request(client, doc, "scan")
    assert preview["estimated_cents"] == 5 and preview["reserve_cents"] == 6 and FakeProvider.submitted == []
    bad = {**request, "approved_cents": 5}
    assert client.post("/api/jobs", json=bad).status_code == 400
    assert FakeProvider.submitted == []
    created = client.post("/api/jobs", json=request).json()
    job = terminal(client, created["id"])
    assert job["status"] == "completed" and job["spent_cents"] == 5 and job["reserved_cents"] == 6
    repeat = client.post("/api/jobs", json=request).json()
    assert repeat["id"] == created["id"] and len(FakeProvider.submitted) == 1
    assert client.post("/api/jobs", json={**request, "idempotency_key": "second-job-12345"}).status_code == 400
    assert len(FakeProvider.submitted) == 1
    scan = client.get("/api/documents/" + doc["id"]).json()["versions"][0]["scans"][0]
    assert scan["label"] == "Human" and scan["provider_version"] == "4.1" and scan["raw_response"]["windows"]


def test_stop_while_preparing_paid_client_skips_submission_and_reservation(api):
    client, app, _ = api
    connect(client)
    doc = document(client)
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()

    class SlowSetupProvider(FakeProvider):
        def __init__(self, key):
            super().__init__(key)
            entered.set()
            assert release.wait(5)

        def close(self):
            finished.set()

    app.state.jobs.provider_factory = SlowSetupProvider
    request, _ = job_request(client, doc, "scan")
    jid = client.post("/api/jobs", json=request).json()["id"]
    assert entered.wait(5)
    try:
        assert client.post(f"/api/jobs/{jid}/cancel").json()["status"] == "cancelled"
    finally:
        release.set()
    assert finished.wait(5)
    assert not FakeProvider.submitted
    state = client.get(f"/api/jobs/{jid}").json()
    assert state["status"] == "cancelled" and state["reserved_cents"] == 0


def test_cached_same_text_avoids_second_paid_submission(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    terminal(client, client.post("/api/jobs", json=body).json()["id"])
    body2, preview = job_request(client, doc, "scan")
    body2["idempotency_key"] = "second-job-12345"
    assert preview["cached"] and preview["reserve_cents"] == 0
    terminal(client, client.post("/api/jobs", json=body2).json()["id"])
    assert len(FakeProvider.submitted) == 1
    scans = client.get("/api/documents/" + doc["id"]).json()["versions"][0]["scans"]
    assert scans[-1]["cached"] and scans[-1]["estimated_cents"] == 0


def test_uncertain_post_not_retried_or_released_on_restart(api):
    client, app, path = api
    connect(client)
    FakeProvider.uncertain = True
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["status"] == "uncertain" and job["reserved_cents"] == 6
    assert job["can_retrieve_result"] is False
    assert client.get("/api/jobs").json()[0]["can_retrieve_result"] is False
    assert client.post("/api/jobs/" + job["id"] + "/resume").status_code == 400
    from prose_lab.store import Store

    restarted = Store(path)
    assert restarted.job(job["id"])["reserved_cents"] == 6
    assert restarted.pending(job["id"])[0]["state"] == "uncertain"
    body2, _ = job_request(client, doc, "scan")
    body2["idempotency_key"] = "second-job-12345"
    second = terminal(client, client.post("/api/jobs", json=body2).json()["id"])
    assert second["status"] == "failed" and len(FakeProvider.submitted) == 1


def test_get_timeout_resume_uses_saved_task_without_post(api):
    client, app, path = api
    connect(client)
    FakeProvider.pending = True
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["status"] == "uncertain" and job["pending_scans"][0]["task_id"] == "task_1"
    assert job["can_retrieve_result"] is True
    assert client.get("/api/jobs").json()[0]["can_retrieve_result"] is True
    assert client.post("/api/jobs/" + job["id"] + "/cancel").json()["status"] == "uncertain"
    FakeProvider.pending = False
    assert client.post("/api/jobs/" + job["id"] + "/resume").status_code == 200
    recovered = terminal(client, job["id"])
    assert recovered["status"] == "completed" and recovered["spent_cents"] == 5 and len(FakeProvider.submitted) == 1


@pytest.mark.parametrize("recovered_label,reason,winning_index", [("AI", "scan_recovered", 0), ("Human", "human", 1)])
def test_recovery_selects_best_without_new_generation_or_charges(api, recovered_label, reason, winning_index):
    client, app, _ = api
    connect(client)

    class PausingProvider(FakeProvider):
        pause = True

        def poll(self, task, text, cancel):
            if task == "task_2" and self.pause:
                raise PendingScan("Interrupted polling.")
            self.label = "Mixed" if task == "task_1" else recovered_label
            return super().poll(task, text, cancel)

    app.state.jobs.provider_factory = PausingProvider
    doc = document(client)
    req, _ = job_request(client, doc, "rewrite_scan", scan_original=True, max_attempts=3)
    paused = terminal(client, client.post("/api/jobs", json=req).json()["id"])
    assert paused["status"] == "uncertain"
    assert paused["best_version_id"] == doc["versions"][0]["id"]
    assert len(FakeProvider.submitted) == 2
    PausingProvider.pause = False
    assert client.post("/api/jobs/" + paused["id"] + "/resume").status_code == 200
    job = terminal(client, paused["id"])
    versions = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert job["best_version_id"] == versions[winning_index]["id"] and job["stop_reason"] == reason
    assert versions[1]["scans"][0]["label"] == recovered_label
    assert len(versions) == len(FakeProvider.submitted) == 2


def test_quality_blocks_truncated_and_missing_literals_without_scans(api):
    client, app, path = api
    connect(client)
    app.state.jobs.writer.generate = lambda *args, **kwargs: {
        "text": "This draft omits required identifiers.",
        "finish_reason": "length",
    }
    doc = document(client)
    body, _ = job_request(client, doc, "rewrite_scan")
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert FakeProvider.submitted == [] and job["result_version_ids"]
    candidate = client.get("/api/documents/" + doc["id"]).json()["versions"][-1]
    assert candidate["quality"]["blockers"] and "1001" in candidate["quality"]["missing_literals"]


def test_preview_invalid_after_settings_change_and_unknown_selector(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    client.put("/api/settings", json={"provider": "openai_compatible", "model_name": "changed"})
    assert client.post("/api/jobs", json=body).status_code == 400
    with pytest.raises(ValueError):
        price(100, "default")
    with pytest.raises(ValueError):
        price(100, "pangram-5")
    assert not FakeProvider.submitted


def test_literal_tokens_not_substrings_and_lossless_chunk_tail():
    quality = quality_check(
        "Ticket 1001. See https://example.com/a and `x`.",
        "Ticket 10010. See https://example.com/ab and `xx`.",
        "stop",
        100,
    )
    assert {"1001", "https://example.com/a", "x"} <= set(quality["missing_literals"])
    source = "# Heading\n\n" + "word " * 1700 + "\n\n```sql\nSELECT 42;\n```\n\nLAST TAIL SENTENCE."
    pieces = chunks(source)
    assert "".join(p["text"] for p in pieces) == source
    assert any(p["protected"] and "SELECT 42" in p["text"] for p in pieces)
    assert pieces[-1]["text"].endswith("LAST TAIL SENTENCE.")
    with pytest.raises(ValueError):
        chunks("word " * 6001)


def test_pangram_real_wire_contract_and_failed_stage_never_human():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.headers["x-api-key"] == "secret"
        if request.method == "POST":
            data = json.loads(request.content)
            assert data == {"text": "Exact 123 text", "model": "pangram-4", "public_dashboard_link": False}
            return httpx.Response(200, json={"task_id": "saved-id"})
        return httpx.Response(200, json={"stage": "STAGE_FAILED", "prediction_short": "Human", "fraction_ai": 0})

    provider = Pangram(
        "secret", httpx.Client(base_url="https://text.external-api.pangram.com", transport=httpx.MockTransport(handler))
    )
    tid = provider.submit("Exact 123 text", "pangram-4")
    with pytest.raises(PendingScan):
        provider.poll(tid, "Exact 123 text", threading.Event())
    assert len(calls) == 2
    provider.close()


@pytest.mark.parametrize("bad_fields", [None, {"text": None}, {"prediction_short": []}, {"fraction_ai": True}])
def test_malformed_paid_result_can_be_recovered_without_a_second_charge(api, bad_fields):
    client, app, _ = api
    connect(client)
    doc = document(client)
    source = doc["versions"][0]["text"]
    good = FakeProvider("fixture").poll("fixture", source, None)
    calls = []

    def handler(request):
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(200, json={"task_id": "saved-task"})
        if len(calls) == 2:
            return httpx.Response(200, json=[] if bad_fields is None else good | bad_fields)
        return httpx.Response(200, json=good)

    app.state.jobs.provider_factory = lambda key: Pangram(
        key, httpx.Client(base_url="https://fixture.invalid", transport=httpx.MockTransport(handler))
    )
    request, _ = job_request(client, doc, "scan")
    jid = client.post("/api/jobs", json=request).json()["id"]
    unresolved = terminal(client, jid)
    assert unresolved["status"] == "uncertain" and unresolved["reserved_cents"] == 6
    assert client.get(f"/api/documents/{doc['id']}").json()["versions"][0]["scans"] == []
    assert client.post(f"/api/jobs/{jid}/resume").status_code == 200
    assert terminal(client, jid)["spent_cents"] == 5
    assert calls == ["POST", "GET", "GET"]


def test_post_network_timeout_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("secret provider data")

    provider = Pangram(
        "secret", httpx.Client(base_url="https://text.external-api.pangram.com", transport=httpx.MockTransport(handler))
    )
    with pytest.raises(UncertainScan) as error:
        provider.submit("content", "pangram-4")
    assert len(calls) == 1 and "secret provider data" not in str(error.value)
    provider.close()


def test_no_redirect_credential_forwarding():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(302, headers={"Location": "https://evil.example/"})

    provider = Pangram(
        "secret",
        httpx.Client(
            base_url="https://text.external-api.pangram.com",
            transport=httpx.MockTransport(handler),
            follow_redirects=False,
        ),
    )
    with pytest.raises(UncertainScan):
        provider.submit("content", "pangram-4")
    assert len(calls) == 1
    provider.close()


def test_worker_launch_protocol(monkeypatch):
    monkeypatch.setattr("sys.frozen", True, raising=False)
    result = worker_command("--worker", Path("/tmp/input"), Path("/tmp/output"))
    assert result[1:] == ["--worker", "/tmp/input", "/tmp/output"]
    assert worker_command("--worker", Path("/tmp/input"), Path("/tmp/output"), "/python")[1:3] == ["-m", "prose_lab"]


def test_feedback_revises_flagged_paragraph_and_returns_to_best_after_regression(api):
    client, app, _ = api
    connect(client)
    calls = []
    trials = [
        "The first explanation is clear.\n\nThe second paragraph needs some work.",
        "A less helpful second paragraph.",
        "The example comes first. Both ideas are present in the explanation.",
    ]

    def generate(text, settings, style, instructions, seed, cancel, progress, writer_key=""):
        calls.append((text, style, instructions, seed))
        return {"text": trials[len(calls) - 1], "finish_reason": "stop"}

    class FeedbackProvider(FakeProvider):
        def poll(self, task, text, cancel):
            result = super().poll(task, text, cancel)
            label, human = [("AI", 0.01), ("Mixed", 0.64), ("AI", 0.08), ("Human", 0.93)][len(self.polled) - 1]
            result.update(prediction_short=label, fraction_human=human, fraction_ai=1 - human)
            if label == "Mixed":
                echo = " ".join(text.split())
                cut = echo.index(" The second")
                result.update(
                    text=echo,
                    windows=[
                        {"text": echo[:cut], "label": "Human Written", "start_index": 0, "end_index": cut},
                        {"text": echo[cut:], "label": "AI-Generated", "start_index": cut, "end_index": len(echo)},
                    ],
                )
            return result

    app.state.jobs.writer.generate = generate
    app.state.jobs.provider_factory = FeedbackProvider
    doc = document(client, "The original explanation compares a first idea and a second idea.")
    body, preview = job_request(client, doc, "rewrite_scan", scan_original=True, max_attempts=5, budget_cents=200)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    versions = client.get("/api/documents/" + doc["id"]).json()["versions"]
    original, improved, regressed, winning = versions
    assert job["status"] == "completed" and job["attempt"] == 3
    assert job["stop_reason"] == "human" and job["best_version_id"] == winning["id"]
    assert len(FakeProvider.submitted) == 4
    assert calls[0] == (original["text"], "simple", "", 418)
    assert calls[1][0] == "The second paragraph needs some work."
    assert regressed["text"] == "The first explanation is clear.\n\n" + trials[1]
    assert FakeProvider.submitted[2][0] == regressed["text"]
    assert regressed["provenance"]["feedback_scan_id"] == improved["scans"][0]["id"]
    assert calls[2][:2] == (improved["text"], "case_first")
    assert winning["parent_id"] == regressed["parent_id"] == improved["id"]
    assert job["reserved_cents"] <= preview["reserve_cents"] <= body["budget_cents"]


def test_free_local_retries_stop_when_the_only_paid_check_is_used(api, monkeypatch):
    client, app, _ = api
    connect(client)
    monkeypatch.setattr("prose_lab.jobs.status", lambda *args, **kwargs: {"available": True})
    client.put("/api/settings", json={"provider": "mlx"}).raise_for_status()
    doc = document(client, "This draft discusses opening hours.")
    FakeProvider.label = "AI"

    body, preview = job_request(client, doc, "rewrite_scan", scan_original=False, max_attempts=5, budget_cents=6)
    assert (preview["max_attempts"], preview["max_scans"]) == (5, 1)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "budget_limit" and job["attempt"] == 1
    assert len(FakeProvider.submitted) == 1 and job["reserved_cents"] == 6


@pytest.mark.parametrize("local_tight_budget", [True, False])
def test_rejected_broad_change_retries_the_whole_source_before_scanning(api, monkeypatch, local_tight_budget):
    client, app, _ = api
    connect(client)
    doc = client.post(
        "/api/documents",
        json={
            "title": "Exhibit",
            "html": "<p>The gallery admits visitors after noon. Tickets include the archive.</p>",
        },
    ).json()
    source = doc["versions"][0]["text"]
    bad = "Admission is always free and the archive is closed."
    expected = "Visitors may enter after noon. The ticket covers the archive."
    generations, reviews = [], []

    def generate(passage, settings, style, *args):
        generations.append((passage, style))
        return {"text": bad if len(generations) == 1 else expected, "finish_reason": "stop"}

    def review(original, draft, *args, **kwargs):
        reviews.append((original, draft))
        result = {"comparison": "The opening time and archive admission agree."}
        result["issues" if kwargs.get("verify") else "edits"] = []
        if draft == bad:
            result.update(reject_reason="It changes both admission and access.", source_quote=source, draft_quote=bad)
        return {"text": json.dumps(result), "finish_reason": "stop"}

    app.state.jobs.writer.generate = generate
    app.state.jobs.writer.review = review
    if local_tight_budget:
        monkeypatch.setattr("prose_lab.jobs.status", lambda *args, **kwargs: {"available": True})
        assert client.put("/api/settings", json={"provider": "mlx"}).status_code == 200
    body, preview = job_request(
        client, doc, "rewrite_scan", max_attempts=2, budget_cents=6 if local_tight_budget else 100
    )
    if local_tight_budget:
        assert preview["max_attempts"] == 2 and preview["max_scans"] == 1 and preview["reserve_cents"] == 6
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    _, blocked, accepted = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert job["stop_reason"] == "human"
    assert generations == [(source, "simple"), (source, "case_first")]
    assert reviews == [(source, bad), (source, expected), (source, expected)]
    assert blocked["quality"]["blockers"] and not blocked["scans"]
    assert accepted["text"] == expected and accepted["provenance"]["strategy"] == "case_first"
    assert FakeProvider.submitted == [(expected, "pangram-4")]


@pytest.mark.parametrize("finish", ["length", "incomplete", None])
def test_incomplete_writing_is_retained_and_bypasses_review_and_paid_scoring(api, finish):
    client, app, _ = api
    connect(client)
    doc = document(client, "The gallery admits visitors after noon. Tickets include the archive.")
    app.state.jobs.writer.generate = lambda *args: {
        "text": "The gallery admits visitors after",
        "finish_reason": finish,
    }
    app.state.jobs.writer.review = lambda *args: pytest.fail("An unfinished piece reached review.")
    body, _ = job_request(client, doc, "rewrite_scan")
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    candidate = client.get("/api/documents/" + doc["id"]).json()["versions"][-1]
    assert job["status"] == "completed" and job["stop_reason"] == "quality_blocked"
    assert candidate["quality"]["blockers"] and candidate["scans"] == []
    assert not FakeProvider.submitted


def test_mixed_original_gets_one_full_trial_then_its_flagged_paragraph(api):
    client, app, _ = api
    connect(client)
    doc = client.post(
        "/api/documents", json={"title": "Passage", "html": "<p>Keep this paragraph.</p><p>Clarify this one.</p>"}
    ).json()
    source = doc["versions"][0]
    calls = []

    def generate(text, *args):
        calls.append(text)
        new_text = "The full rewrite makes a different point." if len(calls) == 1 else "This point is clearer."
        return {"text": new_text, "finish_reason": "stop"}

    class BaselineProvider(FakeProvider):
        def poll(self, task, text, cancel):
            result = super().poll(task, text, cancel)
            if len(self.polled) == 1:
                echo = " ".join(text.split())
                cut = echo.index(" Clarify")
                return dict(
                    result,
                    text=echo,
                    prediction_short="Mixed",
                    fraction_ai=0.4,
                    fraction_human=0.6,
                    windows=[
                        {"text": echo[:cut], "label": "Human Written", "start_index": 0, "end_index": cut},
                        {"text": echo[cut:], "label": "AI-Generated", "start_index": cut, "end_index": len(echo)},
                    ],
                )
            if len(self.polled) == 2:
                return dict(result, prediction_short="AI", fraction_ai=1, fraction_human=0)
            return result

    app.state.jobs.writer.generate = generate
    app.state.jobs.provider_factory = BaselineProvider
    body, _ = job_request(client, doc, "rewrite_scan", scan_original=True, max_attempts=3, budget_cents=100)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "human"
    assert calls == [source["text"], "Clarify this one."]
    assert FakeProvider.submitted[-1][0] == source["text"].replace("Clarify this one.", "This point is clearer.")


def test_verified_duplicate_original_stops_without_writing_or_charging(api):
    client, app, _ = api
    connect(client)
    first = document(client)
    req, _ = job_request(client, first, "scan")
    assert terminal(client, client.post("/api/jobs", json=req).json()["id"])["stop_reason"] == "human"
    second = document(client)
    body, _ = job_request(client, second, "rewrite_scan", scan_original=False)
    body["idempotency_key"] = "cached-human-source"
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    version = client.get("/api/documents/" + second["id"]).json()["versions"][0]
    assert job["stop_reason"] == "human" and job["best_version_id"] == version["id"]
    assert job["reserved_cents"] == 0 and job["result_version_ids"] == []
    assert version["scans"][0]["label"] == "Human" and version["scans"][0]["cached"]
    assert len(FakeProvider.submitted) == 1


def test_unsafe_window_offsets_fall_back_to_complete_text():
    from prose_lab.feedback import flagged_paragraphs

    source = "Shared ideas.\n\nOther ideas."
    scan = {
        "label": "Mixed",
        "raw_response": {
            "text": source,
            "windows": [{"text": "Other ideas.", "start_index": 0, "end_index": 12, "label": "AI-Generated"}],
        },
    }
    assert flagged_paragraphs(source, scan) == []


def test_running_job_blocks_key_endpoint_change_and_cancels(api):
    client, app, path = api
    entered, release = threading.Event(), threading.Event()

    def generate(*args, **kwargs):
        entered.set()
        assert release.wait(2)
        return {"text": args[0], "finish_reason": "stop"}

    app.state.jobs.writer.generate = generate
    doc = document(client)
    body, _ = job_request(client, doc)
    job = client.post("/api/jobs", json=body).json()
    assert entered.wait(1)
    assert client.put("/api/settings", json={"provider": "mlx"}).status_code == 400
    assert client.post("/api/credentials", json={"writer_key": "new-key"}).status_code == 400
    assert client.delete("/api/credentials").status_code == 400
    client.post("/api/jobs/" + job["id"] + "/cancel")
    release.set()
    result = terminal(client, job["id"])
    assert result["status"] == "cancelled" and FakeProvider.submitted == []


def test_expired_preview_requires_fresh_approval(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    with app.state.store.connect() as db:
        db.execute("UPDATE previews SET created_at='2000-01-01T00:00:00+00:00' WHERE id=?", (body["preview_id"],))
    assert client.post("/api/jobs", json=body).status_code == 400
    assert FakeProvider.submitted == []


def test_model_install_requires_ack_and_never_on_bootstrap(api):
    client, app, path = api
    assert client.get("/api/bootstrap").status_code == 200
    assert client.get("/api/model-install").json()["status"] == "idle"
    response = client.post("/api/model-install", json={"acknowledge_noncommercial": False})
    assert response.status_code == 400
    assert client.get("/api/model-install").json()["status"] == "idle"


def test_cited_prose_is_rewritten_with_explicit_literal_prompt():
    from prose_lab.writer import system_prompt

    linked = "A proposed exercise cites [the source](https://example.com/research) and does not claim it has happened."
    text = "Rewrite this introduction.\n\n" + linked + "\n\nRewrite this conclusion."
    parts = chunks(text)
    assert "".join(p["text"] for p in parts) == text
    assert all(not p["protected"] for p in parts if "https://example.com/research" in p["text"])
    prompt = system_prompt("natural", "", linked)
    assert "https://example.com/research" in prompt
    assert "hypothetical or proposed" in prompt


def test_health_proves_backend_instance_without_exposing_token(api):
    from prose_lab.core import digest

    client, app, path = api
    body = client.get("/health", headers={"X-Prose-Token": ""}).json()
    assert body["instance_id"] == digest("test-token")
    assert "test-token" not in json.dumps(body)


def test_new_numbers_and_urls_block_scoring_even_when_original_literals_survive(api):
    client, app, path = api
    connect(client)
    app.state.jobs.writer.generate = lambda *args, **kwargs: {
        "text": args[0] + " The recovered database contains 3000 records. See https://invented.example/claim.",
        "finish_reason": "stop",
    }
    doc = document(client)
    body, _ = job_request(client, doc, "rewrite_scan")
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    candidate = client.get("/api/documents/" + doc["id"]).json()["versions"][-1]
    assert "3000" in candidate["quality"]["added_literals"]
    assert any(value.startswith("https://invented.example/claim") for value in candidate["quality"]["added_literals"])
    assert not candidate["quality"]["missing_literals"]
    assert candidate["quality"]["blockers"] and candidate["scans"] == []
    assert FakeProvider.submitted == [] and job["spent_cents"] == job["reserved_cents"] == 0


def test_existing_numbers_with_added_inline_formatting_are_not_new_literals():
    source = "The fixture contains ticket 1001 with exactly 25 events and 10% urgent requests."
    candidate = "The fixture contains ticket `1001` with exactly **25** events and **10%** urgent requests."
    check = quality_check(source, candidate, "stop", 100)
    assert check["added_literals"] == []
    assert check["missing_literals"] == []
    assert check["blockers"] == []


def test_numeric_addition_is_not_hidden_by_similar_existing_token():
    check = quality_check("Use ticket 1001.", "Use ticket 1001 or 10010.", "stop", 100)
    assert check["added_literals"] == ["10010"]
    assert check["blockers"]


def known_blocked_version(app, doc):
    text = "A draft incorrectly introduces 3000 records."
    return app.state.store.add_version(
        doc["id"],
        "rewrite",
        doc["versions"][0]["id"],
        "<p>" + text + "</p>",
        text,
        quality={
            "warnings": ["Known invention"],
            "blockers": ["Invented number"],
            "added_literals": ["3000"],
            "missing_literals": [],
        },
    )


@pytest.mark.parametrize("action,scan_original", [("scan", False), ("rewrite_scan", True)])
def test_known_blocked_draft_rejects_direct_scan_and_baseline_preview(api, action, scan_original):
    client, app, path = api
    connect(client)
    doc = document(client)
    candidate = known_blocked_version(app, doc)
    response = client.post(
        "/api/jobs/preview",
        json={
            "document_id": doc["id"],
            "version_id": candidate["id"],
            "action": action,
            "scan_original": scan_original,
            "model_selector": "pangram-4",
        },
    )
    assert response.status_code == 400 and "quality blockers" in response.text
    assert FakeProvider.submitted == []


def test_unchanged_editor_save_inherits_blockers_and_cannot_scan(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    candidate = known_blocked_version(app, doc)
    edited = client.post("/api/documents/" + doc["id"] + "/versions", json={"html": candidate["html"]}).json()
    assert edited["text_sha256"] == candidate["text_sha256"]
    assert edited["quality"]["blockers"] == candidate["quality"]["blockers"]
    response = client.post(
        "/api/jobs/preview",
        json={"document_id": doc["id"], "version_id": edited["id"], "action": "scan", "model_selector": "pangram-4"},
    )
    assert response.status_code == 400 and FakeProvider.submitted == []
    # A genuine edit remains a fresh, reviewable version rather than permanently inheriting unrelated failures.
    fixed = client.post(
        "/api/documents/" + doc["id"] + "/versions",
        json={"html": "<p>The draft contains no invented record count.</p>"},
    ).json()
    assert not fixed["quality"].get("blockers")
    response = client.post(
        "/api/jobs/preview",
        json={"document_id": doc["id"], "version_id": fixed["id"], "action": "scan", "model_selector": "pangram-4"},
    )
    assert response.status_code == 200 and FakeProvider.submitted == []


def test_start_rechecks_known_quality_even_after_a_prior_valid_preview(api):
    client, app, path = api
    connect(client)
    doc = document(client)
    body, _ = job_request(client, doc, "scan")
    source = doc["versions"][0]
    app.state.store.add_version(
        doc["id"],
        "rewrite",
        source["id"],
        source["html"],
        source["text"],
        quality={"blockers": ["Known failure discovered after preview"], "warnings": [], "missing_literals": []},
    )
    response = client.post("/api/jobs", json=body)
    assert response.status_code == 400 and "quality blockers" in response.text
    assert FakeProvider.submitted == [] and client.get("/api/jobs").json() == []


@pytest.mark.parametrize("estimated,expected", [(5, 6), (50, 55), (100, 110)])
def test_reserve_uses_exact_integer_cents(estimated, expected):
    from prose_lab.pangram import reserve_for

    assert reserve_for(estimated) == expected


@pytest.mark.parametrize(
    "case,maximum,expected_reason,expected_attempts,expected_scans",
    [
        ("duplicate", 5, "attempt_limit", 5, 1),
        ("stalled", 5, "attempt_limit", 5, 5),
        ("limit", 2, "attempt_limit", 2, 2),
        ("blocked", 5, "quality_blocked", 5, 0),
        ("blocked", 1, "quality_blocked", 1, 0),
    ],
)
def test_completed_loop_preserves_why_it_stopped(
    api, case, maximum, expected_reason, expected_attempts, expected_scans
):
    client, app, path = api
    connect(client)
    FakeProvider.label = "AI"
    generated = []

    def generate(text, *args, **kwargs):
        position = len(generated)
        if case == "blocked":
            candidate = text + " There are 3000 extra records."
        elif case == "duplicate":
            candidate = text.replace("draft", "repeated revision")
        else:
            candidate = (
                "The "
                + ("first", "second", "third", "fourth", "fifth")[position]
                + " revision explains ticket 1001 and its history. Read the records carefully."
            )
        generated.append(candidate)
        return {"text": candidate, "finish_reason": "stop"}

    app.state.jobs.writer.generate = generate
    doc = document(client)
    body, _ = job_request(client, doc, "rewrite_scan", max_attempts=maximum, budget_cents=200)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["status"] == "completed"
    assert job["stop_reason"] == expected_reason
    assert job["attempt"] == len(generated) == expected_attempts
    assert len(FakeProvider.submitted) == expected_scans
    assert "Bounded workflow finished" not in job["message"]
    if expected_reason == "attempt_limit":
        assert "without a Human result" in job["message"]
    else:
        assert "preservation checks" in job["message"]
    assert client.get("/api/jobs").json()[0]["stop_reason"] == expected_reason


@pytest.mark.parametrize(
    "action,label,reason", [("scan", "AI", "checked"), ("scan", "Human", "human"), ("rewrite", "AI", "rewrite_saved")]
)
def test_single_action_completion_has_specific_reason(api, action, label, reason):
    client, app, path = api
    connect(client)
    FakeProvider.label = label
    doc = document(client)
    body, _ = job_request(client, doc, action)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["status"] == "completed" and job["stop_reason"] == reason


def test_rewrite_only_preserves_but_blocks_a_draft_that_changed_the_claim(api, monkeypatch):
    client, app, _ = api
    doc = document(client, "The committee deferred the proposal until after the election.")
    writer = app.state.jobs.writer
    changed = "The committee approved the proposal before the election."
    monkeypatch.setattr(writer, "generate", lambda *args: {"text": changed, "finish_reason": "stop"})

    def reject(*args, **kwargs):
        raise ValueError("The review found that the decision and its timing changed.")

    monkeypatch.setattr(writer, "review", reject)
    body, preview = job_request(client, doc)
    assert preview["max_scans"] == 0
    assert preview["max_writer_review_calls_per_attempt"] == 3
    assert "up to 3 source comparisons" in preview["writer_cost_note"]
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "quality_blocked"
    versions = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert versions[0]["text"] == doc["versions"][0]["text"]
    assert versions[-1]["text"] == changed and versions[-1]["quality"]["blockers"]
    connect(client)
    rescan = {
        "document_id": doc["id"],
        "version_id": versions[-1]["id"],
        "action": "scan",
        "model_selector": "pangram-4",
    }
    assert client.post("/api/jobs/preview", json=rescan).status_code == 400
    assert FakeProvider.submitted == []


def test_official_writer_setup_is_local_atomic_and_session_only(api, monkeypatch):
    from prose_lab.core import HEMMINGWAY_API, HEMMINGWAY_MODEL

    client, app, path = api
    before = app.state.config.snapshot()

    def no_remote(*args, **kwargs):
        pytest.fail("Setup must not make a provider request")

    monkeypatch.setattr(FakeProvider, "account", no_remote)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", no_remote)
    for invalid in ("", "contains whitespace"):
        result = client.post("/api/hemmingway-setup", json={"writer_key": invalid})
        assert result.status_code == 400
        assert app.state.config.snapshot() == before
    assert (
        client.post(
            "/api/hemmingway-setup", json={"writer_key": "safe", "base_url": "https://elsewhere.test"}
        ).status_code
        == 422
    )
    setup = client.post("/api/hemmingway-setup", json={"writer_key": "synthetic-preset-key"})
    assert setup.status_code == 200
    bootstrap = setup.json()
    assert bootstrap["settings"]["base_url"] == HEMMINGWAY_API
    assert bootstrap["settings"]["model_name"] == HEMMINGWAY_MODEL
    assert bootstrap["writer"]["available"]
    assert "synthetic-preset-key" not in setup.text
    assert app.state.config.secrets.writer_for(HEMMINGWAY_API) == "synthetic-preset-key"
    assert b"synthetic-preset-key" not in (path / "settings.json").read_bytes()
    with TestClient(
        create_app(path, token="restart"), base_url="http://127.0.0.1", headers={"X-Prose-Token": "restart"}
    ) as restarted:
        state = restarted.get("/api/bootstrap").json()
        assert state["settings"]["base_url"] == HEMMINGWAY_API
        assert not state["writer"]["available"]
    assert not FakeProvider.submitted


def test_writer_keys_only_reach_exact_configured_endpoint(api):
    from prose_lab.core import HEMMINGWAY_API

    client, app, _ = api
    doc = document(client)
    assert client.post("/api/hemmingway-setup", json={"writer_key": "official-only"}).status_code == 200
    calls = []

    def record(text, settings, style, instructions, seed, cancel, progress, writer_key=""):
        calls.append((settings["base_url"], writer_key))
        return {"text": "A revised document.", "finish_reason": "stop"}

    app.state.jobs.writer.generate = record

    def attempt(key):
        body, _ = job_request(client, doc)
        body["idempotency_key"] = key
        job = client.post("/api/jobs", json=body)
        assert job.status_code == 200
        terminal(client, job.json()["id"])

    attempt("official-test-01")
    endpoint = "https://teacher.example/custom/v1"
    settings = app.state.config.snapshot() | {"base_url": endpoint, "model_name": "teacher"}
    assert client.put("/api/settings", json=settings).status_code == 200
    attempt("new-host-test-02")
    assert (
        client.post(
            "/api/credentials", json={"writer_key": "generic-only", "writer_base_url": endpoint + "/"}
        ).status_code
        == 200
    )
    attempt("new-host-test-03")
    assert calls == [(HEMMINGWAY_API, "official-only"), (endpoint, ""), (endpoint, "generic-only")]
    assert client.put("/api/settings", json=settings | {"base_url": HEMMINGWAY_API}).status_code == 200
    assert not client.get("/api/bootstrap").json()["writer"]["available"]


def test_cleared_official_key_stops_frozen_run_before_paying_for_baseline(api):
    client, app, _ = api
    connect(client)
    client.post("/api/hemmingway-setup", json={"writer_key": "session-only"})
    body, _ = job_request(client, document(client), "rewrite_scan", scan_original=True)
    client.post("/api/credentials", json={"writer_key": ""})
    assert client.post("/api/jobs", json=body).status_code == 400
    assert not FakeProvider.submitted


@pytest.mark.parametrize("style", ["natural", "concise"])
def test_official_preset_uses_published_chat_contract(tmp_path, monkeypatch, style):
    from prose_lab.core import HEMMINGWAY_API, HEMMINGWAY_MODEL, Settings
    from prose_lab.writer import Writer

    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "Revised wording."}, "finish_reason": "stop"}]}
        )

    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **options: real_client(transport=httpx.MockTransport(handler), **options)
    )
    settings = Settings(provider="openai_compatible", base_url=HEMMINGWAY_API, model_name=HEMMINGWAY_MODEL).model_dump()
    result = Writer(tmp_path).generate(
        "Revise this short passage.",
        settings,
        style,
        "Keep the complete rewrite within 24 words." if style == "concise" else "",
        7,
        threading.Event(),
        lambda _: None,
        "synthetic-recipient-key",
        **({"maximum_words": 24} if style == "concise" else {}),
    )
    assert result["text"] == "Revised wording."
    assert len(requests) == 1
    assert str(requests[0].url) == "https://hemmingway.io/v1/chat/completions"
    assert requests[0].headers["Authorization"] == "Bearer synthetic-recipient-key"
    payload = json.loads(requests[0].content)
    assert payload["model"] == HEMMINGWAY_MODEL and payload["enable_thinking"] is False
    assert payload["seed"] == 7 and 0 < payload["max_tokens"] <= 32768
    if style == "concise":
        assert "within 24 words" in payload["messages"][0]["content"]
        assert payload["messages"][1] == {"role": "user", "content": "Revise this short passage."}


def test_partial_budget_allows_every_word_in_the_affordable_price_band(api):
    client, _, _ = api
    connect(client)
    doc = document(client, " ".join(["word"] * 301))
    _, preview = job_request(client, doc, "rewrite_scan", scan_original=False, max_attempts=1, budget_cents=33)
    assert (preview["max_candidate_words"], preview["reserve_cents"], preview["max_scans"]) == (600, 33, 1)


def test_auto_budget_keeps_the_original_and_only_affordable_retries(api):
    client, _, _ = api
    connect(client)
    doc = document(client)
    # A 5-cent original + full-sized 10-cent rewrite have 6 and 11 cent reserves.
    body, preview = job_request(client, doc, "rewrite_scan", scan_original=True, max_attempts=5, budget_cents=17)
    assert preview["max_attempts"] == 1 and preview["max_scans"] == 2 and preview["reserve_cents"] == 17
    assert preview["budget_limited"] and not FakeProvider.submitted
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "human" and len(FakeProvider.submitted) == 1


def test_baseline_only_budget_and_cached_human_do_not_generate(api):
    client, app, _ = api
    connect(client)
    doc = document(client)
    app.state.jobs.writer.generate = lambda *args, **kw: pytest.fail("No rewrite was affordable")
    FakeProvider.label = "AI"
    body, preview = job_request(client, doc, "rewrite_scan", scan_original=True, max_attempts=5, budget_cents=6)
    assert preview["max_attempts"] == 0 and preview["reserve_cents"] == 6
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "budget_limit" and len(FakeProvider.submitted) == 1
    # An independently cached Human original can finish for zero.
    separate = document(client, "Different saved text for the cached exact original.")
    FakeProvider.label = "Human"
    scan, _ = job_request(client, separate, "scan")
    scan["idempotency_key"] = "paid-distinct-scan"
    assert terminal(client, client.post("/api/jobs", json=scan).json()["id"])["status"] == "completed"
    body, preview = job_request(client, separate, "rewrite_scan", scan_original=True, max_attempts=5, budget_cents=0)
    assert (
        preview["cached"] and not preview["budget_limited"] and preview["reserve_cents"] == preview["max_attempts"] == 0
    )
    body["idempotency_key"] = "free-history-run"
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["stop_reason"] == "human" and len(FakeProvider.submitted) == 2


def test_repeat_automatic_runs_continue_from_saved_generations_for_this_source(api):
    client, app, _ = api
    connect(client)
    doc = document(client, "The draft lists library hours.")
    source = doc["versions"][0]
    store = app.state.jobs.store
    seen = []

    def generate(text, settings, style, instructions, seed, *args):
        seen.append(seed)
        return {"text": text, "finish_reason": "stop", "provenance": {"seed": seed}}

    def run(action, key, **overrides):
        req, _ = job_request(client, doc, action, **overrides)
        req["idempotency_key"] = key
        response = client.post("/api/jobs", json=req)
        response.raise_for_status()
        jid = response.json()["id"]
        assert terminal(client, jid)["status"] == "completed"
        return req, jid

    app.state.jobs.writer.generate = generate
    # A legacy saved rewrite should open and still receive the new policy's first seed.
    store.add_version(
        doc["id"],
        "rewrite",
        source["id"],
        source["html"],
        source["text"],
        {"source_sha256": source["text_sha256"], "seed": 9900},
    )
    req, first = run("rewrite_scan", "first-repeat-test", max_attempts=2)
    assert seen == [418, 419]
    assert client.post("/api/jobs", json=req).json()["id"] == first
    run("rewrite", "manual-repeat-test", seed=8000)
    run("rewrite_scan", "second-repeat-test")
    assert seen == [418, 419, 8000, 420]

    changed = client.post("/api/documents/" + doc["id"] + "/versions", json={"html": "<p>A changed draft.</p>"}).json()
    run("rewrite_scan", "other-source-test", version_id=changed["id"])
    assert seen[-1] == 418
    assert store.next_automatic_seed("another-document", source["text_sha256"]) == 418


def test_automatic_retry_restores_one_source_passage_and_rechecks_the_whole_saved_draft(api):
    client, app, _ = api
    connect(client)
    opening = "Admission is free."
    source = (
        opening
        + " Visitors can request to see the full collection during their visit. Bags stay in the lockers at reception."
    )
    raw = "Admission is costly. Ask at the desk if you want to see the entire collection. Leave your bags in a locker when you arrive."
    fixed = raw.replace("Admission is costly.", opening)
    doc = document(client, source)
    generated, reviewed = [], []

    def generate(*args):
        generated.append(args[0])
        return {"text": raw, "finish_reason": "stop"}

    def review(original, draft, *args, verify=False):
        reviewed.append((draft, verify))
        assert original == source
        report = {"comparison": "Compared admission, collection access and bag storage."}
        if draft == raw:
            report.update(
                edits=[], reject_reason="Reverses the price of entry.", source_quote="free", draft_quote="costly"
            )
        else:
            report["issues" if verify else "edits"] = []
        return {"finish_reason": "stop", "text": json.dumps(report)}

    app.state.jobs.writer.generate = generate
    app.state.jobs.writer.review = review
    body, _ = job_request(client, doc, "rewrite_scan", max_attempts=2)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    _, rejected, repaired = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert job["stop_reason"] == "human" and generated == [source]
    assert reviewed == [(raw, False), (fixed, False), (fixed, True)]
    assert rejected["quality"]["blockers"] and not rejected["scans"]
    assert repaired["parent_id"] == rejected["id"] and repaired["provenance"]["strategy"] == "source_repair"
    assert repaired["text"] == fixed and repaired["provenance"]["restorations"][0]["after"] == opening
    assert FakeProvider.submitted == [(fixed, "pangram-4")]


@pytest.mark.parametrize("output_words", [1000, 1001])
def test_tight_budget_rewrites_the_whole_source_and_only_submits_within_the_word_cap(api, output_words):
    client, app, _ = api
    connect(client)
    paragraphs = [" ".join(["original"] * 352), " ".join(["middle"] * 352), " ".join(["final"] * 351)]
    doc = document(client, "</p><p>".join(paragraphs))
    original = doc["versions"][0]["text"]
    proposed = " ".join(["revised"] * output_words)
    generated_from = []

    def generate(text, settings, style, instructions, *args, maximum_words):
        generated_from.append(text)
        assert style == "concise" and maximum_words == 1000
        assert str(maximum_words) in instructions
        return {"text": proposed, "finish_reason": "stop"}

    app.state.jobs.writer.generate = generate
    body, preview = job_request(client, doc, "rewrite_scan", scan_original=False, budget_cents=55)
    assert preview["max_candidate_words"] == 1000 and preview["source_words"] == 1055
    assert preview["reserve_cents"] == 55 and preview["max_scans"] == 1
    assert any("whole passage" in note for note in preview["notes"])
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert generated_from == [original]
    candidate = client.get("/api/documents/" + doc["id"]).json()["versions"][-1]
    assert candidate["text"] == proposed and candidate["provenance"]["strategy"] == "concise"
    if output_words > preview["max_candidate_words"]:
        assert job["stop_reason"] == "quality_blocked" and not FakeProvider.submitted
    else:
        assert job["stop_reason"] == "human" and FakeProvider.submitted == [(proposed, "pangram-4")]


def test_preview_explains_minimum_for_a_modestly_shortened_draft(api):
    client, _, _ = api
    connect(client)
    doc = document(client, " ".join(["word"] * 1055))
    body, preview = job_request(client, doc, "rewrite_scan", scan_original=False, budget_cents=50)
    assert preview["max_candidate_words"] == 900
    request = {k: v for k, v in body.items() if k not in {"preview_id", "approved_cents", "idempotency_key"}}
    rejected = client.post("/api/jobs/preview", json={**request, "budget_cents": 49})
    assert rejected.status_code == 400 and "$0.50" in rejected.json()["detail"]
    assert not FakeProvider.submitted
