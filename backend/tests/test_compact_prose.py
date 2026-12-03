import json

from prose_lab.compact_prose import compact_document, edit_flagged_document, editorial_scope_preserved
from prose_lab.core import citation_targets, words


def test_concrete_lead_moves_with_its_reference_and_preserves_separators():
    source = (
        "Rain falls. [Atlas](https://atlas.example/)\r\n\r\n"
        "Soil absorbs rain.\r\n\r\n"
        "A garden fills with water. [Garden](https://garden.example/)"
    )
    rewrites = ["Water fills a garden.", "It rains.", "Rain soaks into the soil."]

    def call(prompt, prefix, seed, cap):
        if prefix == '{"paragraph":':
            return "3}", {}
        return json.dumps({"paragraph": rewrites.pop(0)}, separators=(",", ":"))[len(prefix) :], {
            "finish_reason": "stop"
        }

    result, details = compact_document(source, 60, 19, call, lambda _: None)
    assert result == (
        "Water fills a garden. [Garden](https://garden.example/)\r\n\r\n"
        "It rains. [Atlas](https://atlas.example/)\r\n\r\nRain soaks into the soil."
    )
    assert details["paragraph_order"] == [2, 0, 1]
    assert citation_targets(source) == citation_targets(result)


def test_compact_does_not_cut_a_literal_or_leave_a_paragraph_empty():
    source = "Tea costs 20 dollars. Tea is a drink. Tea is a beverage."

    def call(prompt, prefix, seed, cap):
        if prefix == '{"cuts":[':
            return "[1,3],[2,3]]}", {}
        return json.dumps({"paragraph": source}, separators=(",", ":"))[len(prefix) :], {"finish_reason": "stop"}

    result, details = compact_document(source, 9, 19, call, lambda _: None)
    assert result == "Tea costs 20 dollars. Tea is a beverage."
    assert words(result) <= 9
    assert len(details["cuts"]) == 1


def test_keeps_structure_and_protected_text_with_malformed_writer_output():
    source = "# Context\n\n- wait here\n\nPlain prose.\n\n```\nprint(10)\n```\n"
    result, _ = compact_document(source, 60, 19, lambda *_: ("invalid", {"finish_reason": "length"}), lambda _: None)
    assert result == source


def test_lead_premise_survives_an_editor_suggestion_to_cut_it():
    source = "Research begins.\n\nPeople debate.\n\nA study might establish an effect. A study can inform a decision."
    source_paragraphs = [
        "A study might establish an effect. A study can inform a decision.",
        "Research begins.",
        "People debate.",
    ]

    def call(prompt, prefix, seed, cap):
        if prefix == '{"paragraph":':
            return '3,"hypothetical":true}', {}
        if prefix == '{"cuts":[':
            return "[1,2]]}", {}
        if prefix.startswith('{"paragraph":"'):
            if "Suppose " in prefix:
                source_paragraphs.pop(0)
                return 'a study finds an effect. A study can inform a decision."}', {"finish_reason": "stop"}
            return source_paragraphs.pop(0) + '"}', {"finish_reason": "stop"}
        return "invalid", {"finish_reason": "length"}

    result, details = compact_document(source, 14, 10, call, lambda _: None)
    assert result.startswith(("Suppose a study finds an effect.", "A study might establish an effect."))
    assert not details["cuts"]


def test_flagged_editor_moves_only_an_edited_example_and_locks_untouched_prose_after_review():
    paragraphs = [
        "The café studies which customers return.",
        "A receipt records the next order. [Receipts](https://books.test/receipt)",
        "Imagine 2 customers paying for coffee. [Coffee](https://books.test/coffee)",
    ]
    parent = "\r\n\r\n".join(paragraphs)
    reference = "\n\n".join(
        [paragraphs[0], paragraphs[1], "Suppose 2 people buy coffee. [Coffee](https://books.test/coffee)"]
    )
    span = [parent.index(paragraphs[2]), len(parent)]
    calls = []

    def call(prompt, prefix, seed, cap):
        calls.append(prompt)
        if prefix == '{"paragraph":':
            return '3,"hypothetical":true}', {"finish_reason": "stop"}
        if prefix == '{"notes":[':
            assert "Suppose 2 people buy coffee." in prompt
            return '"Two customers hypothetically buy coffee."]}', {"finish_reason": "stop"}
        assert "Two customers hypothetically buy coffee." in prompt
        assert "Imagine 2 customers paying for coffee" not in prompt
        assert prefix == '{"paragraph":"Suppose '
        return '2 customers each buy a coffee."}', {"finish_reason": "stop"}

    result, details = edit_flagged_document(parent, [span], 13, call, lambda _: None, reference_text=reference)
    assert len(calls) == 3
    assert result == "\r\n\r\n".join(
        ["Suppose 2 customers each buy a coffee. [Coffee](https://books.test/coffee)", *paragraphs[:2]]
    )
    assert details == {
        "paragraph_order": [2, 0, 1],
        "moved_paragraph": 2,
        "edited_spans": [span],
        "edited_paragraphs": [{"index": 2, "source_span": span, "reference_paragraph": 2}],
        "retained_paragraphs": [0, 1],
    }
    args = (details["edited_spans"], details["paragraph_order"])
    assert editorial_scope_preserved(parent, result, *args)
    for revised in (
        result.replace("café", "bakery"),
        result.replace("[Coffee]", "[Beans]"),
        result.replace("2", "7"),
        result.replace("\r\n", "\n"),
        "# " + result,
    ):
        assert not editorial_scope_preserved(parent, revised, *args)


def test_flagged_editor_skips_bad_offsets_protected_layout_and_incomplete_edits():
    text = "# Café\n\nKeep this paragraph.\n\nPrices are 2 dollars."
    span = (text.index("Prices"), len(text))

    def unexpected(*args):
        raise AssertionError("No generation should run for invalid evidence")

    for spans in ([], [(0, 6)], [(span[0] + 1, span[1])], [span, span], [(True, len(text))]):
        assert edit_flagged_document(text, spans, 2, unexpected, lambda _: None) is None
    assert (
        edit_flagged_document(text, [span], 2, unexpected, lambda _: None, reference_text="Swallows migrate.") is None
    )
    for answer, finish in [
        ('The price is 7 dollars."}', "stop"),
        ('The price is 2 dollars."}', "length"),
        ('- Prices are 2 dollars."}', "stop"),
    ]:
        assert (
            edit_flagged_document(
                text, [span], 2, lambda *_, reply=(answer, {"finish_reason": finish}): reply, lambda _: None
            )
            is None
        )
