import json
import threading

import pytest

from prose_lab.core import digest
from prose_lab.fidelity import apply_review, review_candidate


def test_factual_edits_match_the_raw_draft_and_preserve_the_rest():
    draft = "Part 1\nA primary key identifies a table. The schema specifies the columns."
    result = apply_review(
        draft,
        json.dumps(
            {
                "decision": "repair",
                "edits": [
                    {"before": "Part 1\n", "after": ""},
                    {"before": "identifies a table", "after": "identifies a row"},
                ],
            }
        ),
    )
    assert result["text"] == "A primary key identifies a row. The schema specifies the columns."
    assert result["provenance"]["edits"][0]["after"] == ""


@pytest.mark.parametrize(
    "edits",
    [
        [{"before": "missing", "after": "elsewhere"}],
        [{"before": "both", "after": "one"}],
        [{"before": "both ways", "after": "up"}, {"before": "ways once", "after": "down"}],
    ],
)
def test_ambiguous_factual_corrections_are_rejected_before_scoring(edits):
    with pytest.raises(ValueError):
        apply_review("both ways once, both times", json.dumps({"decision": "repair", "edits": edits}))


def test_reviewer_noop_pairs_do_not_count_as_corrections():
    draft = "Topic (Part 1)\nA note about ownership."
    edits = [{"before": "ownership", "after": "ownership"}] * 13
    edits.append({"before": " (Part 1)", "after": ""})
    result = apply_review(draft, json.dumps({"edits": edits}))
    assert result["text"] == "Topic\nA note about ownership."
    assert result["provenance"]["edits"] == edits[-1:]


class RecordedReviewer:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []

    def review(self, source, draft, settings, cancel, progress, writer_key, *, verify=False):
        self.calls.append((draft, verify))
        record = {"comparison": "Recorded comparison of the supplied passages.", **next(self.replies)}
        return {"text": json.dumps(record), "finish_reason": "stop", "model": "test"}

    def run(self, source, draft):
        return review_candidate(self, source, draft, {}, threading.Event(), lambda _: None, "")


@pytest.mark.parametrize("extra", ["", " Half the lights are on."])
def test_accepted_paraphrase_is_saved_verbatim(extra):
    source = (
        "Regional libraries preserve local newspapers. Opening hours vary by district. "
        "Eight of the nine other branches lock their doors on Saturdays and Sundays." + extra
    )
    draft = "Regional libraries preserve local newspapers, whereas most other branches close on weekends." + extra
    writer = RecordedReviewer({"edits": []}, {"issues": []})
    assert writer.run(source, draft)["text"] == draft
    assert writer.calls == [(draft, False), (draft, True)]


@pytest.mark.parametrize(
    ("source", "draft", "before", "after", "evidence"),
    [
        (
            "Reserve prices generally refer to minimum acceptable bids. The seller chooses the figure.",
            "The “Reserve” part of reserve price means “minimum acceptable bid”. The seller chooses the figure.",
            "The “Reserve” part of reserve price means “minimum acceptable bid”",
            "A reserve price generally means the lowest acceptable bid",
            "Reserve prices generally refer to minimum acceptable bids.",
        ),
        (
            "Regional museums record artifact ownership. Collection rules vary by institution.",
            "Regional museums record artifact ownership, whereas most other museums discard provenance notes.",
            ", whereas most other museums discard provenance notes",
            ". Collection rules differ by institution",
            "Collection rules vary by institution.",
        ),
        (
            "Competition being common does not justify maximizing it. That requires an argument about what is valuable.",
            "Competition is common. Encouraging more of it depends on whether the benefits outweigh the costs.",
            "Encouraging more of it depends on whether the benefits outweigh the costs",
            "Making as much competition as possible a goal needs a further argument about what is valuable",
            "Competition being common does not justify maximizing it. That requires an argument about what is valuable.",
        ),
    ],
)
def test_only_evidenced_and_verified_edits_are_applied(source, draft, before, after, evidence):
    edit = {"before": before, "after": after, "evidence": evidence}
    writer = RecordedReviewer({"edits": [edit]}, {"issues": []})
    result = writer.run(source, draft)
    corrected = draft.replace(before, after)
    assert result["text"] == corrected
    assert result["provenance"]["edits"] == [edit]
    assert result["provenance"]["verification"]["draft_sha256"] == digest(corrected)
    assert writer.calls == [(draft, False), (corrected, True)]


