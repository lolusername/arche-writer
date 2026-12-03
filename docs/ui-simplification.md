# Using the writing interface

The editor opens with **Rewrite until Human** selected. This action asks a writer to revise your passage and Pangram to classify the result. To check a passage once or get one rewrite, open **Change action**. [Illustrated walkthrough](../README.md#your-first-pangram-run)

| Action | What happens after approval | Accounts it uses |
| --- | --- | --- |
| **Rewrite until Human** | The app can check the original first, then rewrite and check eligible drafts until it reaches a stopping condition. | Pangram and the selected writer |
| **Check** | Pangram classifies the selected text. The app can reuse a saved result for identical text and the selected detector. | Pangram |
| **Rewrite** | The writer produces one draft and the app saves the result beside the source. | The selected writer |

An on-device writer uses the downloaded model. An online writer receives the text and can charge for writing and checking it. Saving, reopening and exporting a document work without connecting a service.

## Before a run

1. Paste your passage under **Add text**, or import a file. Check that the imported words and formatting are what you expect. **Document title** lets you name the document.
2. Connect the services shown for your action. On Mac, saving the Pangram key and saving an online writer key are separate choices.
3. For a Pangram run, enter a scan budget. Under **More options**, the automatic action lets you choose whether to check the original first and how many rewrite attempts to allow. The initial settings are $2, an original check and up to five attempts.
4. Open the preview. Check the saved source, the maximum scans and the amount you are approving. If your budget covers a slightly shorter draft, open **Estimate details** to see its word limit. The writer tries to fit the entire passage into that space. A smaller budget may cover only the original. For a rewrite without a scan, **Review rewrite** opens the writing confirmation. Hosted writing and review charges are billed separately from the Pangram budget.

## What happens to a draft

The app compares an eligible rewrite with the original and checks for changes to details such as numbers and links. For longer drafts, it can make a limited number of extra comparisons to trace changed passages to the source. An unclear answer from the reviewer is saved under **Review notes**. The automatic action can still send the draft to Pangram. These checks can miss a change in meaning. [How source checks work](methodology.md)

If a check blocks a draft, the draft stays in the document with review notes. If the reviewer identifies a change in meaning and points to the exact wording, the app can restore a few passages from the starting text, then check the whole repaired draft. It can also try a different whole-passage rewrite. After a Mixed score, another attempt can focus on a paragraph Pangram flagged. When a draft is eligible, Pangram checks the **whole version**, including the text around any edit.

A run stops when Pangram returns **Human**, the approved budget or attempt limit is reached, or a request cannot proceed. **Results** records the reason. A Human label describes Pangram’s judgment of those words. Compare the original and rewrite yourself before using the text.

## Find and export a version

A completed automatic run opens on its highest-ranked scored version when it has one. **All attempts & activity** keeps earlier attempts, including a rewrite whose score got worse. A separate factual review can produce its own version and score. [How results are ranked](rewrite-rules.md)

Open **Saved documents** to return to a document. Under **Versions & export**, choose the version you want as the working copy. Use **Export working version** to download it as Word, plain text or Markdown. Saving a later version keeps the earlier text available.

## Interface references

The editor shows setup and costs where they are needed, puts less common choices under **More options**, and allows pasted API keys. The following references inform those choices. [Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/) · [GOV.UK question pages](https://design-system.service.gov.uk/patterns/question-pages/) · [W3C accessible authentication](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)
