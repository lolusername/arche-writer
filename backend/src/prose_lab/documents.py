from __future__ import annotations

import html
import io
import re
import zipfile
from pathlib import Path

import bleach
from bs4 import BeautifulSoup
from docx import Document
from markdown_it import MarkdownIt
from pypdf import PdfReader

from .core import MAX_TEXT, MAX_UPLOAD

TAGS = {
    "p",
    "br",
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
    "th": ["scope"],
    "td": ["colspan", "rowspan"],
    "ol": ["start"],
    "code": lambda tag, name, value: name == "class" and bool(re.fullmatch(r"language-[\w+-]{1,32}", value)),
}


def sanitize(value: str) -> tuple[str, str]:
    if len(value) > MAX_TEXT * 6:
        raise ValueError("The document markup is too large. Choose a smaller excerpt.")
    soup = BeautifulSoup(value, "html.parser")
    for item in soup.find_all(["script", "style", "iframe", "object", "embed", "svg", "math"]):
        item.decompose()
    clean = bleach.clean(
        str(soup),
        tags=TAGS,
        attributes=ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
        strip_comments=True,
    )
    text = markdown_export(clean).strip()
    if not text:
        raise ValueError("The document contains no readable text.")
    if len(text) > MAX_TEXT:
        raise ValueError("The document exceeds the 300,000-character text limit. Choose a smaller excerpt.")
    return clean, text


def plain_html(text: str) -> str:
    return "".join(
        "<p>" + html.escape(p).replace("\n", "<br>") + "</p>" for p in re.split(r"\n\s*\n", text) if p.strip()
    )


def extract(filename: str, data: bytes) -> tuple[str, str, list[str]]:
    if len(data) > MAX_UPLOAD:
        raise ValueError("Files must be no larger than 20 MB.")
    suffix = Path(filename.replace("\\", "/")).suffix.lower()
    warnings = []
    if suffix in {".txt", ".md"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save the text file as UTF-8, then upload it again.") from exc
        markup = (
            plain_html(text)
            if suffix == ".txt"
            else MarkdownIt("commonmark", {"html": False}).enable("table").render(text)
        )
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
                if hasattr(item, "rows"):
                    finish_list()
                    pieces.append(
                        "<table><tbody>"
                        + "".join(
                            "<tr>"
                            + "".join(
                                "<td>" + "".join("<p>" + paragraph_html(p) + "</p>" for p in c.paragraphs) + "</td>"
                                for c in r.cells
                            )
                            + "</tr>"
                            for r in item.rows
                        )
                        + "</tbody></table>"
                    )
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
                "DOCX extraction includes body paragraphs and tables. Headers, footers, notes, images, tracked-change detail, and exact layout are not preserved. The original file is retained."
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
    clean, text = sanitize(markup)
    return clean, text, warnings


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
            value = node.get_text()
            ticks = "`" * (1 + max((len(run) for run in re.findall(r"`+", value)), default=0))
            pad = (
                " "
                if value.startswith("`")
                or value.endswith("`")
                or (value.startswith(" ") and value.endswith(" ") and value.strip())
                else ""
            )
            return ticks + pad + value + pad + ticks
        content = "".join(render(c, in_cell) for c in node.children)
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
            rows = node.find_all("tr")
            width = max((len(r.find_all(["td", "th"], recursive=False)) for r in rows), default=0)
            if width:
                table = container.add_table(rows=len(rows), cols=width)
                for ri, row in enumerate(rows):
                    for ci, cell in enumerate(row.find_all(["td", "th"], recursive=False)):
                        target = table.cell(ri, ci)
                        inline(target.paragraphs[0], cell)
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
