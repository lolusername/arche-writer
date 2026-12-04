from __future__ import annotations

import html
import io
import re
import zipfile
from pathlib import Path
from string import punctuation

import bleach
from bs4 import BeautifulSoup, NavigableString, Tag
from docx import Document
from docx.table import Table
from markdown_it import MarkdownIt
from pypdf import PdfReader

from .core import MAX_TEXT, MAX_UPLOAD

TAGS = {
    "p",
    "br",
    "span",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
    "code",
    "pre",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "hr",
}
ATTRIBUTES = {
    "a": ["href", "title"],
    "span": lambda tag, name, value: name == "data-literal" and value == "true",
    "th": ["scope"],
    "td": ["colspan", "rowspan"],
    "ol": ["start"],
    "code": lambda tag, name, value: name == "class" and bool(re.fullmatch(r"language-[\w+-]{1,32}", value)),
}


_BLOCKS = {"p", "div", "blockquote", "ul", "ol", "li", "table", "pre", "hr", *(f"h{n}" for n in range(1, 7))}


def _clean_html(value: str) -> str:
    if len(value) > MAX_TEXT * 6:
        raise ValueError("The document markup is too large. Choose a smaller excerpt.")
    soup = BeautifulSoup(value, "html.parser")
    for item in soup.find_all(["script", "style", "iframe", "object", "embed", "svg", "math"]):
        item.decompose()
    for image in soup.find_all("img"):
        image.replace_with(image.get("alt", ""))
    for span in soup.find_all("span"):
        if span.get("data-literal") != "true" or any(c not in punctuation for c in span.get_text()):
            span.unwrap()
    for div in soup.find_all("div"):
        # Preserve browser block boundaries when discarding layout-only divs.
        if div.find(_BLOCKS, recursive=False):
            div.unwrap()
        else:
            div.name = "p"
    return bleach.clean(
        str(soup),
        tags=TAGS,
        attributes=ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
        strip_comments=True,
    )


def _validate(text: str) -> str:
    if not text.strip():
        raise ValueError("The document contains no readable text.")
    if len(text) > MAX_TEXT:
        raise ValueError("The document exceeds the 300,000-character text limit. Choose a smaller excerpt.")
    return text


def sanitize(value: str) -> tuple[str, str]:
    """Return safe markup and the corresponding rich Markdown export."""
    clean = _clean_html(value)
    return clean, _validate(markdown_export(clean).strip())


def _copied_link(state, silent):
    """Recognize a copied [label]\\(https\\://...) outside code using CommonMark's link parser."""
    if state.src[state.pos] != "[":
        return False
    start, limit = state.pos, state.posMax
    end = state.md.helpers.parseLinkLabel(state, start, True)
    if end < 0 or not state.src.startswith(r"\(", end + 1):
        return False
    dest = state.md.helpers.parseLinkDestination(state.src, end + 3, limit)
    if not dest.ok or dest.pos >= limit or state.src[dest.pos] != ")":
        return False
    href = state.md.normalizeLink(dest.str)
    if not href.lower().startswith(("http://", "https://")) or not state.md.validateLink(href):
        return False
    if not silent:
        state.push("link_open", "a", 1).attrSet("href", href)
        state.pos, state.posMax = start + 1, end
        state.linkLevel += 1
        state.md.inline.tokenize(state)
        state.linkLevel -= 1
        state.push("link_close", "a", -1)
    state.pos, state.posMax = dest.pos + 1, limit
    return True


def _visible_url(state, silent):
    # Markdown's normal emphasis rules would change a visible /_path_/ or /*path*/.
    if not state.src.startswith("://", state.pos) or not re.search(r"(?i)\bhttps?$", state.pending[-6:]):
        return False
    match = _URL_BODY.match(state.src, state.pos, state.posMax)
    if not match:
        return False
    value = match.group().rstrip(".,;:!?)]}")
    for delimiter in reversed(state.delimiters):
        if delimiter.open and value.endswith(chr(delimiter.marker)):
            value = value.rstrip(chr(delimiter.marker))
            break
    if not silent:
        state.pending += value
    state.pos += len(value)
    return True


