# arche-writer’s rewrite rules

The automatic workflow uses the rules below to choose passages, compare drafts, and estimate the cost of a scan. [Plain-language walkthrough](methodology.md)

<details>
<summary>How drafts are ranked</summary>

The app compares the overall label first (Human, Mixed, AI), then the share of the text Pangram called Human, then the share it called AI (smaller wins). An exact tie keeps the earlier winner. In mathematical terms this is a **lexicographic comparison** of `(label priority, fraction_human, −fraction_ai)`, using priorities 2, 1, 0. The app stops on the whole-document Human label. Pangram supplies the labels and fractions and sets its own thresholds. [Ranking function][rank] · [Selection and stopping rules][promotion]

</details>

<details>
<summary>How a paragraph is chosen and what the writer receives</summary>

For a new original, the first attempt covers the entire passage. For ordinary prose the writer gets Hemmingway’s short instruction to humanize the supplied text. This applies even if the original scored Mixed. A local run resumed from a saved edit or rewrite with a Mixed score can start with the flagged paragraphs. For longer input, the writer groups prose into sections of up to 700 words. It prefers paragraph breaks, then sentence endings, then whitespace. An indivisible span that exceeds the limit passes through unchanged. The app slices the original text at the chosen boundaries, preserving its spacing and line endings. A rewrite accepts up to 6,000 source words. [Writing instructions][chunks] · [Section boundaries][sections]

After a Mixed result, Pangram can identify parts of the text it called AI-generated or AI-assisted. It reports these as character ranges called *windows*. To use them the app needs at least two paragraphs and a complete sequence of windows whose quoted text fits their positions. The words must also match the submission in order, allowing changes in spacing and line breaks. If the ranges cannot be matched reliably or the submitted document contains a fenced code block, the app can work with the whole passage. [Matching rules][windows]

For each paragraph, the app locates the beginning and end of its prose in Pangram’s returned text, using the shared sequence of non-whitespace tokens to match offsets. Reference links at paragraph endings and blank lines are excluded from that range. It calculates how much of that span falls inside the flagged windows.

`flagged share = number of characters in the overlap ÷ number of characters in the paragraph’s span`

Paragraphs with a positive overlap are ranked by that share, then by the number of overlapping characters, then by their original order. For a paragraph edit, the app checks that the text on either side stayed fixed, checks the edited paragraph itself, and submits the full draft. [Paragraph selection][windows] · [Checks on a focused edit][focused]

When the writer recognizes a reference at a paragraph ending, it can hold the reference aside and reattach it to the revised paragraph. On the Mac it can rewrite one or two neighboring sentences at a time. If a fragment fails its checks, its original wording goes back into the paragraph. [Citation handling][cited] · [Writer implementation][chunks]

For a local edit based on a Mixed result, the app can select the top one or two paragraphs from that ranking and match each to the source using a unique reference or shared wording. The writer makes notes on the original claims, qualifications and attributions, then drafts each paragraph from the notes. It can move a selected example to the opening. The app checks the other paragraphs, their order and their references. [Paragraph editing][compact] · [Checking the edits](../backend/src/prose_lab/editorial_review.py)

On later attempts from the same best version, the app can try an example-first rewrite of the whole text or select another flagged paragraph. When it works on the whole text, its prompts can call for an example-first, direct, explanatory or natural style. A stronger score restarts the selection process. When review identifies a specific change of meaning, the app can also try restoring the affected source passage. [Retry schedule][schedule] · [Instructions][chunks]

The writer’s *seed* is a number that controls randomness. For a new automatic run source it starts at 418. Further generated drafts for the same starting text in the same document advance the saved number, including when you run the same document again. Restoring source text uses no new generation seed. Ordinary sections add their zero-based section index to the base seed. The on-device writer samples ordinary prose with temperature 1.0, top-p 0.95 and top-k 20. Hosted writing requests specify temperature 1.0 and the section seed. Ordinary sections allow up to `max(768, min(4096, 4 × section_words + 256))` output tokens. [Saved seed sequence][seeds] · [Writing settings][mlx]

