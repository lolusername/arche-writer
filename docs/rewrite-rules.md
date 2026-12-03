# arche-writer’s rewrite rules

This reference gives the rules and formulas used by the automatic rewrite. [Read the plain-language walkthrough](methodology.md)

<details>
<summary>How drafts are ranked</summary>

The app compares the overall label first (Human, Mixed, AI), then the share of the text Pangram called Human, then the share it called AI (smaller wins). An exact tie keeps the earlier winner. In mathematical terms this is a **lexicographic comparison** of `(label priority, fraction_human, −fraction_ai)`, using priorities 2, 1, 0. The app stops on the whole-document Human label. Pangram supplies the labels and fractions and sets its own thresholds. [Ranking function][rank] · [Selection and stopping rules][promotion]

</details>

<details>
<summary>How a paragraph is chosen and what the writer receives</summary>

The first attempt starts from the whole selected version with an instruction to revise only the supplied passage and preserve its claims and qualifications. This applies even if the original scored Mixed. For longer input, the writer groups prose into sections of up to 700 words. It prefers paragraph breaks, then sentence endings, then whitespace. An indivisible span that exceeds the limit passes through unchanged. Markdown headings and fenced or indented code pass through unchanged at this stage. The app slices the original text at the chosen boundaries, preserving its spacing and line endings. A rewrite accepts up to 6,000 source words. [Writing instructions][chunks] · [Section boundaries][sections]

After a Mixed result, Pangram can identify parts of the text it called AI-generated or AI-assisted. It reports these as character ranges called *windows*. To use them the app needs at least two paragraphs, no triple-backtick code markers, and a complete sequence of windows whose quoted text fits their positions. The words must also match the submission in order, allowing changes in spacing and line breaks. If the ranges cannot be matched reliably, the app works with the whole passage. [Matching rules][windows]

For each paragraph, the app locates its first and last words in Pangram’s returned text. It calculates how much of that span falls inside the flagged windows.

`flagged share = number of characters in the overlap ÷ number of characters in the paragraph’s span`

Paragraphs with a positive overlap are ranked by that share, then by the number of overlapping characters, then by their original order. For a paragraph edit, the app checks that the text on either side stayed fixed, checks the edited paragraph itself, and submits the full draft. [Paragraph selection][windows] · [Checks on a focused edit][focused]

Starting with attempt two, a counter tracks retries from the current winner. At 0, 2, 4 and so on, the app tries the next ranked paragraph if available. At 1, if there are targets, it tries a whole-passage rewrite that leads with an example. When neither rule applies, the fallback instructions cycle by attempt number through example-first, direct, explanatory and natural. A stronger scan resets the counter. After a draft fails a quality check, the app tries a smaller edit from the current best version. It selects one sentence in an ordinary paragraph and keeps text on either side fixed. It can try the next sentence if this one repeats or fails a check. A successful scan returns the run to its ordinary schedule. [Retry schedule][schedule] · [Instructions][chunks]

The automatic writer’s seed starts at 418 and increases by one per attempt, plus the section index starting at zero. The on-device MLX writer uses temperature 1.0, top-p 0.95 and top-k 20. The online request specifies temperature 1.0 and the seed. Both limit each generated section to `max(768, min(4096, 4 × section_words + 256))` output tokens. These values describe the implementation. Their effect on the chance of a Human label has not been measured here. [Online settings][hosted] · [On-device settings][mlx]

</details>

<details>
<summary>How the app checks meaning and handles corrections</summary>

Each new draft is compared with the saved text the user chose at the start of the run, even when it was written from a later version. The app flags empty text, signs that the writer stopped mid-draft, internal reasoning tags, excessive length, missing numbers, links, headings or code, and new numbers or links. A draft also needs at least `max(1, floor(0.55 × source_words))` words. The app checks which numbers are present. Two dates can trade places and still pass that check. [Checks on wording and length][quality]

Before asking the writer to review a draft, the app rules out empty replacement text, recognized truncation, excess length and an exact repeat of the source or one of the run’s previous final drafts. The same writer compares the whole proposed draft with the run’s starting text, even for a paragraph edit. Each proposed correction must quote both the exact words to replace and supporting text from the source. The reviewer can also reject a change. A fresh comparison checks the resulting wording before it can go to Pangram. On longer drafts, the app also groups changed excerpts and asks the writer which part of the original supports them. The writer can bill for each comparison when it runs online. [Review eligibility and checks][focused] · [Edit application][edits] · [Grouping changed passages][grounding]

For a raw draft of 85 words or fewer, the two complete readings are the only model comparisons. Above 85 words, the maximum number of extra checks is `min(12, ceil(raw draft words ÷ 255))`. The preview uses the longest draft it permits to show the upper limit on writer charges. For example, a 600-word draft can use three extra checks. These cutoffs limit requests to the writer. Their values have not been validated as a measure of accuracy. [Review limits and excerpt selection][grounding]

Each passage to replace must occur exactly once in the draft, including overlapping matches. Replacements cannot overlap one another. The limit is 12 changes with a combined size of at most `max(160 characters, 55% of the draft’s characters)`, counting the longer of the old and new wording for each change. The app also checks citation destinations when the input contains links copied as escaped Markdown. [Edit limits][edits]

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

The app sets aside the allowance for the original if it needs a paid scan. It then calculates how many drafts fit the remaining budget. It can lower the draft length limit slightly to fit an extra check, or allow a draft the length of the source if the full allowance is too expensive. On-device writing can use the remaining approved writing attempts after a rejected or repeated draft, as long as at least one check still fits. The preview shows separate limits for attempts and scans. At submission the app uses the saved draft’s actual length. [Budget calculation][budget] · [Submission][submit]

For example, a 301-word source starts with a 602-word draft allowance. A 602-word draft has a 35¢ estimate and 39¢ reserve. A 600-word draft has a 30¢ estimate and 33¢ reserve. The app tries the previous 100-word boundary if that leaves room for the source length, retains at least 90% of the original allowance and fits more attempts. With the original result already saved and 75¢ available, it can allow **two scans at 33¢ each**. [Budget adjustment][budget]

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
