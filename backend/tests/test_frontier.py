import json
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

from prose_lab.app import create_app
from prose_lab.frontier import REVIEW_MODELS, review_text

SOURCE = "Primary keys identify rows. Foreign keys connect records in related tables."
DRAFT = "Primary keys identify rows. Foreign keys identify each row."
EDIT = {
    "before": "Foreign keys identify each row.",
    "after": "Foreign keys connect records in related tables.",
    "evidence": "Foreign keys connect records in related tables.",
    "reason": "The draft gave foreign keys the role of primary keys.",
}
KEYS = {"openai": "sk-proj-test-private", "anthropic": "sk-ant-test-private"}


def envelope(provider, result):
    text = json.dumps(result)
    receipt = {"model": REVIEW_MODELS[provider][0], "usage": {"input_tokens": 30, "output_tokens": 15}}
    if provider == "openai":
        return receipt | {
            "status": "completed",
            "output": [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]}],
        }
    return receipt | {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}


def run_review(monkeypatch, replies, *, source=SOURCE, draft=DRAFT, provider="openai"):
    calls = []

    def handle(_, req):
        assert (
            req.headers.get("Authorization") == f"Bearer {KEYS[provider]}"
            if provider == "openai"
            else req.headers["x-api-key"] == KEYS[provider]
        )
        assert str(req.url) == (
            "https://api.openai.com/v1/responses" if provider == "openai" else "https://api.anthropic.com/v1/messages"
        )
        payload = json.loads(req.content)
        if provider == "openai":
            assert not payload["store"] and payload["text"]["format"]["strict"]
            assert "api_key" not in payload and "tools" not in payload
        else:
            assert payload["output_config"]["format"]["type"] == "json_schema" and "tools" not in payload
        response = replies[len(calls)]
        calls.append(payload)
        if isinstance(response, int):
            return httpx.Response(response, text=KEYS[provider])
        return httpx.Response(200, json=envelope(provider, response))

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    result = review_text(
        provider=provider,
        model=REVIEW_MODELS[provider][0],
        key=KEYS[provider],
        source=source,
        draft=draft,
        cancel=threading.Event(),
        progress=lambda _: None,
    )
    return result, calls


@pytest.mark.parametrize("provider", REVIEW_MODELS)
def test_source_anchored_correction_and_independent_verification(monkeypatch, provider):
    result, calls = run_review(monkeypatch, [{"edits": [EDIT], "issues": []}, {"issues": []}], provider=provider)
    assert result["verified"] and result["text"] == SOURCE and result["edits"] == [EDIT]
    assert [r["stage"] for r in result["calls"]] == ["review", "verify"]
    assert all(r["usage"] == {"input_tokens": 30, "output_tokens": 15} for r in result["calls"])
    instruction_field = "instructions" if provider == "openai" else "system"
    assert calls[0][instruction_field] != calls[1][instruction_field]
    for ix, payload in enumerate(calls):
        text = payload["input"] if provider == "openai" else payload["messages"][0]["content"]
        assert json.loads(text) == {"original": SOURCE, "draft": DRAFT if ix == 0 else SOURCE}
        assert EDIT["reason"] not in text and KEYS[provider] not in text


def test_formatting_in_a_correction_is_removed_before_verification(monkeypatch):
    formatted = {**EDIT, "after": "**Foreign keys** connect records in related tables."}
    result, calls = run_review(monkeypatch, [{"edits": [formatted], "issues": []}, {"issues": []}])
    assert result["text"] == SOURCE
    assert result["edits"] == [EDIT]
    assert json.loads(calls[1]["input"])["draft"] == SOURCE


@pytest.mark.parametrize(
    "issues",
    [[], [{"claim": "Primary keys identify rows.", "reason": "Confirm the definition in the supplied source."}]],
)
def test_unchanged_or_uncertain_outputs_skip_second_call(monkeypatch, issues):
    result, calls = run_review(monkeypatch, [{"edits": [], "issues": issues}])
    assert result["text"] == DRAFT and result["verified"] is (not issues) and result["issues"] == issues
    assert len(calls) == 1