On the on-device sentence-pair path, the writer uses temperature 0.55, top-p 0.9 and top-k 20. The token allowance for each fragment is `min(400, max(120, 3 × source_words))`. The fragment seed adds 100 times the zero-based section index and the first sentence’s index within that section. [Fragment settings][cited] · [Model settings][mlx]

</details>

<details>
<summary>How the app checks meaning and handles corrections</summary>

An automatic run compares changes with the most recent user-saved edit in the selected version’s history, or with the original if there is no such edit. The app flags empty text, signs that the writer stopped mid-draft, internal reasoning tags, excessive length, missing numbers, links, headings or code, and new numbers or links. A draft also needs at least `max(1, floor(0.55 × source_words))` words. The app checks which numbers are present. Two dates can trade places and still pass that check. [Checks on wording and length][quality]

Before asking the writer to review a draft, the app rules out empty replacement text, recognized truncation, excess length and an exact repeat of the source or one of the run’s previous final drafts. For a whole-draft review, the same writer compares the proposed draft with the source. In the local editing pass that targets up to two paragraphs, it reviews each changed paragraph against its corresponding source paragraph. The app checks the rest against the version being revised. Each proposed correction must quote both the exact words to replace and supporting text from the source. The reviewer can also reject a change. A fresh comparison checks the resulting wording unless it exactly reproduces the starting text. On longer drafts, the app also groups changed excerpts and asks the writer which part of the original supports them. The writer can bill for each comparison when it runs online. [Review eligibility and checks][focused] · [Edit application][edits] · [Grouping changed passages][grounding]

For a draft of 85 words or fewer undergoing whole-document review, the app can use up to two model comparisons. Above 85 words, the maximum number of extra checks is `min(12, ceil(raw draft words ÷ 255))`. The preview uses the longest draft it permits to estimate how many review calls an online writer could bill for. For example, a 600-word draft can use three extra checks. These cutoffs limit requests to the writer. [Review limits and excerpt selection][grounding]

Each passage to replace must occur exactly once in the draft, including overlapping matches. Replacements cannot overlap one another. The limit is 12 changes with a combined size of at most `max(160 characters, 55% of the draft’s characters)`, counting the longer of the old and new wording for each change. The app also checks the destinations and counts of recognized citation links against the source. [Edit limits][edits]

In an automatic run, an unreadable or incomplete review, or a proposed edit without matching evidence, becomes a saved warning. The app discards an unusable edit and can check the unchanged wording. A finding that identifies a material difference with matching passages from the source and draft blocks the scan. The writer can misjudge even a pair of correctly quoted passages.

A blocked full draft may still contain good work. When the writer pinpoints a few changes, the app can expand each quotation to its enclosing passage and copy the original wording into the rewrite. Both quotations must be uniquely locatable. Restorations must agree where they refer to the same passage, cannot overlap, and must affect at most three passages and at most one quarter of the draft’s characters, using the larger of each old and new span. The app spends an approved attempt checking the complete repaired version. The blocked version stays in the history. [Review and restoration][edits] · [Retry conditions][focused]

**Review facts and recheck** is a separate choice after you have a result. OpenAI or Anthropic compares the selected draft with the document’s original version. A proposed correction needs a quotation from the original and a unique match in the draft. If the wording changes and there are no unresolved issues, the reviewer gets both texts again to verify the correction. Failed checks or unresolved claims stop the rescan. If nothing changes, the old result still applies. A verified change needs a score for its exact wording, which may be lower. Claims requiring outside evidence still need the author’s attention. [Optional review][review] · [Rescoring][rescore]

</details>

<details>
<summary>How the app estimates the cost of a run</summary>

For the supported Pangram 4 setting, the app estimates five cents for each started block of 100 words, with a one-block minimum. It adds 10% per scan and rounds the allowance up to the next whole cent where needed. The app uses the larger of two word counts, one based on spaces and the other on word patterns. Pangram’s word count and actual charge can differ. Here `ceil` rounds up and `floor` rounds down. [Counting words][count] · [Price and reserve][price]

