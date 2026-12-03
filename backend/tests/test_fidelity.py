import json

import pytest

from prose_lab.fidelity import apply_review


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
