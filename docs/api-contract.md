# arche-writer API contract

The Vue browser and Electron desktop clients use the same FastAPI loopback service. The service preserves the original, each generated version, and the detector result for the exact text scanned. **Rewrite until Human** maps to the `rewrite_scan` action.

## Transport

- Base `/api`; JSON unless multipart/download. Auth `X-Prose-Token` per service launch. Token supplied via URL fragment for local browser bootstrap; Electron preload supplies `{baseUrl,token}` through `window.proseDesktop.bootstrap()`. Renderer removes the fragment after storing token in sessionStorage. No API keys in URLs or localStorage.
- The launchers bind the service to `127.0.0.1`. The middleware accepts Host names `localhost` and `127.0.0.1`. When an Origin header is present, it must use HTTP and one of those hostnames. Status endpoints report whether a provider key is configured. The service holds provider keys in memory for that service session. The desktop app can optionally remember Pangram and writer keys using Electron safeStorage.
- Errors `{detail: string}`; UI must show actionable errors. No fake scan success, mock generation, or fallback sample output in production.

## Endpoints

`GET /` serves the built frontend when it is available. If the frontend directory is missing, the service returns a JSON message explaining how to build it.

`GET /health` requires no token and returns `{ok,version,instance_id}`. The launcher can compare `instance_id` with the SHA-256 digest of its launch token to identify the service instance.

`GET /api/bootstrap`: `{name,version,frontier_review:{providers},pangram:{configured,models:[],balance:null|object},writer:{provider,available,status,model_name,model_path,license_notice},settings:{provider,model_path,python_path,base_url,model_name}}`.

`PUT /api/settings`: local writer options `{provider:'mlx'|'openai_compatible',model_path?,python_path?,base_url?,model_name?}`. Returns the updated bootstrap state. This replaces the writer settings, so omitted fields take their schema defaults. A hosted inference URL requires HTTPS. HTTP is accepted for loopback endpoints. Writer credentials are set separately. A configured hosted writer is first tested by an inference request when a job runs.

`POST /api/hemmingway-setup` accepts `{writer_key}` and returns the updated bootstrap state. One explicit save selects the official Hemmingway URL and model and binds the supplied key to that endpoint for this session. Setup makes zero calls to Hemmingway or Pangram. Desktop users may separately opt in to OS-encrypted key storage.

`POST /api/credentials`: `{pangram_key?,writer_key?,writer_base_url?}` returns `{configured,models,balance}`. Validate every supplied value before changing state. A nonempty Pangram key is verified with read-only account/model requests before replacing any existing key or cached account state. Failed validation or verification leaves both existing connections, models, and balance unchanged; errors never include credential values. Writer keys are bound to the supplied base URL or the currently saved writer URL. Setup and restoration do not submit an inference request. Omitted fields remain unchanged; an explicitly empty field clears that key (clearing Pangram also clears models/balance). `DELETE /api/credentials` clears all in-memory provider keys, including optional review keys, and clears Pangram account state. Removing any desktop-encrypted copy is a separate desktop operation. Credential changes are rejected while a job is active. No text or paid scan is sent during connection.

Desktop remembering connects before replacing the encrypted saved copy. Pangram keys receive an account check. Saving the hosted writer key configures the endpoint and makes no inference request. If secure storage fails after connection succeeds, the response reports that the connection is session-only. Refresh bootstrap after connection errors or storage warnings so the UI reflects actual session state.

**Optional post-result factual review.** `GET /api/review-providers` exposes the supported OpenAI and Anthropic models and each provider’s connected status. `PUT /api/review-credentials` accepts `{provider,api_key}`; an empty key clears the selected provider. These keys are session-only. The regular rewrite/check action never calls this reviewer.

The separate `review_scan` action previews and starts through the same job endpoints. Supply the saved, scored `version_id`, `review_provider`, `review_model`, Pangram selector and spending limit. The approved review covers one source comparison, a separate verification request if edits change the text, pass reference checks, and leave no unresolved findings, and at most one Pangram check of a changed, eligible version. Previously scored identical text can reuse its saved detector result. Review findings distinguish supported corrections from issues that need more evidence. The stored job identifies both the version being reviewed and its resulting version; the corrected draft can score lower than its parent. An interrupted provider request needs inspection before anyone initiates another paid review.