```text
estimated cents per scan = 5 × max(1, ceil(words / 100))
reserved cents per scan  = ceil(1.10 × estimated cents)
```

The initial length allowance for an automatic rewrite is `max(original_words + 100, 2 × original_words)`.

The app reserves the cost of an original scan when one is needed. It then counts how many drafts the remaining budget can cover. It can lower the word limit to fit another check. If a draft as long as the source would cost too much, the app can ask for a shorter version. The affordable word limit must still cover at least 85% of the original length. The writer receives the whole passage. An oversized draft is saved and skips the paid scan. [Budget calculation][budget]

With the on-device writer, a document with at least three movable paragraphs can open with an example from later in the source. The model chooses the example and rewrites each paragraph. Recognized references move with their paragraphs.

If the result exceeds the limit, the model can suggest a sentence that repeats another sentence in the same paragraph. The app keeps the first sentence of the opening paragraph and checks the effect of each proposed cut on source wording and protected details. It can then ask for shorter versions of individual source sentences. It compares those with the original wording and nearby sentences from the paragraph rewrite. This step aims for 97% of the word allowance to leave room for corrections during review. A shorter sentence can still lose nuance. [On-device concise writing][compact]

The hosted writer receives a concise rewriting instruction and the approved word ceiling. On-device writing can use remaining writing attempts after a rejected or repeated draft while a check still fits. The preview gives separate limits for attempts and scans. The app uses the saved draft’s actual length when submitting it. [Writing instructions][hosted] · [Submission][submit]

To fit another scan, the app can reduce the initial draft allowance to the preceding multiple of 100 words. It uses this adjustment when it keeps at least the source length and at least 90% of the initial allowance. [Budget adjustment][budget]

</details>

<details>
<summary>When a saved result can be used again</summary>

Each result carries a fingerprint (SHA-256) of the exact submitted text. The app can reuse a result from the same workspace only for the same text and detector setting. It keeps the detector version Pangram originally reported. It checks for duplicate wording again after corrections, before scanning. A raw draft that was corrected last time can therefore reach the review step again. [Cache lookup][cache] · [Duplicate check][promotion]

For a new result, Pangram must report its version, a recognized document label, and all three shares (Human, AI-assisted and AI), each between 0 and 1. The returned text must match the submission when differences in whitespace are ignored. If a paid submission has an uncertain outcome, the app avoids submitting it again automatically. A saved task ID lets it ask for the existing result. [Response checks][response] · [Recovery][recover]

</details>

[rank]: ../backend/src/prose_lab/feedback.py
[promotion]: ../backend/src/prose_lab/jobs.py
[response]: ../backend/src/prose_lab/pangram.py
[chunks]: ../backend/src/prose_lab/writer.py
[grounding]: ../backend/src/prose_lab/grounding.py
[compact]: ../backend/src/prose_lab/compact_prose.py
[cited]: ../backend/src/prose_lab/cited_prose.py
[seeds]: ../backend/src/prose_lab/store.py
[sections]: ../backend/src/prose_lab/text_sections.py
[windows]: ../backend/src/prose_lab/feedback.py
[focused]: ../backend/src/prose_lab/jobs.py
[schedule]: ../backend/src/prose_lab/jobs.py
[hosted]: ../backend/src/prose_lab/writer.py
[mlx]: ../backend/src/prose_lab/writer.py
[quality]: ../backend/src/prose_lab/core.py
[edits]: ../backend/src/prose_lab/fidelity.py
[review]: ../backend/src/prose_lab/frontier.py
[rescore]: ../backend/src/prose_lab/jobs.py
[count]: ../backend/src/prose_lab/core.py
[price]: ../backend/src/prose_lab/pangram.py
[budget]: ../backend/src/prose_lab/jobs.py
[submit]: ../backend/src/prose_lab/jobs.py
[cache]: ../backend/src/prose_lab/store.py
[recover]: ../backend/src/prose_lab/jobs.py