@pytest.mark.parametrize("evidence", [None, "  ", "invented quotation"])
def test_ungrounded_edit_aborts_before_verification(evidence):
    edit = {"before": "approved", "after": "rejected", "evidence": evidence}
    writer = RecordedReviewer({"edits": [edit]})
    with pytest.raises(ValueError, match="supporting quotation"):
        writer.run("The vote failed.", "The motion was approved.")
    assert len(writer.calls) == 1


@pytest.mark.parametrize(
    "verification",
    [
        {"issues": [{"source_quote": "vote failed", "draft_quote": "rejected", "reason": "Unresolved concern."}]},
        {"issues": [{"source_quote": "invented", "draft_quote": "rejected", "reason": "Unsupported finding."}]},
        {"edits": []},
    ],
)
def test_unresolved_correction_is_blocked(verification):
    edit = {"before": "approved", "after": "rejected", "evidence": "vote failed"}
    writer = RecordedReviewer({"edits": [edit]}, verification)
    with pytest.raises(ValueError, match="difference|could not be matched|incomplete assessment"):
        writer.run("The vote failed.", "The motion was approved.")


def test_contradictory_rejection_and_overlapping_duplicate_spans_are_blocked():
    with pytest.raises(ValueError, match="material issue"):
        apply_review("text", json.dumps({"decision": "keep", "edits": [], "reject_reason": "Dropped a negation."}))
    with pytest.raises(ValueError, match="uniquely"):
        apply_review("banana", json.dumps({"edits": [{"before": "ana", "after": "a"}]}))


def test_repair_that_restores_exact_source_needs_no_second_model_call():
    source, draft = "The merger was rejected.", "The merger was approved."
    writer = RecordedReviewer({"edits": [{"before": "approved", "after": "rejected", "evidence": source}]})
    result = writer.run(source, draft)
    assert result["text"] == source
    assert result["provenance"]["verification"]["method"] == "identical_to_source"
    assert len(writer.calls) == 1


def test_empty_edit_list_without_a_comparison_is_incomplete():
    with pytest.raises(ValueError, match="omitted its comparison"):
        apply_review("A draft.", '{"edits":[]}', source="An original.")


def test_source_check_handles_changed_passages_and_skips_unchanged_text():
    from prose_lab.grounding import grounding_batches, max_grounding_calls

    context = "The venue director kept the original record in the archive. " * 12
    source = "The vote took place. " + context
    draft = "The vote might take place. " + context
    batches = grounding_batches(source, draft, max_grounding_calls(130))
    assert batches[0].scope == "local"
    assert batches[0].source == ["The vote took place."]
    assert [b.assertions for b in batches] == [["The vote might take place."]]
    assert grounding_batches(source, source, 1) == []


@pytest.mark.parametrize("size", [84, 85, 86, 256, 6000])
def test_source_check_batch_count_is_bounded_by_the_preview(size):
    from prose_lab.grounding import grounding_batches, max_grounding_calls

    draft = "\n".join(f"Item {i}." for i in range(1200))
    limit = max_grounding_calls(size)
    batches = grounding_batches("The agenda was unavailable.", draft, limit)
    assert len(batches) <= limit <= 12
    if size <= 85:
        assert not batches
    else:
        assert "Item 1199." in batches[-1].assertions[-1]
        assert max(len(batch.assertions) for batch in batches) <= 10


@pytest.mark.parametrize(
    "checks",
    [
        [],
        [{"id": 1, "source_id": 99, "supported": True, "reason": "A quote."}],
        [{"id": 1, "source_id": 1, "reason": "Maybe."}],
    ],
)
def test_grounding_rejects_incomplete_or_unattributed_verdicts(checks):
    from prose_lab.fidelity import verify_grounding

    with pytest.raises(ValueError):
        verify_grounding(
            ["The application was denied."],
            ["The application was granted."],
            json.dumps({"comparison": "Consider the decision.", "checks": checks}),
        )


