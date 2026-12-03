"""Compare a rewrite with its saved source and apply only unambiguous, localized corrections."""

from __future__ import annotations

import json
import re

from .core import citation_targets, digest, words
from .grounding import grounding_batches, max_grounding_calls, numbered


class FidelityReviewError(ValueError):
    """A completed review could not establish that this draft preserves the source."""


class MeaningDifference(FidelityReviewError):
    """The verifier reported a difference supported by quotations from both documents."""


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
            'and add "reject_reason". For equivalent passages use an empty array.'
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
    if record.get("reject_reason"):
        raise FidelityReviewError("The factual review found a material issue: " + str(record["reject_reason"])[:350])
    if record.keys() - {"comparison", "decision", "edits", "reject_reason", "reason", "source_quote"}:
        raise FidelityReviewError("The factual review returned unrecognized findings.")
    if "decision" not in record and isinstance(record.get("edits"), list):
        record["decision"] = "repair" if record["edits"] else "keep"
    if record.get("decision") not in ("keep", "repair", "reject"):
        raise FidelityReviewError("The factual review did not return a usable decision.")
    decision = record["decision"]
    if decision == "reject":
        reason = record.get("reason", "")
        raise FidelityReviewError(
            "The factual review found a material change in meaning."
            + (" " + reason[:350] if isinstance(reason, str) and reason else "")
        )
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
    if issues:
        # Report the first unresolved difference. Any issue blocks this draft's paid scan.
        first = issues[0]
        if not isinstance(first, dict):
            raise FidelityReviewError("The final verification returned an unreadable finding.")
        original_quote, draft_quote, reason = (first.get(key) for key in ("source_quote", "draft_quote", "reason"))
        if (
            not all(isinstance(value, str) and value.strip() for value in (original_quote, draft_quote, reason))
            or original_quote not in source
            or draft_quote not in draft
        ):
            raise FidelityReviewError("A finding in the final verification could not be matched to both passages.")
        raise MeaningDifference(
            f"The final verification found a difference: {reason[:350]} Original: “{original_quote[:240]}” "
            f"Draft: “{draft_quote[:240]}”"
        )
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
            raise FidelityReviewError("A changed passage lacked a usable source reference or judgment.")
        evidence = originals[source_id - 1]
        if not supported:
            raise MeaningDifference(
                f"The source check found an unsupported claim: {reason[:350]} "
                f"Draft: “{assertion[:240]}” Nearest original passage: “{evidence[:240]}”"
            )
        findings.append({"draft": assertion, "source": evidence, "reason": reason})
    return {"comparison": comparison, "checks": findings}


def review_candidate(writer, original_text, candidate_text, settings, event, progress_callback, writer_key):
    reply = writer.review(original_text, candidate_text, settings, event, progress_callback, writer_key)
    if reply.get("finish_reason") != "stop" or not isinstance(reply.get("text"), str):
        raise FidelityReviewError("The factual review did not finish.")
    result = apply_review(candidate_text, reply["text"], source=original_text)
    final_text = result["text"]
    if citation_targets(final_text) != citation_targets(original_text):
        # The remaining checks only issue verdicts. They cannot restore a missing link.
        raise FidelityReviewError("The checked draft still changes citation destinations or their counts.")
    if final_text == original_text:
        # Equality establishes fidelity without another writing-provider call.
        verification_receipt = {"method": "identical_to_source"}
    else:
        verification = writer.review(
            original_text, final_text, settings, event, progress_callback, writer_key, verify=True
        )
        if verification.get("finish_reason") != "stop" or not isinstance(verification.get("text"), str):
            raise FidelityReviewError("The verification of the final draft did not finish.")
        comparison = verify_meaning(original_text, final_text, verification["text"])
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
                if reply_batch.get("finish_reason") != "stop" or not isinstance(reply_batch.get("text"), str):
                    raise FidelityReviewError("The check for unsupported claims did not finish.")
                findings = verify_grounding(batch.source, batch.assertions, reply_batch["text"])
                evidence.append({**findings, "usage": reply_batch.get("usage"), "model": reply_batch.get("model")})
            verification_receipt["source_checks"] = evidence
            verification_receipt["source_check_scope"] = batches[0].scope
    result["provenance"]["verification"] = {**verification_receipt, "draft_sha256": digest(final_text)}
    result["provenance"].update(model=reply.get("model"), usage=reply.get("usage"), source_sha256=digest(original_text))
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
