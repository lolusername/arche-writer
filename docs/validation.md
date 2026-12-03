# Validation and limits

The browser and desktop editions run locally. Prior releases were exercised with simulated detector responses. Version 0.1.3 also completed an authorized live scan through the installed desktop service.

## Optional factual review in 0.1.4

A headless browser exercised the production Vue build, FastAPI service, SQLite storage, and both stages of the new review workflow against simulated upstream HTTP responses. A synthetic library policy gave the hold period as three days; its scored draft said thirty days. Opening the original Human result, entering the reviewer key, and previewing the price produced zero upstream calls. Approval triggered the review and a separate verification of the corrected text. The service then sent exactly that text for a Pangram check. The resulting screen showed the older Human label, the corrected version’s Mixed label, and the original sentence supporting the change. Both versions remained accessible.

Backend tests exercise both provider protocols, the unchanged-text cache, unresolved claims, citation preservation, incomplete responses, spending limits, idempotency, and interrupted scanning. No live reviewer request or paid Pangram scan was made for this release verification.

## Automatic rewrite in 0.1.3

A previously studied 301-word teaching passage was imported into the installed Mac app. Its exact original had already received AI, so the repeat run skipped the original scan. With a $0.75 limit, the app reserved up to $0.66 for two complete drafts. The local writer produced its first draft, the automated review amended three passages, and the app submitted the complete result once. Pangram 4.1 returned Human with a Human fraction of 0.9299663. The app stopped automatically after 85 seconds. The observed account debit was $0.30. The submitted draft received no manual edits. This passage had informed the choice of rewriting strategy, so this repeat establishes automation on a familiar example. Generalization to new passages remains unmeasured.

The controlled regression suite also exercised a worse second result, retention of the stronger version, selection of a flagged paragraph, full-text rescoring, early success on an original, and budget-limited runs. The 0.1.3 Mac installation and a fresh copy from the sharing ZIP opened with the automatic workflow selected and accepted pasted text without prompt controls.

## First use and private sharing in 0.1.2

The fresh screen presents a document editor and three keyboard-accessible actions. The 33 browser workflows cover paste and import without a key, switching modes, conditional provider setup, explicit approval, separate storage of versions and Word export. Eleven frontend unit tests, 84 backend tests, and 14 Electron tests passed. Paid-provider cases used fixtures.

The previous fresh Mac launch could block the editor while checking the availability of optional Keychain storage. Two isolated launches from the new ZIP each typed into the native window. A separate clean workspace using the extracted app’s real web UI and packaged backend imported a Word paragraph, used the already-downloaded local Hemmingway weights, saved an independent rewrite, and exported a Word document with the original still intact. It submitted zero detector scans. Desktop and 390-pixel layouts were checked.

Both Debian packages were installed and exercised as ordinary users with external networking disabled. ARM64 was tested under Ubuntu and AMD64 under Debian with CPU emulation. The checks included TXT import, Word export, a second launch opening the same session, a new token after restart, and saved document recovery. Under Wine, the Windows x64 package’s embedded interpreter and native wheels served the production UI, checked session authentication, saved an original and exported Word. A second double-click reopened the same workspace. Short-lived test connections intermittently reset under emulation. The browser-style persistent connection completed the final end-to-end run. Physical Chromebook, native Windows desktop prompts and observed first-time participant completion remain unmeasured.

Apple Gatekeeper requires an accepted distribution build for a routine downloaded launch. The release machine has no Developer ID Application signing identity. The shareable Mac ZIP is ad hoc signed and lacks an Apple notarization ticket.

## Hosted writing and draft generation — November 29, 2026

Version 0.1.1 passed 84 backend tests, 29 browser workflows, 11 frontend domain tests, and 13 Electron tests. Browser workflows exercised both provider choices, key isolation on switching providers, editing the generated original, preserving unsaved work, and selecting that original for a Hemmingway rewrite. Separate tests exercised inline download and cancellation, saving the official Hemmingway preset, persistence of request IDs across restarts, and simultaneous submissions of the same generation request. Provider responses used isolated fixtures. Actual account access, provider billing, and output quality require a real account run.

