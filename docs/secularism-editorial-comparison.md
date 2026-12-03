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

## What did Codex write?

**The surveillance example moved from the end to the beginning.** Rewrite 4 began its last paragraph with “In a contemporary example a scientific investigation may find that a particular form of surveillance reduces crime in a society.” Codex wrote a new opening around that same hypothetical. “Suppose a city puts up surveillance cameras and a study finds that crime fell on the streets with cameras. Did the cameras bring crime down?” The new paragraph asks what the researchers counted as crime and what residents might give up in privacy.

**The ending gave the reader something to picture.** Rewrite 4 said, “Husserl's phenomenological inquiry asked how things appear in experience and become meaningful there.” Codex kept the first four sentences of that paragraph, then asked the reader to consider what an observer must do to record an observation, including how to “recognize it as the thing being studied”. It ended with “For Husserl, looking closely at that experience was itself a way of being rigorous.”

Pangram marked the first seven sentences of the new opening **AI**. It marked the opening’s last question and the entire ending **Human**. Both edits were in the same submission, so the scans cannot tell us how much either edit contributed on its own.

## Did the change to the ethics argument matter?

The original argues that finding competition in society tells us little about whether society should maximize it. Its final sentence leaves the choice of values open. The version labeled Human narrows that question to whether the benefits of **more** competition outweigh its costs.

On December 2, Codex restored the original sentence, “That conclusion needs a further argument about what is valuable.” Every other character stayed the same. Pangram labeled both complete essays **Human**, with **92.64%** before the correction and **92.61%** after. Restoring that distinction mattered to the argument and barely moved the detector score. [Corrected essay](../examples/retest/secularism-and-science-ethics-edit.txt) · [Scan records for the original, final and corrected essays](../examples/retest/pangram-results.json)
