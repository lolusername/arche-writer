"""Select rewrite targets from the detector's verified full-document response."""

import re

from .core import normalized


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
