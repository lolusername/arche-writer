"""Keep standalone source references attached to the prose they document."""

import re

from markdown_it import MarkdownIt
from markdown_it.helpers import parseLinkDestination

from .core import MAX_INPUT_WORDS, quality_check, words
from .text_sections import chunks, prose_edit_spans

# Pasted Markdown can encode an empty line as consecutive hard breaks.
_BLANK = re.compile(r"(?:\\?[ \t]*(?:\r\n|\r|\n)){2,}")
_REFERENCE = re.compile(r"[ \t]+\[[^\[\]\r\n]+\]\\?\(")


def _citation_start(paragraph: str) -> int | None:
    # A link embedded in a sentence is prose. Only a separate source reference
    # after a sentence can be removed from the writing request unambiguously.
    for match in _REFERENCE.finditer(paragraph):
        if not paragraph[: match.start()].rstrip("\"”’')]").endswith((".", "?", "!", "。", "？", "！")):
            continue
        start = match.start()
        while match:
            link = parseLinkDestination(paragraph, match.end(), len(paragraph))
            if not link.ok or not link.str.lower().startswith(("http://", "https://")):
                break
            if paragraph[link.pos : link.pos + 1] != ")":
                break
            end = link.pos + 1
            if not paragraph[end:].strip():
                return start
            match = _REFERENCE.match(paragraph, end)
    return None


def _cited_spans(text: str):
    line_starts = [0, *(m.end() for m in re.finditer(r"\r\n|\r|\n", text)), len(text)]
    for token in MarkdownIt("commonmark").parse(text):
        if token.type != "paragraph_open" or token.level:
            continue
        first, last = token.map
        start = line_starts[first]
        block_end = line_starts[last]
        for gap in _BLANK.finditer(text, start, block_end):
            offset = _citation_start(text[start : gap.start()])
            if offset is not None:
                yield start, start + offset, gap.end()
            start = gap.end()
        offset = _citation_start(text[start:block_end])
        if offset is not None:
            yield start, start + offset, block_end


def writing_sections(text: str, style: str) -> list[dict]:
    if style == "copyedit" or not _REFERENCE.search(text):
        return chunks(text)
    spans = list(_cited_spans(text))
    if not spans:
        return chunks(text)
    if words(text) > MAX_INPUT_WORDS:
        raise ValueError(f"Rewrite at most {MAX_INPUT_WORDS:,} words per job. Split a longer document into sections.")

    sections = []

    def add_uncited(fragment):
        if not fragment:
            return
        if sections and not fragment.strip():
            sections[-1]["suffix"] = sections[-1].get("suffix", "") + fragment
            return
        # The writer must not interpret pasted blank-line delimiters as prose.
        ending = re.search(r"(?:\\?[ \t]*(?:\r\n|\r|\n)){2,}\Z", fragment)
        body = fragment[: ending.start()] if ending else fragment
        if body:
            sections.extend(chunks(body))
        if ending:
            if sections:
                sections[-1]["suffix"] = sections[-1].get("suffix", "") + ending.group()
            else:
                sections.append({"text": fragment, "protected": True, "reason": "paragraph separator"})

    previous = 0
    for start, citation, end in spans:
        add_uncited(text[previous:start])
        sections.extend(chunks(text[start:citation]))
        sections[-1]["suffix"] = text[citation:end]
        previous = end
    add_uncited(text[previous:])
    return sections


_CITED_EDITOR = (
    "You are editing an author's prose. State the same ideas in clear, everyday English. "
    "Keep every distinction, uncertainty, and example. Use only the facts in the passage, "
    "and use about the same number of words. Give only the rewritten passage."
)


def edit_cited_sections(sections, base_seed, generate, progress):
    """Edit neighboring claims together; retain the source where a local edit fails its checks."""
    output, records = [], []
    for paragraph_index, section in enumerate(sections):
        source = section["text"]
        suffix = section.get("suffix", "")
        spans = [] if section["protected"] else prose_edit_spans(source)
        cursor, edits, fragments = 0, [], []
        i = 0
        while i < len(spans):
            sentence_index = i
            start, end = spans[i]
            i += 1
            if i < len(spans):
                separator = source[end : spans[i][0]]
                if not separator.strip() and not _BLANK.search(separator):
                    end = spans[i][1]
                    i += 1
            original = source[start:end]
            progress({"phase": "generating", "message": f"Rewriting passage {paragraph_index + 1} of {len(sections)}."})
            seed = base_seed + 100 * paragraph_index + sentence_index
            token_cap = min(400, max(120, 3 * words(original)))
            result, metadata = generate(original, _CITED_EDITOR, token_cap, seed)
            proposed = result.strip()
            length = words(original)
            check = quality_check(original, proposed, metadata["finish_reason"], max(length + 9, int(1.4 * length)))
            keep_source = bool(check["blockers"])
            edits.extend((source[cursor:start], original if keep_source else proposed))
            cursor = end
            fragments.append(
                {
                    "source": original,
                    "candidate": proposed,
                    "seed": seed,
                    "max_tokens": token_cap,
                    **metadata,
                    "kept_source": keep_source,
                    "blockers": check["blockers"],
                }
            )
        edits.extend((source[cursor:], suffix))
        output.extend(edits)
        records.append({"source": source, "suffix": suffix, "protected": not spans, "fragments": fragments})
    return "".join(output), records
