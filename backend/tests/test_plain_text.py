from html import escape
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from prose_lab.documents import docx_export, editor_document, html_plain_text, import_document, markdown_document


def test_markdown_structure_and_links_have_separate_reading_and_export_views():
    source = (
        "## Reading list\n\n"
        "> Read **one** *chapter* by [Friday](https://library.example/long-path).\n\n"
        "4. Find a seat.\n5. Read.\n\n"
        "- Quiet room\n- Open windows\n\n"
        "| Place | Cover |\n| --- | --- |\n| Main desk | ![Blue jacket](https://library.example/image) |\n\n"
        "See https://library.example or <https://branch.example>."
    )
    rich, visible = markdown_document(source)
    assert visible == (
        "Reading list\n\nRead one chapter by Friday.\n\n4. Find a seat.\n5. Read.\n\n"
        "Quiet room\nOpen windows\n\nPlace\tCover\nMain desk\tBlue jacket\n\n"
        "See https://library.example or https://branch.example."
    )
    soup = BeautifulSoup(rich, "html.parser")
    assert soup.select_one("blockquote strong").string == "one"
    assert soup.find("a", string="Friday")["href"] == "https://library.example/long-path"
    assert "Blue jacket" in soup.table.get_text()
    assert html_plain_text(rich) == visible


def test_literal_punctuation_math_code_and_angles_survive():
    prose = r"Use C#, snake_case and x < y, even if <value> is empty. Check $x_1 * x_2$, \(m * n\), and 3 * 4."
    assert markdown_document(prose)[1] == prose
    assert editor_document(f"<p>{escape(prose)}</p>")[1] == prose
    code = "    if x < 3:\n\tvalue = '**raw**'\n\n    # [link]\\(https\\://example.org/path)\n"
    source = "Try `x_y` and `**literal**`.\n\n```python\n" + code + "```"
    rich, text = markdown_document(source)
    assert text == "Try x_y and **literal**.\n\n" + code
    assert editor_document(rich)[1] == text
    assert html_plain_text("<pre><code>    a\n\n\tb\n</code></pre>") == "    a\n\n\tb\n"


def test_mixed_rich_and_markdown_nodes_and_image_alt():
    markup = (
        '<p><strong>Ready</strong> for *class*. Read <a href="https://secret.example">this</a> '
        "and [the notes](https://secret.example/notes). See <code>**literal**</code>. "
        'Look for <img src="https://secret.example/img" alt="a blue bin">.</p>'
        "<script>hiddenWords();</script><div>Next room</div>"
    )
    rich, prose = editor_document(markup)
    assert prose == "Ready for class. Read this and the notes. See **literal**. Look for a blue bin.\n\nNext room"
    assert 'href="https://secret.example/notes"' in rich and "<script" not in rich
    assert editor_document(rich)[1] == prose


@pytest.mark.parametrize("suffix", [".md", ".txt"])
def test_escaped_copied_citations_and_paragraph_markers_match_the_entire_supplied_essay(suffix):
    path = Path(__file__).resolve().parents[2] / "examples" / "secularism-and-science-original.txt"
    original = path.read_bytes()
    rich, text, _ = import_document("essay" + suffix, original)
    labels = [a.get_text() for a in BeautifulSoup(rich, "html.parser").select("a[href]")]
    assert len(labels) == 9
    assert all(label in text for label in labels)
    assert "https://" not in text and "\\" not in text
    assert len(text.split("\n\n")) == 11
    raw_lines = original.decode().splitlines()
    for markup in (
        "<p>" + "<br>".join(escape(line) for line in raw_lines) + "</p>",
        "".join(f"<p>{escape(line)}</p>" for line in raw_lines),
        rich,
    ):
        assert editor_document(markup)[1] == text
    assert markdown_document(text)[1] == text


def test_real_editor_line_wrapping_does_not_insert_paragraphs_in_tables_or_code():
    raw = [
        "# Report",
        "First paragraph.",
        "Second paragraph.",
        "|x|y|",
        "|---|---|",
        "|1|2|",
        "```",
        "    a",
        "",
        "    b",
        "```",
    ]
    rich, prose = editor_document("".join(f"<p>{escape(line)}</p>" for line in raw))
    assert prose == "Report\n\nFirst paragraph.\n\nSecond paragraph.\n\nx\ty\n1\t2\n\n    a\n\n    b\n"
    assert editor_document(rich)[1] == prose


def test_word_link_and_literal_characters_are_read_as_already_formatted():
    rich = '<h2>A heading</h2><p>Read <a href="https://secret.example/path">the paper</a>. Type **literal**.</p>'
    markup, text, warnings = import_document("report.docx", docx_export(rich))
    assert text == "A heading\n\nRead the paper. Type **literal**."
    assert "https://secret.example/path" in markup and warnings


