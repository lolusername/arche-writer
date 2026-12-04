import io

from bs4 import BeautifulSoup
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from prose_lab.documents import docx_export, extract, from_markdown, import_document, markdown_export, sanitize


def test_merged_cells_and_nested_tables_keep_each_value_once_in_reading_order():
    document = Document()
    table = document.add_table(rows=3, cols=2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Timetable"
    table.cell(1, 0).merge(table.cell(2, 0)).text = "Tuesday"
    cell = table.cell(1, 1)
    cell.text = "Before"
    cell.add_table(rows=1, cols=1).cell(0, 0).text = "Meeting moved"
    cell.add_paragraph("After")
    table.cell(2, 1).text = "Last session"
    data = io.BytesIO()
    document.save(data)

    markup, text, _ = import_document("schedule.docx", data.getvalue())
    assert text.split() == "Timetable Tuesday Before Meeting moved After Last session".split()
    exported = docx_export(markup)
    roundtrip = Document(io.BytesIO(exported)).tables[0]
    assert len(roundtrip.rows) == 3
    assert roundtrip.cell(1, 1).tables[0].cell(0, 0).text == "Meeting moved"
    assert roundtrip.cell(2, 1).text == "Last session"
    assert import_document("again.docx", exported)[1] == text


def test_word_table_with_offset_row_and_trailing_nested_table_stays_aligned():
    document = Document()
    table = document.add_table(rows=3, cols=3)
    table.cell(0, 0).merge(table.cell(1, 1)).text = "Shared heading"
    table.cell(1, 2).text = "Right column"
    tail = table.cell(2, 2)
    tail.add_table(1, 1).cell(0, 0).text = "Final change"
    # Word can omit leading grid positions instead of storing an empty cell.
    row = table.rows[2]._tr
    row.remove(row.tc_lst[0])
    offset = OxmlElement("w:gridBefore")
    offset.set(qn("w:val"), "1")
    row.get_or_add_trPr().append(offset)
    data = io.BytesIO()
    document.save(data)
    encoded = data.getvalue()
    for _ in range(2):
        markup, text, _ = import_document("offset.docx", encoded)
        assert text.split() == "Shared heading Right column Final change".split()
        encoded = docx_export(markup)
        table = Document(io.BytesIO(encoded)).tables[0]
        assert all(len(row.cells) == 3 for row in table.rows)
        assert table.cell(1, 2).text == "Right column"
        tail = table.cell(2, 2)
        assert [block.tag for block in tail._tc.inner_content_elements] == [qn("w:tbl"), qn("w:p")]


def test_markdown_table_preserves_literal_separators_and_the_following_cell():
    source = (
        "<table><tr><th>Examples</th><th>Notes</th></tr><tr>"
        r"<td>A | B, C\|D, **literal**, <code>a`b|c</code> and <em>a|b</em></td>"
        "<td>keep me</td></tr></table>"
    )
    exported = markdown_export(source)
    for _ in range(2):
        imported, saved, _ = extract("table.md", exported.encode())
        cells = BeautifulSoup(imported, "html.parser").select("tbody tr td")
        assert [c.get_text() for c in cells] == [r"A | B, C\|D, **literal**, a`b|c and a|b", "keep me"]
        assert cells[0].code.string == "a`b|c"
        assert cells[0].em.string == "a|b"
        assert not cells[0].find("strong")
        assert saved == exported.strip()
        exported = markdown_export(imported)


def test_docx_numbered_requirements_and_links_survive_export_import():
    markup = '<h2>Required checks</h2><ol start="4"><li>Keep ticket 1001.</li><li>Read <a href="https://example.org/reference">the source</a>.</li></ol><p><strong>Record the outcome.</strong></p>'
    exported = docx_export(markup)
    imported, text, warnings = extract("requirements.docx", exported)
    assert "4. Keep ticket 1001." in text
    assert "5. Read [the source](https://example.org/reference)." in text
    assert "## Required checks" in text
    assert "**Record the outcome.**" in text
    assert 'href="https://example.org/reference"' in imported
    assert any("original file is retained" in warning for warning in warnings)


def test_word_list_styles_are_not_lost_as_unnumbered_paragraphs():
    document = Document()
    document.add_paragraph("First requirement", style="List Number")
    document.add_paragraph("Second requirement", style="List Number")
    document.add_paragraph("Explanation between steps")
    document.add_paragraph("Third requirement", style="List Number")
    document.add_paragraph("A bullet", style="List Bullet")
    output = io.BytesIO()
    document.save(output)
    _, text, _ = extract("steps.docx", output.getvalue())
    assert "1. First requirement" in text
    assert "2. Second requirement" in text
    assert "3. Third requirement" in text
    assert "- A bullet" in text


def test_nested_list_items_are_not_dropped_in_word_export():
    markup = "<ol><li><p>Main item</p><ul><li><p>Nested child</p></li></ul></li><li><p>Second main item</p></li></ol>"
    exported = docx_export(markup)
    document = Document(io.BytesIO(exported))
    assert [p.text for p in document.paragraphs] == ["Main item", "Nested child", "Second main item"]
    numbered = [p._p.pPr.numPr.numId.val for p in document.paragraphs]
    assert numbered[0] == numbered[2] != numbered[1]
    assert all(p._p.pPr.numPr.ilvl.val == 0 for p in document.paragraphs)


def test_export_preserves_body_order_table_and_code():
    markup = "<p>Before</p><table><tbody><tr><th>Ticket</th><th>Status</th></tr><tr><td>1001</td><td>open</td></tr></tbody></table><pre><code>commit();\nrollback();</code></pre><p>After</p>"
    exported = docx_export(markup)
    document = Document(io.BytesIO(exported))
    assert [node.tag.rsplit("}", 1)[-1] for node in document.element.body][:4] == ["p", "tbl", "p", "p"]
    assert document.tables[0].cell(1, 0).text == "1001"
    assert document.paragraphs[1].text == "commit();\nrollback();"
    assert document.paragraphs[1].runs[0].font.name == "Courier New"


def test_markdown_ordered_start_and_fenced_code_are_retained():
    text = markdown_export('<ol start="7"><li>Check one</li><li>Check two</li></ol><pre><code>x = 1\n</code></pre>')
    assert "7. Check one\n8. Check two" in text
    assert "```\nx = 1\n```" in text


def test_code_blank_lines_survive_markdown_and_own_docx_roundtrip():
    markup = "<p>Example</p><pre><code>first()\n\n\nsecond()</code></pre>"
    assert "first()\n\n\nsecond()" in markdown_export(markup)
    _, text, _ = extract("code.docx", docx_export(markup))
    assert "```\nfirst()\n\n\nsecond()\n```" in text


def test_fence_language_survives_markdown_import_editor_and_export():
    source = "# Example\n\n```python\nfirst()\n\n\nsecond()\n```\n"
    imported, text, _ = extract("code.md", source.encode())
    assert 'class="language-python"' in imported
    assert "```python\nfirst()\n\n\nsecond()\n```" in text
    assert sanitize(from_markdown(text))[1] == text
    clean, _ = sanitize('<pre><code class="evil" onclick="alert(1)">x</code></pre>')
    assert "onclick" not in clean and "evil" not in clean
