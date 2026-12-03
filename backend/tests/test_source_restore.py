from prose_lab.source_restore import restore_claims


def test_component_vs_compound_restores_only_the_supported_definition():
    source = "Reserve prices generally refer to minimum acceptable bids. The seller chooses the figure."
    draft = "The “Reserve” part of reserve price usually means “minimum acceptable bid”. The seller chooses the figure."
    text, edits = restore_claims(source, draft)
    assert len(edits) == 1
    assert text == source
    explicit = source + " Reserve means minimum acceptable bid."
    assert restore_claims(explicit, draft) == (draft, [])
    assert restore_claims(source, text) == (text, [])


def test_unsupported_majority_contrast_requires_source_caveat_and_anchor():
    source = "Regional museums document artifact ownership. Collection rules vary across institutions."
    draft = "Regional museums document artifact ownership, whereas most other museums discard provenance notes."
    assert restore_claims(source, draft)[0] == "Regional museums document artifact ownership."
    for addition in (
        " A majority of museums discard provenance notes.",
        " Other museums discard their provenance notes.",
        " Remaining facilities generally throw such records away.",
    ):
        assert restore_claims(source + addition, draft) == (draft, [])
    assert restore_claims(source.split(".")[0], draft) == (draft, [])
    assert restore_claims(source, "```text\n" + draft + "\n```")[1] == []
