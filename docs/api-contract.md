# Text rewrite API contract

The Vue browser and Electron desktop clients use the same FastAPI loopback service. The service preserves the original, each generated version, and the detector result for the exact text scanned. **Rewrite until Human** maps to the `rewrite_scan` action.

## Transport

- Base `/api`; JSON unless multipart/download. Auth `X-Prose-Token` per service launch. Token supplied via URL fragment for local browser bootstrap; Electron preload supplies `{baseUrl,token}` through `window.proseDesktop.bootstrap()`. Renderer removes the fragment after storing token in sessionStorage. No API keys in URLs or localStorage.
- Server binds `127.0.0.1`; explicit allowed origins and Host checks. Credential values are never returned in status, logs, jobs, or exports. Browser key is session-only. Desktop optionally encrypts credentials through Electron safeStorage; no plaintext persistence fallback.
- Errors `{detail: string}`; UI must show actionable errors. No fake scan success, mock generation, or fallback sample output in production.

## Endpoints

`GET /health` (no auth): `{ok,version}`.

`GET /api/bootstrap`: `{name,version,pangram:{configured,models:[],balance:null|object},writer:{provider,available,status,model_name,model_path,license_notice},settings:{provider,model_path,python_path,base_url,model_name}}`.

`PUT /api/settings`: local writer options `{provider:'mlx'|'openai_compatible',model_path?,python_path?,base_url?,model_name?}`. Optional inference API credential is a separate secret endpoint. Never accept arbitrary external URL redirects carrying a credential. Prefer an explicit configured endpoint; protect local paths from upload names.

`POST /api/hemmingway-setup` accepts `{writer_key}` and returns the updated bootstrap state. One explicit save selects the official Hemmingway URL and model and binds the supplied key to that endpoint for this session. Setup makes zero calls to Hemmingway or Pangram. Desktop users may separately opt in to OS-encrypted key storage.

`POST /api/credentials`: `{pangram_key?,writer_key?,writer_base_url?}` returns `{configured,models,balance}`. Validate every supplied value before changing state. A nonempty Pangram key is verified with read-only account/model requests before replacing any existing key or cached account state. Failed validation or verification leaves both existing connections, models, and balance unchanged; errors never include credential values. Writer keys are bound to the supplied base URL or the currently saved writer URL. Setup and restoration do not submit an inference request. Omitted fields remain unchanged; an explicitly empty field clears that key (clearing Pangram also clears models/balance). `DELETE /api/credentials` clears both keys and Pangram account state. Credential changes are rejected while a job is active. No text or paid scan is sent during connection.

Desktop remembering verifies the new credentials with this endpoint before replacing the encrypted saved copy. If secure storage fails after connection succeeds, the response reports that the connection is session-only. Refresh bootstrap after connection errors or storage warnings so the UI reflects actual session state.

**Optional post-result factual review.** `GET /api/review-providers` exposes the supported OpenAI and Anthropic models and each provider’s connected status. `PUT /api/review-credentials` accepts `{provider,api_key}`; an empty key clears the selected provider. These keys are session-only. The regular rewrite/check action never calls this reviewer.

The separate `review_scan` action previews and starts through the same job endpoints. Supply the saved, scored `version_id`, `review_provider`, `review_model`, Pangram selector and spending limit. The approved review covers one source comparison, a separate verification request if edits are proposed, and at most one Pangram check of a changed, eligible version. Previously scored identical text can reuse its saved detector result. Review findings distinguish supported corrections from issues that need more evidence. The stored job identifies both the version being reviewed and its resulting version; the corrected draft can score lower than its parent. An interrupted provider request needs inspection before anyone initiates another paid review.

**Legacy generation endpoint.** The current editor accepts pasted or uploaded text and has no prompt composer. For compatibility with older clients, `POST /api/generated-drafts` accepts `{provider,model,api_key,prompt,request_id,title?,max_output_tokens?}` and returns the saved document. One explicit action sends one bounded request to OpenAI Responses or Anthropic Messages. The original version retains the provider, model, token counts when available, and a hash of the prompt. The API key is used for that request. Repeating its UUID with the same inputs returns a completed document or reports a pending or unresolved attempt. A new paid attempt needs a new UUID. The default output allowance is 2,048 tokens.

`GET /api/documents`: array `{id,title,created_at,updated_at,word_count,version_count}`.

`POST /api/documents`: `{title,html}` => Document.

`POST /api/imports`: multipart `file` => Document; support `.txt,.md,.docx,.pdf`; explicit text extraction preview/warnings; preserve original bytes. No OCR claim; reject image-only PDFs helpfully. Max 20MB. Malicious HTML sanitized. DOCX full-layout round-trip not promised.

