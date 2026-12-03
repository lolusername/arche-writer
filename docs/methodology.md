# How arche-writer works

**Rewrite until Human** asks two different questions about a passage. The writer, Hemmingway by default, tries to express the same ideas in different words. The detector, Pangram, reads each version sent to it and assigns a label. Here’s what happens to a passage you paste into the app.

## 1. Start with a passage and a budget

The app keeps the words you started with. By default it asks Pangram to check them first. If Pangram says **Human**, the run ends there. If the app already has a result for precisely that text and detector setting, it can show the saved result.

The opening settings allow up to **five rewrite attempts** and **$2 for Pangram checks**. The preview shows how many checks your budget covers before you approve them. If the budget covers only a slightly shorter draft, the app asks for a more concise version of the entire passage. Only drafts within the approved word limit can be sent. An online writer can charge separately. The on-device writer runs on your Mac.

## 2. Rewrite the passage

The first attempt covers the whole passage. For a short piece of ordinary prose, Hemmingway gets the text with a short instruction to rewrite it. Longer pieces can be written in sections.

Suppose an essay ends its paragraphs with source links. The app can set those references aside and put each one back after the paragraph it belongs to. For this kind of text, the on-device writer can work on two neighboring sentences at a time. If a sentence pair comes back incomplete or changes a number, the app can keep the original wording for that pair.

## 3. Compare the rewrite with the starting text

The app checks details it can count or match, including numbers and link destinations. The writer also reads for meaning. A proposed correction has to identify the words to replace and quote the source that supports the change. The writer then compares the result with the starting passage again. For longer drafts it can also look up individual claims in the source.

A missing link or a specific change of meaning can block a scan. If the writer pinpoints a small difference, the app can restore the original sentence and check the repaired draft. If the reviewer gives an answer the app cannot interpret or match to the text, the automatic run can still scan the draft. Open **Review notes** to see that uncertainty. Both readings use the same writer, so they can miss the same mistake.

## 4. Use the score to pick another draft

Pangram scores the **whole version**. The app prefers **Human**, then **Mixed**, then **AI**. Within a label, it prefers a larger share marked Human, then a smaller share marked AI. An exact tie keeps the earlier version.

For example, if one rewrite gets Mixed and the next gets AI, both stay in the document. The next attempt can return to the Mixed version and revise a paragraph Pangram flagged. The app can also try a different approach to the whole piece, such as opening with an example already in the source.

## 5. Read the result

The run stops at a Human label, the approved spending or attempt limit, or a failure that prevents it from continuing. **Results** shows the strongest scored version available. **Compare with original** highlights changes from the version used to make that rewrite. A Human label is Pangram’s judgment about those words. Read the draft alongside your starting text before using it.

[Detailed rules and formulas](rewrite-rules.md) · [Illustrated walkthrough](../README.md#your-first-pangram-run)
