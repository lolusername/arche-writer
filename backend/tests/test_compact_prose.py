import json

from prose_lab.compact_prose import compact_document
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
