# Arche-writing interface

## Current workflow

The editor opens with **Rewrite until Human** selected. The user supplies text, connects Pangram and a writer if needed, and chooses a scan budget. The interface supplies the writing directions and presents the cost for approval. **Check** and **Rewrite** remain available for single operations. Opening a saved document also preserves earlier versions and provenance from older releases.

## Research used

- NN/G's **November 20, 2026** study found that generated interfaces benefited from explicit, synthesized findings and recommendations. Its two design tasks do not establish that this app is usable; the useful application here is to turn this user's feedback into testable changes before redesigning. [Study](https://www.nngroup.com/articles/raw-data-vs-synthesized-data/)
- NN/G's **August 28, 2026** discussion describes the confusion caused by interfaces built faster than their user experience is evaluated. This supports removing generic promotional content and checking the complete task, including errors and stopped runs. [Article](https://www.nngroup.com/articles/ai-ux-debt/)
- The editor uses progressive disclosure. It shows text, connection, budget, and results in the main workflow. Less frequently used settings, including the attempt limit, live under **More options**. [NN/G guidance](https://www.nngroup.com/articles/progressive-disclosure/)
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

- When the editor first opens, it is set to a $2 budget, an original check, and at most five rewrite attempts. Choosing **New text** resets the action to **Rewrite until Human** and carries those three settings forward if the user changed them. If only the original scan fits, the cost preview says so.
- The first automatic rewrite uses an internal minimal instruction. For eligible drafts a separate writer call compares the draft to the original, accepting it, proposing localized corrections, or rejecting it. Preservation checks catch certain changes to numbers, URLs and similar details. Both reviews have limits.
- Pangram scores the exact complete draft. Its document label determines whether the Human goal was met. The controller ranks results by document label and then by the fractions of Human- and AI-classified text. For a Mixed version with usable segment boundaries, it can rewrite a flagged paragraph and hold the surrounding text fixed. It can also try a different structure using an existing example.
- A lower-scoring retry stays in history. A completed automatic run opens on its highest-ranked scored version. If the latest job was an optional factual review, reopening the document shows its reviewed version when available, even if its score went down. The app displays the recorded stopping reason and keeps the model weights fixed.

## Validation scope

Use isolated data and simulated provider replies for the key/scan workflow tests. Exercise actual local document saving, imports, exports, keyboard operation, narrow layouts, and the packaged desktop launch. Keep real provider keys out of tests and logs. No paid detector evaluation or claim of improved Human-label efficacy is part of this UI change. Automated interaction checks and visual review are evidence of implementation; the user's experience with the redesigned screen remains the decisive usability feedback.

## Historical verification from November 23, 2026

The November 23 interface was built, visually checked at desktop and mobile widths, and installed in the user’s Applications folder. A native launch showed the three-step workflow and the existing local writer ready. At the time of verification, the packaged and installed bundles matched, a backup of the previous app was retained, and the saved profile and model metadata matched their pre-installation records. That run passed 55 backend, 11 frontend domain, 23 browser workflow, and 12 desktop tests. Key and detector tests used simulated responses and spent no scan credits. [Validation report](validation.md)
