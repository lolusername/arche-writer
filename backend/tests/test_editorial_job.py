"""An automatic retry must not score changes outside the saved detector's flagged paragraphs."""

import json

import pytest
from test_api import FakeProvider, connect, job_request, terminal

from prose_lab.compact_prose import edit_flagged_document
from prose_lab.core import digest
from prose_lab.documents import from_markdown

pytest_plugins = ["test_api"]


@pytest.mark.parametrize(
    ("case", "starts_from_manual_edit"),
    [("repair", False), ("repair", True), ("reject", False), ("changed_middle", False), ("wrong_reference", False)],
)
def test_scoped_editorial_job_reviews_only_changed_text_against_its_authored_source(
    api, monkeypatch, case, starts_from_manual_edit
):
    client, app, _ = api
    connect(client)
    monkeypatch.setattr("prose_lab.jobs.status", lambda *args, **kwargs: {"available": True})
    client.put("/api/settings", json={"provider": "mlx"}).raise_for_status()
    paragraphs = [
        "Visitors borrow books from the library.",
        "The librarians store coats at the desk.",
        "The library opens after breakfast.",
    ]
    markup = "".join(f"<p>{p}</p>" for p in paragraphs)
    initial = markup.replace("borrow books", "borrow maps") if starts_from_manual_edit else markup
    doc = client.post("/api/documents", json={"html": initial}).json()
    source = (
        client.post(f"/api/documents/{doc['id']}/versions", json={"html": markup}).json()
        if starts_from_manual_edit
        else doc["versions"][0]
    )
    parent = "\n\n".join(paragraphs).replace("store coats", "keep coats")
    child = app.state.store.add_version(doc["id"], "rewrite", source["id"], from_markdown(parent), parent)
    window_ends = [parent.index("\n\n"), parent.rindex("\n\n"), len(parent)]
    windows = [
        {"start_index": a, "end_index": b, "text": parent[a:b], "label": label}
        for a, b, label in zip(
            [0, *window_ends[:-1]], window_ends, ["AI-Generated", "Human Written", "AI-Generated"], strict=True
        )
    ]
    app.state.store.add_scan(
        child,
        "pangram-4",
        {
            "text": parent,
            "version": "4.1",
            "prediction_short": "Mixed",
            "fraction_human": 0.5,
            "fraction_ai": 0.5,
            "fraction_ai_assisted": 0,
            "windows": windows,
        },
        5,
    )

    def generate(
        text, settings, style, instructions, seed, cancel, progress, writer_key, *, editorial_spans, reference_text
    ):
        assert (text, reference_text) == (parent, source["text"])

        def call(prompt, prefix, *_):
            if prefix == '{"paragraph":':
                return '3,"hypothetical":false}', {"finish_reason": "stop"}
            if prefix == '{"notes":[':
                return json.dumps([prompt.splitlines()[-1]])[1:] + "}", {"finish_reason": "stop"}
            if "Visitors borrow books" in prompt:
                return 'The library lends books to visitors."}', {"finish_reason": "stop"}
            return 'After breakfast, the library closes."}', {"finish_reason": "stop"}

        result, provenance = edit_flagged_document(
            text, editorial_spans, seed, call, progress, reference_text=reference_text
        )
        if case == "changed_middle":
            result = result.replace("keep coats", "store coats")
        if case == "wrong_reference":
            provenance["edited_paragraphs"][0]["reference_paragraph"] = 1
        return {"text": result, "finish_reason": "stop", "provenance": provenance}

    reviews = []

    def review(original, draft, settings, cancel, progress, writer_key="", *, verify=False, grounding=False):
        reviews.append(original)
        assert original in (paragraphs[0], paragraphs[2])
        if verify:
            data = {"comparison": "The revised paragraph agrees with its source.", "issues": []}
        elif "closes" not in draft:
            data = {"comparison": "Borrowing and lending describe the same exchange.", "edits": []}
        elif case == "reject":
            data = {
                "comparison": "The time is right but the action is reversed.",
                "edits": [],
                "reject_reason": "The draft reverses when the library is open.",
                "source_quote": "opens after breakfast",
                "draft_quote": "the library closes",
            }
        else:
            data = {
                "comparison": "Restore the original opening time.",
                "edits": [{"before": "closes", "after": "opens", "evidence": "opens after breakfast"}],
            }
        return {"text": json.dumps(data), "finish_reason": "stop"}

    monkeypatch.setattr(app.state.jobs.writer, "generate", generate)
    monkeypatch.setattr(app.state.jobs.writer, "review", review)
    body, _ = job_request(client, doc, "rewrite_scan", version_id=child["id"], scan_original=False)
    job = terminal(client, client.post("/api/jobs", json=body).json()["id"])
    assert job["status"] == "completed", job
    result = app.state.store.version(job["result_version_ids"][0])
    assert result["parent_id"] == child["id"]
    provenance = result["provenance"]
    assert provenance["review_source_sha256"] == source["text_sha256"] and provenance["strategy"] == "flagged_editorial"
    if case == "repair":
        assert set(reviews) == {paragraphs[0], paragraphs[2]}
        assert (
            result["text"]
            == "After breakfast, the library opens.\n\nThe library lends books to visitors.\n\nThe librarians keep coats at the desk."
        )
        assert job["stop_reason"] == "human" and FakeProvider.submitted == [(result["text"], "pangram-4")]
        audit = provenance["review"]
        assert audit["decision"] == "repair" and audit["verification"]["draft_sha256"] == digest(result["text"])
        assert audit["source_sha256"] == digest(source["text"]) and audit["parent_sha256"] == digest(parent)
        assert [(r["index"], r["position"], r["reference_paragraph"]) for r in audit["paragraph_reviews"]] == [
            (2, 0, 2),
            (0, 1, 0),
        ]
        assert audit["paragraph_reviews"][0]["review"]["edits"][0]["after"] == "opens"
        return
    assert job["stop_reason"] == "quality_blocked" and not FakeProvider.submitted and not result["scans"]
    if case == "reject":
        assert reviews == [paragraphs[2]]
        rejected = provenance["review"]["paragraph_reviews"][0]
        assert provenance["review"]["decision"] == "reject"
        assert rejected["review"]["findings"][0]["draft"] == "the library closes"
        assert "keep coats" in result["text"]
    else:
        assert not reviews
        assert any(
            "outside the selected paragraphs" in b or "alignment does not match" in b
            for b in result["quality"]["blockers"]
        )
