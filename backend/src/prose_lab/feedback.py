"""Select rewrite targets from the detector's verified full-document response."""

import re
from bisect import bisect_right
from dataclasses import dataclass

from .compact_prose import _blocks
from .core import normalized


def rank(scan):
    result = scan["raw_response"]
    return (scan["label"] == "Human", scan["label"] == "Mixed", result["fraction_human"], -result["fraction_ai"])


def flagged_paragraphs(text, scan):
    """Return exact source slices ranked by flagged coverage; fall back to a full rewrite if uncertain."""
    if not isinstance(scan, dict) or scan.get("label") != "Mixed" or "```" in text:
        return []
    response = scan.get("raw_response")
    if not isinstance(response, dict):
        return []
    echo = response.get("text")
    windows = response.get("windows")
    if not isinstance(echo, str) or normalized(text) != normalized(echo) or not isinstance(windows, list):
        return []

    flagged = []
    cursor = 0
    for window in windows:
        if not isinstance(window, dict):
            return []
        start, end = window.get("start_index"), window.get("end_index")
        if type(start) is not int or type(end) is not int or not cursor == start < end <= len(echo):
            return []
        if window.get("text") != echo[start:end]:
            return []
        label = window.get("label")
        if not isinstance(label, str):
            return []
        if label in {"AI-Generated", "AI-Assisted", "AI-Assisted Written", "AI"}:
            flagged.append((start, end))
        elif label not in {"Human", "Human Written"}:
            return []
        cursor = end
    if cursor != len(echo) or not flagged:
        return []

    try:
        blocks = _blocks(text)
    except ValueError:
        return []
    if len(blocks) < 2:
        return []

    # Whitespace can change in the echo. The non-whitespace tokens are identical,
    # even when a trailing backslash and the preceding word form a single token.
    source_starts = [m.start() for m in re.finditer(r"\S+", text)]
    echo_starts = [m.start() for m in re.finditer(r"\S+", echo)]

    def echo_offset(character):
        token = bisect_right(source_starts, character) - 1
        return echo_starts[token] + character - source_starts[token]

    targets = []
    offset = 0
    for block in blocks:
        prose = block["text"]
        source_start = offset
        source_end = source_start + len(prose) + len(block["suffix"])
        offset = source_end + len(block["gap"])
        if block["protected"] or not prose.strip():
            continue
        start = echo_offset(source_start + len(prose) - len(prose.lstrip()))
        end = echo_offset(source_start + len(prose.rstrip()) - 1) + 1
        overlap = sum(max(0, min(end, b) - max(start, a)) for a, b in flagged)
        if overlap:
            targets.append((overlap / (end - start), overlap, (source_start, source_end)))
    targets.sort(key=lambda item: (-item[0], -item[1], item[2][0]))
    return [span for _, _, span in targets]


@dataclass(frozen=True)
class RewritePlan:
    strategy: str
    style: str
    start: int
    end: int
    editorial_spans: tuple[tuple[int, int], ...] = ()

    @property
    def focused(self) -> bool:
        return self.strategy == "flagged_paragraph"


def plan_rewrite(text, scan, attempt, trials_from_best, after_rejection, *, local_editorial=False):
    """Choose a source slice. Only scored versions can become the parent."""
    # Rebuild from the best scored text after a rejection. A one-sentence edit
    # cannot recover the rest of a discarded whole-document rewrite.
    targets = [] if after_rejection else flagged_paragraphs(text, scan)
    if local_editorial and trials_from_best == 0 and targets:
        return RewritePlan("flagged_editorial", "case_first", 0, len(text), tuple(targets[:2]))
    if attempt == 1:
        return RewritePlan("full", "simple", 0, len(text))
    paragraph_index = trials_from_best // 2
    if trials_from_best % 2 == 0 and paragraph_index < len(targets):
        return RewritePlan("flagged_paragraph", "simple", *targets[paragraph_index])
    if targets and trials_from_best == 1:
        return RewritePlan("case_first", "case_first", 0, len(text))
    style = ("case_first", "direct", "explanatory", "natural")[(attempt - 2) % 4]
    return RewritePlan("case_first" if style == "case_first" else "full", style, 0, len(text))
