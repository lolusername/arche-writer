"""Review changed paragraphs against their authored sources; verify unchanged material exactly."""

from .compact_prose import _blocks, _source_evidence, _target_indices, editorial_scope_preserved
from .core import citation_targets, digest
from .fidelity import FidelityReviewError, MeaningDifference, review_candidate


def review_editorial_candidate(
    writer, source, candidate, settings, event, progress, writer_key, *, parent, approved_spans, details
):
    order = details.get("paragraph_order")
    if not editorial_scope_preserved(parent, candidate, approved_spans, order):
        raise FidelityReviewError("The editorial revision changed text outside the selected paragraphs.")
    if citation_targets(source) != citation_targets(candidate):
        raise FidelityReviewError("The editorial revision changed the source citations or their counts.")

    before, after = _blocks(parent), _blocks(candidate)
    originals = before if source == parent else _blocks(source)
    targets = _target_indices(parent, before, approved_spans)
    alignment = []
    for pos, i in enumerate(order):
        if before[i]["text"] == after[pos]["text"]:
            continue
        reference = i if originals is before else _source_evidence(before[i], originals)
        if i not in targets or reference is None:
            raise FidelityReviewError("A changed paragraph could not be matched to its source.")
        alignment.append({"index": i, "source_span": targets[i], "reference_paragraph": reference})
    if len({row["reference_paragraph"] for row in alignment}) != len(alignment):
        raise FidelityReviewError("The changed paragraphs do not have distinct original source matches.")
    spans = [row["source_span"] for row in alignment]
    if not alignment or alignment != details.get("edited_paragraphs") or spans != details.get("edited_spans"):
        raise FidelityReviewError("The saved editorial alignment does not match the changed paragraphs.")
    if order[0] != 0 and targets[order[0]] not in spans:
        raise FidelityReviewError("The moved opening was not among the edited paragraphs.")

    receipts, warnings, blockers = [], [], []
    for row in alignment:
        pos = order.index(row["index"])
        original = originals[row["reference_paragraph"]]["text"]
        draft = after[pos]["text"]
        receipt = {**row, "position": pos, "source_sha256": digest(original), "raw_draft_sha256": digest(draft)}
        receipts.append(receipt)
        progress({"message": f"Checking the changes in paragraph {pos + 1} against its original source paragraph."})
        try:
            result = review_candidate(writer, original, draft, settings, event, progress, writer_key, best_effort=True)
            after[pos]["text"] = result["text"]
            receipt["review"] = result["provenance"]
            warnings.extend(f"Paragraph {pos + 1}: {warning}" for warning in result["provenance"].get("warnings", []))
        except FidelityReviewError as exc:
            blockers.append(str(exc))
            receipt["review"] = {"decision": "reject", "reason": str(exc)}
            if isinstance(exc, MeaningDifference):
                receipt["review"]["findings"] = exc.findings
                after[pos]["text"] = exc.checked_text or draft
        receipt["draft_sha256"] = digest(after[pos]["text"])
        if blockers:
            break

    reviewed = "".join(b["text"] + b["suffix"] + b["gap"] for b in after)
    if not editorial_scope_preserved(parent, reviewed, spans, order):
        blockers.append("The source review changed the editorial layout, protected literals, or citations.")
        reviewed = candidate
    decision = "reject" if blockers else "inconclusive" if warnings else "repair" if reviewed != candidate else "keep"
    return {
        "text": reviewed,
        "finish_reason": "stop",
        "blockers": blockers,
        "provenance": {
            "decision": decision,
            "scope": "Changed paragraphs reviewed against their matched authored paragraphs; all other paragraphs, citation suffixes and separators checked against the exact saved parent.",
            "source_sha256": digest(source),
            "parent_sha256": digest(parent),
            "raw_draft_sha256": digest(candidate),
            "paragraph_reviews": receipts,
            "warnings": warnings,
            "verification": {"method": "changed_paragraphs_and_exact_parent_scope", "draft_sha256": digest(reviewed)},
        },
    }
