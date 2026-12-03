"""Rewrite a complete document within the approved scan's word allowance."""

import json
import re
from difflib import SequenceMatcher

from markdown_it import MarkdownIt

from .cited_prose import writing_sections
from .core import MAX_INPUT_WORDS, citation_targets, protected_literals, quality_check, words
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
    return value if isinstance(value, dict) else {}, metadata


def _paragraph_order(blocks, call, eligible=None):
    order = list(range(len(blocks)))
    movable = all(not b["protected"] for b in blocks) and all(_GAP.fullmatch(b["gap"]) for b in blocks[:-1])
    if len(order) < 3 or not movable or eligible == {0}:
        return order, False
    question = (
        "Read the numbered passages. Which one begins with a self-contained, concrete example a reader could imagine? "
        "Choose the best example that could move to the very beginning without earlier context or breaking references "
        "in the remaining paragraphs. If none qualifies, use 1. Return JSON with the paragraph number and a boolean "
        "hypothetical indicating whether the example is imaginary or proposed.\n\n"
    )
    if eligible is not None:
        question += (
            "Choose only from these paragraph numbers: " + ", ".join(str(i + 1) for i in sorted(eligible | {0})) + ".\n"
        )
    choice, metadata = _answer(
        call, question + "\n".join(f"[{i}] {b['text']}" for i, b in enumerate(blocks, 1)), '{"paragraph":', 0, 32
    )
    position = choice.get("paragraph")
    if type(position) is int and 1 < position <= len(blocks):
        lead = position - 1
        if eligible is None or (
            lead in eligible and metadata.get("finish_reason") == "stop" and type(choice.get("hypothetical")) is bool
        ):
            order.remove(lead)
            order.insert(0, lead)
            return order, choice.get("hypothetical") is True
    return order, False


def compact_document(source, maximum, seed, call, progress, *, shorten=True):
    blocks = _blocks(source)
    order, hypothetical_lead = _paragraph_order(blocks, call)

    target_ratio = maximum / max(1, words(source)) * 0.8 if shorten else 1.0
    drafts = [b["text"] for b in blocks]
    records = []
    for pos, i in enumerate(order):
        section = blocks[i]
        original = section["text"]
        if section["protected"]:
            continue
        progress({"message": f"Writing paragraph {pos + 1} of {len(order)} within the scan allowance."})
        target = max(6, int(words(original) * target_ratio))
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
    if shorten and words(assemble()) > maximum:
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
    if shorten and words(assemble()) > target_with_review_room:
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


def _paragraph_shape(text):
    tokens = MarkdownIt("commonmark").parse(text)
    if [token.type for token in tokens] != ["paragraph_open", "inline", "paragraph_close"]:
        return None
    return [
        (
            token.type,
            token.markup,
            token.attrs,
            token.content if token.type in {"code_inline", "html_inline", "image"} else "",
        )
        for token in tokens[1].children
        if token.type not in {"text", "softbreak"}
    ]


def _target_indices(text, blocks, spans):
    """Match complete paragraph offsets, including their source notes, to the exact saved text."""
    if not isinstance(spans, (tuple, list)) or not 1 <= len(spans) <= 2:
        return {}
    offsets = {}
    cursor = 0
    for i, block in enumerate(blocks):
        body = block["text"] + block["suffix"]
        full = body + block["gap"]
        if not text.startswith(full, cursor):
            return {}
        if not block["protected"]:
            offsets[cursor + len(body) - len(body.lstrip(" \t")), cursor + len(body.rstrip(" \t"))] = i
        cursor += len(full)
    if cursor != len(text):
        return {}
    targets = {}
    for pair in spans:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2 or any(type(n) is not int for n in pair):
            return {}
        a, b = pair
        if not 0 <= a < b <= len(text):
            return {}
        span = text[a:b]
        index = offsets.get((a + len(span) - len(span.lstrip(" \t")), a + len(span.rstrip(" \t"))))
        if index is None or index in targets or _paragraph_shape(blocks[index]["text"]) is None:
            return {}
        targets[index] = [a, b]
    return targets


def _source_evidence(block, references):
    """Prefer the original paragraph bearing the same citation, then an unambiguous wording match."""
    links = citation_targets(block["suffix"])
    matches = [
        i
        for i, ref in enumerate(references)
        if not ref["protected"] and links and citation_targets(ref["suffix"]) == links
    ]
    if len(matches) == 1:
        return matches[0]
    vocabulary = _content_words(block["text"])
    candidates = matches or [i for i, ref in enumerate(references) if not ref["protected"]]
    scores = []
    for i in candidates:
        other = _content_words(references[i]["text"])
        overlap = len(vocabulary & other) / max(1, len(vocabulary | other))
        scores.append((overlap, i))
    scores.sort(reverse=True)
    if scores and scores[0][0] >= 0.15 and (len(scores) == 1 or scores[0][0] - scores[1][0] >= 0.06):
        return scores[0][1]
    return None


