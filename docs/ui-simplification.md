# Text rewrite interface

## Current workflow

The editor opens with **Rewrite until Human** selected. The user supplies text, connects Pangram and a writer if needed, and chooses a scan budget. The interface supplies the writing directions and presents the cost for approval. **Check** and **Rewrite** remain available for single operations. Opening a saved document also preserves earlier versions and provenance from older releases.

## Research used

- NN/G's **November 20, 2026** study found that generated interfaces benefited from explicit, synthesized findings and recommendations. Its two design tasks do not establish that this app is usable; the useful application here is to turn this user's feedback into testable changes before redesigning. [Study](https://www.nngroup.com/articles/raw-data-vs-synthesized-data/)
- NN/G's **August 28, 2026** discussion describes the confusion caused by interfaces built faster than their user experience is evaluated. This supports removing generic promotional content and checking the complete task, including errors and stopped runs. [Article](https://www.nngroup.com/articles/ai-ux-debt/)
- Progressive disclosure is an established practice, not a new visual fashion: keep the frequent, important decisions visible and make secondary controls easy to find when needed. Here the editor shows the text, connection, budget, and result. Less frequently used settings, including the attempt limit, live under More options. [Guidance](https://www.nngroup.com/articles/progressive-disclosure/)
- GOV.UK's current question-page guidance emphasizes explaining why information is needed and avoiding repeated entry. The connected-key state should acknowledge a saved connection without requiring the key again. [Guidance](https://design-system.service.gov.uk/patterns/question-pages/)
- W3C's authentication guidance supports copy/paste to reduce transcription and memory demands. API-key entry permits paste and has a visible label, optional reveal control, and local validation feedback. This is a design application, not a claim of a complete WCAG audit. [Guidance](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html)

## Decisions and acceptance criteria

| User problem | Change | Acceptance criterion |
|---|---|---|
| Decorative brand overwhelms the purpose | Plain system typography, neutral colors, functional title and document icon | No logo, slogan, serif hero, decorative illustration, sparkle motif, or branded footer in the interface |
| Too many simultaneous choices | One vertical workflow: add text, connect Pangram, run | Primary steps are obvious; no permanent library sidebar or empty result panel |
| The purpose of iteration is unclear | State the Human-label goal and the rewrite/check/retry sequence | A user can see the goal, maximum attempts, scan budget, and early-stop conditions before approving |
| Key entry is buried | Inline key input and Connect button in step 2 | Paste, show/hide, Enter-to-connect, success/error state, and get-key link work without opening advanced settings |
| A mistyped replacement can disrupt a working connection | Verify before replacing session or remembered credentials | Failed replacement leaves the working connection and encrypted saved value intact |
| Finished jobs can look successful without Human | Report the actual ending reason | Human, budget limit, attempt limit, content-check failures, cancellation, and provider uncertainty are distinguishable |
| Important information gets hidden with advanced controls | Keep budgets and relevant failures visible | Raw JSON may be collapsed; costs, missing/invented literals, and lack of a Human result remain visible |
| Existing work could be lost during redesign | Keep storage identity and immutable versions | Existing data, selected model, and encrypted-key service remain compatible; no paid scans are needed for the update |

## What the loop shows

- A new document defaults to a $2 scan budget, an original check, and at most five rewrite attempts. The budget preview reduces the count when fewer attempts fit. If only the original scan fits, the preview explicitly says so.
- The first automatic rewrite uses an internal minimal instruction. For eligible drafts a separate writer call compares the draft to the original, accepting it, proposing localized corrections, or rejecting it. Preservation checks catch certain changes to numbers, URLs and similar details. Both reviews have limits.
- Pangram scores the exact complete draft. Its document label determines whether the Human goal was met. The controller ranks results by document label and then by the fractions of Human- and AI-classified text. For a Mixed version with usable segment boundaries, it can rewrite a flagged paragraph and hold the surrounding text fixed. It can also try a different structure using an existing example.
- A lower-scoring retry stays in history. Results opens the highest-ranked scored version, including when the user reopens the document. If the process ends with a limit or an error, the recorded reason is visible. The controller uses feedback during each job and keeps the model weights fixed.

## Validation scope

Use isolated data and simulated provider replies for the key/scan workflow tests. Exercise actual local document saving, imports, exports, keyboard operation, narrow layouts, and the packaged desktop launch. Keep real provider keys out of tests and logs. No paid detector evaluation or claim of improved Human-label efficacy is part of this UI change. Automated interaction checks and visual review are evidence of implementation; the user's experience with the redesigned screen remains the decisive usability feedback.

## Historical verification from November 23, 2026

The November 23 interface was built, visually checked at desktop and mobile widths, and installed as `~/Applications/Text rewrite.app`. A normal native launch showed the complete three-step workflow and the existing local writer ready. The packaged and installed bundles match; the old application is retained as a backup and the existing profile/model metadata is unchanged. The final checks passed 55 backend, 11 frontend domain, 23 browser workflow, and 12 desktop tests. The key and detector tests use simulated responses. No scan credits were spent. See the [validation report](validation.md) for the evidence and remaining limits.
