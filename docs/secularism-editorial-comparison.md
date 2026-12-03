# How the secularism essay reached 92.6% on Pangram

On November 30, 2026, Pangram 4.1 labeled an AI-generated essay about philosophy **AI**. It later labeled an edited version **Human**, with 92.64% of the text marked Human. Both the prose and the editing involved AI. Hemmingway drafted passages on the Mac. Codex edited those drafts and wrote the final opening and part of the ending. [Original essay](../examples/secularism-and-science-original.txt) · [Version labeled Human](../examples/secularism-and-science-rewrite.txt)

## Which draft did the editor change?

| Complete essay submitted, in order | Pangram label | Share marked Human |
| --- | --- | ---: |
| Original | AI | 8.35% |
| Rewrite 1 | Mixed | 54.30% |
| Rewrite 2 | Mixed | 68.23% |
| Rewrite 3 | Mixed | 70.88% |
| Rewrite 4 | Mixed | 87.48% |
| Rewrite 5, one ending for Rewrite 4 | Mixed | 82.69% |
| Final version, a different edit of Rewrite 4 | Human | 92.64% |

Rewrite 4 was the starting point for **both** of the last two submissions. For Rewrite 5, Hemmingway drafted a different ending and Codex edited it. For the final version, Codex went back to Rewrite 4. Its first nine paragraphs became paragraphs two through ten, word for word. All nine citations stayed with their topics. The two edits together raised the Human share by 5.16 percentage points from Rewrite 4. [Read Rewrite 4](../examples/retest/secularism-and-science-editorial-parent.txt)

## What happened before the 87.48% draft?

Codex first cleaned up the pasted formatting, fixed the stray `(sec` at the beginning, and set the nine citations aside while Hemmingway rewrote the paragraphs. It put the references back with their claims. The first model draft blurred the distinction between secularism and secularization and put quotation marks around a paraphrase of Hume. Codex corrected both before submitting Rewrite 1. That first edited version received 54.30%. The study did not score the raw model draft.

The next attempts largely revised the back of the essay. For Rewrite 4, Hemmingway rewrote the last four source paragraphs. Codex restored their paragraph breaks and corrected the account of Husserl before submitting the full essay. By the time Codex wrote the final opening and ending, the earlier changes had already taken the score to 87.48%.

## What did Codex write in the last edit?

**The surveillance example moved from the end to the beginning.** Rewrite 4 began its last paragraph with “In a contemporary example a scientific investigation may find that a particular form of surveillance reduces crime in a society.” Codex wrote a new opening around that same hypothetical. “Suppose a city puts up surveillance cameras and a study finds that crime fell on the streets with cameras. Did the cameras bring crime down?” The new paragraph asks what the researchers counted as crime and what residents might give up in privacy.

**The ending gave the reader something to picture.** Rewrite 4 said, “Husserl's phenomenological inquiry asked how things appear in experience and become meaningful there.” Codex kept the first four sentences of that paragraph, then asked the reader to consider what an observer must do to record an observation, including how to “recognize it as the thing being studied”. It ended with “For Husserl, looking closely at that experience was itself a way of being rigorous.”

Pangram marked the first seven sentences of the new opening **AI**. It marked the opening’s last question and the entire ending **Human**. Both edits were in the same submission, so the scans cannot tell us how much either edit contributed on its own.

## Did the change to the ethics argument matter?

The original argues that finding competition in society tells us little about whether society should maximize it. Its final sentence leaves the choice of values open. The version labeled Human narrows that question to whether the benefits of **more** competition outweigh its costs.

On December 2, Codex restored the original sentence, “That conclusion needs a further argument about what is valuable.” Every other character stayed the same. Pangram labeled both complete essays **Human**, with **92.64%** before the correction and **92.61%** after. Restoring that distinction mattered to the argument and barely moved the detector score. [Corrected essay](../examples/retest/secularism-and-science-ethics-edit.txt) · [Scan records for the original, final and corrected essays](../examples/retest/pangram-results.json)

## Could the on-device writer make the next edit?

Starting from the **87.48% Mixed draft**, a development version of arche-writer produced a new version using Hemmingway on the Mac. Pangram 4.1 labeled it **Human**, with **96.83%** of the text marked Human. The run cost **55¢**. The local model received the earlier Mixed draft and the original essay. The opening and ending Codex wrote for the historical winner were never supplied to it. [Exact 1,141-word local revision](../examples/retest/local-editorial/mixed-01.txt)

![The saved 1,141-word rewrite in arche-writer, labeled Human by Pangram 4.1 with 96.8% marked Human.](images/secularism-local-result.png)

The first local attempt edited the two flagged paragraphs and was held for review. The second attempt worked on the whole essay, moved the surveillance case from the end to the opening, and asked three questions about causation, the definitions of crime and safety, and privacy. Four paragraphs kept the earlier wording exactly. This second attempt produced the Human result.

The result has a substantive problem. The original distinguishes **secularism**, a question about the authority of religion, from **secularization**, the historical process through which that authority changes. The local draft says both terms concern “where religion ought to be in institutions and public discourse.” That turns a historical description into a claim about what ought to happen. Pangram still labeled the essay Human. [Original essay](../examples/secularism-and-science-original.txt) · [Complete scan records](../examples/retest/local-editorial/pangram-results.json)

For a separate local edit, Codex selected the paragraph with those two definitions. Given the original and a general instruction to preserve the meaning of each term, Hemmingway wrote, “Secularism is about the role of religion in institutions and public discourse. Secularization is the process by which that role changes.” The other ten paragraphs and all nine references stayed unchanged. This corrected version has no Pangram score. [Read the corrected version](../examples/retest/local-editorial/definitions-repaired-unscanned.txt)


## What happened with a draft that Codex had never edited?

The local app had previously produced a full 1,169-word rewrite that Pangram labeled **Mixed**, with **28.85%** marked Human. A new run used that draft and its saved result. Hemmingway changed one paragraph about moral obligations. The other ten paragraphs retained their wording and order. Pangram labeled the new 1,177-word essay **Mixed**, with **46.51%** marked Human. This scan cost **55¢**. [Earlier automatic draft](../examples/retest/secularism-followup/rewrite-02.txt) · [Exact later revision](../examples/retest/local-editorial/automatic-01.txt)

The rewrite says “learning that competition is common in nature does not answer the question of whether or not we ought to maximize competition in society.” Hume’s point about the gap between a fact and a moral judgment survives. The words “in nature” give the example a setting the original left open.

Both this comparison and the 96.83% result used saved versions with their original formatting. The newer app also tested the visible prose from a fresh import of the supplied essay. Pangram labeled that unedited 967-word text **AI**, with less than 0.01% marked Human. [Starting scores and plain-text trials](rewrite-quality.md#what-happened-when-the-formatting-was-removed)
