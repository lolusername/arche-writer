"""Rewrite a complete document within the approved scan's word allowance."""

import json
import re
from difflib import SequenceMatcher

from markdown_it import MarkdownIt

from .cited_prose import writing_sections
from .core import quality_check, words
from .text_sections import prose_edit_spans

# Preserve the original separators even when a paragraph and its citation move.
_GAP = re.compile(r"(?:\\?[ \t]*(?:\r\n|\r(?!\n)|\n)){2,}")
_END = re.compile(r"(?:[ \t]|\\?(?:\r\n|\r|\n))+\Z")


def _blocks(text):
    blocks = []
    for section in writing_sections(text, "concise"):
        body, suffix = section["text"], section.get("suffix", "")
        if section["protected"]:
            blocks.append({"text": body, "suffix": suffix, "gap": "", "protected": True})
            continue
        start = 0
        for gap in _GAP.finditer(body):
            blocks.append({"text": body[start : gap.start()], "suffix": "", "gap": gap.group()})
            start = gap.end()
        end = _END.search(suffix or body[start:])
        trailing = end.group() if end else ""
        core = body[start:] if suffix or not trailing else body[start : len(body) - len(trailing)]
        citation = suffix[: -len(trailing)] if suffix and trailing else suffix
        blocks.append({"text": core, "suffix": citation, "gap": trailing})
    merged = []
    for block in blocks:
        start = re.match(r"(?:[ \t]*\r?\n|[ \t]*\r)+", block["text"])
        if merged and start:
            merged[-1]["gap"] += start.group()
            block["text"] = block["text"][start.end() :]
        if merged and not block["text"].strip() and not block["suffix"]:
            merged[-1]["gap"] += block["text"] + block["gap"]
        else:
            merged.append(block)
    blocks = merged
    parser = MarkdownIt("commonmark")
    for block in blocks:
        if "protected" not in block:
            tokens = parser.parse(block["text"])
            block["protected"] = not tokens or any(
                t.nesting == 1 and t.level == 0 and t.type != "paragraph_open" for t in tokens
            )
    return blocks


def _answer(call, prompt, prefix, seed, cap):
    answer, metadata = call(prompt, prefix, seed, cap)
    try:
        value = json.loads(prefix + answer)
    except (ValueError, TypeError):
        value = {}
    return value, metadata


