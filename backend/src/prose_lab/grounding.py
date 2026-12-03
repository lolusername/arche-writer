"""Select changed passages for source attribution without relying on topic vocabulary."""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from math import ceil

from .text_sections import prose_edit_spans


def max_grounding_calls(candidate_words: int) -> int:
    """Enforced per-attempt allowance, also used in the hosted writing cost preview."""
    return 0 if candidate_words <= 85 else min(12, ceil(candidate_words / 255))


def _passages(text: str) -> list[str]:
    # Do not discard headings, list items, fenced text or citations outside ordinary prose.
    spans = []
    previous = 0
    for start, end in [*prose_edit_spans(text), (len(text), len(text))]:
        spans.extend(
            (previous + m.start(), previous + m.end()) for m in re.finditer(r"\S[^\r\n]*", text[previous:start])
        )
        if end > start:
            spans.append((start, end))
        previous = end
    units = []
    for start, end in spans:
        if units and re.search(r"\b(?:[A-Za-z]\.){2,}$", text[slice(*units[-1])].rstrip()):
            # Sentence splitting at the last period in an abbreviation can detach its object.
            units[-1] = (units[-1][0], end)
        else:
            units.append((start, end))
    return [text[a:b].strip() for a, b in units]


@dataclass
class GroundingBatch:
    source: list[str]
    assertions: list[str]
    scope: str


def grounding_batches(source: str, final: str, call_limit: int) -> list[GroundingBatch]:
    if not call_limit:
        return []
    originals, revised = _passages(source), _passages(final)
    differences = [op for op in SequenceMatcher(None, originals, revised).get_opcodes() if op[0] != "equal"]
    if len(differences) == 1:
        _, a, b, c, d = differences[0]
        if b - a == d - c == 1:
            # Unchanged context locates this edit. Compare aligned clauses in small
            # pairs so the agreement of the surrounding prose does not mask a shift.
            old = re.split(r"(?<=[,;:])\s+", originals[a])
            new = re.split(r"(?<=[,;:])\s+", revised[c])
            if len(old) == len(new):
                changed = [(before, after) for before, after in zip(old, new, strict=True) if before != after]
                size = max(1, ceil(len(changed) / call_limit))
                batches = []
                for i in range(0, len(changed), size):
                    group = changed[i : i + size]
                    before = [original for original, _ in group]
                    after = [draft for _, draft in group]
                    batches.append(GroundingBatch(before, after, "local"))
                return batches
    changes = [passage for _, _, _, start, end in differences for passage in revised[start:end]]
    if not changes:
        return []
    # Keep every changed passage. Large documents receive fewer, larger batches to stay
    # inside the previewed call cap. Bound the number of decisions requested per reply.
    group_size = max(1, ceil(len(changes) / (call_limit * 10)))
    items = ["\n".join(changes[i : i + group_size]) for i in range(0, len(changes), group_size)]
    batch_size = max(3, ceil(len(items) / call_limit))
    return [GroundingBatch(originals, items[i : i + batch_size], "document") for i in range(0, len(items), batch_size)]


def numbered(passages: list[str]) -> str:
    return "\n".join(f"[{i}] {text}" for i, text in enumerate(passages, 1))
