# Methodology — how arche-writer works

When you choose **Rewrite until Human**, two tools take turns. **Hemmingway** writes. **Pangram** reads the versions submitted for a scan and labels them **Human**, **Mixed**, or **AI**. The app uses each result to decide what to try next.

## 1. Check the starting passage

The app saves the passage you chose. With the default settings, Pangram checks it first. If it gets **Human**, the app stops. If the app already has a result for those exact words and detector setting, it reuses that result.

You approve the cost before a paid scan. The default is a **$2 scan budget** and **up to five rewrite attempts**. The app allows for longer drafts when estimating how many scans fit. An online writer charges separately.

## 2. Write a draft and check its meaning

Hemmingway’s first rewrite covers the whole passage. The app checks details such as numbers, links, and headings against the starting version. The writer compares the draft with the starting passage. To correct a claim, it must point to words in the original. The same writer then gets a fresh comparison. For a longer rewrite, it can also be asked to identify which part of the source supports a changed passage. A draft with an unresolved problem stays in your history and skips the paid scan.

## 3. Choose which draft to build on

Pangram reads the **whole draft**, even when only one paragraph changed. The app prefers **Human**, then **Mixed**, then **AI**. For two drafts with the same label, the larger share marked Human wins. If those shares match, the smaller share marked AI wins. An exact tie keeps the earlier draft.

For example, suppose a rewrite gets **Mixed** and the next gets **AI**. The app saves both and goes back to the Mixed draft for its next edit.

## 4. Decide what to change next

After a **Mixed** result, the app can use Pangram’s markings to pick a paragraph. It starts with the paragraph with the largest share of text flagged and keeps the surrounding words fixed. It can also try a different approach to the whole passage, such as moving an existing example to the opening. If a draft changes the meaning or loses an important detail, the next attempt can take a smaller step. The writer edits one sentence from the current best version and leaves the surrounding text in place. If that edit passes review, Pangram still checks the whole document. With the on-device writer, a rejected draft uses one writing attempt and leaves the scan allowance available for the next draft.

## 5. Read the result

The run ends when Pangram labels a version **Human** or the approved attempts run out. **Results** shows the highest-scoring version available. A result of **92% Human** means Pangram marked 92% of that passage as Human. To see exactly what a rewrite changed from its previous draft, choose **Compare with original**.

[Exact rules and formulas](rewrite-rules.md) · [Illustrated walkthrough](../README.md#your-first-pangram-run)
