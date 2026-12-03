# arche-writer’s rewrite rules

This reference gives the rules and formulas used by the automatic rewrite. Before any new check, the app converts editor content and imported Markdown to visible text. Link labels, code contents, mathematical operators and visible web addresses remain. Hidden link destinations and formatting delimiters drop out of the text used for word counts, pricing, writing, and scoring. [Text conversion](../backend/src/prose_lab/documents.py) [Read the plain-language walkthrough](methodology.md)

<details>
<summary>How drafts are ranked</summary>

The app compares the overall label first (Human, Mixed, AI), then the share of the text Pangram called Human, then the share it called AI (smaller wins). An exact tie keeps the earlier winner. In mathematical terms this is a **lexicographic comparison** of `(label priority, fraction_human, −fraction_ai)`, using priorities 2, 1, 0. The app stops on the whole-document Human label. Pangram supplies the labels and fractions and sets its own thresholds. [Ranking function][rank] · [Selection and stopping rules][promotion]

</details>

<details>
<summary>How a paragraph is chosen and what the writer receives</summary>

The first attempt starts from the whole selected version. For ordinary prose the writer gets Hemmingway’s short instruction to humanize the supplied text. This applies even if the original scored Mixed. A local run resumed from a saved edit or rewrite with a Mixed score can start with the flagged paragraphs. For longer input, the writer groups prose into sections of up to 700 words. It prefers paragraph breaks, then sentence endings, then whitespace. An indivisible span that exceeds the limit passes through unchanged. The sectioner can also recognize literal code fences or headings that survive as part of the visible content. Ordinary Markdown headings and fences have already been converted at import. The app slices the original text at the chosen boundaries, preserving its spacing and line endings. A rewrite accepts up to 6,000 source words. [Writing instructions][chunks] · [Section boundaries][sections]

After a Mixed result, Pangram can identify parts of the text it called AI-generated or AI-assisted. It reports these as character ranges called *windows*. To use them the app needs at least two paragraphs, no triple-backtick code markers, and a complete sequence of windows whose quoted text fits their positions. The words must also match the submission in order, allowing changes in spacing and line breaks. If the ranges cannot be matched reliably, the app works with the whole passage. [Matching rules][windows]

For each paragraph, the app locates the beginning and end of its prose in Pangram’s returned text, using the shared sequence of non-whitespace tokens to match offsets. Reference links at paragraph endings and blank lines are excluded from that range. It calculates how much of that span falls inside the flagged windows.

`flagged share = number of characters in the overlap ÷ number of characters in the paragraph’s span`

Paragraphs with a positive overlap are ranked by that share, then by the number of overlapping characters, then by their original order. For a paragraph edit, the app checks that the text on either side stayed fixed, checks the edited paragraph itself, and submits the full draft. [Paragraph selection][windows] · [Checks on a focused edit][focused]

The writer also has a path for literal citation syntax that reaches it, used by the earlier formatted-text experiments. An ordinary Markdown link now reaches the writer as its label alone. When the citation syntax is present at a paragraph ending, the following rule applies. The app sets those references aside, groups neighboring sentences in the same paragraph (leaving a single sentence when needed), and asks the writer to express the same ideas in everyday English. If a fragment fails the length, completion or literal checks, its original wording goes back into the paragraph. The app then reattaches the references and reviews the assembled draft. The hosted writer also sets recognized end references aside, but writes the sections as a whole. [Citation handling][cited] · [Writer implementation][chunks]

Starting with attempt two, the app counts retries from the strongest scored version. On the Mac, at count 0, it can revise the two highest-ranked paragraphs together, or one if that is all the receipt flags. The model can move a selected example to the opening within an uninterrupted series of prose paragraphs. A unique shared reference link or a sufficiently distinct wording match identifies the source paragraph. The model makes notes, writes new prose, and reads each changed paragraph against that source. The app separately verifies the other paragraphs, reference links and separators. In other supported configurations, count 0 selects one paragraph. At counts 2, 4 and so on, it tries the next ranked paragraph if available. At count 1, with targets available, it tries an example-first rewrite of the whole passage. Other full attempts cycle by attempt number through example-first, direct, explanatory and natural styles. A stronger score resets the counter. After a rejection, the run can first try restoring specific passages from the starting text. Otherwise it tries a different whole-passage approach from the strongest scored version, or from the starting version if none has a score. [Retry schedule][schedule] · [Instructions][chunks]

The writer’s *seed* is a number that controls randomness. For a new automatic run source it starts at 418. Further generated drafts for the same starting text in the same document advance the saved number, including when you run the same document again. Restoring source text uses no new generation seed. Ordinary sections add their zero-based section index to the base seed. The on-device writer samples ordinary prose with temperature 1.0, top-p 0.95 and top-k 20. Hosted writing requests specify temperature 1.0 and the section seed. Ordinary sections allow up to `max(768, min(4096, 4 × section_words + 256))` output tokens. [Saved seed sequence][seeds] · [Writing settings][mlx]

On the on-device sentence-pair path, the writer uses temperature 0.55, top-p 0.9 and top-k 20. The token allowance for each fragment is `min(400, max(120, 3 × source_words))`. The fragment seed adds 100 times the zero-based section index and the first sentence’s index within that section. These are generation settings. The project has no measurement that isolates their effect on Pangram’s labels. [Fragment settings][cited] · [Model settings][mlx]

</details>

<details>
<summary>How the app checks meaning and handles corrections</summary>

Each new draft is compared with the saved text the user chose at the start of the run, even when it was written from a later version. The app flags empty text, signs that the writer stopped mid-draft, internal reasoning tags, excessive length, missing numbers, links, headings or code, and new numbers or links. A draft also needs at least `max(1, floor(0.55 × source_words))` words. The app checks which numbers are present. Two dates can trade places and still pass that check. [Checks on wording and length][quality]

