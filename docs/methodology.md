# Methodology — what happens to a passage

Arche-writing tries different wordings of a passage to see whether **Pangram**, an AI detector, will label one **Human**. When the app calls a draft “best,” it means that draft did best with Pangram. You decide whether it still says what you meant.

## Did the rewrite keep the argument?

The philosophy passage asks whether observing how people behave can tell society what to aim for. The example is competition. Here are the last two sentences of the paragraph in each version.

**Original**

> For example, discovering that competition is common does not establish that society should maximize competition. That conclusion needs a further argument about what is valuable.

**Rewrite**

> For example, just because competition is common doesn’t establish that society should maximize competition. That conclusion would need an argument that the benefits of more competition are worth its costs.

In both versions, “that conclusion” means **society should maximize competition**. The original leaves room for a debate about what makes that goal worthwhile. The rewrite narrows the debate to costs and benefits, then quietly shifts from **as much competition as possible** to **more competition**. A town might benefit from a second grocery store. Does that mean its goal should be to have as many competing stores as possible? A reader could agree with the rewrite’s last sentence and still reject the conclusion it was supposed to justify. [Read the original paragraph in context](../examples/secularism-and-science-original.txt) · [Read the rewrite](../examples/secularism-and-science-rewrite.txt)

Pangram labeled the **whole original** AI and the **whole rewrite** Human. It marked **92.6% of the rewritten passage** as Human. Both versions involved AI. The original was supplied as output from Astra 6.2. Another AI writer, Hemmingway, produced drafts, and Codex helped choose and edit them. The verdict changed across drafts, but the test doesn’t show which edits mattered to the detector. [Two-passage study](validation.md#two-passage-study)

## How does the app revise a passage on its own?

1. **Check the starting version.** You choose a passage and approve a budget for Pangram to read it. This reading is called a *scan*. With the usual settings, if Pangram already calls the original **Human**, the app stops there.
2. **Try a rewrite.** If another scan fits the budget, the writing tool, usually Hemmingway, tries revising the whole passage. On a later attempt it may concentrate on a paragraph Pangram flagged, or move an example already in the text to the opening.
3. **Check what changed.** The app looks for missing details, such as a date or a link. For drafts that reach review, it asks the same writer to read the original and the rewrite side by side and look for changes in meaning. A draft with an unresolved problem stays in your history and skips the paid scan. These checks can catch a missing date and still miss a shift in an argument.
4. **Choose where to start the next rewrite.** Pangram reads the *whole* revised passage, even if only one paragraph changed. The app prefers **Human**, then **Mixed**, then **AI**. If two drafts both get Mixed, it prefers the one with a larger percentage marked Human. If the latest draft scores worse, you can still read it, and the app can go back to the earlier one for its next attempt.

The app starts with a $2 scan budget and allows up to five rewrite attempts. It can stop sooner, and the original can keep the highest score. In **Results**, choose **Compare with original** on a rewrite to see which words it added and removed from the version it came from. [Guide to using the app](../README.md#your-first-pangram-run)

## What has been measured?

- **Two passages with editorial help.** Pangram read seven versions of the philosophy passage for $3.55 and eight versions of the database passage for $1.70. Those 15 scans include both originals. Pangram 4.1 labeled both originals AI and both selected rewrites Human. Codex chose and edited drafts during those runs. [Read all four texts and the study results](validation.md#two-passage-study)
- **One automatic run.** Later, version 0.1.3 of the app tried the same database passage. The original had already scored AI. The app wrote and reviewed a different draft, sent it for one more scan, and stopped when Pangram called it Human. That run took 85 seconds and cost another $0.30. The passage was already familiar from developing the method. [Automatic database run](validation.md#automatic-rewrite-in-013)
- **Two drafts stopped before payment for a scan.** In a separate test on a lesson about database recovery, one draft dropped a link. Another added the number `3000` and ran too long. Both stayed unscored. [Read about the failed drafts][failures]

How often does the app earn a Human label **and** preserve the author’s meaning on a new passage? That question is still open. Each rewrite builds on earlier results for the same passage. Five attempts on one essay still tell you about just one essay. [Study limits][limits]

## How the scan budget is calculated

A short original can lead to a longer rewrite. Before you start, the app estimates the price of reading each possible version and rounds up a little on each scan. In the README example, it estimates **55¢** to check the original and up to five rewrites, and asks you to approve **up to 61¢**. The run may use fewer scans. Your Pangram account records the actual charge. Online writing and optional outside review are billed separately. [See the cost screen](../README.md#3-review-the-cost-and-start)

## Exact rules and calculations

Version 0.1.6 uses these rules. Each section opens separately and links to the code or test behind it.

<details>
<summary>How drafts are ranked, with a worked example</summary>

The app compares the overall label first (Human, Mixed, AI), then the share of the text Pangram called Human, then the share it called AI (smaller wins). An exact tie keeps the earlier winner. In mathematical terms this is a **lexicographic comparison** of `(label priority, fraction_human, −fraction_ai)`, using priorities 2, 1, 0. The app stops on the whole-document Human label. Pangram supplies the labels and fractions and sets its own thresholds. [Ranking function][rank] · [Selection and stopping rules][promotion]

In this software test, the writer’s drafts and Pangram’s replies are simulated. The app runs its real rules on the supplied answers.

| Version | Label | Share marked Human | What the app does |
| --- | --- | ---: | --- |
| Starting text | AI | 1% | Tries a full rewrite. |
| First rewrite | Mixed | 64% | Keeps this draft and tries changing its second paragraph. |
| Second rewrite | AI | 8% | Saves this attempt and returns to the first rewrite. |
| Third rewrite | Human | 93% | Stops and shows the third rewrite. |

The second and third attempts both started from the first rewrite. On the third, the writer was asked to open with an existing example if suitable. Feedback changes which draft and instruction the writer receives. The app does not retrain the writing tool. [Worked test and assertions][trace] · [Editor defaults][defaults] · [Start of the automatic workflow][loop]

</details>

<details>
<summary>How a paragraph is chosen and what the writer receives</summary>

The first attempt starts from the whole selected version with the instruction “Humanize the following text:”. This applies even if the original scored Mixed. For longer input, the writer groups prose into sections targeting 700 words. Recognized Markdown headings and code enclosed in triple backticks pass through unchanged at this stage. The app verifies that the sections join back into the input. A rewrite accepts up to 6,000 source words. [Prompt and section rules][chunks] · [Mixed-original test][mixed]

After a Mixed result, Pangram can identify parts of the text it called AI-generated or AI-assisted. It reports these as character ranges called *windows*. To use them the app needs at least two paragraphs, no triple-backtick code markers, and a complete sequence of windows whose quoted text fits their positions. The words must also match the submission in order, allowing changes in spacing and line breaks. If the ranges cannot be matched reliably, the app works with the whole passage. [Matching rules][windows]

For each paragraph, the app locates its first and last words in Pangram’s returned text. It calculates how much of that span falls inside the flagged windows.

`flagged share = number of characters in the overlap ÷ number of characters in the paragraph’s span`

Paragraphs with a positive overlap are ranked by that share, then by the number of overlapping characters, then by their original order. In the simulated test above, Pangram flagged 0 of 31 characters in the first paragraph and 37 of 37 in the second. The writer received the second paragraph. The app checked that the text on either side stayed fixed, checked the edited paragraph itself, and submitted the full draft. [Paragraph selection][windows] · [Checks on a focused edit][focused]

Starting with attempt two, a counter tracks retries from the current winner. At 0, 2, 4 and so on, the app tries the next ranked paragraph if available. At 1, if there are targets, it tries a whole-passage rewrite that leads with an example. When neither rule applies, the fallback instructions cycle by attempt number through example-first, direct, explanatory and natural. A stronger scan resets the counter. A previous failure can add a reminder to retain missing details and change a focused edit to explanatory style. [Retry schedule][schedule] · [Instructions][chunks]

The automatic writer’s seed starts at 418 and increases by one per attempt, plus the section index starting at zero. The on-device MLX writer uses temperature 1.0, top-p 0.95 and top-k 20. The online request specifies temperature 1.0 and the seed. Both limit each generated section to `max(768, min(4096, 4 × section_words + 256))` output tokens. These values describe the implementation. Their effect on the chance of a Human label has not been measured here. [Online settings][hosted] · [On-device settings][mlx]

</details>

<details>
<summary>How the app checks meaning and handles corrections</summary>

Each new draft is compared with the saved text the user chose at the start of the run, even when it was written from a later version. The app flags empty text, signs that the writer stopped mid-draft, internal reasoning tags, excessive length, missing numbers, links, headings or code, and new numbers or links. A draft also needs at least `max(1, floor(0.55 × source_words))` words. The app checks which numbers are present. Two dates can trade places and still pass that check. [Checks on wording and length][quality]

Before asking the writer to review a draft, the app rules out empty replacement text, recognized truncation, excess length and an exact repeat of the source or one of the run’s previous final drafts. The same writer reviews the whole proposed draft against the run’s starting text, even for a paragraph edit. It can accept the draft, suggest specific replacements or reject it. The app repeats its checks after a successful review. An online writer receives this material in a separate request. [Review eligibility and checks][focused] · [Edit application][edits]

In one software test the reviewer changes “A primary key identifies a table” to “A primary key identifies a row”. Each passage to replace must occur exactly once in the draft, counting nonoverlapping matches. Replacements cannot overlap one another. The limit is 12 changes with a combined size of at most `max(160 characters, 55% of the draft’s characters)`, counting the longer of the old and new wording for each change. Two narrow rules can also restore a definition incorrectly assigned to part of a term or remove an unsupported “whereas most other …” comparison. [Worked correction][editexample] · [Edit limits][edits] · [Wording rules][restore] · [Tests for those rules][restoretests]

**Review facts and recheck** is a separate choice after you have a result. OpenAI or Anthropic compares the selected draft with the document’s original version. A proposed correction needs a quotation from the original and a unique match in the draft. If the wording changes and there are no unresolved issues, the reviewer gets both texts again to verify the correction. Failed checks or unresolved claims stop the rescan. If nothing changes, the old result still applies. A verified change needs a score for its exact wording, which may be lower. Claims requiring outside evidence still need the author’s attention. [Optional review][review] · [Rescoring][rescore] · [Simulated downgrade][downgrade] · [Recorded example][reviewrecord]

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

The app sets aside the allowance for the original if it needs a paid scan. It then calculates how many drafts fit the remaining budget. It can lower the draft length limit slightly to fit an extra check, or allow a draft the length of the source if the full allowance is too expensive. At submission it uses the saved draft’s actual length. [Budget calculation][budget] · [Submission][submit]

For example, a 301-word source starts with a 602-word draft allowance. A 602-word draft has a 35¢ estimate and 39¢ reserve. A 600-word draft has a 30¢ estimate and 33¢ reserve. The app tries the previous 100-word boundary if that leaves room for the source length, retains at least 90% of the original allowance and fits more attempts. With the original result already saved and 75¢ available, it can allow **two scans at 33¢ each**. This is the 0.1.5 calculation. The earlier 0.1.3 automatic run also approved up to 66¢ and actually spent 30¢. [Budget adjustment][budget] · [Live run record][live]

</details>

<details>
<summary>When a saved result can be used again</summary>

Each result carries a fingerprint (SHA-256) of the exact submitted text. The app can reuse a result from the same workspace only for the same text and detector setting. It keeps the detector version Pangram originally reported. It checks for duplicate wording again after corrections, before scanning. A raw draft that was corrected last time can therefore reach the review step again. [Cache lookup][cache] · [Duplicate check][promotion]

For a new result, Pangram must report its version, a recognized document label, and all three shares (Human, AI-assisted and AI), each between 0 and 1. The returned text must match the submission when differences in whitespace are ignored. If a paid submission has an uncertain outcome, the app avoids submitting it again automatically. A saved task ID lets it ask for the existing result. [Response checks][response] · [Recovery][recover]

</details>

[defaults]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/frontend/src/App.vue#L168-L172
[loop]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L414-L462
[trace]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/tests/test_api.py#L478-L526
[rank]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/feedback.py#L8-L10
[promotion]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L560-L612
[response]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/pangram.py#L105-L120
[chunks]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/writer.py#L31-L92
[mixed]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/tests/test_api.py#L529-L570
[windows]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/feedback.py#L13-L59
[focused]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L504-L559
[schedule]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L459-L502
[hosted]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/writer.py#L301-L340
[mlx]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/writer.py#L392-L438
[quality]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/core.py#L176-L219
[edits]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/fidelity.py#L28-L101
[restore]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/source_restore.py#L38-L94
[restoretests]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/tests/test_source_restore.py
[editexample]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/tests/test_fidelity.py#L8-L25
[review]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/frontier.py#L148-L198
[rescore]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L325-L411
[downgrade]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/tests/test_frontier_jobs.py#L72-L88
[count]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/core.py#L38-L39
[price]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/pangram.py#L27-L37
[budget]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L114-L174
[submit]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L250-L277
[cache]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/store.py#L269-L275
[recover]: https://github.com/lolusername/Arche-writing/blob/8cbcb08deb4d8413ede5e868bc8cfce41852ff5d/backend/src/prose_lab/jobs.py#L644-L672
[live]: validation.md#automatic-rewrite-in-013
[failures]: validation.md#real-writing-failures-found-during-integration
[reviewrecord]: validation.md#optional-factual-review-in-014
[limits]: validation.md#what-still-needs-human-judgment-or-separate-validation
