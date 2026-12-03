"""Compare a rewrite with its saved source and apply only unambiguous, localized corrections."""

from __future__ import annotations

import json
import re

from .core import citation_targets, digest, words
from .documents import plain_generated_text
from .grounding import grounding_batches, max_grounding_calls, numbered, passages


class FidelityReviewError(ValueError):
    """A completed review could not establish that this draft preserves the source."""


class MeaningDifference(FidelityReviewError):
    """The verifier reported a difference supported by quotations from both documents."""

    def __init__(self, message, findings):
        super().__init__(message)
        self.findings = findings
        self.checked_text = None


def _whole_passage(text, units, quote):
    start = text.find(quote)
    if not quote or start < 0 or text.find(quote, start + 1) >= 0:
        return None
    end = start + len(quote)
    first = next((a for a, b in units if a <= start < b), None)
    last = next((b for a, b in units if a < end <= b), None)
    return (first, last) if first is not None and last is not None else None


def _passage_positions(text):
    positions = []
    offset = 0
    for passage in passages(text):
        start = text.index(passage, offset)
        offset = start + len(passage)
        positions.append((start, offset))
    return positions


def restore_cited_passages(source, draft, findings):
    """Build a limited repair for the next attempt from exact, uniquely located source passages."""
    source_units, draft_units = _passage_positions(source), _passage_positions(draft)
    changes = {}
    for finding in findings:
        original = _whole_passage(source, source_units, finding["source"])
        changed = _whole_passage(draft, draft_units, finding["draft"])
        if not original or not changed:
            return None
        before, after = draft[slice(*changed)], source[slice(*original)]
        if before == after or (after in draft and after not in before):
            return None
        if changed in changes and changes[changed]["after"] != after:
            return None
        changes[changed] = {"before": before, "after": after, "reason": finding["reason"]}
    spans = sorted(changes)
    if not spans or len(spans) > 3 or any(left[1] > right[0] for left, right in zip(spans, spans[1:], strict=False)):
        return None
    if sum(max(len(edit["before"]), len(edit["after"])) for edit in changes.values()) > len(draft) / 4:
        return None
    repaired = draft
    for start, end in reversed(spans):
        repaired = repaired[:start] + changes[(start, end)]["after"] + repaired[end:]
    return {
        "text": repaired,
        "finish_reason": "stop",
        "provenance": {"restorations": [changes[span] for span in spans]},
    }


def review_prompt(source: str, draft: str, *, verify: bool = False, grounding: str = "") -> str:
    if grounding == "local":
        return (
            "You are testing whether two passages express the same claims. Short excerpts can be phrases from a "
            "sentence. Read each draft phrase in the same context as the original. Synonyms, word order and changes "
            "of grammatical form are all fine when they describe the same thing with the same factual status. "
            "Look for a concrete difference that would matter to a reader. Ask whether a phrase introduces a detail "
            "or changes a claim about what happened into a claim about what could happen. Being consistent with "
            "the original is not enough to express the same claim.\n\nSource phrases:\n"
            + source
            + "\n\nDraft phrases:\n"
            + draft
            + "\n\nBriefly describe any real change in meaning. Then return one check for each draft phrase, in "
            'order. Each check has numeric "id", numeric "source_id", a short "reason", and boolean '
            '"supported". Mark a faithful rephrasing true. Mark false only if you can identify a concrete difference '
            'in what the passage asserts. Output JSON with "comparison" followed by "checks".'
        )
    if grounding:
        return (
            "Read each numbered assertion below. Does the source document give evidence for its entire meaning? "
            "Check specifics, quantities and examples. Distinguish what happened from what could happen. A faithful "
            "rephrasing can change many words.\n\nDraft assertions:\n"
            + draft
            + "\n\nSource document (numbered passages):\n"
            + source
            + "\n\nEvaluate each assertion separately, using the source as your only evidence. If a detail is "
            "unsupported, identify it even if most of the sentence is accurate. Return JSON starting with a brief "
            '"comparison", then a "checks" list, one object per assertion in order. Include its numeric "id", '
            'the closest original "source_id", a short "reason", and a boolean "supported". Use true only if the '
            "source justifies the entire assertion. Account for pronouns, scope, and qualifications. A change "
            "between possibility and actual practice can change the meaning.\n"
        )
    if verify:
        instructions = (
            "Compare these passages carefully for equivalence. Focus on what each says about whom or what, "
            "not on how it is phrased. Is an assignment of a definition, a fact, a qualification or a reason "
            "materially different in the second version? Equivalent statements can use different words and "
            "appear in a different order.\n"
            'Return JSON with a short "comparison" followed by an "issues" list. Report only actual differences '
            'in meaning, with exact short quotations under "source_quote" and "draft_quote" and a "reason". '
            "If nothing has changed in meaning, return an empty issues list."
        )
    else:
        instructions = (
            "As a careful editor, decide whether the rewrite says the same thing as the original. First briefly "
            "compare both passages as written, then decide. Differences in wording, sentence order, or supported "
            "restatements are fine. Consider whether facts, scope, or the reasoning changed. If the comparison "
            "finds a real difference in meaning, make the smallest correction.\n"
            'Output JSON with "comparison" (your short comparison) and "edits" (an array). Each edit has "before" '
            '(an exact quote from the draft), "after" (its replacement), and "evidence" (an exact quote from the '
            "original supporting the correction). For material differences too large to repair, use an empty array "
            'and include "reject_reason", an exact "source_quote" and an exact "draft_quote". For equivalent '
            "passages use an empty array."
        )
    return f"{instructions}\n\nOriginal passage:\n{source}\n\nRewritten passage:\n{draft}\n\nCopy editor’s JSON:\n"