def editorial_scope_preserved(parent, reviewed, spans, paragraph_order):
    """Recheck the final document after factual review, independently of the writer's saved edits."""
    if words(reviewed) > MAX_INPUT_WORDS:
        return False
    before, after = _blocks(parent), _blocks(reviewed)
    targets = _target_indices(parent, before, spans)
    if not targets or len(before) != len(after) or not isinstance(paragraph_order, (list, tuple)):
        return False
    if any(type(i) is not int for i in paragraph_order):
        return False
    order = list(paragraph_order)
    unchanged_order = list(range(len(before)))
    if order != unchanged_order:
        if not order or order[0] not in targets or order != [order[0], *(i for i in unchanged_order if i != order[0])]:
            return False
        if any(b["protected"] for b in before) or not all(_GAP.fullmatch(b["gap"]) for b in before[:-1]):
            return False
    for pos, i in enumerate(order):
        old, new = before[i], after[pos]
        if old["suffix"] != new["suffix"] or before[pos]["gap"] != new["gap"] or old["protected"] != new["protected"]:
            return False
        if i not in targets:
            if old["text"] != new["text"]:
                return False
        elif _paragraph_shape(old["text"]) != _paragraph_shape(new["text"]) or protected_literals(
            old["text"]
        ) != protected_literals(new["text"]):
            return False
    return (
        "".join(b["text"] + b["suffix"] + b["gap"] for b in after) == reviewed
        and citation_targets(parent) == citation_targets(reviewed)
        and protected_literals(parent) == protected_literals(reviewed)
    )


def edit_flagged_document(text, spans, seed, call, progress, *, reference_text=None):
    """Edit at most two receipt-matched paragraphs. Return None when no edit can be applied safely."""
    blocks = _blocks(text)
    targets = _target_indices(text, blocks, spans)
    if not targets:
        return None
    references = _blocks(reference_text) if reference_text is not None and reference_text != text else blocks
    evidence = {i: i if references is blocks else _source_evidence(blocks[i], references) for i in targets}
    eligible = {i for i in targets if evidence[i] is not None}
    if not eligible:
        return None
    order, hypothetical = _paragraph_order(blocks, call, eligible)
    edits = {}
    for i in (index for index in order if index in eligible):
        current = blocks[i]["text"]
        source = references[evidence[i]]["text"]
        progress({"message": f"Editing flagged paragraph {i + 1} against its source."})
        # Draft from the model's account of the argument, so the previous wording
        # does not dictate the new sentences. The source is checked again after generation.
        notes, note_meta = _answer(
            call,
            "Make brief notes for an editor about this source paragraph. What question does it answer? "
            "What must the reader observe or reason through? Preserve each named position, qualification "
            "and attribution. If it gives a hypothetical example, keep it hypothetical. Use only this "
            "source. Return a JSON object with a notes array of short strings.\n\n" + source,
            '{"notes":[',
            seed + i,
            min(550, max(170, 3 * words(source))),
        )
        points = notes.get("notes")
        if note_meta.get("finish_reason") != "stop" or not isinstance(points, list) or not points:
            continue
        if not all(isinstance(point, str) and point.strip() for point in points):
            continue
        lead = i != 0 and i == order[0]
        prompt = (
            "Write one paragraph for a curious reader using these notes. Give the distinct claims in your own words. "
            "Keep names, uncertainty, and who believes what. Explain a step of reasoning through something a reader "
            "could actually observe or ask. An illustration must stay hypothetical. Do not invent a study result, "
            "speaker, quotation or experience. Aim for about "
            + str(words(current))
            + " words. Preserve any required literals or inline formatting. Return JSON with the field paragraph."
        )
        if lead:
            prompt += " This example opens the essay. Put the reader in the situation and ask the questions it raises."
        prefix = '{"paragraph":"Suppose ' if lead and hypothetical else '{"paragraph":"'
        value, meta = _answer(
            call,
            prompt + "\n\nSource notes:\n" + "\n".join(points)
            + "\n\nRequired literals: " + json.dumps(sorted(protected_literals(current)), ensure_ascii=False),
            prefix, seed + i, min(650, max(140, 4 * words(current))),
        )
        proposed = value.get("paragraph")
        if not isinstance(proposed, str):
            continue
        draft = proposed.strip()
        if draft == current.strip() or _paragraph_shape(current) != _paragraph_shape(draft):
            continue
        check = quality_check(
            current, draft, meta.get("finish_reason"), max(words(current) + 10, int(words(current) * 1.4))
        )
        if not check["blockers"] and protected_literals(current) == protected_literals(draft):
            edits[i] = draft
    if not edits:
        return None
    if order[0] != 0 and order[0] not in edits:
        order = list(range(len(blocks)))
    result = "".join(
        edits.get(i, blocks[i]["text"]) + blocks[i]["suffix"] + blocks[pos]["gap"] for pos, i in enumerate(order)
    )
    accepted = [targets[i] for i in edits]
    if not editorial_scope_preserved(text, result, accepted, order):
        return None
    return result, {
        "paragraph_order": order,
        "moved_paragraph": order[0] if order[0] else None,
        "edited_spans": accepted,
        "edited_paragraphs": [
            {"index": i, "source_span": targets[i], "reference_paragraph": evidence[i]} for i in edits
        ],
        "retained_paragraphs": [i for i in range(len(blocks)) if i not in edits],
    }
