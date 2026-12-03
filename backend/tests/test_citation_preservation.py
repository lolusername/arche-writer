from prose_lab.core import citation_targets, quality_check


def test_citation_targets_survive_markdown_escaping_and_balanced_parentheses():
    target = "https://example.org/history_(book)?a=one&b=two"
    escaped = r"[source]\(https\://example\.org/history_\(book\)?a=one&b=two\)"
    normal = f"[source]({target})"
    assert citation_targets(escaped) == citation_targets(normal) == {target: 1}
    assert not quality_check(escaped, normal, "stop", 100)["blockers"]
    assert target in quality_check(escaped, "source", "stop", 100)["missing_literals"]


def test_repeated_citation_removed_from_one_claim_is_reported():
    original = "See [one](https://example.org/a). See [two](https://example.org/a)."
    draft = "See [one](https://example.org/a). See two."
    assert quality_check(original, draft, "stop", 100)["missing_literals"] == ["https://example.org/a"]


def test_formatted_bare_urls_keep_literal_stars_but_exclude_markdown_delimiters():
    target = "https://library.example/archive"
    assert citation_targets(f"See **{target}** today.") == citation_targets(f"See {target} today.")
    assert not quality_check(f"See **{target}** today.", f"See {target} today.", "stop", 32)["blockers"]
    for source in (target + "*", target + r"\*", f"[Archive]({target}*)", f"<{target}*>"):
        assert citation_targets(source) == {target + "*": 1}
    assert quality_check(target + "*", target, "stop", 32)["blockers"]


def test_escaped_citations_before_markdown_hard_breaks_keep_only_the_destination():
    target = "https://example.org/section_(one)"
    source = r"See [archive]\(https\://example.org/section_\(one\))" + "\\\n\\\nNext paragraph."
    assert citation_targets(source) == {target: 1}
    assert citation_targets("See [archive](" + target + ").") == {target: 1}


def test_reference_links_autolinks_and_unused_definitions_keep_their_targets():
    source = (
        "Source [here][ref] and again [here][ref]. Also <https://b.example/item!>.\n\n"
        "[ref]: https://a.example/path\n[unused]: https://a.example/unused\n"
    )
    assert citation_targets(source) == {
        "https://a.example/path": 2,
        "https://b.example/item!": 1,
        "https://a.example/unused": 1,
    }