def _read_report(answer: str) -> dict:
    # Compatible writing endpoints can wrap their structured answer in a Markdown fence.
    fenced = re.fullmatch(r"\s*```(?:json)?\s*\n(.*?)\n```\s*", answer, re.DOTALL | re.IGNORECASE)
    try:
        record = json.loads(fenced[1] if fenced else answer)
    except (ValueError, TypeError) as exc:
        raise FidelityReviewError("The factual review returned an unreadable decision.") from exc
    if not isinstance(record, dict):
        raise FidelityReviewError("The factual review returned an incomplete report.")
    return record


def _comparison(record: dict) -> str:
    comparison = record.get("comparison")
    if not isinstance(comparison, str) or not comparison.strip():
        raise FidelityReviewError("The factual review omitted its comparison of the passages.")
    return comparison


def apply_review(draft: str, answer: str, *, source: str | None = None) -> dict:
    record = _read_report(answer)
    if record.get("reject_reason") or record.get("decision") == "reject":
        reason = record.get("reject_reason") or record.get("reason")
        source_quote, draft_quote = (record.get(name) for name in ("source_quote", "draft_quote"))
        if (
            source is not None
            and all(isinstance(value, str) and value.strip() for value in (reason, source_quote, draft_quote))
            and source_quote in source
            and draft_quote in draft
        ):
            raise MeaningDifference(
                f"The factual review found a material issue: {reason[:350]} "
                f"Original: “{source_quote[:240]}” Draft: “{draft_quote[:240]}”",
                [{"source": source_quote, "draft": draft_quote, "reason": reason}],
            )
        detail = " " + reason[:350] if isinstance(reason, str) else ""
        raise FidelityReviewError("The factual review reported a material issue without matching quotations." + detail)
    if record.keys() - {"comparison", "decision", "edits", "reject_reason", "reason", "source_quote", "draft_quote"}:
        raise FidelityReviewError("The factual review returned unrecognized findings.")
    if "decision" not in record and isinstance(record.get("edits"), list):
        record["decision"] = "repair" if record["edits"] else "keep"
    if record.get("decision") not in ("keep", "repair", "reject"):
        raise FidelityReviewError("The factual review did not return a usable decision.")
    decision = record["decision"]
    comparison = _comparison(record) if source is not None else None
    edits = record.get("edits")
    if not isinstance(edits, list) or (decision == "repair") != bool(edits):
        raise FidelityReviewError("The factual review did not supply a consistent set of corrections.")

    spans = []
    applied_edits = []
    for edit in edits:
        if not isinstance(edit, dict):
            raise FidelityReviewError("The factual review returned a malformed correction.")
        before, after = edit.get("before"), edit.get("after")
        if not isinstance(before, str) or not before.strip() or not isinstance(after, str):
            raise FidelityReviewError("The factual review returned a malformed correction.")
        if source is not None:
            after = plain_generated_text(after, source)
        if before == after:
            continue
        start = draft.find(before)
        if start < 0 or draft.find(before, start + 1) != -1:
            raise FidelityReviewError("A correction could not be matched uniquely to the draft.")
        applied = {"before": before, "after": after}
        if source is not None:
            evidence = edit.get("evidence")
            if not isinstance(evidence, str) or not evidence.strip() or evidence not in source:
                raise FidelityReviewError("A correction lacked an exact supporting quotation from the original.")
            applied["evidence"] = evidence
        applied_edits.append(applied)
        spans.append((start, start + len(before), after))
    if len(applied_edits) > 12:
        raise FidelityReviewError("The factual review requested too many changes for a localized correction.")
    spans.sort()
    if any(right[0] < left[1] for left, right in zip(spans, spans[1:], strict=False)):
        raise FidelityReviewError("The factual review supplied overlapping corrections.")
    changed = sum(max(end - start, len(after)) for start, end, after in spans)
    if changed > max(160, len(draft) * 0.55):
        raise FidelityReviewError("The factual review requested a substantial rewrite.")
    result = draft
    for start, end, after in reversed(spans):
        result = result[:start] + after + result[end:]
    if not result.strip():
        raise FidelityReviewError("The factual review removed the entire draft.")
    return {
        "text": result,
        "finish_reason": "stop",
        "provenance": {
            "decision": "repair" if applied_edits else "keep",
            "edits": applied_edits,
            **({"comparison": comparison} if comparison else {}),
            "raw_draft_sha256": digest(draft),
        },
    }