_URL_BODY = re.compile(r"://[^\s<>`]+")


def _literal_span(value: str) -> str:
    return '<span data-literal="true">' + html.escape(value) + "</span>"


def _literal_escapes(state):
    # The editor otherwise sees fresh Markdown in the *next* save of a rendered
    # escape. Mark just the escaped characters as literal editor text.
    for token in state.tokens:
        for child in token.children or ():
            if (
                child.type == "text_special"
                and child.info == "escape"
                and len(child.content) == 1
                and child.content in punctuation
            ):
                child.type = "escaped_literal"


def _math_literal(state, silent):
    """Keep the delimiters and operators inside explicitly delimited math."""
    if state.src[state.pos] == "*" and state.pos > 0 and state.pos + 1 < state.posMax:
        # A product such as 2*3*4 or x*y*z has an operand on each side.
        left, right = state.src[state.pos - 1], state.src[state.pos + 1]
        left_boundary = state.pos < 2 or not state.src[state.pos - 2].isalnum()
        right_boundary = state.pos + 2 >= state.posMax or not state.src[state.pos + 2].isalnum()
        if (left.isdigit() or left.isalpha() and left_boundary) and (
            right.isdigit() or right.isalpha() and right_boundary
        ):
            if not silent:
                state.pending += "*"
            state.pos += 1
            return True
    for opening, closing in ((r"\(", r"\)"), (r"\[", r"\]"), ("$$", "$$"), ("$", "$")):
        if not state.src.startswith(opening, state.pos):
            continue
        start = state.pos + len(opening)
        end = state.src.find(closing, start, state.posMax)
        if end <= start:
            return False
        if opening == "$" and (state.src[start].isspace() or state.src[end - 1].isspace()):
            return False
        stop = end + len(closing)
        if opening == r"\[" and state.src.startswith("(", stop):
            return False  # Escaped Markdown link label.
        if not silent:
            state.pending += state.src[state.pos : stop]
        state.pos = stop
        return True
    return False


def _markdown_parser():
    parser = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable(["table", "strikethrough"])
    parser.core.ruler.before("text_join", "literal_escapes", _literal_escapes)
    parser.add_render_rule(
        "escaped_literal", lambda self, tokens, idx, options, env: _literal_span(tokens[idx].content)
    )
    parser.inline.ruler.before("escape", "visible_url", _visible_url)
    parser.inline.ruler.before("link", "copied_link", _copied_link)
    parser.inline.ruler.before("escape", "literal_math", _math_literal)
    return parser


def html_plain_text(markup: str) -> str:
    """Read sanitized rich text, without ever interpreting visible characters as Markdown."""

    def flow(node):
        blocks = []
        inline = []
        previous = None

        def flush():
            value = "".join(inline)
            if value.strip():
                blocks.append(value.strip("\n"))
            inline.clear()

        for child in node.children:
            if isinstance(child, NavigableString):
                value = str(child)
                if previous == "br":
                    value = value.removeprefix("\n")  # Whitespace emitted after <br> by MarkdownIt
                inline.append(value)
            elif child.name in _BLOCKS:
                flush()
                value = block(child)
                if value:
                    blocks.append(value)
            elif child.name == "br":
                inline.append("\n")
            elif child.name == "code":
                inline.append(child.get_text())
            else:
                inline.append(flow(child))
            previous = child.name
        flush()
        output = []
        for index, value in enumerate(blocks):
            output.append(value)
            if index + 1 < len(blocks):
                trailing = len(value) - len(value.rstrip("\n"))
                output.append("\n" * max(0, 2 - trailing))
        return "".join(output)

    def block(node):
        if node.name == "pre":
            return node.get_text()
        if node.name in {"ul", "ol"}:
            items = [flow(item) for item in node.find_all("li", recursive=False)]
            if node.name == "ol":
                start = str(node.get("start", 1))
                items = [f"{number}. {item}" for number, item in enumerate(items, int(start) if start.isdigit() else 1)]
            return "\n".join(items)
        if node.name == "table":
            return "\n".join(
                "\t".join(flow(cell) for cell in row.find_all(["th", "td"], recursive=False))
                for row in node.find_all("tr")
                if row.find_parent("table") is node
            )
        return flow(node)

    return flow(BeautifulSoup(markup, "html.parser"))