def compact_document(source, maximum, seed, call, progress):
    blocks = _blocks(source)
    order = list(range(len(blocks)))
    hypothetical_lead = False
    movable = all(not b["protected"] for b in blocks) and all(_GAP.fullmatch(b["gap"]) for b in blocks[:-1])
    if len(blocks) >= 3 and movable:
        question = (
            "Read the numbered passages. Which one begins with a self-contained, concrete example a reader could imagine? "
            "Choose the best example that could move to the very beginning as a hook without losing its meaning. "
            "If the current opening is best or no passage meets these conditions, use 1. Return JSON with the paragraph number and a boolean hypothetical indicating whether the selected example is imaginary or proposed.\n\n"
            + "\n".join(f"[{i}] {b['text']}" for i, b in enumerate(blocks, 1))
        )
        choice, _ = _answer(call, question, '{"paragraph":', 0, 32)
        position = choice.get("paragraph")
        if type(position) is int and 1 < position <= len(blocks):
            order.remove(position - 1)
            order.insert(0, position - 1)
            hypothetical_lead = choice.get("hypothetical") is True

    drafts = [b["text"] for b in blocks]
    records = []
    for pos, i in enumerate(order):
        section = blocks[i]
        original = section["text"]
        if section["protected"]:
            continue
        progress({"message": f"Writing paragraph {pos + 1} of {len(order)} within the scan allowance."})
        target = max(6, int(words(original) * maximum / max(1, words(source)) * 0.8))
        opening = (
            "Put the reader directly into the source's example. Ask the reader the questions the example actually raises. "
            "Keep a hypothetical situation hypothetical. "
            if pos == 0 and i != 0
            else "Start with the point or a direct question the reader might reasonably ask. "
        )
        prompt = (
            "Write a magazine paragraph for an interested reader outside the field. "
            + opening
            + f"Write conversationally, using about {target} words. Preserve the argument, its qualifications, "
            "names and examples. Use only details from this passage. Return JSON with one string field, paragraph.\n\n"
            + original
        )
        prefix = '{"paragraph":"Suppose ' if pos == 0 and hypothetical_lead else '{"paragraph":"'
        value, meta = _answer(call, prompt, prefix, seed + i, max(160, 3 * words(original)))
        draft = value.get("paragraph")
        draft = draft.strip() if isinstance(draft, str) else ""
        quality = quality_check(
            original, draft, meta["finish_reason"], max(words(original) + 12, int(words(original) * 1.35))
        )
        if not quality["blockers"]:
            drafts[i] = draft
        records.append(
            {"index": i, "draft": draft, "kept_source": bool(quality["blockers"]), "blockers": quality["blockers"]}
        )

    def assemble():
        return "".join(drafts[i] + blocks[i]["suffix"] + blocks[pos]["gap"] for pos, i in enumerate(order))

    # Ask which complete statements repeat an idea expressed elsewhere. A proposed
    # cut must identify the passage that retains the idea and keep the other claims.
    cuts = []
    if words(assemble()) > maximum:
        positions = []
        numbered = []
        for i in order:
            if blocks[i]["protected"]:
                continue
            for a, b in prose_edit_spans(drafts[i]):
                positions.append((i, a, b))
                numbered.append(f"[{len(positions)}] {drafts[i][a:b]}")
        prompt = (
            "You are editing the following numbered sentences for space. Which sentences repeat an idea conveyed elsewhere "
            "or provide only an introductory transition? Select the safest cuts FIRST. Keep every distinct main claim, "
            "question, historical attribution, example and qualification. For each proposed cut give its sentence number, "
            "then the number of another sentence that keeps its point. Return JSON with a cuts array of [cut, retained] pairs.\n\n"
            + "\n".join(numbered)
        )
        value, _ = _answer(call, prompt, '{"cuts":[', 0, 450)
        dropped, retained = set(), set()
        paragraphs = drafts.copy()
        proposals = value.get("cuts")
        for pair in proposals if isinstance(proposals, list) else []:
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or any(type(n) is not int or not 1 <= n <= len(positions) for n in pair)
            ):
                continue
            cut, support = pair
            if cut == support or cut in retained | dropped or support in dropped:
                continue
            i, a, b = positions[cut - 1]
            if i != positions[support - 1][0] or (i == order[0] and a == 0):
                continue
            proposed = [positions[n - 1][1:] for n in dropped | {cut} if positions[n - 1][0] == i]
            draft = paragraphs[i]
            for start, end in sorted(proposed, reverse=True):
                draft = (draft[:start].rstrip() + " " + draft[end:].lstrip()).strip()
            if quality_check(blocks[i]["text"], draft, "stop", max(words(paragraphs[i]), words(blocks[i]["text"])))[
                "blockers"
            ]:
                continue
            # Removing a sentence must leave its distinctive source vocabulary
            # in this paragraph, even if the model called it redundant.
            if (
                len((_content_words(paragraphs[i][a:b]) & _content_words(blocks[i]["text"])) - _content_words(draft))
                > 1
            ):
                continue
            drafts[i] = draft
            dropped.add(cut)
            retained.add(support)
            cuts.append({"paragraph": i, "removed": paragraphs[i][a:b], "covered_by": numbered[support - 1]})
            if words(assemble()) <= maximum:
                break

    shorter = []
    target_with_review_room = max(1, round(maximum * 0.97))
    if words(assemble()) > target_with_review_room:
        # Keep the conversational lead when another paragraph can supply the
        # needed space. Every source sentence receives a replacement or survives.
        priority = sorted(order, key=lambda i: (i == order[0], words(blocks[i]["text"]) - words(drafts[i])))
        for i in priority:
            if blocks[i]["protected"]:
                continue
            original = blocks[i]["text"]
            progress({"message": f"Shortening paragraph {order.index(i) + 1} while keeping its source claims."})
            revision, alternatives = _shorter_sentences(original, drafts[i], seed + 100 * i, call)
            if words(revision) < words(drafts[i]):
                drafts[i] = revision
                shorter.append({"index": i, "sentences": alternatives})
            if words(assemble()) <= target_with_review_room:
                break

    return assemble(), {
        "paragraph_order": order,
        "paragraphs": records,
        "cuts": cuts,
        "maximum_words": maximum,
        "shortened_paragraphs": shorter,
    }


def _content_words(text):
    return {word.casefold() for word in re.findall(r"\b[^\W\d_]{4,}\b", text)}


def _shorter_sentences(original, paragraph, seed, call):
    spans = prose_edit_spans(original)
    revised = [paragraph[a:b] for a, b in prose_edit_spans(paragraph)]
    selected, details, end, used = [], [], 0, set()
    for j, (a, b) in enumerate(spans):
        source = original[a:b]
        selected.append(original[end:a])
        limit = words(source)
        prompt = (
            f"How could the author say this in one short sentence? Keep the meaning, names and qualifications, "
            f"using no more than {max(4, round(limit * 0.65))} words. Return JSON with just the sentence.\n\nOriginal:\n{source}"
        )
        value, meta = _answer(call, prompt, '{"sentence":"', seed + j, max(110, limit * 3))
        candidate = value.get("sentence")
        options = [source]
        if (
            isinstance(candidate, str)
            and not quality_check(source, candidate, meta["finish_reason"], limit)["blockers"]
        ):
            options.append(candidate.strip())
        # A whole-paragraph rewrite may already express this sentence more economically.
        # Consider only its closest unassigned sentence, in the same part of the paragraph.
        nearby = [k for k in range(len(revised)) if k not in used and abs(k - j * len(revised) / len(spans)) <= 1.5]
        if nearby:
            source_words = set(re.findall(r"\w+", source.casefold()))
            k = max(nearby, key=lambda k: SequenceMatcher(None, source.casefold(), revised[k].casefold()).ratio())
            proposed = set(re.findall(r"\w+", revised[k].casefold()))
            overlap = len(source_words & proposed) / max(1, len(source_words | proposed))
            if overlap >= 0.24 and not quality_check(source, revised[k], "stop", limit)["blockers"]:
                options.append(revised[k])
                used.add(k)
        choice = min(options, key=words)
        selected.append(choice)
        details.append({"source": source, "selected": choice})
        end = b
    selected.append(original[end:])
    return "".join(selected), details