`GET /api/documents/{id}` => Document: `{id,title,created_at,original_filename?,original_download_url?,warnings:[],versions:Version[]}`.

Version: `{id,document_id,kind:'original'|'edit'|'rewrite',parent_id?,html,text,text_sha256,word_count,created_at,provenance:{},quality:{warnings:[],missing_literals:[]},scans:Scan[]}`.

`POST /api/documents/{id}/versions`: `{html}` => Version. Each save makes immutable version; source original remains.

`GET /api/documents/{id}/original` original bytes if imported; otherwise original text attachment.

`GET /api/versions/{id}/export?format=txt|md|docx` => attachment. DOCX is a clean newly generated document, not a claim to preserve source layout.

### Preview and run

`POST /api/jobs/preview` accepts the job request. The browser’s automatic defaults are shown below.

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

A user can also choose `scan`, `rewrite`, or the separate post-result `review_scan` action. Direct API callers can request one to five attempts. If optional fields are omitted from a direct request, the schema defaults to one attempt, original scanning off, and a 100-cent budget. The clients supply the UI defaults explicitly. The old `style`, `instructions`, and `seed` fields remain accepted for compatible callers. Automatic mode chooses these internally. Browser and desktop requests omit all three.

The response includes `preview_id`, `source_words`, `estimated_cents`, `reserve_cents`, `max_scans`, `max_attempts`, `max_candidate_words`, `budget_limited`, `cached`, `model_selector`, `writer_cost_note`, and `notes`. The application freezes source, settings, and affordable attempts in the preview. It includes the original if selected and a paid check is needed, then reserves candidate checks up to the requested limit. If a source-length candidate fits but an expanded candidate would exceed the budget, the preview can lower the permitted candidate length. A baseline-only preview can have zero rewrite attempts. An exact cached Human baseline can finish at zero scan cost. The provider determines the final charge. Hosted writer charges for rewriting and reviewing are separate.

`POST /api/jobs`: JobRequest + `{preview_id,approved_cents,idempotency_key}` => Job. Preview must match exact source/settings; paid submissions require explicit approval of at least the frozen reserve within the requested budget. No automatic retry of ambiguous paid POST. Reserve before network; preserve uncertain reservation and stop.

`GET /api/jobs` => recent Job[]; `GET /api/jobs/{id}` => Job; `POST /api/jobs/{id}/cancel` => Job. Jobs run off the request thread; survive as interrupted records after restart. Cancel stops inference process; an already submitted scan may still be charged.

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

Scan: `{id,version_id,text_sha256,model_selector,provider_version?,label,ai_fraction:null|number,word_count,estimated_cents,cached,created_at,raw_response:object}`. Keep provider classification separate from fractions. Normalize provider text only for full-text equivalence checks; retain exact payload/hash. Detector results are not proof of authorship.

## Automatic workflow

1. Save the input and obtain the exact original result when requested. An eligible cached scan can be reused. A full-document **Human** label ends the run.
2. The first automatic attempt gives Hemmingway the internal instruction “Humanize the following text:” and the source prose. Headings and fenced code use the writer’s preservation path. An attempt can make multiple model calls for separate sections.
3. For an eligible candidate the configured writer compares the draft with the original in a separate model call. Its decision can keep the draft, propose small uniquely matched edits, or reject it. After accepted edits the service repeats the deterministic checks. An unchecked, unparseable, or rejected factual review and unresolved preservation errors block a paid candidate scan. This comparison is fallible and uses the source as its reference. It does not independently verify the source’s claims against external evidence.
4. The service sends the exact complete candidate for scoring. Results are ranked by the full-document Human label, then Mixed, then higher Human fraction and lower AI fraction. `best_version_id` can point to the baseline or a rewrite. A worse later result stays in the version history.
5. Further attempts start from the strongest scored version. For a Mixed result, verified Pangram windows can identify a flagged paragraph. The controller can rewrite that paragraph, check that surrounding text was preserved, or restructure the complete version around an existing example. When windows cannot be mapped reliably, the controller can try a whole-text revision. The input hash, parent, strategy and available feedback are recorded with each candidate.
6. The job finishes when the verified score is Human, affordable attempts run out, the user cancels, or an error prevents continuing. The model weights stay fixed. Simulated provider replies exercise the software’s decisions. A live detector result applies to the exact document that received it.

## Deliverables

Backend and tests under `backend/`; frontend under `frontend/`; Electron under `desktop/`. Root owns orchestration, packaging, README/business notes and final integration. Dependencies lockfiles committed. Local MLX supports Apple Silicon; no silent 15GB model install. Model acquisition and commercial license are explicit separate setup steps. Existing model/runtime may be selected for development without copying weights or credentials.