def markdown_document(text: str) -> tuple[str, str]:
    """Interpret Markdown from a text file, clipboard, or writer and return its visible prose."""
    if len(text) > MAX_TEXT * 6:
        raise ValueError("The document markup is too large. Choose a smaller excerpt.")
    clean = _clean_html(_markdown_parser().render(text))
    return clean, _validate(html_plain_text(clean))


def _code_span(value: str) -> str:
    ticks = "`" * (1 + max((len(run) for run in re.findall(r"`+", value)), default=0))
    pad = (
        " "
        if value.startswith("`")
        or value.endswith("`")
        or (value.startswith(" ") and value.endswith(" ") and value.strip())
        else ""
    )
    return ticks + pad + value + pad + ticks


def plain_generated_text(text: str, source: str) -> str:
    """Read new Markdown while retaining patch boundaries and literal lines from the already-plain source."""
    content = text.strip()
    if not content:
        return ""
    if text == source or content in source.splitlines():
        return text
    if all(c.isspace() or c in "*_`#>~|" for c in content):
        return ""
    if content in source:
        return text
    if len(text) > MAX_TEXT * 6:
        raise ValueError("The document markup is too large. Choose a smaller excerpt.")
    start = len(text) - len(text.lstrip())
    end = len(text.rstrip())
    parser = _markdown_parser()
    original_lines = set(source.splitlines())
    lines = content.split("\n")
    if any(line and line in original_lines for line in lines):
        # A copied code comment or Markdown example may look like fresh markup.
        # Inline code quoting lets the parser preserve those exact visible lines;
        # code inside a new fence already has that protection.
        fenced = {row for token in parser.parse(content) if token.type == "fence" for row in range(*token.map)}
        for index, line in enumerate(lines):
            if index not in fenced and line and line in original_lines:
                lines[index] = _code_span(line)
    visible = html_plain_text(_clean_html(parser.render("\n".join(lines))))
    return text[:start] + _validate(visible) + text[end:] if visible.strip() else ""


