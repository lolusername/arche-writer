# Reading the two rewrites again

## What happened when the formatting was removed?

The same Astra 6.2 essay about secularism and science has two starting scores. The older check included the pasted Markdown, URLs behind the citation labels and backslashes at line breaks. The updated app imported the very same file and sent its visible text to Pangram. Hemmingway had not rewritten a word in either starting version.

| What Pangram 4.1 received | App word count | Label | Share marked Human |
| --- | ---: | --- | ---: |
| [Original upload with Markdown](../examples/secularism-and-science-original.txt) | 1,055 | AI | 8.35% |
| [Visible text from the same upload](../examples/retest/local-editorial/plain-starting-text.txt) | 967 | AI | Less than 0.01% |

The plain-text check cost **50¢**. You can see what the app removed by looking at the reference to medieval philosophy. The upload contains the Stanford Encyclopedia link in Markdown. The clean version keeps the visible label, `plato.stanford.edu`. The stray `(sec` before the first word survives in both versions. [Full results for these trials](../examples/retest/local-editorial/pangram-results.json)

## What did the local writer do with earlier drafts?

Two starting drafts had already received **Mixed** from Pangram. The historical one included Codex edits. The other came entirely from local Hemmingway and the app's automatic checks. Each kept its earlier formatting for this comparison.

| Starting draft | What the next paid check found | Charge |
| --- | --- | ---: |
| [87.48% Human, previously edited with Codex](../examples/retest/secularism-and-science-editorial-parent.txt) | **Human**, 96.83%. Hemmingway moved the hypothetical surveillance study to the opening. [Read the local rewrite](../examples/retest/local-editorial/mixed-01.txt) | 55¢ |
| [28.85% Human, earlier automatic rewrite](../examples/retest/secularism-followup/rewrite-02.txt) | **Mixed**, 46.51%. Hemmingway revised the paragraph on ethics. The other ten stayed word for word. [Read the local rewrite](../examples/retest/local-editorial/automatic-01.txt) | 55¢ |