@pytest.mark.parametrize("source", ["---", "![](https://example.org/no-caption.png)"])
def test_formatting_without_visible_content_is_rejected(source):
    with pytest.raises(ValueError, match="no readable text"):
        markdown_document(source)


def test_generated_patch_preserves_boundary_whitespace_and_sentence_punctuation():
    from prose_lab.documents import plain_generated_text

    assert plain_generated_text(" \tRead [one]\\(https\\://example.org/a).  \n", "Draft.") == " \tRead one.  \n"
    assert plain_generated_text("  **useful** \t", "Source.") == "  useful \t"
    assert plain_generated_text(" not ", "The data are not final.") == " not "
    for empty in ("  **  ", "---", "![](https://example.org/image)", ""):
        assert plain_generated_text(empty, "Source.") == ""


def test_changed_draft_preserves_literal_source_code_lines_but_reads_new_markdown():
    from prose_lab.documents import plain_generated_text

    source = "Earlier note.\n\n# Keep the following example.\n    result = '[one](https://sample.org)'\n**literal**"
    code = source.split("\n\n")[1]
    assert plain_generated_text("**New** wording.\n\n" + code, source) == "New wording.\n\n" + code
    fenced = "```txt\n# Keep the following example.\n    half = 1\n```"
    assert plain_generated_text(fenced, source) == "# Keep the following example.\n    half = 1\n"


def test_reopening_generated_prose_preserves_source_code_and_accepts_fresh_markdown():
    from prose_lab.documents import plain_html

    source_html = "<p>Enter <code>**raw**</code>.</p><pre><code># comment\n    x = 1\n\n\ty = 2\n</code></pre>"
    text = "New note. Enter **raw** here.\n\n# comment\n    x = 1\n\n\ty = 2\n\nAll done."
    rich = plain_html(text, source_html)
    soup = BeautifulSoup(rich, "html.parser")
    assert soup.p.code.string == "**raw**" and soup.pre and soup.p.get_text() == "New note. Enter **raw** here."
    assert html_plain_text(rich) == text
    assert editor_document(rich.replace("All done.", "Read [the **note**](https://secret.example)."))[
        1
    ] == text.replace("All done.", "Read the note.")


def test_generated_unchanged_whole_source_line_preserves_literal_marker():
    from prose_lab.documents import plain_generated_text

    assert plain_generated_text("  **  ", "Keep these exact symbols.\n**\nDone.") == "  **  "
    assert plain_generated_text("**", "Here is a **literal**.") == ""


@pytest.mark.parametrize("entry", [markdown_document, lambda value: editor_document("<p>" + escape(value) + "</p>")])
def test_rendered_literal_escapes_survive_repeated_editor_saves(entry):
    source = r"Read **this**: \*literal\* and \[notes\](archive)."
    markup, visible = entry(source)
    assert visible == "Read this: *literal* and [notes](archive)."
    for _ in range(2):
        markup, reopened = editor_document(markup)
        assert reopened == visible


def test_math_products_and_a_bare_url_with_markup_characters_remain_literal():
    source = "Use 2*3*4 and x*y*z. Read **https://example.org/_file_/v2**. Still *important*."
    markup, visible = markdown_document(source)
    assert visible == "Use 2*3*4 and x*y*z. Read https://example.org/_file_/v2. Still important."
    assert editor_document(markup)[1] == visible


def test_paste_reopen_save_preserves_code_newlines_at_end_and_before_next_paragraph():
    for tail in ("", "\n\nNext paragraph."):
        source = "Prior.\n\n```txt\n    value\n\n```" + tail
        rich, visible = editor_document("<p>" + escape(source).replace("\n", "<br>") + "</p>")
        assert html_plain_text(rich) == visible == editor_document(rich)[1]
        assert visible == "Prior.\n\n    value\n\n" + ("Next paragraph." if tail else "")


def test_literal_punctuation_retains_plain_typography_and_markdown_export_after_edit():
    from prose_lab.documents import markdown_export, plain_html

    markup, text = markdown_document(r"Keep \*visible\* here.")
    assert not BeautifulSoup(markup, "html.parser").find("code")
    assert markdown_export(markup).strip() == r"Keep \*visible\* here."
    changed = text.replace("here", "on the board")
    regenerated = plain_html(changed, markup)
    assert editor_document(regenerated)[1] == changed
    assert editor_document('<p><span style="font-family:serif"># Title</span></p>')[1] == "Title"