def verify_meaning(source: str, draft: str, answer: str) -> str:
    record = _read_report(answer)
    comparison = _comparison(record)
    issues = record.get("issues")
    if record.keys() != {"comparison", "issues"} or not isinstance(issues, list):
        raise FidelityReviewError("The final verification returned an incomplete assessment.")
    differences = []
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        original_quote, draft_quote, reason = (issue.get(key) for key in ("source_quote", "draft_quote", "reason"))
        if (
            all(isinstance(value, str) and value.strip() for value in (original_quote, draft_quote, reason))
            and original_quote in source
            and draft_quote in draft
        ):
            differences.append({"source": original_quote, "draft": draft_quote, "reason": reason})
    if differences:
        first = differences[0]
        raise MeaningDifference(
            f"The final verification found a difference: {first['reason'][:350]} Original: “{first['source'][:240]}” "
            f"Draft: “{first['draft'][:240]}”",
            differences,
        )
    if issues:
        raise FidelityReviewError("A finding in the final verification could not be matched to both passages.")
    return comparison


def _reference_id(value) -> int | None:
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    number = str(value).removeprefix("[").removesuffix("]").removeprefix("(").removesuffix(")")
    return int(number) if number.isascii() and number.isdigit() and len(number) <= 6 else None


def verify_grounding(originals: list[str], assertions: list[str], answer: str) -> dict:
    record = _read_report(answer)
    comparison = _comparison(record)
    checks = record.get("checks")
    if record.keys() != {"comparison", "checks"} or not isinstance(checks, list) or len(checks) != len(assertions):
        raise FidelityReviewError("The source check did not cover each changed passage.")
    findings = []
    ids = [_reference_id(check.get("id")) for check in checks if isinstance(check, dict)]
    # Some compatible models count from zero. Only an exhaustive ordered list is unambiguous.
    if ids not in (list(range(len(assertions))), list(range(1, len(assertions) + 1))):
        raise FidelityReviewError("A source check could not be matched to the changed passage.")
    differences = []
    invalid_reference = False
    for check, assertion in zip(checks, assertions, strict=True):
        source_id, reason, supported = (
            _reference_id(check.get("source_id")),
            check.get("reason"),
            check.get("supported"),
        )
        if (
            source_id is None
            or not (1 <= source_id <= len(originals))
            or not isinstance(reason, str)
            or not reason.strip()
            or not isinstance(supported, bool)
        ):
            invalid_reference = True
            continue
        evidence = originals[source_id - 1]
        finding = {"draft": assertion, "source": evidence, "reason": reason}
        if not supported:
            differences.append(finding)
        else:
            findings.append(finding)
    if differences:
        first = differences[0]
        raise MeaningDifference(
            f"The source check found an unsupported claim: {first['reason'][:350]} "
            f"Draft: “{first['draft'][:240]}” Nearest original passage: “{first['source'][:240]}”",
            differences,
        )
    if invalid_reference:
        raise FidelityReviewError("A changed passage lacked a usable source reference or judgment.")
    return {"comparison": comparison, "checks": findings}


