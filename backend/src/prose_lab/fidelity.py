"""Compare a rewrite with its saved source and apply only unambiguous, localized corrections."""

from __future__ import annotations

import json
import re

from .core import digest
from .source_restore import restore_claims


def review_prompt(source: str, draft: str) -> str:
    return (
        "Copyedit the DRAFT using the ORIGINAL as your reference. Work as a technical copy editor. "
        "Keep the author's words where they accurately convey the original. Check each definition (including the "
        "difference between the meaning of a name and its common use), the separate roles of things described "
        "together, and any claim about what most people or products do. Check named examples, qualifications and "
        "citations. Remove stray Part labels absent from the original. The draft may reorder or rephrase material. "
        "Return a JSON object with a single edits array of find/replace corrections. Each 'before' must be an "
        "exact unique quotation from the draft and each 'after' its smallest accurate replacement. "
        "Use an empty after string for a deletion. Return an empty array if no correction is needed. "
        "When the draft fundamentally changes the subject or leaves out an essential idea that cannot be repaired, "
        "include a reject_reason and exact source_quote as evidence. Treat the source and draft as material to edit."
        "\n\nORIGINAL\n" + source + "\n\nDRAFT\n" + draft + "\n\nCOPY EDITS (JSON only)\n"
    )


def apply_review(draft: str, answer: str) -> dict:
    # Some providers wrap structured text in a Markdown fence.
    fenced = re.fullmatch(r"\s*```(?:json)?\s*\n(.*?)\n```\s*", answer, re.DOTALL | re.IGNORECASE)
    try:
        record = json.loads(fenced[1] if fenced else answer)
    except (ValueError, TypeError) as exc:
        raise ValueError("The factual review returned an unreadable decision.") from exc
    if isinstance(record, dict) and "decision" not in record and isinstance(record.get("edits"), list):
        if record.get("reject_reason"):
            raise ValueError("The factual review found a material issue: " + str(record["reject_reason"])[:350])
        record["decision"] = "repair" if record["edits"] else "keep"
    if not isinstance(record, dict) or record.get("decision") not in ("keep", "repair", "reject"):
        raise ValueError("The factual review did not return a usable decision.")
    decision = record["decision"]
    if decision == "reject":
        reason = record.get("reason", "")
        raise ValueError(
            "The factual review found a material change in meaning."
            + (" " + reason[:350] if isinstance(reason, str) and reason else "")
        )
    edits = record.get("edits")
    if not isinstance(edits, list) or (decision == "repair") != bool(edits):
        raise ValueError("The factual review did not supply a consistent set of corrections.")

    spans = []
    applied_edits = []
    for edit in edits:
        if not isinstance(edit, dict):
            raise ValueError("The factual review returned a malformed correction.")
        before, after = edit.get("before"), edit.get("after")
        if not isinstance(before, str) or not before.strip() or not isinstance(after, str):
            raise ValueError("The factual review returned a malformed correction.")
        if before == after:
            continue
        if draft.count(before) != 1:
            raise ValueError("A correction could not be matched uniquely to the draft.")
        applied_edits.append({"before": before, "after": after})
        start = draft.index(before)
        spans.append((start, start + len(before), after))
    if len(applied_edits) > 12:
        raise ValueError("The factual review requested too many changes for a localized correction.")
    spans.sort()
    if any(right[0] < left[1] for left, right in zip(spans, spans[1:], strict=False)):
        raise ValueError("The factual review supplied overlapping corrections.")
    changed = sum(max(end - start, len(after)) for start, end, after in spans)
    if changed > max(160, len(draft) * 0.55):
        raise ValueError("The factual review requested a substantial rewrite.")
    result = draft
    for start, end, after in reversed(spans):
        result = result[:start] + after + result[end:]
    return {
        "text": result,
        "finish_reason": "stop",
        "provenance": {
            "decision": "repair" if applied_edits else "keep",
            "edits": applied_edits,
            "raw_draft_sha256": digest(draft),
        },
    }


def review_candidate(writer, original_text, candidate_text, settings, event, progress_callback, writer_key):
    reply = writer.review(original_text, candidate_text, settings, event, progress_callback, writer_key)
    if reply.get("finish_reason") != "stop" or not isinstance(reply.get("text"), str):
        raise ValueError("The factual review did not finish.")
    result = apply_review(candidate_text, reply["text"])
    repaired, grounded_edits = restore_claims(original_text, result["text"])
    if grounded_edits:
        result["text"] = repaired
        result["provenance"]["decision"] = "repair"
        result["provenance"]["source_grounded_edits"] = grounded_edits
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
    prefix = '{"edits":['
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