**Legacy generation endpoint.** The current editor accepts pasted or uploaded text and has no prompt composer. For compatibility with older clients, `POST /api/generated-drafts` accepts `{provider,model,api_key,prompt,request_id,title?,max_output_tokens?}` and returns the saved document. One explicit action sends one bounded request to OpenAI Responses or Anthropic Messages. The original version retains the provider, model, token counts when available, and a hash of the prompt. The API key is used for that request. Repeating its UUID with the same inputs returns a completed document or reports a pending or unresolved attempt. A new paid attempt needs a new UUID. The default output allowance is 2,048 tokens.

`GET /api/documents`: array `{id,title,created_at,updated_at,word_count,version_count}`.

`POST /api/paste` accepts `{text}` for a plain clipboard or `{html}` for rich content. It returns sanitized `html` and visible `text` without creating a document or contacting a provider.

`POST /api/word-count` accepts `{html}` and returns `{word_count}`. The local service converts the editor contents to the same visible plain text used when saving a version. It counts the words in memory.

`POST /api/documents`: `{title,html}` => Document.

`POST /api/imports` accepts a multipart `file` up to 20 MiB and immediately saves the extracted document. The response includes the saved version and any extraction warnings. Supported inputs are UTF-8 text files (`.txt` or `.md`), DOCX, and unencrypted text PDFs of up to 500 pages. Extracted version text is limited to 300,000 characters. Image-only PDFs require OCR elsewhere. The app sanitizes the editor markup and retains the original upload bytes separately. The saved version’s `text` contains visible plain text and `html` retains supported rich formatting for exports and editing. Link labels survive, hidden destinations do not appear in the writer or detector input, and an address displayed as text survives. The scan hash can differ from the raw file hash.

`GET /api/documents/{id}` => Document: `{id,title,created_at,updated_at,original_filename?,original_download_url?,warnings:[],versions:Version[]}`.

Version: `{id,document_id,kind:'original'|'edit'|'rewrite'|'plain',parent_id?,html,text,text_sha256,word_count,created_at,provenance:{},quality:{warnings:[],missing_literals:[],added_literals?:[],blockers?:[]},scans:Scan[]}`.

`POST /api/documents/{id}/versions`: `{html,parent_id?}` => Version. Each save creates an immutable version. An optional `parent_id` identifies the selected version in the same document. Omitting it uses the document’s most recent version. Saving identical text again within the same document carries any known quality blockers forward.

`GET /api/documents/{id}/original` original bytes if imported; otherwise original text attachment.

`GET /api/versions/{id}/export?format=txt|md|docx` => attachment. DOCX is a clean newly generated document, not a claim to preserve source layout.

### Preview and run

`POST /api/jobs/preview` accepts the job request. The response includes `working_version_id` and `source_normalized`. For a historical version whose visible text differs, preview creates or reuses a separate plain-text child. The hash, estimate, cache and subsequent job use the clean child. A previous receipt remains attached to the exact text that earned it. Loaded historical versions can carry `requires_plain_text` to explain this in the editor. The browser’s automatic defaults are shown below.

```json
{
  "document_id": "<saved document ID>",
  "version_id": "<saved source ID>",
  "action": "rewrite_scan",
  "scan_original": true,
  "max_attempts": 5,
  "budget_cents": 200,
  "model_selector": "pangram-4"
}
```

A user can also choose `scan`, `rewrite`, or the separate post-result `review_scan` action. The `rewrite_scan` action accepts one to five requested attempts. Check-only and rewrite-only schedule one operation. For `review_scan`, use `max_attempts: 1`, `scan_original: false`, and empty or omitted `instructions`. If optional fields are omitted from a direct request, the schema defaults to one attempt, original scanning off, and a 100-cent budget. The clients supply the UI defaults explicitly. The old `style`, `instructions`, and `seed` fields remain accepted for compatible callers. Automatic mode chooses these internally. Browser and desktop requests omit all three.

