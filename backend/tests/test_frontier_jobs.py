"""Post-result factual correction and exact-rescan acceptance checks."""

import threading

import pytest
from test_api import FakeProvider, connect, document, terminal

from prose_lab.frontier import REVIEW_MODELS

pytest_plugins = ["test_api"]


def prepare(api, monkeypatch, *, change=True, verified=True, issues=None):
    client, app, _ = api
    connect(client)
    app.state.config.secrets.put("review_openai", "scoped-review-key")
    doc = document(client, "A primary key identifies a row. Each record can carry a name.")
    selected = client.post(
        f"/api/documents/{doc['id']}/versions",
        json={"html": "<p>A primary key identifies a table. Each record can carry a name.</p>"},
    ).json()
    receipt = FakeProvider("fixture").poll("old", selected["text"], None)
    app.state.store.add_scan(selected, "pangram-4", receipt, 5)
    inputs = []

    def review(**args):
        inputs.append((args["source"], args["draft"]))
        assert args["key"] == "scoped-review-key"
        return {
            "text": selected["text"].replace("identifies a table", "uniquely identifies a row")
            if change
            else selected["text"],
            "edits": (
                [
                    {
                        "before": "identifies a table",
                        "after": "uniquely identifies a row",
                        "evidence": "A primary key identifies a row.",
                        "reason": "Corrects the object.",
                    }
                ]
                if change
                else []
            ),
            "issues": issues or [],
            "verified": verified,
            "calls": [{"model": args["model"]}] * (2 if change else 1),
        }

    monkeypatch.setattr("prose_lab.jobs.review_text", review)
    body = {
        "action": "review_scan",
        "document_id": doc["id"],
        "version_id": selected["id"],
        "model_selector": "pangram-4",
        "budget_cents": 100,
        "review_provider": "openai",
        "review_model": REVIEW_MODELS["openai"][0],
    }
    preview = client.post("/api/jobs/preview", json=body)
    assert preview.status_code == 200, preview.text
    details = preview.json()
    assert details["max_scans"] == 1 and details["max_review_calls"] == 2 and details["previous_label"] == "Human"
    assert not inputs and not FakeProvider.submitted
    start = {
        **body,
        "preview_id": details["preview_id"],
        "approved_cents": details["reserve_cents"],
        "idempotency_key": "review-once-1234",
    }
    return client, app, doc, selected, start, inputs


def test_corrected_text_gets_own_score_and_previous_human_remains(api, monkeypatch):
    client, _, doc, selected, start, inputs = prepare(api, monkeypatch)
    FakeProvider.label = "Mixed"
    started = client.post("/api/jobs", json=start)
    assert started.status_code == 200, started.text
    job = terminal(client, started.json()["id"])
    assert job["stop_reason"] == "review_scored"
    assert job["best_version_id"] == selected["id"] and job["reviewed_version_id"] != selected["id"]
    assert job["frontier_review"]["corrected_label"] == "Mixed" and job["frontier_review"]["verified"]
    assert inputs == [(doc["versions"][0]["text"], selected["text"])]
    versions = client.get("/api/documents/" + doc["id"]).json()["versions"]
    assert len(versions) == 3 and versions[1]["scans"][0]["label"] == "Human"
    assert versions[2]["parent_id"] == selected["id"] and versions[2]["provenance"]["strategy"] == "frontier_review"
    assert FakeProvider.submitted == [(versions[2]["text"], "pangram-4")]
    assert (
        versions[2]["scans"][0]["label"] == "Mixed"
        and versions[2]["scans"][0]["text_sha256"] == versions[2]["text_sha256"]
    )
    assert (
        client.post("/api/jobs", json=start).json()["id"] == job["id"]
        and len(inputs) == len(FakeProvider.submitted) == 1
    )


@pytest.mark.parametrize(
    ("change", "verified", "reason"),
    [
        (False, True, "review_unchanged"),
        (False, False, "review_needs_attention"),
        (True, False, "review_needs_attention"),
    ],
)
def test_no_paid_rescan_on_identical_or_unresolved_text(api, monkeypatch, change, verified, reason):
    issues = (
        []
        if verified
        else [{"claim": "Claim that needs another source.", "reason": "The original does not establish it."}]
    )
    client, _, doc, selected, start, inputs = prepare(api, monkeypatch, change=change, verified=verified, issues=issues)
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    assert job["stop_reason"] == reason and not FakeProvider.submitted and len(inputs) == 1
    assert len(client.get("/api/documents/" + doc["id"]).json()["versions"]) == 2 + int(change)
    assert (job["reviewed_version_id"] == selected["id"]) == (not change)
    assert job["frontier_review"]["issues"] == issues
    assert job["best_version_id"] == selected["id"]


