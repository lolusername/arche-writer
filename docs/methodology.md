# How arche-writer works

Hemmingway, the default writer, revises a passage. Pangram, the detector, reads a complete version and labels it **Human**, **Mixed**, or **AI**. Choose **Check** to see what Pangram says about your text as it stands. Choose **Rewrite until Human** to let the app try other versions.

## What happens when I start a run?

Paste a passage or upload a file. The app counts the words and shows what it expects each check to cost. The default budget is **$2 for Pangram**, with up to **five rewrite attempts**. You approve the limit before the run starts. The downloaded writer runs on your Mac. An online writer can charge separately.

By default, Pangram checks your starting passage first. A Human label ends the run. An exact match for a saved scan with the same detector setting can be reused.

## How does the writer revise a passage?

For a new document, the first attempt covers the entire passage. The usual instruction for ordinary prose begins “Humanize the following text.” The writer can work on long passages in sections. If your budget will only cover a shorter draft, the instruction includes a word limit.

For another attempt, the app can change the instruction. It might ask the writer to open with an example already in the source, or to explain the argument in more direct sentences.

## How does the app check the meaning?

The app looks for details it can match, such as numbers and web addresses. The writer then reads the draft alongside the source. A proposed correction must identify the words to replace and quote the source passage that supports the change. The writer checks the corrected wording again. For longer drafts, it can also trace individual claims back to the source.

A concrete change of meaning can block a scan. If it affects a small part of a draft, the app can put the original wording back there and check the repaired version. An inconclusive review can leave a warning and still allow a scan. **Review notes** shows what the writer found. The same model writes and reviews, so it can overlook its own mistakes.

## How does Pangram’s feedback change the next attempt?

Suppose Pangram labels a draft Mixed. Its response can show which passages it marked AI or AI-assisted. The local writer can work on up to two paragraphs with the largest share flagged. It finds the corresponding passages in the source, makes notes on their claims and qualifications, and uses those notes to rewrite them. If one contains a suitable example, the writer can move it to the opening.

The app compares each changed paragraph with its source and checks that the other paragraphs kept their wording. Pangram then reads the **whole draft**, including the paragraphs the writer left alone.

## How do I read the result?

The app prefers Human over Mixed and Mixed over AI. Within the same label, a larger share marked Human wins. If that share is tied, the smaller share marked AI wins. A complete tie keeps the first result. A run stops on a Human label, when it reaches a limit, or when it cannot continue.

**Results** shows the strongest scored version. The percentage is the share of that text Pangram marked Human. **Compare with original** highlights changes from the version the writer revised. Read the passages side by side to see whether the meaning and emphasis still fit.

[Detailed rules and formulas](rewrite-rules.md) · [Illustrated walkthrough](../README.md#your-first-pangram-run)