def test_second_read_detects_unresolved_issue_already_in_source(monkeypatch):
    issue = {"claim": "Primary keys identify rows.", "reason": "The assignment's definition of row is not supplied."}
    result, calls = run_review(monkeypatch, [{"edits": [EDIT], "issues": []}, {"issues": [issue]}])
    assert len(calls) == 2 and not result["verified"] and result["issues"] == [issue]


@pytest.mark.parametrize(
    "edits,issues",
    [
        ([EDIT | {"before": "two repeated words"}], []),
        ([EDIT | {"evidence": "fabricated quotation"}], []),
        ([EDIT | {"after": "The database contains 4,000 rows."}], []),
        ([EDIT, EDIT | {"before": "keys identify each row."}], []),
        ([], [{"claim": "fabricated quotation", "reason": "unverifiable"}]),
        ([], ["not structured"]),
    ],
)
def test_bad_evidence_output_or_ambiguous_spans_never_verified(monkeypatch, edits, issues):
    with pytest.raises(ValueError):
        run_review(monkeypatch, [{"edits": edits, "issues": issues}])


def test_repeated_source_citations_cannot_be_silently_removed(monkeypatch):
    source = "A uses [ref](https://example.org/p). B uses [ref](https://example.org/p)."
    edit = {"before": "B uses [ref](https://example.org/p).", "after": "B.", "evidence": "B uses", "reason": "Shorten."}
    with pytest.raises(ValueError, match="citation"):
        run_review(monkeypatch, [{"edits": [edit], "issues": []}], source=source, draft=source)


def test_provider_refusal_does_not_echo_body_or_retry(monkeypatch):
    with pytest.raises(ValueError, match="rejected the API key") as exc:
        run_review(monkeypatch, [401])
    assert KEYS["openai"] not in str(exc.value)


def test_review_credentials_are_session_scoped_separate_and_never_transmitted(tmp_path, monkeypatch):
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda *a: pytest.fail("Key configuration must not call a provider.")
    )
    app = create_app(tmp_path, token="test")
    with TestClient(app, base_url="http://127.0.0.1", headers={"X-Prose-Token": "test"}) as client:
        path = "/api/review-credentials"
        assert not any(
            p["configured"] for p in client.get("/api/bootstrap").json()["frontier_review"]["providers"].values()
        )
        for provider, key in KEYS.items():
            r = client.put(path, json={"provider": provider, "api_key": key})
            assert r.status_code == 200 and key not in r.text and r.json()["providers"][provider]["configured"]
        wrong = client.put(path, json={"provider": "openai", "api_key": KEYS["anthropic"]})
        assert wrong.status_code == 400 and KEYS["anthropic"] not in wrong.text
        assert app.state.config.secrets.get("review_openai") == KEYS["openai"]
        assert not app.state.config.secrets.get("writer") and not app.state.config.secrets.get("pangram")
        r = client.put(path, json={"provider": "openai", "api_key": ""})
        assert not r.json()["providers"]["openai"]["configured"] and r.json()["providers"]["anthropic"]["configured"]
        assert client.get("/api/review-providers").json() == r.json()
    assert not app.state.config.secrets.get("review_anthropic")
    assert all(k.encode() not in f.read_bytes() for f in tmp_path.rglob("*") if f.is_file() for k in KEYS.values())


@pytest.mark.parametrize("escaped", [False, True])
@pytest.mark.parametrize("correction", ["B uses the same archive.", "B uses {renamed}."])
def test_frontier_blocks_changed_shared_citation_before_requesting_verification(monkeypatch, escaped, correction):
    def cite(label):
        if escaped:
            return rf"\[{label}\]\(https\://library.example/archive\)"
        return f"[{label}](https://library.example/archive)"

    original = "A uses " + cite("first") + ". B uses " + cite("second") + "."
    before = "B uses " + cite("second") + "."
    edit = {
        "before": before,
        "after": correction.format(renamed=cite("different label")),
        "evidence": before,
        "reason": "Shorten the reference.",
    }
    with pytest.raises(ValueError, match="source citation"):
        run_review(monkeypatch, [{"edits": [edit], "issues": []}], source=original, draft=original)
