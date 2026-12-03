"""Exercise the same serialized editor HTML and job endpoints used by the desktop app."""

from html import escape
from uuid import uuid4

import pytest
from test_api import FakeProvider, connect, job_request, terminal

from prose_lab.core import digest, words

pytest_plugins = ["test_api"]

MARKDOWN = "Read the **draft** by the *window*. Bring [the notes](https://library.example.org/a/long/link) to class."
PROSE = "Read the draft by the window. Bring the notes to class."


def editor_html(text):
    return "".join(f"<p>{escape(paragraph)}</p>" for paragraph in text.split("\n\n"))


def start(client, body):
    result = client.post("/api/jobs", json={**body, "idempotency_key": uuid4().hex})
    assert result.status_code == 200, result.text
    job = terminal(client, result.json()["id"])
    assert job["status"] == "completed", job
    return job


@pytest.mark.parametrize("entry", ["paste", "markdown-file", "text-file"])
def test_editor_and_file_inputs_bill_and_scan_the_same_plain_text(api, entry):
    client, _, _ = api
    connect(client)
    # Put the visible words exactly on a 100-word price boundary. A hidden link
    # destination would push this submission into the next price band.
    padding = " books" * (100 - words(PROSE))
    raw, expected = MARKDOWN + padding, PROSE + padding
    assert words(expected) == 100 and words(raw) > 100
    markup = editor_html(raw)
    if entry == "paste":
        result = client.post("/api/documents", json={"html": markup})
    else:
        filename = "library.md" if entry == "markdown-file" else "library.txt"
        result = client.post("/api/imports", files={"file": (filename, raw.encode(), "text/plain")})
    assert result.status_code == 200, result.text
    doc = result.json()
    assert doc["versions"][0]["text"] == expected
    assert doc["versions"][0]["text_sha256"] == digest(expected)
    if entry != "paste":
        assert client.get(f"/api/documents/{doc['id']}/original").content == raw.encode()
    count = client.post("/api/word-count", json={"html": markup}).json()["word_count"]
    body, preview = job_request(client, doc, "scan")
    assert count == preview["source_words"] == 100
    assert preview["estimated_cents"] == 5
    start(client, body)
    assert FakeProvider.submitted == [(expected, "pangram-4")]
    saved = client.get(f"/api/documents/{doc['id']}").json()["versions"]
    matched = [v for v in saved if v["scans"] and v["text_sha256"] == digest(expected)]
    assert len(matched) == 1
    v = matched[0]
    assert v["text"] == expected and v["word_count"] == 100
    assert v["scans"][0]["raw_response"]["text"] == expected
    assert client.get(f"/api/versions/{v['id']}/export", params={"format": "txt"}).content == expected.encode()


def test_cleaned_editor_version_reaches_writer_and_detector(api, monkeypatch):
    client, app, _ = api
    connect(client)
    parent = client.post("/api/documents", json={"html": "<p>Library note.</p>"}).json()
    saved = client.post(f"/api/documents/{parent['id']}/versions", json={"html": editor_html(MARKDOWN)}).json()
    inputs = []
    generate = app.state.jobs.writer.generate
    reviewed = []
    review = app.state.jobs.writer.review

    def capture(text, *args, **kwargs):
        inputs.append(text)
        result = generate(text, *args, **kwargs)
        result["text"] = result["text"].replace("revised", "**revised**")
        return result

    def capture_review(source, draft, *args, **kwargs):
        reviewed.append((source, draft))
        return review(source, draft, *args, **kwargs)

    monkeypatch.setattr(app.state.jobs.writer, "generate", capture)
    monkeypatch.setattr(app.state.jobs.writer, "review", capture_review)
    doc = client.get(f"/api/documents/{parent['id']}").json()
    # Manual Rewrite and Scan use the same selected saved revision.
    body, _ = job_request(client, doc, "rewrite", version_id=saved["id"], budget_cents=0)
    job = start(client, body)
    assert inputs == [PROSE]
    assert reviewed and set(reviewed) == {(PROSE, PROSE.replace("draft", "revised"))}
    rewrite = app.state.store.version(job["result_version_ids"][0])
    body, _ = job_request(client, doc, "scan", version_id=rewrite["id"])
    start(client, body)
    expected = PROSE.replace("draft", "revised")
    assert FakeProvider.submitted == [(expected, "pangram-4")]
    assert rewrite["text_sha256"] == digest(expected)


def test_legacy_formatted_receipt_remains_with_its_original_bytes(api):
    client, app, _ = api
    connect(client)
    # Simulate a document saved by the old version; the historical receipt
    # applies to the marked-up bytes even if it had classified those bytes Human.
    store = app.state.store
    doc = store.create_document(
        "Library", editor_html(MARKDOWN), MARKDOWN, filename="library.md", data=MARKDOWN.encode()
    )
    original = doc["versions"][0]
    historical = store.add_scan(
        original,
        "pangram-4",
        {
            "stage": "STAGE_SUCCESS",
            "prediction_short": "Human",
            "version": "4.1",
            "text": MARKDOWN,
            "fraction_human": 1.0,
            "fraction_ai_assisted": 0.0,
            "fraction_ai": 0.0,
        },
        5,
    )
    body, preview = job_request(client, doc, "scan")
    assert preview["source_words"] == words(PROSE)
    assert preview["cached"] is False and preview["estimated_cents"] == 5
    FakeProvider.label = "AI"
    start(client, body)
    assert FakeProvider.submitted == [(PROSE, "pangram-4")]
    versions = client.get(f"/api/documents/{doc['id']}").json()["versions"]
    old = next(v for v in versions if v["id"] == original["id"])
    assert old["text"] == MARKDOWN and old["scans"] == [historical]
    assert client.get(f"/api/documents/{doc['id']}/original").content == MARKDOWN.encode()
    clean = next(v for v in versions if v["text_sha256"] == digest(PROSE))
    assert clean["kind"] == "plain" and clean["parent_id"] == original["id"]
    assert preview["source_normalized"] and preview["working_version_id"] == clean["id"]
    assert clean["scans"][0]["label"] == "AI"
    assert clean["scans"][0]["raw_response"]["text"] == PROSE
    # Requesting the old selection again can now reuse the *clean* receipt.
    body, again = job_request(client, doc, "scan")
    assert again["cached"] and again["reserve_cents"] == 0
    start(client, body)
    assert FakeProvider.submitted == [(PROSE, "pangram-4")]


def test_plain_legacy_text_keeps_its_matching_receipt_and_version(api):
    client, app, _ = api
    connect(client)
    text = "The draft names file_data and gives the calculation 2 * 3 = 6."
    doc = app.state.store.create_document("Legacy note", editor_html(text), text)
    old = doc["versions"][0]
    app.state.store.add_scan(
        old,
        "pangram-4",
        {
            "stage": "STAGE_SUCCESS",
            "prediction_short": "Mixed",
            "version": "4.1",
            "text": text,
            "fraction_human": 0.8,
            "fraction_ai_assisted": 0.0,
            "fraction_ai": 0.2,
        },
        5,
    )
    body, preview = job_request(client, doc, "scan")
    assert preview["working_version_id"] == old["id"] and not preview["source_normalized"]
    assert preview["cached"] and preview["reserve_cents"] == 0
    start(client, body)
    assert not FakeProvider.submitted
    assert [v["id"] for v in client.get(f"/api/documents/{doc['id']}").json()["versions"]] == [old["id"]]