The response includes `preview_id`, `source_words`, `estimated_cents`, `reserve_cents`, `max_scans`, `max_attempts`, `max_writer_review_calls_per_attempt`, `max_candidate_words`, `budget_limited`, `cached`, `model_selector`, `writer_cost_note`, and `notes`. The application freezes source, settings and limits in the preview. On-device rewriting can use all requested attempts while a paid candidate check remains available. A rejected draft uses no candidate check. For hosted writing, the preview also limits writing attempts to the number of affordable checks. It includes the original if selected and a paid check is needed, then calculates the reserve needed for affordable candidate checks. The preview itself sends no paid request. If the normal expansion allowance is unaffordable, the preview can choose the longest affordable 100-word band that holds at least 85% of the starting word count. A ceiling below the source length adds a note to the preview and selects a full-passage `concise` rewrite. The generated draft must meet the saved word ceiling to qualify for scoring. A smaller reduction to the preceding band is also possible when it leaves at least 90% of the normal allowance, holds the source and pays for another check. A baseline-only preview can have zero rewrite attempts. An exact cached Human baseline can finish at zero scan cost. The provider determines the final charge. Hosted writer charges for rewriting and reviewing are separate.

`POST /api/jobs` accepts the job request plus `{preview_id,approved_cents,idempotency_key}` and returns a Job. A preview expires after 30 minutes and must match the saved source hash, applicable settings, and job parameters. The requested budget and approval must each cover the frozen reserve. Each preview authorizes one job. Repeating the same request with its idempotency key returns that job. The app reserves each scan before contacting Pangram and retains the reservation if the paid submission has an uncertain outcome.

`GET /api/jobs` returns up to 100 jobs, newest first. `GET /api/jobs/{id}` also returns the job’s `pending_scans`. Jobs run off the request thread. After a service restart, formerly queued or running jobs are marked interrupted. `POST /api/jobs/{id}/cancel` requests cancellation. A local MLX worker can be terminated. A hosted request that is already in flight may still finish and incur a provider fee.

`POST /api/jobs/{id}/resume` resumes polling for a saved Pangram task with the corresponding account connected. Recovery uses GET requests and finishes the job after recovering the result. A submission with an unknown task ID requires account-side inspection.

The job’s `max_attempts` records the requested number. The preview’s `max_attempts` limits writing attempts. Its `max_scans` limits paid detector calls, including any original scan. In job responses, `reserved_cents` accumulates the per-submission buffers and estimates reserved so far. `spent_cents` accumulates the app’s estimated prices for completed paid scans. The provider’s account activity supplies the actual charge.

Job: `{id,document_id,source_version_id,action,status:'queued'|'running'|'completed'|'failed'|'cancelled'|'uncertain'|'interrupted',phase,message,stop_reason?,created_at,updated_at,attempt,max_attempts,spent_cents,reserved_cents,result_version_ids:[],best_version_id?,reviewed_version_id?,frontier_review?,events:[{time,message}],error?}`.

`completed` means the bounded workflow finished; it does not imply a Human classification or successful preservation checks. Normal workflow completion records one of these `stop_reason` values:

| Reason | Meaning |
| --- | --- |
| `human` | Pangram classified the exact saved original or candidate as Human; an exact cached result may have been reused. |
| `review_scored` | The corrected version carries its own verified Pangram receipt. |
| `review_unchanged` | The reviewer found no required changes. The exact prior label remains available with no new scan. |
| `review_needs_attention` | A claim or preservation check is unresolved. Review details identify the issue and the run stops before a rescan. |
| `checked` | Check-only finished with a non-Human result. |
| `rewrite_saved` | Rewrite-only saved a candidate that passed the local blocking checks; no Pangram scan was sent. |
| `budget_limit` | The approved budget covered the original only or limited the number of attempts. The best scored version remains available. |
| `quality_blocked` | The workflow stopped with a candidate that failed preservation checks; that candidate was retained but not sent for a paid scan. |
| `attempt_limit` | The chosen attempt limit was reached without a Human result. |

