import json
from threading import Event

import httpx
import pytest

from prose_lab.core import quality_check, words
from prose_lab.feedback import plan_rewrite
from prose_lab.text_sections import prose_edit_spans
from prose_lab.writer import Cancelled, Writer, chunks


def test_prefers_complete_sentences_and_then_whitespace():
    passage = "Birds sing. City buses start their morning routes."
    assert [part["text"] for part in chunks(passage, 4)] == [
        "Birds sing. ",
        "City buses start their ",
        "morning routes.",
    ]
    paragraph = "The sign reads “Open!”  The library opens today.\n\nShoppers arrive shortly."
    assert [part["text"] for part in chunks(paragraph, 4)] == [
        "The sign reads “Open!”  ",
        "The library opens today.\n\n",
        "Shoppers arrive shortly.",
    ]


def test_unbroken_url_can_exceed_the_section_limit_without_being_split_or_sent_to_the_writer():
    uri = "https://books.example/one/two/three/four"
    passage = "Read this. " + uri + " oak/elm/ash \r\nKeep searching."
    parts = chunks(passage, 3)
    assert "".join(part["text"] for part in parts) == passage
    assert all(words(part["text"]) <= 3 for part in parts if not part["protected"])
    assert any(part["protected"] and part["text"].strip() == uri for part in parts)


def test_chunk_fallback_keeps_inline_code_and_link_labels_with_their_targets():
    link = '[critical legal notice](https://example.test "full text")'
    code = "`read. The rule.`"
    source = f"In {link} and {code} the notice is mandatory."
    parts = chunks(source, 5)
    assert "".join(part["text"] for part in parts) == source
    assert any(link in part["text"] for part in parts)
    assert any(code in part["text"] for part in parts)
    assert all(words(part["text"]) <= 5 for part in parts if not part["protected"])


def test_recovery_uses_different_full_document_strategies():
    source = "# Heading\r\n\r\nThe doors open.  They close at dusk.\r\n\r\n~~~\r\nprint(1)\r\n~~~\r\n"
    assert [source[a:b] for a, b in prose_edit_spans(source)] == ["The doors open.", "They close at dusk."]
    styles = []
    for attempt in range(2, 6):
        plan = plan_rewrite(source, None, attempt, trials_from_best=0, after_rejection=True)
        assert not plan.focused and source[plan.start:plan.end] == source
        styles.append(plan.style)
    assert len(set(styles)) == 4
    code = "```\nprint(1)\n```"
    assert prose_edit_spans(code) == []


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_markdown_code_and_headings_are_preserved_verbatim(newline):
    lines = [
        "# Title",
        "New text.",
        "",
        "````md",
        "```",
        "# sample",
        "```",
        "````",
        "~",
        "~~~",
        "protected",
        "~~~",
        "End.",
    ]
    source = newline.join(lines)
    parts = chunks(source)
    assert "".join(part["text"] for part in parts) == source
    protected = [part["text"] for part in parts if part["protected"]]
    assert "# Title" + newline in protected
    assert newline.join(lines[3:8]) + newline in protected
    assert newline.join(lines[9:12]) + newline in protected


def hosted_writer(tmp_path, monkeypatch, handler):
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    settings = {"provider": "openai_compatible", "model_path": "", "base_url": "http://localhost", "model_name": "test"}

    def run(source, cancel=None, *, style="natural"):
        return Writer(tmp_path).generate(source, settings, style, "", 1, cancel or Event(), lambda _: None)

    return run


def chat_reply(content, reason):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}, "finish_reason": reason}]})


def test_initial_prompt_passes_the_entire_section_with_real_newlines(tmp_path, monkeypatch):
    source = "The first paragraph stays here.\n\nThe final paragraph ends here."

    def handler(request):
        body = json.loads(request.content)
        assert body["messages"] == [{"role": "user", "content": "Humanize the following text:\n\n" + source}]
        return chat_reply("Both paragraphs were received.", "stop")

    result = hosted_writer(tmp_path, monkeypatch, handler)(source, style="simple")
    assert result["provenance"]["chunks"][0]["source"] == source


def test_echoed_generation_preserves_section_edges_and_protected_content(tmp_path, monkeypatch):
    sent = []

    def handler(request):
        text = json.loads(request.content)["messages"][-1]["content"]
        sent.append(text)
        return chat_reply(text.strip(), "stop")

    paragraph = "Arches and windows " * 235
    source = (
        "Introduction.\r\n\r\n" + paragraph + "\r\n# Heading\r\n\r\n~~~\r\nunchanged()\r\n~~~\r\nClosing line.  \r\n"
    )
    result = hosted_writer(tmp_path, monkeypatch, handler)(source)
    assert result["text"] == source
    assert result["finish_reason"] == "stop"
    assert len(sent) >= 3
    assert all("unchanged()" not in text and "# Heading" not in text for text in sent)


@pytest.mark.parametrize(
    ("provider_reason", "expected"),
    [
        ("length", "length"),
        ("max_tokens", "length"),
        ("max_output_tokens", "length"),
        ("content_filter", "incomplete"),
        ("tool_calls", "incomplete"),
        (None, "incomplete"),
    ],
)
def test_incomplete_sections_keep_raw_response_and_stop_before_next_request(
    tmp_path, monkeypatch, provider_reason, expected
):
    calls = []

    def handler(request):
        calls.append(request)
        return chat_reply("The library will remain open until", provider_reason)

    src = "The library is open. " * 350
    result = hosted_writer(tmp_path, monkeypatch, handler)(src)
    assert result["finish_reason"] == expected
    assert result["provenance"]["chunks"][-1]["finish_reason"] == provider_reason
    assert len(calls) == 1
    assert quality_check(src, result["text"], result["finish_reason"], 5000)["blockers"]


def test_empty_generated_section_cannot_be_hidden_among_protected_text(tmp_path, monkeypatch):
    src = "# Library\nOpening hours."
    result = hosted_writer(tmp_path, monkeypatch, lambda _: chat_reply(" ", "stop"))(src)
    assert result["finish_reason"] == "incomplete"


def test_cancellation_during_last_hosted_response_stops_the_job(tmp_path, monkeypatch):
    event = Event()

    def handler(request):
        event.set()
        return chat_reply("Revised text.", "stop")

    with pytest.raises(Cancelled):
        hosted_writer(tmp_path, monkeypatch, handler)("Original text.", event)


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_scoped_edit_leaves_visible_markdown_paragraph_breaks_outside_its_span(newline):
    citation = r"See [archive]\(https\://library.example/archive)"
    gap = "\\" + newline + "\\" + newline
    source = "This is one claim." + gap + citation + gap + "The final claim is independent."
    assert [source[a:b] for a, b in prose_edit_spans(source)] == [
        "This is one claim.",
        citation,
        "The final claim is independent.",
    ]
