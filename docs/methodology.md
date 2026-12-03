# How arche-writer works

**Rewrite until Human** asks two different questions about a passage. The writer, Hemmingway by default, tries to express the same ideas in different words. The detector, Pangram, reads each version sent to it and assigns a label. Here’s what happens to a passage you paste into the app.

## 1. Start with a passage and a budget

The app turns formatting into ordinary text. A heading such as `## Library hours` becomes “Library hours.” A link contributes its visible words, and a web address written out in a sentence stays in the text. Code inside backticks keeps its contents, including punctuation. You can recover the file you uploaded with **Download original**.

The word count and cost preview use this plain text. By default the app asks Pangram to check it first. If Pangram says **Human**, the run ends there. If the app already has a result for precisely that text and detector setting, it can show the saved result.

The opening settings allow up to **five rewrite attempts** and **$2 for Pangram checks**. The preview shows how many checks your budget covers before you approve them. If the budget covers only a slightly shorter draft, the app asks for a more concise version of the entire passage. Only drafts within the approved word limit can be sent. An online writer can charge separately. The on-device writer runs on your Mac.

## 2. Rewrite the passage

For a new original, the first attempt covers the whole passage. With the usual length allowance, the first prompt for ordinary prose begins “Humanize the following text” and includes the passage itself. Longer pieces can be written in sections.

Hemmingway works from the same plain text you can export. If it adds formatting of its own, the app strips that formatting before it checks the rewrite. For example, a newly italicized book title keeps its words.

## 3. Compare the rewrite with the starting text

The app checks details it can count or match, including numbers and web addresses present in the text. The same model that wrote the draft also gets a separate instruction to compare it with the original. It reads the two passages side by side for changes in meaning. A proposed correction has to identify the words to replace and quote the source that supports the change. The writer then compares the result with the starting passage again. For longer drafts it can also look up individual claims in the source.

A missing web address or a specific change of meaning can block a scan. If the writer pinpoints a small difference, the app can restore the original sentence and check the repaired draft. If the reviewer gives an answer the app cannot interpret or match to the text, the automatic run can still scan the draft. Open **Review notes** to see that uncertainty. Both readings use the same writer, so they can miss the same mistake.

## 4. Use the score to pick another draft

Pangram scores the **whole version**. The app prefers **Human**, then **Mixed**, then **AI**. Within a label, it prefers a larger share marked Human, then a smaller share marked AI. An exact tie keeps the earlier version.

If one rewrite gets Mixed and the next gets AI, both stay in the document. With the local writer, the app can return to the Mixed version and select up to two paragraphs where Pangram marked the largest share of prose AI. It finds the corresponding passages in the author's source. Hemmingway makes notes about the argument, then writes from those notes. If one selected paragraph contains an example that makes sense on its own, the writer can move it to the opening.

The app checks each changed paragraph against its source and checks the rest of the text against the saved version, including visible web addresses. A manual edit you saved becomes the source for later rewrites on that branch. If you reopen a saved Mixed rewrite, this editing pass can run immediately.

For a whole-passage retry, the app can change the prompt. One built-in instruction asks the writer to open with an example already in the source. Another asks for direct, economical sentences. If the previous problem was a specific change of meaning, the app can instead copy the original wording back into that part of the draft.

## 5. Read the result

Scores stay with the exact text Pangram read. If you open an older version that still contains Markdown, the app saves a separate plain-text copy for the next run. The old version and its result remain available in the history.

The run stops at a Human label, the approved spending or attempt limit, or a failure that prevents it from continuing. **Results** shows the strongest scored version available. **Compare with original** highlights changes from the version used to make that rewrite. A Human label is Pangram’s judgment about those words. Read the draft alongside your starting text before using it.

[Detailed rules and formulas](rewrite-rules.md) · [Illustrated walkthrough](../README.md#your-first-pangram-run)
