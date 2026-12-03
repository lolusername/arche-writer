# Validation and limits

## arche-writer 0.1.10

The Mac app opened from its disk image, used the installed Hemmingway model to rewrite a short note and exported both versions to Word. In a separate offline check, the packaged writer used the original secularism essay and the saved feedback on a previous rewrite. It changed one of the two selected paragraphs and kept the other ten paragraphs exactly as saved. That particular draft has no Pangram score. [Read the essay used for this check](../examples/retest/secularism-followup/rewrite-02.txt)

Upgrading from 0.1.9 preserved both versions of a saved document and their Word exports on a Mac, in AMD64 and ARM64 Linux containers, and under Wine for Windows. A physical Chromebook and a native Windows desktop still need a first-launch check. The four installers inside the sharing kit matched the standalone downloads byte for byte. The Mac app passed strict ad hoc signature verification. The release also passed 221 backend tests, 3 launcher tests, 11 editor tests, 40 browser workflows and 14 Electron tests. [Downloads and checksums](https://github.com/lolusername/arche-writer/releases/tag/v0.1.10)

## arche-writer 0.1.9

The automatic workflow started from the supplied Astra 6.2 files and submitted complete rewrites to Pangram 4.1. Local Hemmingway handled generation and source review. The test recorded the spelling and punctuation of every submission, matched Pangram’s reply to that text, and compared the account balance before and after each scan. The same passages informed the changes to the writer. A success rate for unfamiliar text would require a separate experiment. [Read each result alongside its source](rewrite-quality.md#automatic-rewrites-in-019) · [Download the scan records](../examples/retest/0.1.9/pangram-results.json)

A separate follow-up spent **$3.85** scanning seven complete versions of the secularism essay. Five received **AI** and two received **Mixed**. The released app reached 28.8% marked Human. An experiment that revised passages using Pangram’s feedback reached 32.8%. [Secularism follow-up](rewrite-quality.md#the-secularism-essay)

The database result reopened in **Saved documents** with the Human label attached to Rewrite 2. **Download Word** exported that version. The README includes a screenshot of this result. The full philosophy essay from the first run also reopened and exported with its own AI result. [See the database result](images/sql-pangram-result.png)

The release passed 209 backend tests, three portable-launcher tests, 11 editor unit tests, 40 browser workflows and 14 Electron tests. The Mac app opened from its disk image, ran the bundled writing model and exported a Word document. Upgrade checks on all four platforms reopened and exported work saved in version 0.1.8. The Linux upgrades ran in AMD64 and ARM64 containers. The Windows upgrade ran under Wine. A native Windows desktop and a physical Chromebook still need a first-launch test. The four installers inside the sharing kit matched their standalone downloads. [Downloads and checksums](https://github.com/lolusername/arche-writer/releases/tag/v0.1.9)

## arche-writer 0.1.8

The two original Astra passages and their earlier rewrites received the same four labels in fresh Pangram 4.1 scans. The retest includes the exact texts, the cost of each scan, a one-sentence correction to the philosophy argument, and what happened when the writer started again. [Read the retest](rewrite-quality.md)

The service passed 186 backend tests, plus three portable-launcher tests. The editor passed 11 unit tests and 40 browser workflows. The desktop wrapper passed 14 tests. These test counts cover application behavior. The real writing model also faced cases where it mistakenly rejected a faithful edit. [Meaning checks and their limits](rewrite-quality.md#how-the-meaning-checks-performed)

Two document versions saved in 0.1.7 reopened and exported to Word after upgrading on an Apple Silicon Mac, in AMD64 Debian and ARM64 Ubuntu containers, and on Windows x64 under Wine. The Mac disk image launched the packaged editor and passed strict ad hoc signature and native Metal checks. Apple notarization, a first launch on a physical Chromebook, and a native Windows desktop launch remain unverified. Each installer inside the sharing kit matched its standalone download. [Release and checksums](https://github.com/lolusername/arche-writer/releases/tag/v0.1.8)

## arche-writer 0.1.7

The browser page, editor heading, and Mac application menu displayed **arche-writer**. The new service reopened both versions of a document saved with 0.1.6 and exported them to Word. The automated checks passed for 122 backend tests, 11 frontend unit tests, 37 browser workflows, 14 desktop tests, and three portable-launcher tests.

The Linux packages upgraded from both 0.1.5 and 0.1.6 on AMD64 and ARM64. Each upgrade recovered a saved note and exported it to Word. The Windows ZIP’s launcher, application files, and 43 native x64 binaries passed package checks. First launch on native Windows or a physical Chromebook remains unverified.

## Release 0.1.6

The Mac app opened from its disk image with an isolated profile. The window, page title, and application menu displayed the release’s app name, and the editor accepted typed text. The disk image contained the Applications shortcut and license notices. The app passed strict signature verification and its bundled writing runtime completed a native Metal calculation. The signature is ad hoc. Apple has not notarized this release.

The Linux upgrade checks started with a note saved in 0.1.5. On AMD64 Debian and ARM64 Ubuntu, the 0.1.6 packages reopened the note and exported it to Word. The new launcher and the old shortcut both reached the upgraded workspace. A separate check of the Python service recovered and exported two versions saved with 0.1.5. The Windows ZIP contains the renamed launcher, the checked application files, and 43 native binaries that match the previous release. First launch on native Windows and a physical Chromebook remains unverified.

All four installers in the sharing kit matched the downloadable copies byte for byte. The release checks included 122 backend tests, 11 frontend unit tests, 37 browser workflows, 14 desktop tests, and two portable-launcher tests. These checks used no paid detector scans. The passage results below are from the earlier experiments.

## Release 0.1.5

The release Mac disk image mounted read-only. Its app passed strict signature verification, opened with a new profile, accepted text in the editor, and started with **Rewrite until Human** selected. The packaged backend passed a Metal calculation. A separate check opened a saved synthetic result and the factual-review dialog. These checks used no paid provider requests. The app has an ad hoc signature and no Apple notarization ticket.

Both Debian package builds passed local checks for text import, Word export, reopening an active workspace, and recovering documents after a restart. The Windows package's backend source and frontend assets matched the build, and its 43 native runtime binaries matched the previously tested runtime. The Windows workflow was last exercised under Wine for 0.1.2. The release packages include third-party notices. Their copies inside the sharing kit matched the standalone packages by SHA-256. Native Windows prompts and first launch on a physical Chromebook remain untested.

The 0.1.5 checks establish packaging and application behavior. The paid results below come from an earlier two-passage study and a separate automatic run on its database passage. Performance on independent passages remains unmeasured.

## Two-passage study

On November 30, 2026, two supplied Astra 6.2 passages were checked with Pangram 4.1. Hemmingway generated drafts locally. Codex chose, edited, and submitted drafts during the chat. Each count below includes the original scan. The costs are the observed Pangram balance changes.

| Passage | Original label | Selected rewrite label | Share of rewrite labeled Human | Paid scans | Cost |
| --- | --- | --- | ---: | ---: | ---: |
| SQL and NoSQL | [AI](../examples/sql-and-nosql-original.txt) | [Human](../examples/sql-and-nosql-rewrite.txt) | 100% | 8 | $1.70 |
| Secularism, science, and philosophy | [AI](../examples/secularism-and-science-original.txt) | [Human](../examples/secularism-and-science-rewrite.txt) | 92.6% | 7 | $3.55 |

**The two passages took 15 paid scans and $5.25 in total.** The SQL rewrite expanded from 301 to 557 words when counted by whitespace. The editor corrected the discussion of database keys and validation before submitting it. For philosophy, the editor moved the original surveillance example to the opening and revised the discussion of observation. The punctuation and stray `(sec` at the beginning of the philosophy input are preserved in the original file as submitted.

The four linked files match the submission hashes in the study records. A separate check uploaded each file through the 0.1.5 browser editor and exported it as plain text. All four exports matched their inputs byte for byte. The [automatic SQL run](#automatic-rewrite-in-013) used the same original and produced a different rewrite. Its $0.30 charge was separate.

## Optional factual review in 0.1.4

A headless browser exercised the production Vue build, FastAPI service, SQLite storage, and both stages of the new review workflow against simulated upstream HTTP responses. A synthetic library policy gave the hold period as three days. Its draft said thirty days and already had a simulated Human result. Opening that result, entering the reviewer key, and previewing the price produced zero upstream calls. Approval triggered the review and a separate verification of the corrected text. The service sent exactly that text to the simulated Pangram endpoint. The resulting screen showed the older Human label, the corrected version’s Mixed label, and the original sentence supporting the change. Both versions remained accessible.

Backend tests exercise both provider protocols, the unchanged-text cache, unresolved claims, citation preservation, incomplete responses, spending limits, idempotency, and interrupted scanning. No live reviewer request or paid Pangram scan was made for this release verification.

## Automatic rewrite in 0.1.3

A previously studied 301-word teaching passage was imported into the installed Mac app. Its exact original had already received AI, so the repeat run skipped the original scan. With a $0.75 limit, the app reserved up to $0.66 for two complete drafts. The local writer produced its first draft, the automated review amended three passages, and the app submitted the complete result once. Pangram 4.1 returned Human with a Human fraction of 0.9299663. The app stopped automatically after 85 seconds. The observed account debit was $0.30. The submitted draft received no manual edits. This passage had informed the choice of rewriting strategy, so this repeat establishes automation on a familiar example. Generalization to new passages remains unmeasured.

The controlled regression suite also exercised a worse second result, retention of the stronger version, selection of a flagged paragraph, full-text rescoring, early success on an original, and budget-limited runs. The 0.1.3 Mac installation and a fresh copy from the sharing ZIP opened with the automatic workflow selected and accepted pasted text without prompt controls.

## First use and private sharing in 0.1.2

The fresh screen presents a document editor and three keyboard-accessible actions. The 33 browser workflows cover paste and import without a key, switching modes, conditional provider setup, explicit approval, separate storage of versions and Word export. Eleven frontend unit tests, 84 backend tests, and 14 Electron tests passed. Paid-provider cases used fixtures.

The previous fresh Mac launch could block the editor while checking the availability of optional Keychain storage. Two isolated launches from the new ZIP each typed into the native window. A separate clean workspace using the extracted app’s real web UI and packaged backend imported a Word paragraph, used the already-downloaded local Hemmingway weights, saved an independent rewrite, and exported a Word document with the original still intact. It submitted zero detector scans. Desktop and 390-pixel layouts were checked.

Both Debian packages were installed and exercised as ordinary users with external networking disabled. ARM64 was tested under Ubuntu and AMD64 under Debian with CPU emulation. The checks included TXT import, Word export, a second launch opening the same session, a new token after restart, and saved document recovery. Under Wine, the Windows x64 package’s embedded interpreter and native wheels served the production UI, checked session authentication, saved an original and exported Word. A second double-click reopened the same workspace. Short-lived test connections intermittently reset under emulation. The browser-style persistent connection completed the final end-to-end run. Physical Chromebook, native Windows desktop prompts and observed first-time participant completion remain unmeasured.

The 0.1.2 release machine had no Developer ID Application signing identity. The app in that Mac ZIP was ad hoc signed and lacked an Apple notarization ticket.

## Hosted writing and draft generation — November 29, 2026

Version 0.1.1 passed 84 backend tests, 29 browser workflows, 11 frontend domain tests, and 13 Electron tests. Browser workflows exercised both provider choices, key isolation on switching providers, editing the generated original, preserving unsaved work, and selecting that original for a Hemmingway rewrite. Separate tests exercised inline download and cancellation, saving the official Hemmingway preset, persistence of request IDs across restarts, and simultaneous submissions of the same generation request. Provider responses used isolated fixtures. Actual account access, provider billing, and output quality require a real account run.

A separate Chromium run used the production UI, FastAPI, and a fresh SQLite database. With only upstream HTTP responses simulated, each provider produced an editable original followed by an explicitly approved hosted Hemmingway rewrite. The database contained both original–rewrite pairs and the pre-existing unsaved notes. It recorded zero Pangram submissions. The 390-pixel viewport check found one setup section, one editor, and no horizontal overflow. The installed 0.1.1 Mac app also passed an isolated first launch.

## Interface update — November 23, 2026

The interface update passed **101 automated tests**: 55 backend, 11 frontend domain, 23 browser workflow, and 12 desktop security/lifecycle tests. The production frontend build and backend lint passed. The bundled MLX runtime was rebuilt from the updated backend and passed its native Metal operation check.

The additional checks exercised the visible three-step workflow, inline API-key entry and reveal, failed replacement without losing a working connection, Pangram account verification before encrypted persistence, explicit session-only status after a storage failure, supported detector selection, immutable source handling, exact cost approvals, and distinct non-Human stop messages. All provider replies were simulated.

Desktop and mobile screenshots were visually reviewed. The initial desktop action fits within the tested 1100×900 content viewport. The 390-pixel layout keeps the three steps in one continuous column without horizontal overflow. An initial full-page capture after resizing showed repeated image tiles; a fresh mobile page with one heading and three workflow sections produced the correct capture. This was a capture artifact, not duplicated interface content. The [interface decision record](ui-simplification.md) links the usability research and acceptance criteria.

The November 23 build was installed in the user’s Applications folder. A normal native launch displayed **Rewrite and check**, the three numbered steps, inline Pangram key entry, three attempts, a $2 budget, and **Local writer ready**. Its menus used the neutral application name. Startup diagnostics reported `phase=ready`. The installed bundle matched all 4,488 packaged file/symlink entries. The automatic workflow introduced in 0.1.3 changed the default to five rewrite attempts.

The original Application Support profile stayed in place. Settings/database sizes and modification times, the absent-credentials state, and the model's 14-file / 15,153,262,603-byte inventory were unchanged across the update. The existing model was neither downloaded nor moved. Pangram remained disconnected throughout that check. No real key was read, entered, or submitted, and no paid scan ran.

## Initial release checks — November 20, 2026

The final source passed **79 tests**: 44 backend tests, 11 frontend domain tests, 15 browser workflow tests, and 9 desktop security/lifecycle tests. The production frontend build and backend lint also passed.

The checks cover immutable originals, Word links/numbering/code, Markdown language labels, source-hash score matching, rich text sanitization, frozen cost approvals, exact integer reserves, single-use approvals, uncertain paid submissions, recovery through GET without a second POST, cancellation, missing and invented literals, unchanged-copy scan blocking, download integrity, and worker credential isolation. Browser tests also check keyboard dialogs, mobile overflow, failure messages, and the absence of automatic paid-start retries.

Provider responses in those tests are simulations. They verify control flow and data handling, **not Pangram classification efficacy or account billing**. A live account connection, paid scan, and hosted writing endpoint have not been tested in this release.

The actual bundled MLX runtime performed a Metal array operation and generated text through the HTTP job pipeline. Packaged Electron startup was exercised with real local HTTP authentication, an isolated renderer, restricted IPC, and a deliberately unrelated listener that must not receive the launch secret. The local build includes the MLX runtime but no model weights or user credentials. Its MLX native library requires Apple Silicon and macOS 26.2 or later.

An ordinary GUI launch exposed a macOS Desktop-folder permission prompt for the existing model location. On November 20 the app was installed in the user’s Applications folder, with an APFS copy-on-write clone of the model in its standard Application Support data directory. All 14 cloned assets matched the pinned Hugging Face receipts for revision `d3b274563b7d1c82ccfcbe2a02d109906566901b`. The check reused the original files without another model download. A native accessibility inspection observed **Writer ready**, **Pangram not connected**, an empty document library, and three workflow choices. That installation's startup diagnostic reported `phase=ready`, health and bootstrap HTTP 200, and a matching service identity.

## Real writing failures found during integration

A synthetic recovery lesson was used for two local generations. Both used the existing Hemmingway MLX model and seed 41. These are the same passage with different prompting, **not two independent samples of course-wide performance**.

| Test | Source / draft words, conservative counter | Observed problem | Scan outcome |
|---|---:|---|---|
| Initial system + user prompt | 229 / 325 | Dropped a reference URL; manual review also found changed claims | Not scanned; missing-link blocker |
| Revised single-user prompt | 229 / 383 | Preserved the URL but invented `3000`, changed the scenario, and exceeded the frozen length allowance | Not scanned; invented-number and length blockers |

Generation time summed across chunks was 20.452 seconds and 25.590 seconds respectively. These times exclude startup, model loading, and any detector time; they are not an end-to-end service promise.

The first candidate hash was `ac3f556ecce2cac3d9d7066295d1c73d4ea7f7fb7dc9b1f41d2f82e3a209f84c`; the second was `4a6a1cf9eaf600e2be7a5c627782516980c11a3a620ab96db1409a617957c4ae`. The exact requests, outputs, and provenance are retained under the ignored local `qa/artifacts` directory. No failed draft was substituted for its source.

The final packaged `.app` backend repeated the revised-prompt case through the real HTTP workflow in **28.398 seconds** from job submission through export checks. It preserved original bytes and saved a separate candidate, reported the invented number and excess-length blockers, and exported TXT/Markdown/DOCX. There were no detector credentials, scans, or charges. This was a release integration repeat of the same diagnostic, not another independent efficacy sample. The packaged web UI showed the warning above the candidate, kept the untouched original marked saved, removed the launch token from the URL, and rendered at 390 pixels without horizontal overflow or browser errors.

These failures led to stronger literal guards, prominent blocked-draft warnings, protection against scanning a blocked version through the separate scan action, and feedback to later bounded attempts. They do **not** establish that the revised prompt produces better writing or higher Human rates. In this two-generation diagnostic, zero drafts were accepted as ready to use. The earlier reflection result does not establish a general success rate for this app.

## What still needs human judgment or separate validation

- Literal checks cannot reliably detect a changed claim with the same numbers and URLs. They also cannot certify technical correctness, preserve every nuance, or establish authorship. Review the complete candidate and diff.
- Long inputs are split into bounded sections, up to 6,000 words per rewrite. Unit tests establish lossless input splitting, not whole-book coherence or writing quality.
- Word and PDF import are text/structure extraction. Complex list labels, headers, notes, images, and exact layout need comparison with the retained original. Scanned PDFs require OCR elsewhere.
- The model installer is tested with synthetic download/integrity fixtures; the existing full model was reused. A fresh 15 GB install was not performed just for QA.
- The Mac sharing build has an ad hoc signature. Windows and Debian Linux use the local browser edition. Older macOS support, public hosting, multi-user accounts and commercial model licensing are outside this release.
- A per-job reservation is an application-side estimate. Provider pricing, word counting, and billing can differ. There is no claim of an external provider-enforced spending ceiling.

Any paid efficacy evaluation should freeze the texts, prompts, model revision, and quality criteria first, then get a separate scan budget approved. Count a success only for the exact final version that passes content review and is actually scored. Keep raw and reviewed outcomes separate.