def editor_document(markup: str) -> tuple[str, str]:
    """Handle rich editor HTML, including literal Markdown pasted into plain paragraphs."""
    soup = BeautifulSoup(_clean_html(markup), "html.parser")
    parser = _markdown_parser()
    # The editor can deliver a plain-text paste as one or more simple paragraphs.
    # Parse consecutive simple paragraphs together so references and fences span lines.
    run = []

    def replace_run():
        if run:
            # Browsers also paste each physical line as its own <p>. Preserve
            # actual paragraph breaks without inserting blank lines into a table,
            # a fenced example, or a pair of copied Markdown hard breaks.
            lines = []
            boundaries = set()
            for p in run:
                if lines:
                    boundaries.add(len(lines))
                lines.extend(html_plain_text(str(p)).split("\n"))
            source = "\n".join(lines)
            if boundaries:
                for token in parser.parse(source):
                    if token.type == "paragraph_open" and token.level == 0:
                        start, stop = token.map
                        for index in range(start + 1, stop):
                            if index in boundaries and not lines[index - 1].endswith("\\") and lines[index] != "\\":
                                lines[index - 1] += "\n"
                source = "\n".join(lines)
            fragment = BeautifulSoup(parser.render(source), "html.parser")
            run[0].insert_before(*list(fragment.contents))
            for paragraph in run:
                paragraph.extract()
            run.clear()

    for element in list(soup.contents):
        if isinstance(element, NavigableString) and not element.strip():
            continue
        if isinstance(element, Tag) and element.name == "p" and all(tag.name == "br" for tag in element.find_all()):
            run.append(element)
        else:
            replace_run()
            # Real links and code are already interpreted. Plain words alongside
            # them can independently contain Markdown from a mixed-format paste.
            if isinstance(element, Tag) and element.name not in {"pre", "code", "a"}:
                for value in list(element.find_all(string=True)):
                    if (
                        not value.strip()
                        or value.find_parent(["a", "pre", "code"])
                        or value.find_parent("span", attrs={"data-literal": "true"})
                    ):
                        continue
                    tokens = parser.parseInline(str(value))
                    if any(
                        t.nesting or t.type in {"code_inline", "image", "escaped_literal"} for t in tokens[0].children
                    ):
                        rendered = BeautifulSoup(parser.renderer.render(tokens, parser.options, {}), "html.parser")
                        value.replace_with(*list(rendered.contents))
    replace_run()
    clean = _clean_html(str(soup))
    return clean, _validate(html_plain_text(clean))


def plain_html(text: str, source_html: str | None = None) -> str:
    """Rebuild editor HTML from plain text, retaining recognizable source code spans and blocks."""
    passages = []
    literal_chars = set()
    if source_html:
        soup = BeautifulSoup(source_html, "html.parser")
        for span in soup.select('span[data-literal="true"]'):
            literal_chars.update(span.get_text())
        for node in soup.select("pre, code"):
            if node.find_parent("pre"):
                continue
            value = node.get_text()
            if node.name == "pre":
                value = value.removesuffix("\n")  # A fence contributes its own final line ending.
            start = text.find(value)
            if not value.strip() or start < 0 or text.find(value, start + 1) != -1:
                continue
            stop = start + len(value)
            if node.name == "pre":
                # A block cannot split a newly generated sentence.
                if (start and text[start - 1] != "\n") or (stop < len(text) and text[stop] != "\n"):
                    continue
                if stop < len(text):
                    stop += 1
            passages.append((start, stop, node.name))

    def escaped(value):
        if literal_chars:
            return "".join(_literal_span(c) if c in literal_chars else html.escape(c) for c in value)
        return html.escape(value)

    def paragraphs(markup):
        return "".join("<p>" + p.replace("\n", "<br>") + "</p>" for p in re.split(r"\n\s*\n", markup) if p.strip())

    result = []
    inline = []
    cursor = 0
    for start, stop, kind in sorted(passages):
        if start < cursor:
            continue  # Overlapping fragments do not establish an unambiguous second code range.
        inline.append(escaped(text[cursor:start]))
        literal = "<code>" + html.escape(text[start:stop]) + "</code>"
        if kind == "pre":
            result.append(paragraphs("".join(inline)))
            result.append("<pre>" + literal + "</pre>")
            inline.clear()
        else:
            inline.append(literal)
        cursor = stop
    inline.append(escaped(text[cursor:]))
    result.append(paragraphs("".join(inline)))
    return "".join(result)


def _word_table_html(table: Table) -> str:
    seen = set()
    rows = []
    for row in table.rows:
        cells = ["<td></td>"] * row.grid_cols_before
        for cell in row.cells:
            # Word repeats the same XML cell for every grid slot in a merged region.
            if cell._tc in seen:
                cells.append("<td></td>")
                continue
            seen.add(cell._tc)
            contents = []
            for item in cell.iter_inner_content():
                if isinstance(item, Table):
                    contents.append(_word_table_html(item))
                elif item.text:
                    contents.append("<p>" + paragraph_html(item) + "</p>")
            cells.append("<td>" + "".join(contents) + "</td>")
        cells.extend(["<td></td>"] * row.grid_cols_after)
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return "<table><tbody>" + "".join(rows) + "</tbody></table>"


