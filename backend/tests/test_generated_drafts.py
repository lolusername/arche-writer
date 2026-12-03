import json
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from prose_lab.app import create_app
from prose_lab.core import digest


def draft_body(provider="openai", **changes):
    model = "gpt-6-luna" if provider == "openai" else "claude-haiku-5-5"
    return {
        "provider": provider,
        "model": model,
        "request_id": str(uuid4()),
        "api_key": "sk-synthetic-openai" if provider == "openai" else "sk-ant-synthetic",
        "prompt": "Write a lesson about database transactions.",
        "title": "Transactions",
        **changes,
    }


@pytest.fixture
def session(tmp_path):
    app = create_app(tmp_path, token="launch-token")
    with TestClient(app, base_url="http://127.0.0.1", headers={"X-Prose-Token": "launch-token"}) as client:
        yield client, app, tmp_path


def reply(provider, text):
    if provider == "openai":
        return {
            "status": "completed",
            "model": "gpt-6-luna",
            "output": [
                {"type": "reasoning", "summary": [{"text": "private reasoning"}]},
                {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]},
            ],
            "usage": {"input_tokens": 25, "output_tokens": 15},
        }
    return {
        "stop_reason": "end_turn",
        "model": "claude-haiku-5-5",
        "role": "assistant",
        "content": [{"type": "thinking", "thinking": "private reasoning"}, {"type": "text", "text": text}],
        "usage": {"input_tokens": 25, "output_tokens": 15},
    }


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_paid_generation_is_scoped_bounded_and_replayable(session, provider, monkeypatch):
    client, app, path = session
    body = draft_body(provider)
    requests = []
    text = "# Transactions\n\nA ticket and its history can be saved together."

    def handle(_, request):
        requests.append(request)
        return httpx.Response(200, json=reply(provider, text))

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    result = client.post("/api/generated-drafts", json=body)
    assert result.status_code == 200
    doc = result.json()
    version = doc["versions"][0]
    assert (
        doc["title"] == "Transactions" and version["kind"] == "original" and version["text"] == text.removeprefix("# ")
    )
    assert version["provenance"] == {
        "origin": "provider_generated",
        "text_format": "plain",
        "provider": provider,
        "model": body["model"],
        "returned_model": body["model"],
        "prompt_sha256": digest(body["prompt"]),
        "max_output_tokens": 2048,
        "usage": {"input_tokens": 25, "output_tokens": 15},
    }
    assert body["api_key"] not in result.text and "private reasoning" not in result.text
    assert client.get(doc["original_download_url"]).text == text
    assert client.post("/api/generated-drafts", json=body).json()["id"] == doc["id"]
    assert client.post("/api/generated-drafts", json={**body, "prompt": "Different."}).status_code == 409
    assert len(requests) == 1
    request = requests[0]
    payload = json.loads(request.content)
    assert payload["model"] == body["model"] and body["api_key"] not in request.content.decode()
    if provider == "openai":
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert request.headers["Authorization"] == "Bearer " + body["api_key"]
        assert "x-api-key" not in request.headers
        assert payload["input"] == body["prompt"] and payload["max_output_tokens"] == 2048 and payload["store"] is False
    else:
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == body["api_key"] and request.headers["anthropic-version"] == "2023-06-01"
        assert "Authorization" not in request.headers
        assert payload["messages"] == [{"role": "user", "content": body["prompt"]}] and payload["max_tokens"] == 2048
    assert all(body["api_key"].encode() not in f.read_bytes() for f in path.rglob("*") if f.is_file())
    assert not app.state.config.secrets.get("pangram") and not app.state.config.secrets.get("writer")
    assert not app.state.store.jobs()
    # The saved first version is immediately selectable for the ordinary rewrite flow.
    client.put(
        "/api/settings",
        json={"provider": "openai_compatible", "base_url": "http://127.0.0.1:2000/v1", "model_name": "fixture"},
    )
    preview = client.post(
        "/api/jobs/preview", json={"document_id": doc["id"], "version_id": version["id"], "action": "rewrite"}
    )
    assert preview.status_code == 200 and preview.json()["max_scans"] == 0


@pytest.mark.parametrize(
    "mode", ["timeout", "redirect", "bad_key", "rate_limit", "truncated", "refusal", "empty", "invalid"]
)
def test_errors_never_retry_or_leak_provider_response(session, monkeypatch, mode):
    client, _, _ = session
    body = draft_body()
    calls = []

    def handle(_, request):
        calls.append(request)
        if mode == "timeout":
            raise httpx.ReadTimeout("transport details " + body["api_key"])
        if mode == "redirect":
            return httpx.Response(307, headers={"Location": "https://another.example/v1"})
        if mode in {"bad_key", "rate_limit"}:
            return httpx.Response(401 if mode == "bad_key" else 429, text=body["api_key"])
        data = reply("openai", "" if mode == "empty" else "A short draft.")
        if mode == "truncated":
            data["status"] = "incomplete"
        if mode == "refusal":
            data["output"][-1]["content"].append({"type": "refusal", "refusal": "Cannot comply."})
        return httpx.Response(200, json=None if mode == "invalid" else data)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    response = client.post("/api/generated-drafts", json=body)
    assert response.status_code == 502 and body["api_key"] not in response.text
    assert client.post("/api/generated-drafts", json=body).status_code == 409
    assert len(calls) == 1 and client.get("/api/documents").json() == []


def test_overlapping_requests_never_post_twice(session, monkeypatch):
    client, _, _ = session
    body = draft_body()
    started, release = threading.Event(), threading.Event()
    calls = []

    def handle(_, request):
        calls.append(request)
        started.set()
        assert release.wait(3)
        return httpx.Response(200, json=reply("openai", "The original draft."))

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    with ThreadPoolExecutor(max_workers=1) as pool:
        work = pool.submit(client.post, "/api/generated-drafts", json=body)
        try:
            assert started.wait(3)
            assert client.post("/api/generated-drafts", json=body).status_code == 409
        finally:
            release.set()
        assert work.result().status_code == 200
    assert len(calls) == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"provider": "custom"},
        {"base_url": "https://external.test"},
        {"model": "claude-haiku-5-5"},
        {"prompt": "   "},
        {"prompt": "a" * 16_001},
        {"api_key": " "},
        {"api_key": "bad\nsecret"},
        {"api_key": "sk-ant-anthropic-key"},
        {"provider": "anthropic", "model": "claude-haiku-5-5", "api_key": "sk-proj-openai-key"},
        {"max_output_tokens": 8192},
        {"request_id": "broken"},
    ],
)
def test_bad_or_cross_provider_fields_are_rejected_locally(session, monkeypatch, overrides):
    client, _, _ = session

    def reject_network(*args):
        pytest.fail("No request should be sent")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", reject_network)
    res = client.post("/api/generated-drafts", json=draft_body(**overrides))
    assert res.status_code == 422 and "sk-" not in res.text


def test_redacted_error_and_incomplete_records_survive_restart(session, monkeypatch):
    client, _, path = session
    body = draft_body("anthropic")
    calls = []

    def handle(_, req):
        calls.append(req)
        return httpx.Response(200, json={**reply("anthropic", "Partial text."), "stop_reason": "max_tokens"})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    assert client.post("/api/generated-drafts", json=body).status_code == 502
    with TestClient(
        create_app(path, token="new-token"), base_url="http://127.0.0.1", headers={"X-Prose-Token": "new-token"}
    ) as restarted:
        assert restarted.post("/api/generated-drafts", json=body).status_code == 409
    assert len(calls) == 1
