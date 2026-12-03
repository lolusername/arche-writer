import pytest

from prose_lab.cited_prose import writing_sections
from prose_lab.core import MAX_INPUT_WORDS, citation_targets


def assemble(sections):
    return "".join(part["text"] + part.get("suffix", "") for part in sections)


@pytest.mark.parametrize("gap", ["\n\n", "\r\n\r\n", "\\\n\\\n"])
def test_end_citations_stay_with_the_original_paragraph(gap):
    source = gap.join(
        [
            "An introduction.",
            r"A report records this. [Press]\(https\://news.example/a(b))",
            "Another claim. [Memo](https://notes.example/b) [Later memo](https://notes.example/b)",
            "A closing observation.",
        ]
    )
    sections = writing_sections(source, "simple")
    assert assemble(sections) == source
    assert [s["text"].strip() for s in sections] == [
        "An introduction.",
        "A report records this.",
        "Another claim.",
        "A closing observation.",
    ]
    assert all("https" not in s["text"] for s in sections)
    assert citation_targets(source) == citation_targets(
        "".join("Revised prose." + s.get("suffix", "") for s in sections)
    )
    assert "Press" in sections[1]["suffix"] and "Later memo" in sections[2]["suffix"]


def test_embedded_links_and_fences_do_not_trigger_citation_specialization():
    text = "Read [the minutes](https://minutes.example/) for details.\n\n```\nLiteral. [source](https://code.example/)\n```"
    sections = writing_sections(text, "natural")
    assert assemble(sections) == text and all("suffix" not in s for s in sections)
    assert any(s["protected"] and "https://code.example/" in s["text"] for s in sections)


def test_protected_blocks_survive_between_cited_paragraphs():
    text = "# Notes\n\nFirst. [Memo](https://first.example/)\n\n```\nprint('hi')\n```\n\nLast. [Memo](https://last.example/)"
    sections = writing_sections(text, "simple")
    assert assemble(sections) == text
    assert any(p["protected"] and "print(" in p["text"] for p in sections)


def test_whole_document_limit_still_applies_before_short_cited_sections():
    with pytest.raises(ValueError, match="at most"):
        writing_sections("word " * MAX_INPUT_WORDS + "end. [Memo](https://example.org/)", "simple")


def test_local_edit_failure_restores_just_that_fragment_with_its_citation():
    from prose_lab.cited_prose import edit_cited_sections

    src = "The vehicle has 12 seats. The tour is local. Tea is served. The food is warm. [Menu](https://food.example/)"
    sections = writing_sections(src, "simple")
    calls = []

    def generate(source, prompt, limit, seed):
        calls.append(source)
        if "12" in source:
            return "The vehicle has 100 seats. The tour is local.", {"finish_reason": "stop"}
        return "Tea is available. The food comes warm.", {"finish_reason": "stop"}

    text, history = edit_cited_sections(sections, 418, generate, lambda _: None)
    assert (
        text
        == "The vehicle has 12 seats. The tour is local. Tea is available. The food comes warm. [Menu](https://food.example/)"
    )
    assert len(calls) == 2
    first, second = history[0]["fragments"]
    assert first["kept_source"] and first["candidate"].startswith("The vehicle has 100")
    assert not second["kept_source"] and not second["blockers"]


def test_fragment_edit_does_not_consume_an_intervening_list_or_paragraph_break():
    from prose_lab.cited_prose import edit_cited_sections

    source = "First.\n\n- untouched list item\n\nSecond.\n\nThird. [Memo](https://example.org/)"
    seen = []

    def generate(text, *_):
        seen.append(text)
        return text, {"finish_reason": "stop"}

    result, _ = edit_cited_sections(writing_sections(source, "simple"), 9, generate, lambda _: None)
    assert result == source
    assert seen == ["First.", "Second.", "Third."]
