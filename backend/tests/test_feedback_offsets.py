import pytest

from prose_lab.feedback import flagged_paragraphs


def marked(echo, start, end):
    windows = [
        {"start_index": a, "end_index": b, "text": echo[a:b], "label": label}
        for a, b, label in (
            (0, start, "Human Written"),
            (start, end, "AI-Generated"),
            (end, len(echo), "Human Written"),
        )
        if a < b
    ]
    return {"label": "Mixed", "raw_response": {"text": echo, "windows": windows}}


@pytest.mark.parametrize("echo_normalized", [False, True])
def test_escaped_gaps_and_normalized_whitespace_target_the_correct_occurrence(echo_normalized):
    paragraph = "The same\twords appear again."
    cited_paragraph = paragraph + " [Source](https://example.org)"
    gap = "\\\r\n\\\n"
    text = paragraph + gap + cited_paragraph + "\r\n\r\n" + paragraph
    echo = " ".join(text.split()) if echo_normalized else text
    middle = echo.index("appear", echo.index("appear") + 1)
    scan = marked(echo, middle + 1, middle + 4)

    start = len(paragraph + gap)
    assert flagged_paragraphs(text, scan) == [(start, start + len(cited_paragraph))]


def test_an_escaped_break_attached_to_a_word_does_not_flag_that_word():
    text = "First paragraph.\\\n\\\nSecond paragraph.\n\nLast paragraph."
    echo = " ".join(text.split())
    start, end = echo.index("\\"), echo.index("Second")
    assert flagged_paragraphs(text, marked(echo, start, end)) == []


def test_rejects_normalized_echo_with_an_altered_word():
    text = "First  paragraph.\r\n\r\nSecond paragraph."
    echo = "First paragraph. Last paragraph."
    assert flagged_paragraphs(text, marked(echo, 0, 5)) == []


def test_citation_only_feedback_and_malformed_labels_do_not_trigger_a_rewrite():
    text = "Opening.\n\nAnother idea. [Source](https://example.org)"
    echo = " ".join(text.split())
    scan = marked(echo, echo.index("[Source]"), len(echo))
    assert flagged_paragraphs(text, scan) == []
    scan["raw_response"]["windows"][0]["label"] = []
    assert flagged_paragraphs(text, scan) == []