def _upload_markup(filename: str, data: bytes) -> tuple[str, list[str]]:
    if len(data) > MAX_UPLOAD:
        raise ValueError("Files must be no larger than 20 MB.")
    suffix = Path(filename.replace("\\", "/")).suffix.lower()
    warnings = []
    if suffix in {".txt", ".md"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save the text file as UTF-8, then upload it again.") from exc
        if len(text) > MAX_TEXT * 6:
            raise ValueError("The document markup is too large. Choose a smaller excerpt.")
        markup = _markdown_parser().render(text)
    elif suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                infos = archive.infolist()
                if len(infos) > 4000 or sum(i.file_size for i in infos) > 80 * 1024 * 1024:
                    raise ValueError("This DOCX expands beyond the supported extraction limit.")
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("The file is not a valid Word DOCX document.")
            document = Document(io.BytesIO(data))
            pieces = []
            counts = {}
            list_run = None

            def finish_list():
                nonlocal list_run
                if list_run:
                    pieces.append(list_run["markup"] + f"</{list_run['tag']}>")
                    list_run = None

            for item in document.iter_inner_content():
                if isinstance(item, Table):
                    finish_list()
                    pieces.append(_word_table_html(item))
                elif item.text.strip():
                    numbering = paragraph_numbering(item, document)
                    if numbering:
                        number_id, level, number_format, start = numbering
                        key = (number_id, level)
                        counts[key] = counts.get(key, start - 1) + 1
                        # A new outer item restarts its subordinate counters.
                        for previous in list(counts):
                            if previous[0] == number_id and previous[1] > level:
                                del counts[previous]
                        tag = "ul" if number_format == "bullet" else "ol"
                        group = (number_id, level, tag)
                        if not list_run or list_run["group"] != group:
                            finish_list()
                            attribute = f' start="{counts[key]}"' if tag == "ol" else ""
                            list_run = {"group": group, "tag": tag, "markup": f"<{tag}{attribute}>"}
                        list_run["markup"] += "<li>" + paragraph_html(item) + "</li>"
                        if level or number_format not in {"decimal", "bullet"}:
                            warning = "Nested or custom Word list numbering is simplified in the editor. Check list hierarchy and labels against the retained original."
                            if warning not in warnings:
                                warnings.append(warning)
                        continue
                    finish_list()
                    name = item.style.name if item.style else ""
                    if name == "Prose Code":
                        pieces.append("<pre><code>" + html.escape(item.text) + "</code></pre>")
                        continue
                    match = re.match(r"Heading ([1-6])", name)
                    tag = "h" + match[1] if match else "p"
                    pieces.append(f"<{tag}>" + paragraph_html(item) + f"</{tag}>")
            finish_list()
            markup = "\n".join(pieces)
            warnings.append(
                "DOCX extraction includes body paragraphs and tables. Merged table cells are simplified. Headers, footers, notes, images, tracked-change detail, and exact layout are not preserved. The original file is retained."
            )
        except (zipfile.BadZipFile, KeyError) as exc:
            raise ValueError("The DOCX file could not be read. Export a fresh DOCX or UTF-8 text file.") from exc
    elif suffix == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported. Upload an unlocked copy or text export.")
            if len(reader.pages) > 500:
                raise ValueError("PDFs must contain at most 500 pages.")
            pages = [p.extract_text() or "" for p in reader.pages]
            if not any(p.strip() for p in pages):
                raise ValueError("This PDF has no extractable text. OCR is not included; upload a text-based export.")
            markup = "".join(plain_html(p) for p in pages)
            warnings.append(
                "PDF text order and spacing may differ from the page. Images are not transcribed. Review the extracted text before rewriting or scanning; the original PDF is retained."
            )
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("The PDF could not be read. Upload a text-based PDF, DOCX, or TXT export.") from exc
    else:
        raise ValueError("Supported files: TXT, Markdown, DOCX, and text-based PDF.")
    return _clean_html(markup), warnings


def extract(filename: str, data: bytes) -> tuple[str, str, list[str]]:
    clean, warnings = _upload_markup(filename, data)
    return clean, _validate(markdown_export(clean).strip()), warnings


def import_document(filename: str, data: bytes) -> tuple[str, str, list[str]]:
    """Create rich and visible views of an upload; the caller retains the original bytes."""
    clean, warnings = _upload_markup(filename, data)
    return clean, _validate(html_plain_text(clean)), warnings


def paragraph_numbering(paragraph, document):
    """Resolve standard Word paragraph/style numbering without discarding list items."""
    from docx.oxml.ns import qn

    properties = paragraph._p.pPr
    num_properties = properties.numPr if properties is not None else None
    style = paragraph.style
    visited = set()
    while num_properties is None and style is not None and style.style_id not in visited:
        visited.add(style.style_id)
        properties = style.element.pPr
        num_properties = properties.numPr if properties is not None else None
        style = style.base_style
    if num_properties is None or num_properties.numId is None:
        return None
    number_id = int(num_properties.numId.val)
    if number_id == 0:
        return None
    level = int(num_properties.ilvl.val) if num_properties.ilvl is not None else 0
    root = document.part.numbering_part.element
    number = next((n for n in root.findall(qn("w:num")) if n.get(qn("w:numId")) == str(number_id)), None)
    if number is None:
        return None
    abstract_id = number.find(qn("w:abstractNumId")).get(qn("w:val"))
    abstract = next((n for n in root.findall(qn("w:abstractNum")) if n.get(qn("w:abstractNumId")) == abstract_id), None)
    if abstract is None:
        return None
    definition = next((n for n in abstract.findall(qn("w:lvl")) if n.get(qn("w:ilvl")) == str(level)), None)
    override = next((n for n in number.findall(qn("w:lvlOverride")) if n.get(qn("w:ilvl")) == str(level)), None)
    if override is not None and override.find(qn("w:lvl")) is not None:
        definition = override.find(qn("w:lvl"))
    if definition is None:
        return None
    number_format = definition.find(qn("w:numFmt"))
    start = definition.find(qn("w:start"))
    if override is not None and override.find(qn("w:startOverride")) is not None:
        start = override.find(qn("w:startOverride"))
    return (
        number_id,
        level,
        number_format.get(qn("w:val")) if number_format is not None else "decimal",
        int(start.get(qn("w:val"))) if start is not None else 1,
    )


def paragraph_html(paragraph) -> str:
    def run_html(run):
        value = html.escape(run.text).replace("\n", "<br>")
        if run.bold:
            value = "<strong>" + value + "</strong>"
        if run.italic:
            value = "<em>" + value + "</em>"
        if run.underline:
            value = "<u>" + value + "</u>"
        return value

    result = []
    for item in paragraph.iter_inner_content():
        if hasattr(item, "runs"):
            label = "".join(run_html(r) for r in item.runs)
            result.append(
                '<a href="' + html.escape(item.url, quote=True) + '">' + label + "</a>" if item.url else label
            )
        else:
            result.append(run_html(item))
    return "".join(result)


def markdown_export(markup: str) -> str:
    from bs4 import NavigableString

    def render(node, in_cell=False):
        if isinstance(node, NavigableString):
            if in_cell:
                return re.sub(r"([\\`*_\[\]])", r"\\\1", html.escape(str(node), quote=False))
            return str(node)
        tag = node.name
        if tag == "table":
            rows = [
                [
                    render(cell, in_cell=True).strip().replace("\n", " ").replace("|", r"\|")
                    for cell in row.find_all(["td", "th"], recursive=False)
                ]
                for row in node.find_all("tr")
                if row.find_parent("table") is node
            ]
            if not rows or not (width := max(map(len, rows))):
                return ""
            rows.insert(1, ["---"] * width)
            return (
                "\n\n" + "\n".join("| " + " | ".join(row + [""] * (width - len(row))) + " |" for row in rows) + "\n\n"
            )
        if tag == "code":
            return _code_span(node.get_text())
        content = "".join(render(c, in_cell) for c in node.children)
        if tag == "span" and node.get("data-literal") == "true" and not in_cell:
            return "".join("\\" + char for char in node.get_text())
        if tag == "a":
            return f"[{content}]({node['href']})" if node.get("href") else content
        if tag in {"strong", "b"}:
            return f"**{content}**"
        if tag in {"em", "i"}:
            return f"*{content}*"
        if tag == "pre":
            code = node.find("code")
            classes = code.get("class", []) if code is not None else []
            language = next(
                (c.removeprefix("language-") for c in classes if re.fullmatch(r"language-[\w+-]{1,32}", c)), ""
            )
            return "\n\n```" + language + "\n" + node.get_text().rstrip("\n") + "\n```\n\n"
        if tag == "br":
            return "\n"
        if tag and re.fullmatch(r"h[1-6]", tag):
            return "\n\n" + "#" * int(tag[1]) + " " + content + "\n\n"
        if tag in {"ul", "ol"}:
            start = int(node.get("start", 1)) if str(node.get("start", 1)).isdigit() else 1
            return (
                "\n\n"
                + "\n".join(
                    (f"{start + i}. " if tag == "ol" else "- ") + "".join(render(c) for c in li.children).strip()
                    for i, li in enumerate(node.find_all("li", recursive=False))
                )
                + "\n\n"
            )
        if tag == "blockquote":
            return "\n\n" + "\n".join("> " + line for line in content.strip().splitlines()) + "\n\n"
        if tag in {"p", "hr"}:
            return "\n\n" + ("---" if tag == "hr" else content) + "\n\n"
        return content

    rendered = render(BeautifulSoup(markup, "html.parser"))
    pieces = re.split(r"(?ms)(^```[^\n]*\n.*?^```[^\n]*)", rendered)
    return (
        "".join(piece if i % 2 else re.sub(r"\n{3,}", "\n\n", piece) for i, piece in enumerate(pieces)).strip() + "\n"
    )


def from_markdown(text: str) -> str:
    return bleach.clean(
        MarkdownIt("commonmark", {"html": False}).enable("table").render(text),
        tags=TAGS,
        attributes=ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )


def docx_export(markup: str) -> bytes:
    from bs4 import NavigableString
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    document = Document()
    from docx.enum.style import WD_STYLE_TYPE

    code_style = document.styles.add_style("Prose Code", WD_STYLE_TYPE.PARAGRAPH)
    code_style.font.name = "Courier New"

    def inline(parent, node, bold=False, italic=False, underline=False, strike=False, code=False):
        if isinstance(node, NavigableString):
            run = parent.add_run(str(node))
            run.bold = bold
            run.italic = italic
            run.underline = underline
            run.font.strike = strike
            if code:
                run.font.name = "Courier New"
            return
        if node.name == "br":
            parent.add_run().add_break()
            return
        if node.name == "a" and node.get("href"):
            link = OxmlElement("w:hyperlink")
            link.set(qn("r:id"), parent.part.relate_to(node["href"], RT.HYPERLINK, is_external=True))
            run = OxmlElement("w:r")
            props = OxmlElement("w:rPr")
            style = OxmlElement("w:rStyle")
            style.set(qn("w:val"), "Hyperlink")
            props.append(style)
            run.append(props)
            text = OxmlElement("w:t")
            text.text = node.get_text()
            run.append(text)
            link.append(run)
            parent._p.append(link)
            return
        for child in node.children:
            inline(
                parent,
                child,
                bold or node.name in {"b", "strong"},
                italic or node.name in {"i", "em"},
                underline or node.name == "u",
                strike or node.name == "s",
                code or node.name in {"code", "pre"},
            )

    def list_id(tag, start):
        root = document.part.numbering_part.element
        abstract_id = (
            max((int(n.get(qn("w:abstractNumId"))) for n in root.findall(qn("w:abstractNum"))), default=-1) + 1
        )
        number_id = max((int(n.get(qn("w:numId"))) for n in root.findall(qn("w:num"))), default=0) + 1
        abstract = OxmlElement("w:abstractNum")
        abstract.set(qn("w:abstractNumId"), str(abstract_id))
        level = OxmlElement("w:lvl")
        level.set(qn("w:ilvl"), "0")
        for element, value in [
            ("start", str(start)),
            ("numFmt", "decimal" if tag == "ol" else "bullet"),
            ("lvlText", "%1." if tag == "ol" else "•"),
        ]:
            child = OxmlElement("w:" + element)
            child.set(qn("w:val"), value)
            level.append(child)
        abstract.append(level)
        root.append(abstract)
        number = OxmlElement("w:num")
        number.set(qn("w:numId"), str(number_id))
        reference = OxmlElement("w:abstractNumId")
        reference.set(qn("w:val"), str(abstract_id))
        number.append(reference)
        root.append(number)
        return number_id

    def blocks(node, container, depth=0):
        if isinstance(node, NavigableString):
            if str(node).strip():
                container.add_paragraph(str(node))
            return
        if node.name in {"ul", "ol"}:
            start = int(node.get("start", 1)) if str(node.get("start", 1)).isdigit() else 1
            number_id = list_id(node.name, start)
            for item in node.find_all("li", recursive=False):
                paragraph = container.add_paragraph(style="List Number" if node.name == "ol" else "List Bullet")
                properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
                properties.get_or_add_ilvl().val = 0
                properties.get_or_add_numId().val = number_id
                from docx.shared import Inches

                paragraph.paragraph_format.left_indent = Inches(0.25 * (depth + 1))
                for child in item.children:
                    if getattr(child, "name", None) not in {"ul", "ol", "table"}:
                        inline(paragraph, child)
                for child in item.children:
                    if getattr(child, "name", None) in {"ul", "ol", "table"}:
                        blocks(child, container, depth + 1)
            return
        if node.name == "table":
            rows = [row for row in node.find_all("tr") if row.find_parent("table") is node]
            width = max((len(r.find_all(["td", "th"], recursive=False)) for r in rows), default=0)
            if width:
                table = container.add_table(rows=len(rows), cols=width)
                for ri, row in enumerate(rows):
                    for ci, cell in enumerate(row.find_all(["td", "th"], recursive=False)):
                        target = table.cell(ri, ci)
                        initial = target.paragraphs[0]._p
                        paragraph = None
                        for child in cell.children:
                            if getattr(child, "name", None) in _BLOCKS:
                                blocks(child, target, depth)
                                paragraph = None
                            elif paragraph is not None or not isinstance(child, NavigableString) or str(child).strip():
                                if paragraph is None:
                                    paragraph = target.add_paragraph()
                                inline(paragraph, child)
                        if len(target._tc.inner_content_elements) > 1:
                            target._tc.remove(initial)
            return
        if node.name in {"p", "pre"} or re.fullmatch(r"h[1-6]", node.name or ""):
            style = (
                "Heading " + node.name[1]
                if re.fullmatch(r"h[1-6]", node.name)
                else "Prose Code"
                if node.name == "pre"
                else None
            )
            inline(container.add_paragraph(style=style), node)
            return
        for child in node.children:
            blocks(child, container, depth)

    soup = BeautifulSoup(markup, "html.parser")
    for node in soup.children:
        blocks(node, document)
    data = io.BytesIO()
    document.save(data)
    return data.getvalue()
