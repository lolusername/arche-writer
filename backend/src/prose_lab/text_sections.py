"""Lossless source boundaries for whole-passage and focused rewrites."""

import re

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

from .core import CHUNK_WORDS, MAX_INPUT_WORDS, words

# Keep whitespace on its original side of the cut so drafts can be reassembled.
_PARAGRAPH_END = re.compile(r"(?:\r\n|\r(?!\n)|\n)(?:[ \t]*(?:\r\n|\r(?!\n)|\n))+")
_SENTENCE_END = re.compile(r"""[.!?…。！？]+["'’”»)}\]]*\s+""")
# A blank line written as two CommonMark hard breaks also separates visible paragraphs.
_EDIT_PARAGRAPH_END = re.compile(r"(?<!\\)\\(?:\r\n|\r|\n)(?:[ \t]*\\(?:\r\n|\r|\n))+|\Z")


def _boundary_mask(text, parser, env, limit):
    """Hide potential cuts inside inline Markdown using the parser's original character offsets."""
    if words(text) <= limit or not any(marker in text for marker in ("[", "`")):
        return text
    state = StateInline(text, parser, env, [])
    pieces = []
    while state.pos < len(text):
        start = state.pos
        parser.inline.skipToken(state)
        token = text[start : state.pos]
        if token[0] in "[!`" and len(token) > 1:
            token = "\0" * len(token)
        pieces.append(token)
    return "".join(pieces)


def _split_after(text, mask, separator):
    start = 0
    for match in separator.finditer(mask):
        if (
            separator is _SENTENCE_END
            and text[match.end() : match.end() + 1] == "["
            and mask[match.end() : match.end() + 1] == "\0"
        ):
            continue  # Keep a following citation with the sentence that introduces it.
        yield text[start : match.end()], mask[start : match.end()]
        start = match.end()
    if start < len(text):
        yield text[start:], mask[start:]


def _prose_chunks(text, mask, limit, boundaries=(_PARAGRAPH_END, _SENTENCE_END, re.compile(r"\s+"))):
    if not text:
        return
    if words(text) <= limit:
        yield {"text": text, "protected": not text.strip()}
        return
    if not boundaries:
        # An overlong URL, citation or inline code span has no safe cut.
        yield {"text": text, "protected": True, "reason": "indivisible text exceeds section limit"}
        return

    parts, size = [], 0
    for unit, unit_mask in _split_after(text, mask, boundaries[0]):
        count = words(unit)
        if parts and size + count > limit:
            joined = "".join(parts)
            yield {"text": joined, "protected": not joined.strip()}
            parts, size = [], 0
        if count > limit:
            yield from _prose_chunks(unit, unit_mask, limit, boundaries[1:])
        else:
            parts.append(unit)
            size += count
    if parts:
        joined = "".join(parts)
        yield {"text": joined, "protected": not joined.strip()}


def _line_offsets(text):
    return [0, *(match.end() for match in re.finditer(r"\r\n|\r|\n", text)), len(text)]


def chunks(text: str, limit: int = CHUNK_WORDS) -> list[dict]:
    """Prefer paragraphs, then sentence-ending punctuation, then spaces. Preserve every source character."""
    if limit < 1:
        raise ValueError("The section limit must be positive.")
    if words(text) > MAX_INPUT_WORDS:
        raise ValueError(f"Rewrite at most {MAX_INPUT_WORDS:,} words per job. Split a longer document into sections.")
    # CommonMark's source map counts CR, LF and CRLF as line endings. Slice the
    # original lines so the parser's newline normalization never changes a draft.
    line_starts = _line_offsets(text)
    output = []
    start = 0
    parser, env = MarkdownIt("commonmark"), {}

    def add_prose(source):
        output.extend(_prose_chunks(source, _boundary_mask(source, parser, env, limit), limit))

    for token in parser.parse(text, env):
        if token.type not in {"heading_open", "fence", "code_block"}:
            continue
        first, last = token.map
        add_prose(text[line_starts[start] : line_starts[first]])
        output.append(
            {"text": text[line_starts[first] : line_starts[last]], "protected": True, "reason": "heading or code block"}
        )
        start = last
    add_prose(text[line_starts[start] :])
    return output


def prose_edit_spans(text):
    """Exact sentence slices in ordinary paragraphs, excluding headings, code, and list syntax."""
    parser, env = MarkdownIt("commonmark"), {}
    line_starts = _line_offsets(text)
    spans = []
    for token in parser.parse(text, env):
        if token.type != "paragraph_open" or token.level != 0:
            continue
        first, last = token.map
        offset = line_starts[first]
        paragraph = text[offset : line_starts[last]]
        mask = _boundary_mask(paragraph, parser, env, 0)
        start = 0
        for gap in _EDIT_PARAGRAPH_END.finditer(mask):
            cursor = offset + start
            for unit, visible in _split_after(paragraph[start : gap.start()], mask[start : gap.start()], _SENTENCE_END):
                if any(c.isalpha() for c in visible):
                    spans.append((cursor + len(unit) - len(unit.lstrip()), cursor + len(unit.rstrip())))
                cursor += len(unit)
            start = gap.end()
    return spans