A separate Chromium run used the production UI, FastAPI, and a fresh SQLite database. With only upstream HTTP responses simulated, each provider produced an editable original followed by an explicitly approved hosted Hemmingway rewrite. The database contained both original–rewrite pairs and the pre-existing unsaved notes. It recorded zero Pangram submissions. The 390-pixel viewport check found one setup section, one editor, and no horizontal overflow. The installed 0.1.1 Mac app also passed an isolated first launch.

## Interface update — November 23, 2026

The interface update passed **101 automated tests**: 55 backend, 11 frontend domain, 23 browser workflow, and 12 desktop security/lifecycle tests. The production frontend build and backend lint passed. The bundled MLX runtime was rebuilt from the updated backend and passed its native Metal operation check.

The additional checks exercise the visible three-step workflow, inline API-key entry and reveal, failed replacement without losing a working connection, verification before encrypted persistence, explicit session-only status after a storage failure, supported detector selection, immutable source handling, exact cost approvals, and distinct non-Human stop messages. All provider replies were simulated; none of these tests establish a Human-label success rate.

Desktop and mobile screenshots were visually reviewed. The initial desktop action fits within the tested 1100×900 content viewport. The 390-pixel layout keeps the three steps in one continuous column without horizontal overflow. An initial full-page capture after resizing showed repeated image tiles; a fresh mobile page with one heading and three workflow sections produced the correct capture. This was a capture artifact, not duplicated interface content. The [interface decision record](ui-simplification.md) links the usability research and acceptance criteria.

The rebuilt application is installed at `~/Applications/Text rewrite.app`. A normal native launch displayed **Rewrite and check**, the three numbered steps, inline Pangram key entry, three attempts, a $2 budget, and **Local writer ready**. Its menus use the neutral application name; the previous sidebar, brand, hero, and empty results pane are absent. Startup diagnostics report `phase=ready`. The installed bundle matches all 4,488 packaged file/symlink entries. The previous application is retained under the ignored `qa/artifacts/ui-refresh/Previous application.app` path.

The original Application Support profile stayed in place. Settings/database sizes and modification times, the absent-credentials state, and the model's 14-file / 15,153,262,603-byte inventory were unchanged across the update. The existing model was neither downloaded nor moved. Pangram remains disconnected; no real key was read, entered, or submitted and no paid scan was run. Local screenshots, before/after metadata, installation checks, and the packaged release manifest retain the verification evidence.

## Initial release checks — November 20, 2026

The final source passed **79 tests**: 44 backend tests, 11 frontend domain tests, 15 browser workflow tests, and 9 desktop security/lifecycle tests. The production frontend build and backend lint also passed.

The checks cover immutable originals, Word links/numbering/code, Markdown language labels, source-hash score matching, rich text sanitization, frozen cost approvals, exact integer reserves, single-use approvals, uncertain paid submissions, recovery through GET without a second POST, cancellation, missing and invented literals, unchanged-copy scan blocking, download integrity, and worker credential isolation. Browser tests also check keyboard dialogs, mobile overflow, failure messages, and the absence of automatic paid-start retries.

Provider responses in those tests are simulations. They verify control flow and data handling, **not Pangram classification efficacy or account billing**. A live account connection, paid scan, and hosted writing endpoint have not been tested in this release.

The actual bundled MLX runtime performed a Metal array operation and generated text through the HTTP job pipeline. Packaged Electron startup was exercised with real local HTTP authentication, an isolated renderer, restricted IPC, and a deliberately unrelated listener that must not receive the launch secret. The local build includes the MLX runtime but no model weights or user credentials. Its MLX native library requires Apple Silicon and macOS 26.2 or later.

An ordinary GUI launch exposed a macOS Desktop-folder permission prompt for the existing model location. The installed application now lives at `~/Applications/Prose Lab.app`, with a separate APFS copy-on-write clone of the model in its standard Application Support data directory. All 14 cloned assets matched the existing pinned Hugging Face receipts for revision `d3b274563b7d1c82ccfcbe2a02d109906566901b`; no model download was made and the original files remain intact. A final native accessibility inspection observed the actual open workspace with **Writer ready**, **Pangram not connected**, an empty document library, and all three workflow choices. The installed application's startup diagnostic reports `phase=ready`, health and bootstrap HTTP 200, and a matching service identity. Startup diagnostics retain fixed phases and safe codes, not raw provider responses, document content, or credentials.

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
