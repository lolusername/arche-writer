import io

from docx import Document

from prose_lab.documents import docx_export, extract, from_markdown, markdown_export, sanitize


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