Before asking the writer to review a draft, the app rules out empty replacement text, recognized truncation, excess length and an exact repeat of the source or one of the run’s previous final drafts. The same writer compares the whole proposed draft with the run’s starting text, even for a paragraph edit. Each proposed correction must quote both the exact words to replace and supporting text from the source. The reviewer can also reject a change. A fresh comparison checks the resulting wording unless it exactly reproduces the starting text. On longer drafts, the app also groups changed excerpts and asks the writer which part of the original supports them. The writer can bill for each comparison when it runs online. [Review eligibility and checks][focused] · [Edit application][edits] · [Grouping changed passages][grounding]

For a raw draft of 85 words or fewer, the two complete readings are the only model comparisons. Above 85 words, the maximum number of extra checks is `min(12, ceil(raw draft words ÷ 255))`. The preview uses the longest draft it permits to show the upper limit on writer charges. For example, a 600-word draft can use three extra checks. These cutoffs limit requests to the writer. Their values have not been validated as a measure of accuracy. [Review limits and excerpt selection][grounding]

Each passage to replace must occur exactly once in the draft, including overlapping matches. Replacements cannot overlap one another. The limit is 12 changes with a combined size of at most `max(160 characters, 55% of the draft’s characters)`, counting the longer of the old and new wording for each change. The app also checks citation destinations when the input contains links copied as escaped Markdown. [Edit limits][edits]

In an automatic run, an unreadable or incomplete review, or a proposed edit without matching evidence, becomes a saved warning. The app discards an unusable edit and can check the unchanged wording. A finding that identifies a material difference with matching passages from the source and draft blocks the scan. The writer can misjudge even a pair of correctly quoted passages.

A blocked full draft may still contain good work. When the writer pinpoints a few changes, the app can expand each quotation to its enclosing passage and copy the original wording into the rewrite. Both quotations must be uniquely locatable. Restorations must agree where they refer to the same passage, cannot overlap, and must affect at most three passages and at most one quarter of the draft’s characters, using the larger of each old and new span. The app spends an approved attempt checking the complete repaired version. The blocked version stays in the history. [Review and restoration][edits] · [Retry conditions][focused]

**Review facts and recheck** is a separate choice after you have a result. OpenAI or Anthropic compares the selected draft with the document’s original version. A proposed correction needs a quotation from the original and a unique match in the draft. If the wording changes and there are no unresolved issues, the reviewer gets both texts again to verify the correction. Failed checks or unresolved claims stop the rescan. If nothing changes, the old result still applies. A verified change needs a score for its exact wording, which may be lower. Claims requiring outside evidence still need the author’s attention. [Optional review][review] · [Rescoring][rescore]

</details>

<details>
<summary>How 37 words can produce a 55¢ estimate and a 61¢ approval</summary>

For the supported Pangram 4 setting, the app estimates five cents for each started block of 100 words, with a one-block minimum. It adds 10% per scan and rounds the allowance up to the next whole cent where needed. The app uses the larger of two word counts, one based on spaces and the other on word patterns. Pangram’s word count and actual charge can differ. Here `ceil` rounds up and `floor` rounds down. [Counting words][count] · [Price and reserve][price]

```text
estimated cents per scan = 5 × max(1, ceil(words / 100))
reserved cents per scan  = ceil(1.10 × estimated cents)
```

The initial length allowance for an automatic rewrite is `max(original_words + 100, 2 × original_words)`. For a 37-word original that allows up to 137 words per draft.

| Possible scan | Estimate | Amount allowed |
| --- | ---: | ---: |
| Original (37 words) | 5¢ | 6¢ |
| One rewrite (up to 137 words) | 10¢ | 11¢ |
| Original and up to five rewrites | 5 + 5 × 10 = **55¢** | 6 + 5 × 11 = **61¢** |

The app reserves the cost of an original scan when one is needed. It then counts how many drafts the remaining budget can cover. It can lower the word limit to fit another check. If a draft as long as the source would cost too much, the app can ask for a shorter version. The affordable word limit must still cover at least 85% of the original length. The writer receives the whole passage. An oversized draft is saved and skips the paid scan. [Budget calculation][budget]

With the on-device writer, a document with at least three movable paragraphs can open with an example from later in the source. The model chooses the example and rewrites each paragraph. Recognized references move with their paragraphs.

If the result exceeds the limit, the model can suggest a sentence that repeats another sentence in the same paragraph. The app keeps the first sentence of the opening paragraph and checks the effect of each proposed cut on source wording and protected details. It can then ask for shorter versions of individual source sentences. It compares those with the original wording and nearby sentences from the paragraph rewrite. This step aims for 97% of the word allowance to leave room for corrections during review. A shorter sentence can still lose nuance. [On-device concise writing][compact]

The hosted writer receives a concise rewriting instruction and the approved word ceiling. On-device writing can use remaining writing attempts after a rejected or repeated draft while a check still fits. The preview gives separate limits for attempts and scans. The app uses the saved draft’s actual length when submitting it. [Writing instructions][hosted] · [Submission][submit]

For example, a 301-word source starts with a 602-word draft allowance. A 602-word draft has a 35¢ estimate and 39¢ reserve. A 600-word draft has a 30¢ estimate and 33¢ reserve. The app tries the previous 100-word boundary if that leaves room for the source length, retains at least 90% of the original allowance and fits more attempts. With the original result already saved and 75¢ available, it can allow **two scans at 33¢ each**. With 55¢ and a 1,055-word source whose original score is already saved, one draft of up to 1,000 words fits. The original remains intact. [Budget adjustment][budget]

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
