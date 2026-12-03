"""Select rewrite targets from the detector's verified full-document response."""

import re
from dataclasses import dataclass

from .core import normalized
from .text_sections import prose_edit_spans


def rank(scan):
    result = scan["raw_response"]
    return (scan["label"] == "Human", scan["label"] == "Mixed", result["fraction_human"], -result["fraction_ai"])


def flagged_paragraphs(text, scan):
    """Return exact source slices ranked by flagged coverage; fall back to a full rewrite if uncertain."""
    if not scan or scan["label"] != "Mixed" or "```" in text:
        return []
    response = scan["raw_response"]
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
        if label in {"AI-Generated", "AI-Assisted", "AI-Assisted Written", "AI"}:
            flagged.append((start, end))
        elif label not in {"Human", "Human Written"}:
            return []
        cursor = end
    if cursor != len(echo) or not flagged:
        return []

    # Pangram can collapse paragraph breaks. The provider echo must have the same
    # words in the same order; use their offsets there to locate each original paragraph.
    tokens = list(re.finditer(r"\S+", echo))
    paragraphs = list(re.finditer(r"\S[^\r\n]*(?:\r?\n[ \t]*\S[^\r\n]*)*", text))
    if len(paragraphs) < 2:
        return []
    targets = []
    token_index = 0
    for paragraph in paragraphs:
        count = len(paragraph.group().split())
        start = tokens[token_index].start()
        token_index += count
        end = tokens[token_index - 1].end()
        overlap = sum(max(0, min(end, b) - max(start, a)) for a, b in flagged)
        if overlap:
            targets.append((overlap / (end - start), overlap, paragraph.span()))
    targets.sort(key=lambda item: (-item[0], -item[1], item[2][0]))
    return [span for _, _, span in targets]


@dataclass(frozen=True)
class RewritePlan:
    strategy: str
    style: str
    start: int
    end: int

    @property
    def focused(self) -> bool:
        return self.strategy in {"flagged_paragraph", "source_sentence"}


def plan_rewrite(text, scan, attempt, trials_from_best, recovery_index):
    """Choose a source slice. Only scored versions can become the parent."""
    if attempt == 1:
        return RewritePlan("full", "simple", 0, len(text))
    if recovery_index is not None:
        spans = prose_edit_spans(text)
        if spans:
            return RewritePlan("source_sentence", "copyedit", *spans[recovery_index % len(spans)])
        return RewritePlan("full", "explanatory", 0, len(text))

    targets = flagged_paragraphs(text, scan)
    paragraph_index = trials_from_best // 2
    if trials_from_best % 2 == 0 and paragraph_index < len(targets):
        return RewritePlan("flagged_paragraph", "simple", *targets[paragraph_index])
    if targets and trials_from_best == 1:
        return RewritePlan("case_first", "case_first", 0, len(text))
    style = ("case_first", "direct", "explanatory", "natural")[(attempt - 2) % 4]
    return RewritePlan("case_first" if style == "case_first" else "full", style, 0, len(text))