def review_candidate(
    writer, original_text, candidate_text, settings, event, progress_callback, writer_key, *, best_effort=False
):
    warnings = []
    differences = []
    final_text = candidate_text

    def read(reply, name, parse):
        try:
            if reply.get("finish_reason") != "stop" or not isinstance(reply.get("text"), str):
                raise FidelityReviewError(f"The {name} did not finish.")
            return parse(reply["text"])
        except MeaningDifference as exc:
            exc.checked_text = final_text
            if best_effort and name == "check for unsupported claims":
                differences.append(exc)
                return None
            raise
        except FidelityReviewError as exc:
            if not best_effort:
                raise
            warning = f"Source review inconclusive. {exc} Compare this draft with your original."
            if warning not in warnings:
                warnings.append(warning)
            return None

    reply = writer.review(original_text, candidate_text, settings, event, progress_callback, writer_key)
    result = read(
        reply,
        "factual review",
        lambda answer: apply_review(candidate_text, answer, source=original_text),
    )
    if result is None:
        # A correction lacking a usable quotation never changes the draft.
        result = {
            "text": candidate_text,
            "finish_reason": "stop",
            "provenance": {"decision": "inconclusive", "edits": [], "raw_draft_sha256": digest(candidate_text)},
        }
    final_text = result["text"]
    if citation_targets(final_text) != citation_targets(original_text):
        # The remaining checks only issue verdicts. They cannot restore a missing link.
        raise FidelityReviewError("The checked draft still changes citation destinations or their counts.")
    if final_text == original_text:
        verification_receipt = {"method": "identical_to_source"}
    else:
        verification = writer.review(
            original_text, final_text, settings, event, progress_callback, writer_key, verify=True
        )
        comparison = read(
            verification,
            "verification of the final draft",
            lambda answer: verify_meaning(original_text, final_text, answer),
        )
        verification_receipt = {
            "method": "writer",
            "model": verification.get("model"),
            "usage": verification.get("usage"),
            "comparison": comparison,
        }
        batches = grounding_batches(original_text, final_text, max_grounding_calls(words(candidate_text)))
        if batches:
            evidence = []
            for batch in batches:
                reply_batch = writer.review(
                    numbered(batch.source),
                    numbered(batch.assertions),
                    settings,
                    event,
                    progress_callback,
                    writer_key,
                    grounding=batch.scope,
                )
                findings = read(
                    reply_batch,
                    "check for unsupported claims",
                    lambda answer, batch=batch: verify_grounding(batch.source, batch.assertions, answer),
                )
                evidence.append(
                    {
                        **(findings or {"status": "inconclusive"}),
                        "usage": reply_batch.get("usage"),
                        "model": reply_batch.get("model"),
                    }
                )
            if differences:
                problem = MeaningDifference(str(differences[0]), [f for error in differences for f in error.findings])
                problem.checked_text = final_text
                raise problem
            verification_receipt["source_checks"] = evidence
            verification_receipt["source_check_scope"] = batches[0].scope
    result["provenance"]["verification"] = {**verification_receipt, "draft_sha256": digest(final_text)}
    result["provenance"].update(model=reply.get("model"), usage=reply.get("usage"), source_sha256=digest(original_text))
    if warnings:
        result["provenance"]["warnings"] = warnings
    return result


def mlx_review(payload):
    import mlx.core as mx
    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = load(payload["model_path"])
    mx.random.seed(0)
    formatted = tokenizer.apply_chat_template(
        [{"role": "user", "content": payload["prompt"]}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    prefix = '{"comparison":"'
    formatted += prefix
    parts = [prefix]
    last = None
    for last in stream_generate(model, tokenizer, prompt=formatted, max_tokens=2048, sampler=make_sampler(temp=0)):
        parts.append(last.text)
    return {
        "text": "".join(parts),
        "finish_reason": getattr(last, "finish_reason", None),
        "model": "local MLX",
        "usage": {"output_tokens": getattr(last, "generation_tokens", None)},
    }