def test_ambiguous_scan_recovers_only_corrected_receipt(api, monkeypatch):
    client, app, _, selected, start, inputs = prepare(api, monkeypatch)
    # A user can request recovery as soon as the saved job becomes uncertain.
    jobs = app.state.jobs
    entered, release = threading.Event(), threading.Event()
    cleanup = jobs._release_control

    def delayed_cleanup(jid, event):
        entered.set()
        assert release.wait(10)
        cleanup(jid, event)

    monkeypatch.setattr(jobs, "_release_control", delayed_cleanup)
    FakeProvider.pending = True
    FakeProvider.label = "AI"
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    assert job["status"] == "uncertain" and job["reviewed_version_id"] != job["best_version_id"]
    FakeProvider.pending = False
    assert entered.wait(3)
    try:
        resumed = client.post("/api/jobs/" + job["id"] + "/resume")
        assert resumed.status_code == 200 and resumed.json()["status"] == "queued"
    finally:
        release.set()
    done = terminal(client, job["id"])
    assert done["stop_reason"] == "review_scored" and done["frontier_review"]["corrected_label"] == "AI"
    assert done["best_version_id"] == selected["id"] and done["reviewed_version_id"] == job["reviewed_version_id"]
    assert len(FakeProvider.submitted) == len(inputs) == 1


@pytest.mark.parametrize("account", ["review_openai", "pangram"])
def test_explicit_review_approval_freezes_account_and_pangram_reserve(api, monkeypatch, account):
    client, app, _, selected, start, inputs = prepare(api, monkeypatch)
    assert client.post("/api/jobs", json={**start, "approved_cents": 0}).status_code == 400
    app.state.config.secrets.put(account, "different-account")
    assert client.post("/api/jobs", json=start).status_code == 400
    assert not inputs and not FakeProvider.submitted
    unscored = document(client, "Unscored source for billing boundary.")
    body = {k: v for k, v in start.items() if k not in {"approved_cents", "preview_id", "idempotency_key"}}
    assert (
        client.post(
            "/api/jobs/preview",
            json={**body, "document_id": unscored["id"], "version_id": unscored["versions"][0]["id"]},
        ).status_code
        == 400
    )


def test_frontier_review_skips_local_writer_setup_and_uses_cached_changed_text(api, monkeypatch):
    client, app, doc, selected, start, inputs = prepare(api, monkeypatch)
    corrected_text = selected["text"].replace("identifies a table", "uniquely identifies a row")
    other = document(client, corrected_text)["versions"][0]
    saved = FakeProvider("fixture").poll("old", other["text"], None)
    app.state.store.add_scan(other, "pangram-4", saved, 5)

    def unavailable(*args, **kw):
        pytest.fail("Optional frontier review should not require Hemmingway.")

    monkeypatch.setattr("prose_lab.jobs.status", unavailable)
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    assert len(inputs) == 1 and not FakeProvider.submitted
    reviewed = next(
        v for v in client.get("/api/documents/" + doc["id"]).json()["versions"] if v["id"] == job["reviewed_version_id"]
    )
    assert reviewed["scans"][0]["cached"] and job["stop_reason"] == "review_scored"


def test_original_literals_block_a_mistaken_provider_clearance(api, monkeypatch):
    client, app, _, _, start, inputs = prepare(api, monkeypatch)

    def bad_review(**args):
        inputs.append(args["draft"])
        return {
            "text": args["draft"] + " All 90 rows belong here.",
            "edits": [],
            "verified": True,
            "issues": [],
            "calls": [],
        }

    monkeypatch.setattr("prose_lab.jobs.review_text", bad_review)
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    review = job["frontier_review"]
    assert job["stop_reason"] == "review_needs_attention" and not FakeProvider.submitted
    assert review["provider_verified"] and not review["verified"] and review["quality_blockers"]
    assert app.state.store.version(job["reviewed_version_id"])["scans"] == []


def test_review_transport_failure_does_not_repeat_or_leak_secrets(api, monkeypatch):
    client, _, _, _, start, inputs = prepare(api, monkeypatch)

    def disconnected(**args):
        inputs.append(args["draft"])
        raise ValueError("Review interrupted. Key for test: " + args["key"])

    monkeypatch.setattr("prose_lab.jobs.review_text", disconnected)
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    assert job["status"] == "failed" and job["frontier_review"]["status"] == "incomplete"
    assert "scoped-review-key" not in str(job)
    assert client.post("/api/jobs", json=start).json()["id"] == job["id"]
    assert client.post("/api/jobs/" + job["id"] + "/resume").status_code == 400
    assert len(inputs) == 1 and not FakeProvider.submitted


def test_verification_failure_retains_first_paid_review_receipt(api, monkeypatch):
    client, _, _, _, start, _ = prepare(api, monkeypatch)
    receipt = {"stage": "review", "model": start["review_model"], "usage": {"output_tokens": 25}}

    def interrupted(**args):
        args["progress"]({"message": "First assessment complete.", "receipt": receipt})
        raise ValueError("Verification connection interrupted.")

    monkeypatch.setattr("prose_lab.jobs.review_text", interrupted)
    job = terminal(client, client.post("/api/jobs", json=start).json()["id"])
    assert job["status"] == "failed" and not FakeProvider.submitted
    assert job["frontier_review"]["status"] == "incomplete"
    assert job["frontier_review"]["calls"] == [receipt]