The ethics paragraph still explains why evidence that competition is common cannot, by itself, justify encouraging more of it. The new version adds “in nature” where the original simply says competition is common. The higher-scoring surveillance rewrite introduced a different error in its definition of secularization. [Compare those definitions](secularism-editorial-comparison.md#could-the-on-device-writer-make-the-next-edit)

## The secularism essay

**December 2 checks using the formatted file.** The full Astra 6.2 original received **AI** from Pangram 4.1, with **8.3%** of the text marked Human. A December 2 follow-up started from that same file with a separate $4 scan budget. The writing models ran on a Mac. For each paid check, the app sent the full draft to Pangram. The percentages below give the share of that draft Pangram marked Human. [Read the original](../examples/secularism-and-science-original.txt) · [Original scan record](../examples/retest/pangram-results.json)

**Seven full drafts cost $3.85.** Pangram labeled two Mixed and five AI. The best score came from editing the passages Pangram had flagged. It marked 32.8% of that version Human. The remaining 15¢ could not cover another full-essay scan.

**What the released app did.** In a five-attempt run, the third attempt restored a passage from the source and sent the whole 1,169-word draft to Pangram. It received **Mixed**. Attempts four and five were saved locally after the reviewer flagged changes of meaning. This run used one paid scan. The result below is from the saved document. “Rewrite 10” counts drafts across earlier runs on the same document.

![Pangram 4.1 marked the saved 1,169-word philosophy draft Mixed, with 28.8% of its text marked Human.](images/secularism-mixed.png)

**What happened to the argument?** The original says “discovering that competition is common does not establish that society should maximize competition.” The Mixed draft says “learning that competition is ubiquitous does not tell us that we ought to maximize competition.” Both leave open the question of what is valuable. [Read the complete Mixed draft](../examples/retest/secularism-followup/rewrite-02.txt)

| Full version sent to Pangram | Words counted by the app | Label | Share marked Human | Charge |
| --- | ---: | --- | ---: | ---: |
| [Hemmingway whole-essay experiment](../examples/retest/secularism-followup/rewrite-01.txt) | 1,162 | **AI** | 18.4% | $0.55 |
| [Released app, first run](../examples/retest/secularism-followup/rewrite-02.txt) | 1,169 | **Mixed** | 28.8% | $0.55 |
| [Local Qwen rewrite in the released app](../examples/retest/secularism-followup/rewrite-03.txt) | 1,129 | **AI** | 11.3% | $0.55 |
| [Local Hemmingway edit using Pangram feedback](../examples/retest/secularism-followup/rewrite-04.txt) | 1,368 | **Mixed** | 32.8% | $0.65 |
| [Released app, another run from the original](../examples/retest/secularism-followup/rewrite-05.txt) | 1,156 | **AI** | 5.6% | $0.55 |
| [Local Qwen essay written from notes](../examples/retest/secularism-followup/rewrite-06.txt) | 1,113 | **AI** | 3.6% | $0.55 |
| [Local Hemmingway edit close to the original](../examples/retest/secularism-followup/rewrite-07.txt) | 992 | **AI** | 9.0% | $0.45 |

Starting the released app again from the same original produced a 1,156-word draft scored **AI** (5.6% marked Human). Continuing from the saved Mixed draft was a separate run. One proposed version failed a check against its source, another exceeded the approved length, and neither was sent for a paid scan.

A separate experiment took the 28.8% Mixed draft and kept the twelve spans Pangram had marked Human. Hemmingway rewrote flagged prose using the corresponding paragraphs of the original. On a new scan, Pangram marked 32.8% of the full essay Human and kept the label **Mixed**. The rewrite adds an assertion that theistic, atheistic and agnostic views of faith and reason still compete today. The source gives no such claim.

**The same sentence received two different labels.** Pangram marked “The scientific method consists of observation, modeling, experimentation and testing.” **Human Written** in the first Mixed draft. The sentence stayed exactly the same in the next experiment. This time Pangram grouped it with the preceding sentences and labeled that longer passage **AI-Generated**.

That happened elsewhere in the essay, too. Of the twelve passages originally marked Human and copied word for word, seven fell entirely inside passages now marked AI, four stayed entirely inside passages marked Human, and one crossed both labels. Pangram read the full draft each time. [Compare the twelve passages in both drafts](../examples/retest/secularism-followup/preserved-passages.json)

The whole-essay experiment gave Hemmingway all eleven source paragraphs in one writing request, then reattached the references. The Qwen comparison used another local model through the app’s compatible writer connection. [Exact texts, methods, receipts and charges](../examples/retest/secularism-followup/pangram-results.json)

In the notes experiment, Qwen first summarized the original, then wrote a new essay from those notes. It revised that essay with the original in view. The rewrite opens with the hypothetical surveillance study and keeps all nine source links. It replaces the concrete example about competition with a more abstract claim about optimizing a trait. Pangram labeled the full draft **AI**, with 3.6% marked Human. [Read the essay written from notes](../examples/retest/secularism-followup/rewrite-06.txt)

The last paid version stayed closest to the source. Eight of the eleven paragraphs kept the original wording. Hemmingway shortened the passage about Hume and Kant while keeping its point that philosophy can ask what scientific reasoning takes for granted. The app’s meaning check was inconclusive. Pangram labeled the essay **AI**, with 9.0% marked Human, close to the original’s 8.3%. [Read the 992-word version](../examples/retest/secularism-followup/rewrite-07.txt)

Three other drafts came from a local Llama 3.3 70B model. One dropped the competition example, one repeated nearly every original sentence word for word, and one gave experiments the role the source assigns to formal proof. None went to Pangram or incurred a scan charge.

## Automatic rewrites in 0.1.9

Each run started with one of the complete original files. Each original had already received an AI label from Pangram 4.1 earlier on December 2. In these runs, the app used the on-device Hemmingway model to write, check the meaning and choose what to send. Nobody edited the versions submitted to Pangram. [Earlier original scores](../examples/retest/pangram-results.json) · [Exact automatic submissions and scores](../examples/retest/0.1.9/pangram-results.json)

**Database passage.** The first draft added the title “SQL vs NoSQL databases (Part 1).” The code flagged the new number, and the local writing model flagged the unsupported title. The passage it flagged included the next sentence, which misleadingly suggested that “SQL” means “relational database.” On attempt two the app copied back the source’s opening sentence. In doing so it also fixed the definition.

Pangram marked the entire submitted version **Human**. The scan cost **$0.30**. The opening repeats the point about rows and columns. The draft also says most other databases leave validation to the application. The source says their support varies. That stronger claim deserves an edit before anyone uses the draft to teach databases. [Original](../examples/sql-and-nosql-original.txt) · [Exact scored rewrite](../examples/retest/0.1.9/sql-2.txt)

**Philosophy passage, first run.** The app preserved all nine citation links. It restored short passages during review, then submitted the whole essay on its fourth attempt. Pangram labeled it **AI**, with **15.5%** of the text marked Human. The scan cost **$0.55**. The discussion of competition still asks whether its prevalence gives a reason to maximize it. Elsewhere the rewrite calls Newton a “devout Christian” where the source says he was religious, and turns Hume’s difficulty justifying induction into “we can never justify” it. [Original](../examples/secularism-and-science-original.txt) · [Exact scored rewrite](../examples/retest/0.1.9/philosophy-1.txt)

**Philosophy passage, second run.** The same original went through the automatic workflow with a 55¢ limit. A repaired draft came to 1,001 words, just over the 1,000-word allowance. The app kept it and tried again. On attempt three it submitted a 987-word rewrite. The surveillance example now opens the essay and remains hypothetical. All nine citation links survived. The competition paragraph still says that maximizing competition requires a further argument about value. The final paragraph lost an attribution to naturalists, which makes a position they held sound like the author’s own view. Pangram labeled the full essay **AI**, with **12.4%** marked Human. The scan cost **$0.45**. [Read the exact shorter rewrite](../examples/retest/0.1.9/philosophy-2.txt)

These three scans cost **$1.30**. Together with the seven earlier scans below, the first December 2 retest cost **$4.05** in Pangram charges. The writer ran on the Mac. In that first retest, the database passage reached Human automatically. Both automatic philosophy rewrites received AI. The earlier editor-assisted philosophy rewrite received Human.

## The four saved files

On December 2, 2026, arche-writer sent both complete Astra 6.2 originals and both earlier, editor-assisted rewrites to Pangram again. Each submission used the exact saved file, including its formatting. All four received fresh results from Pangram 4.1.

| Passage | Original | Earlier rewrite | Cost for the pair |
| --- | --- | --- | ---: |
| SQL and NoSQL | AI | Human (100% marked Human) | $0.50 |
| Secularism, science and philosophy | AI | Human (92.6% marked Human) | $1.05 |

All four labels matched the November 30 study. The four scans cost **$1.55** in measured account charges. Rechecking a finished rewrite answers whether Pangram gives those same words the same label today. Running the writer again asks whether it can produce another faithful rewrite. [Exact file hashes, detector fractions and charges](../examples/retest/pangram-results.json) · [Earlier study](validation.md#two-passage-study)

## Starting the writer again in 0.1.8

These runs started with the two complete original files. Hemmingway generated each draft on an Apple Silicon Mac. The app checked each draft against its source before requesting a scan. Codex also read new wording before allowing a paid request during this retest. The writer and its meaning checks ran locally.

**Database passage.** The first draft expanded from 301 to 572 words by the app’s word count. It introduced products such as Neo4j and claimed a student’s courses could be fetched in one or two requests. The source gives no such count. The final run’s 22¢ budget limited the candidate to the original length, so that draft was retained without a scan. In a separate check with the length restriction removed, the model also blocked the draft for adding a promise that the same rules could be used without changes or duplication.

The second attempt changed the opening definition. It retained the examples PostgreSQL and MySQL and kept the rest of the passage byte for byte. Pangram labeled this 300-word draft **AI**. The fresh scan cost **$0.15**. The final software reproduced the exact wording and reused that receipt. [Automatic database rewrite](../examples/retest/sql-and-nosql-automatic-1.txt) · [Expanded draft used in the regression check](../qa/fidelity-sql-expanded.txt)

**Philosophy passage.** The on-device writer had five attempts and room for one paid rewrite scan. The first draft lost all nine citation links. The second changed what philosophy *did* into what it *could* do, and the comparison ended without a usable verdict. Neither went to Pangram. Attempts three and four returned the original wording and used no scan. The fifth draft made a small, readable edit: “how closely philosophy should resemble science” became “how closely philosophy ought to model itself on science.” It preserved the competition paragraph and all nine citations. Pangram labeled the full rewrite **AI**, with 8.34% marked Human. The scan cost **$0.50**. The original scored slightly higher, so the app kept it as the best result. [Automatic philosophy rewrite](../examples/retest/secularism-and-science-automatic-1.txt)

Both automatic rewrites from **version 0.1.8** scored AI. The earlier editor-assisted rewrites both scored Human again. Across all seven fresh scans, including the one-sentence ethics correction below, the observed charge was **$2.75**. Local writing and source comparisons incurred no writer API fees.

## Where the old wording rules lived

Version 0.1.7 could change a sentence *after* the writing model had accepted it. One rule looked for “the ‘…’ part of … means …” and could replace the whole sentence with a definition from the source. A second rule could cut off a clause beginning “whereas most other” or “whereas all other.” It looked elsewhere in the document for words such as “vary,” “half,” or “percent.” It compared some words by their first six letters. An unrelated use of “half” could therefore change what happened to a sentence several paragraphs away. [Old patterns and vocabulary](https://github.com/lolusername/arche-writer/blob/e723c8f5ffd0751bf00ef7f544b41c5b44c47497/backend/src/prose_lab/source_restore.py#L8-L35) · [Old replacement and deletion rules](https://github.com/lolusername/arche-writer/blob/e723c8f5ffd0751bf00ef7f544b41c5b44c47497/backend/src/prose_lab/source_restore.py#L54-L85)

Those rules have been removed. Consider a source that says eight of nine library branches close at weekends. “Most other branches close” follows from that count. The same wording in a passage about museums that gives no count or comparison would introduce a claim. The reader needs to consider the evidence in each passage. [Local model test cases](../qa/fidelity-cases.json)

## Why the philosophy sentence mattered

The original asks whether a common practice ought to be **maximized**. It says that requires an argument about what is valuable. The earlier rewrite says the benefits of **more** competition would need to outweigh its costs. A person could favor a little more competition and oppose maximizing it. The rewrite also supplies a particular way of judging value that the author left open. Its English makes sense, but it changes the argument. To test that one change, Codex restored the original final sentence and kept every other character of the earlier rewrite the same. Pangram again labeled the full passage **Human** (92.61% marked Human, compared with 92.64% before). That additional scan cost $0.55. The original and the historical rewrite are both preserved. [Rewrite with the one-sentence correction](../examples/retest/secularism-and-science-ethics-edit.txt) [Original philosophy passage](../examples/secularism-and-science-original.txt) · [Earlier rewrite](../examples/secularism-and-science-rewrite.txt)

## How the meaning checks performed

Fourteen short comparisons were run through the real on-device reviewer. Nine drafts contained a known change in meaning. The reviewer repaired seven, blocked one with evidence, and withheld one because it could not substantiate a correction. Of five faithful drafts, four passed unchanged. The reviewer rejected “requests can arrive by post or email” even though the source said requests were accepted by post or email.

Whole documents make a harder test. In a changed philosophy opening, “what philosophy studied” became what it *could* investigate, and its actual operation became how it *could* function. Two readings of the whole document accepted the rewrite. In a closer comparison, the model described the distinction between fact and possibility, then repeated itself until its response was incomplete. The app withheld the draft. Three faithful long controls were also withheld after inconclusive reviews. One SQL paraphrase was withheld because the reviewer attributed words to the original that were absent. These are designed comparisons, including examples used during development. They illustrate specific successes and failures and do not give an accuracy rate for unfamiliar writing. [Reproducible cases](../qa/fidelity-cases.json) · [Run the on-device checks](development.md#check-the-actual-writing-model)

## A mistake the Mac app let through

A separate note in the packaged Mac app said that some library volumes had “loose bindings.” The rewrite said they were “bound with elastic or string.” The original names no materials. Both automatic readings passed that draft and the app saved it. No Pangram scan was requested for that note. This is the kind of plausible invention to look for when comparing versions.
