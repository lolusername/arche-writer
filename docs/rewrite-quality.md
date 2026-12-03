# Reading the two rewrites again

## Automatic rewrites in 0.1.9

Each run started with one of the complete original files. Each original had already received an AI label from Pangram 4.1 earlier on December 2. In these runs, the app used the on-device Hemmingway model to write, check the meaning and choose what to send. Nobody edited the versions submitted to Pangram. [Earlier original scores](../examples/retest/pangram-results.json) · [Exact automatic submissions and scores](../examples/retest/0.1.9/pangram-results.json)

**Database passage.** The app wrote a full draft and restored the source’s opening definition on its second attempt. Pangram marked the entire submitted version **Human**. The scan cost **$0.30**. The opening repeats the point about rows and columns. The draft also says most other databases leave validation to the application. The source says their support varies. That stronger claim deserves an edit before anyone uses the draft to teach databases. [Original](../examples/sql-and-nosql-original.txt) · [Exact scored rewrite](../examples/retest/0.1.9/sql-2.txt)

**Philosophy passage, first run.** The app preserved all nine citation links. It restored short passages during review, then submitted the whole essay on its fourth attempt. Pangram labeled it **AI**, with **15.5%** of the text marked Human. The scan cost **$0.55**. The discussion of competition still asks whether its prevalence gives a reason to maximize it. Elsewhere the rewrite calls Newton a “devout Christian” where the source says he was religious, and turns Hume’s difficulty justifying induction into “we can never justify” it. [Original](../examples/secularism-and-science-original.txt) · [Exact scored rewrite](../examples/retest/0.1.9/philosophy-1.txt)

**Philosophy passage, second run.** The same original went through the automatic workflow with a 55¢ limit. A repaired draft came to 1,001 words, just over the 1,000-word allowance. The app kept it and tried again. On attempt three it submitted a 987-word rewrite. The surveillance example now opens the essay and remains hypothetical. All nine citation links survived. The competition paragraph still says that maximizing competition requires a further argument about value. The final paragraph lost an attribution to naturalists, which makes a position they held sound like the author’s own view. Pangram labeled the full essay **AI**, with **12.4%** marked Human. The scan cost **$0.45**. [Read the exact shorter rewrite](../examples/retest/0.1.9/philosophy-2.txt)

The three new scans cost **$1.30**. Together with the seven earlier scans below, the December 2 retest cost **$4.05** in Pangram charges. The writer ran on the Mac. The database passage reached Human automatically. The philosophy passage reached Human in the earlier editor-assisted experiment, and both new automatic submissions received AI.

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