Historical releases could also return `duplicate` and `stalled`. The current automatic loop skips duplicate scans and can try a different strategy after a regression. Preserve and display the specific final `message`; do not replace it with a generic success message. Older stored jobs and jobs completed by recovering an already submitted task may omit `stop_reason`. Recovery retrieves saved task IDs with GET only and does not restart remaining generation. For result badges, use the actual scan tied to the exact version, never job completion alone.

Scan: `{id,version_id,text_sha256,model_selector,provider_version?,label,ai_fraction:null|number,word_count,estimated_cents,cached,created_at,raw_response:object}`. The service stores the provider label and fractions separately. A successful live scan must have a recognized label, a reported detector version, three valid fractions in the range 0–1, and returned text matching the submission after whitespace normalization. Cache lookup uses the exact text hash and requested selector. A cache hit preserves the previously reported detector version. Detector results are not proof of authorship.

## Automatic workflow

1. Use the selected saved version as the run source and check its exact text when a baseline scan is requested. An eligible cached scan can be reused. A full-document **Human** label ends the run.
2. The first automatic attempt gives the configured writer the source prose. For an ordinary passage the request uses Hemmingway’s short rewrite instruction. Headings and fenced code use the writer’s preservation path. For literal standalone citation markup that survives as visible text at paragraph endings, the writer can hold each reference aside and reattach it after revising the paragraph. On-device simple-mode generation can edit neighboring sentences together, retaining the source where fragment checks fail. An attempt can make multiple model calls. A newly generated automatic draft records an `automatic_seed`, starting at 418 and advancing across jobs for the same document and starting-text hash.
3. For an eligible candidate the configured writer compares the draft with the fixed run source in a separate model call. It can keep the draft, propose small find-and-replace edits, or reject it. Each proposed edit needs an exact source quotation. A changed draft receives a fresh comparison. It must pass the deterministic checks before scoring. Longer drafts also receive checks of the changed passages against the source. The single Rewrite action also checks changed wording. In automatic mode, an inconclusive model report or proposed edit without usable quotations produces a saved warning in `quality.warnings` and `provenance.review.warnings` when the review completes. The app can scan the remaining eligible draft. A finding of changed meaning supported by matching source and draft passages, a failed provider call, or an unresolved literal or completion check blocks scoring. Rewrite-only keeps its stricter review behavior. All comparisons use the supplied source as their factual reference.
4. The service sends the exact complete candidate for scoring. Results are ranked by the full-document Human label, then Mixed, then higher Human fraction and lower AI fraction. `best_version_id` can point to the baseline or a rewrite. A worse later result stays in the version history.
5. Further attempts start from the strongest scored version. For a Mixed result, verified Pangram windows can identify a flagged paragraph. The controller can rewrite that paragraph, check that surrounding text was preserved, or restructure the complete version around an existing example. When windows cannot be mapped reliably, the controller can try a whole-text revision. After a substantiated rejection, a `source_repair` attempt can restore a few uniquely identified source passages into the rejected draft and check that entire draft again. This attempt records its parent and `provenance.restorations`, and consumes a writing attempt without generating a new seed. Other retries can use a different approach to the full passage. The input hash, parent, strategy and available feedback are recorded with each candidate.
6. The job finishes when the verified score is Human, affordable attempts run out, the user cancels, or an error prevents continuing. The app changes prompts and input passages across attempts. It never updates model weights. Simulated provider replies exercise the software’s decisions. A live detector result applies to the exact document that received it.

## Local model installation

`GET /api/model-install` returns the installer state, including status, phase, progress, byte counts, and destination. On a supported Apple Silicon system with an MLX runtime, `POST /api/model-install` with `{"acknowledge_noncommercial": true}` starts the separate pinned-model download to the app-owned model directory. `POST /api/model-install/cancel` requests cancellation. The installer runs outside the API request thread.

## Deliverables

The backend and its tests live in `backend/`, the Vue editor in `frontend/`, and the Electron wrapper in `desktop/`. Local inference uses MLX on Apple Silicon. The built-in installer asks users to accept the model’s noncommercial license before downloading the weights. Developers can also select an existing local model and Python runtime. [Build the Mac app](../desktop/README.md#build-for-apple-silicon) · [Model terms](provider-research.md#local-model)
