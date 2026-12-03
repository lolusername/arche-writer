"""Narrow lexical repairs for two observable changes of claim scope."""

from __future__ import annotations

import re

SENTENCE = re.compile(r"[^\r\n.!?]+(?:[.!?]+(?=\s|$)|(?=\r?\n|$))")
REFERENCE = re.compile(
    r"^(.{1,90}?)\s+(?:(?:generally|typically|usually|often|commonly)\s+)?(?:refers? to|means?|denotes?)\s+(.+)", re.I
)
COMPONENT = re.compile(
    r"""^(?:the\s+)?["“‘']([^"”’']+)["”’']\s+part of\s+(.{2,80}?)\s+(?:(?:generally|usually|typically)\s+)?means?\s+["“‘']([^"”’']+)["”’']""",
    re.I,
)
CONTRAST = re.compile(r",\s+whereas\s+(?:most|(?:nearly\s+)?all) other\s+([A-Za-z-]+)\s+(.+)", re.I)
VARIATION = re.compile(r"\b(?:vary|varies|variation|tendencies|case by case|on a case-by-case basis)\b", re.I)
QUANTITY = re.compile(
    r"\b(?:most(?!\s+to\b)|majority|almost all|nearly all|all other|every other|all but|out of|half|percent)\b|\d\s*%",
    re.I,
)
STOP = frozenset(
    "the and that their have with also from this which those other ability more some generally usually commonly typically".split()
)


def tokens(value):
    # Compare ordinary singular/plural variants without treating abbreviations as stems.
    return [
        w.removesuffix("s") if len(w) >= 4 and not w.endswith(("ss", "us")) else w
        for w in re.findall(r"[^\W_]+", value.casefold())
    ]


def meaningful(value):
    return {w[:6] for w in tokens(value) if len(w) >= 4 and w not in STOP}


def restore_claims(source: str, draft: str) -> tuple[str, list[dict[str, str]]]:
    originals = [m.group().strip() for m in SENTENCE.finditer(source)]
    definitions = []
    for sentence in originals:
        match = REFERENCE.match(sentence.replace("**", "").replace("`", ""))
        if match:
            definitions.append((tokens(match[1]), tokens(match[2]), sentence))

    edits = []

    def repair(match):
        exact = match.group()
        before = exact.strip()
        after = before
        if before in originals or "://" in before or "`" in before or "[" in before:
            return exact
        component = COMPONENT.match(before)
        if component:
            part, compound, target = (tokens(group) for group in component.groups())
            matches = [s for subj, obj, s in definitions if subj == compound and obj[: len(target)] == target]
            defined = any(subj == part and obj[: len(target)] == target for subj, obj, _ in definitions)
            tail = meaningful(before[component.end() :]) - {"like", "such", "exampl"}
            if (
                len(matches) == 1
                and part != compound
                and compound[: len(part)] == part
                and not defined
                and tail <= meaningful(matches[0])
            ):
                after = matches[0]
        contrast = CONTRAST.search(before)
        if contrast and VARIATION.search(source) and not QUANTITY.search(source):
            left = before[: contrast.start()]
            group = tokens(contrast[1])[0]
            predicate = meaningful(contrast[2])
            anchors = meaningful(left)
            supported_left = any(len(anchors & meaningful(s)) >= max(3, len(anchors) / 2) for s in originals)
            # An explicit group/property assertion may itself license a quantified paraphrase.
            possible_support = any(
                (group in tokens(s) and predicate & meaningful(s))
                or (
                    re.search(r"\b(?:others?|remaining|rest)\b", s, re.I)
                    and re.search(r"\b(?:usually|normally|typically|generally|tend to|as a rule)\b", s, re.I)
                )
                for s in originals
            )
            if supported_left and predicate and not possible_support:
                after = left + "."
        if before == after:
            return exact
        edits.append({"before": before, "after": after})
        return exact.replace(before, after, 1)

    # Preserve fenced examples verbatim.
    sections = re.split(r"(?ms)(^```[^\n]*\n.*?^```[^\n]*(?:\n|$))", draft)
    result = "".join(section if i % 2 else SENTENCE.sub(repair, section) for i, section in enumerate(sections))
    return result, edits