def test_long_review_withholds_unsupported_claim_after_two_favorable_whole_document_reads():
    from prose_lab.fidelity import MeaningDifference

    context = "The archivist prepared the record for the committee to read. " * 10
    source = "The director described what the gallery exhibited, and how the museum operated. " + context
    draft = "The director described what the gallery could exhibit, and how the museum could operate. " + context

    class Writer(RecordedReviewer):
        def review(self, source, text, *args, grounding="", **kwargs):
            if not grounding:
                return super().review(source, text, *args, **kwargs)
            assert grounding == "local"
            assert "[1] The director described what the gallery exhibited," in source
            assert "[2] and how the museum could operate." in text
            return {
                "finish_reason": "stop",
                "text": json.dumps(
                    {
                        "comparison": "Practice became possibility.",
                        "checks": [
                            {"id": 1, "source_id": 1, "reason": "Practice became possibility.", "supported": False},
                            {"id": 2, "source_id": 2, "reason": "Operation became capacity.", "supported": False},
                        ],
                    }
                ),
            }

    with pytest.raises(MeaningDifference, match="Practice became possibility"):
        Writer({"edits": []}, {"issues": []}).run(source, draft)


def test_dotted_abbreviation_does_not_detach_the_object_from_its_sentence():
    from prose_lab.grounding import grounding_batches

    sentence = "Their equipment (e.g. the projector) was available."
    batches = grounding_batches(sentence, "Their sound equipment was available.", 1)
    assert batches[0].source == [sentence]


def test_missing_citation_after_primary_review_skips_read_only_model_calls():
    source = "The venue is open. [Schedule](https://example.org/calendar)"
    draft = "The venue is open."
    writer = RecordedReviewer({"edits": []})
    with pytest.raises(ValueError, match="citation destinations"):
        writer.run(source, draft)
    assert writer.calls == [(draft, False)]


def test_restoration_uses_whole_unambiguous_original_passages_and_preserves_other_wording():
    from prose_lab.fidelity import restore_cited_passages

    context = (
        "An archivist can bring the records to the reading room on request. "
        "Visitors should leave wet coats and umbrellas outside the room to keep the documents dry. "
        "Original materials stay in this building for their protection."
    )
    source = f"Entry is free. {context} Gloves are optional."
    draft = f"Entry is costly. {context} Gloves are compulsory."
    findings = [
        {"source": "free", "draft": "costly", "reason": "The ticket was free."},
        {"source": "optional", "draft": "compulsory", "reason": "A choice became a rule."},
    ]
    result = restore_cited_passages(source, draft, findings)
    assert result["text"] == source
    assert [c["after"] for c in result["provenance"]["restorations"]] == ["Entry is free.", "Gloves are optional."]
    assert (
        restore_cited_passages(source, draft, [{"source": "room", "draft": "costly", "reason": "Ambiguous."}]) is None
    )
    assert restore_cited_passages(source, draft, [{"source": source, "draft": draft, "reason": "Too large."}]) is None


def test_uncertain_review_keeps_ungrounded_edits_out_of_the_draft_and_saves_the_reason():
    writer = RecordedReviewer(
        {"edits": [{"before": "rain", "after": "snow", "evidence": "not in the source"}]},
        {"issues": []},
    )
    result = review_candidate(
        writer, "It rained.", "There was rain.", {}, threading.Event(), lambda _: None, "", best_effort=True
    )
    assert result["text"] == "There was rain."
    assert result["provenance"]["decision"] == "inconclusive"
    assert "exact supporting quotation" in result["provenance"]["warnings"][0]
    assert writer.calls == [("There was rain.", False), ("There was rain.", True)]


def test_one_unmatched_finding_does_not_suppress_actual_differences():
    from prose_lab.fidelity import MeaningDifference, verify_meaning

    issues = [
        {"source_quote": "invented", "draft_quote": "granted", "reason": "Unconfirmed."},
        {"source_quote": "denied", "draft_quote": "granted", "reason": "Changed the outcome."},
    ]
    with pytest.raises(MeaningDifference, match="Changed the outcome") as error:
        verify_meaning(
            "The board denied it.", "The board granted it.", json.dumps({"comparison": "Verdicts.", "issues": issues})
        )
    assert error.value.findings == [{"source": "denied", "draft": "granted", "reason": "Changed the outcome."}]
