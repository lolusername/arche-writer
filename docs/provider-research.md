# Provider research — 20 November 2026

Verified against primary documentation. No paid requests, user-key reads, purchases, deployment, or vendor contact. This supports implementation; it is not a live API integration test or a guarantee of any detector classification.

## Pangram contract

Base: `https://text.external-api.pangram.com`. All requests use `x-api-key`; JSON writes additionally use `Content-Type: application/json`. [API overview](https://docs.pangram.com/api-reference/introduction).

- `GET /models` → `{"models":["selector", ...]}`. Preserve server order and select an actually returned value. The page's generic schema example shows `{}`, but its field definition and concrete example specify an array. Do not infer entitlements from examples. A series selector does not freeze the minor version. [Model discovery](https://docs.pangram.com/api-reference/models).
- `GET /balance` → `purchased_balance_usd`, `subscription_included_balance_usd`, `available_balance_usd`, all decimal strings. Use decimal arithmetic. Account reads are free; balance includes committed credits only. Respect `Retry-After` on 429. [Balance](https://docs.pangram.com/api-reference/balance).
- `POST /task`, body `{"text":"...","model":"<discovered-selector>","public_dashboard_link":false}` → `{"task_id":"..."}`.
- `GET /task/{task_id}` → `stage`; terminal values `STAGE_SUCCESS` and `STAGE_FAILED`.
- On success, display `prediction_short` (`Human`, `Mixed`, `AI`), `headline`, `prediction`, `fraction_human`, `fraction_ai_assisted`, `fraction_ai` (0–1), and actual `version`. Preserve raw JSON.
- `windows` contain `text`, `label`, `confidence`, `start_index`, `end_index` (exclusive), `word_count`, `token_length`, `ai_assistance_score`, `is_humanized`, `humanizer_score`. Version 4.1 adds `class_probabilities` ordered Human, AI-Assisted, AI-Generated.
- Offsets index the response's top-level `text`, which Pangram may normalize. They do not necessarily index the submitted editor text.
- Failed tasks may explain the issue through `headline`; do not interpret zero fractions on failure as success.

The preceding task contract is documented in [AI Detection](https://docs.pangram.com/api-reference/ai-detection). No minimum word length is specified there or in the current SDK text contract. Do not invent a 75-word provider restriction; reject empty input locally and handle provider validation failures.

The Python SDK uses a 300-second text wait timeout and 0.5-second polling interval by default. These are client defaults, not a service completion promise. Account methods use a 10-second connect/read-inactivity timeout. [SDK reference](https://docs.pangram.com/sdk/python).

Engineering recommendation: submit a paid task once, persist its task ID immediately, and resume polling after a client timeout. A timed-out POST has an uncertain outcome; blindly retrying it can duplicate charges. The documentation inspected did not establish an idempotency-key contract. Give users a recoverable pending/unknown state rather than silently resubmitting.

### Scan budget

Current public pricing lists Pangram 4.1 at **$0.05 per 100 words**, with bulk **20% cheaper**. [Pricing](https://www.pangram.com/pricing). Bulk billing explicitly uses started 100-word blocks for Pangram 4, minimum one per item, and permits up to 1,000 billable units per request. Exactly one of `items` or `text` must be supplied; each job has one selector. Bulk records expire 48 hours after completion. [Bulk API](https://docs.pangram.com/api-reference/bulk-api).

For a supported Pangram 4 quote, use `max(1, ceil(words / 100)) × $0.05` per text, or `$0.04` for bulk. A 1,000-word original plus equally long candidate therefore costs **$1.00 realtime / $0.80 bulk**. Client word counts remain a preview unless reconciled with provider billing. Do not apply this rate to an unknown discovered selector or silently equate `default` with a frozen numbered version. Require an explicit supported rate mapping or show the cost as unavailable.

Pangram advertises custom API integration, but its generic terms restrict transferring/reselling service access. A consumer BYOK client and resale of shared detector credits are different arrangements; the latter needs terms appropriate to the commercial use. This research did not establish permission for a shared-key resale business. [API product](https://www.pangram.com/solutions/api), [Terms](https://www.pangram.com/terms-of-service).

## Hemmingway hosted contract

`POST https://hemmingway.io/v1/chat/completions`

Headers: `Authorization: Bearer <user-key>`, `Content-Type: application/json`.

```json
{
  "model": "hemmingway-1.5",
  "messages": [
    {"role": "system", "content": "<editing instructions>"},
    {"role": "user", "content": "<source text>"}
  ],
  "max_tokens": 2200,
  "temperature": 1.0,
  "enable_thinking": false,
  "stream": false
}
```

Read `choices[0].message.content`; reasoning, if enabled, is separate `reasoning_content`. Save `finish_reason`, `usage`, and `x-request-id`. Usage includes `prompt_tokens`, `completion_tokens`, `total_tokens`; cached input may appear in `prompt_tokens_details.cached_tokens`. Output limits include thinking: maximum/default 32,768, so set a bound. Requests cap at 4 MB and 13 minutes. Prepaid accounts permit eight concurrent requests. Default thinking is `xhigh`; disabling it matches the existing local setting, not proven output equivalence. Streaming uses SSE with `[DONE]`, optional usage, and five-minute idle cutoff. Errors have `error.code` and `error.message`. [API docs](https://hemmingway.io/docs/).

Prepaid prices: **$0.72/M input**, **$0.072/M cached input**, **$2.70/M output including thinking**; minimum purchase **$5**. An illustrative 1,500 input + 1,500 output tokens costs **$0.00513**, before extra thinking. One hundred such calls cost $0.513. This is writing cost, not a forecast of successful detector outcomes. [Platform](https://hemmingway.io/platform/).

Personal BYOK access is feasible. However, the terms require agreement for hosted-service resale/rebranding and describe approved partner arrangements for serving customers. Keep operator-managed paid access disabled until that scope is settled. Never ship an operator's secret in an Electron bundle or frontend. The free app allowance is not a verified free production API. [Terms](https://hemmingway.io/terms/), [Plans](https://hemmingway.io/pricing/).

## Exact existing local model

The course installation contains `cowWhySo/Hemmingway-1.5-MLX-4bit` revision `d3b274563b7d1c82ccfcbe2a02d109906566901b`, sourced from `HemmingwayAI/Hemmingway-1.5` revision `f287c9aba3c870c567810ef3ae4198d445449e08`. Local inventory: three weight files total **15,133,043,507 bytes (14.094 GiB)**; complete directory **15,153,266,845 bytes**. It uses MLX-LM affine 4-bit/group64 and Python `mlx_lm.stream_generate` on Apple Silicon. The local card does not claim benchmark parity for the quantization.

Upstream weights are **CC BY-NC 4.0**; commercial rights require a separate agreement. Its Qwen base uses Apache 2.0, which does not remove the Hemmingway restriction. Separate model download, rather than bundling, does not solve commercial rights. [Hemmingway model card](https://huggingface.co/HemmingwayAI/Hemmingway-1.5), [Qwen base](https://huggingface.co/Qwen/Qwen3.8-27B).

Recommend Apple Silicon with 32 GB+ unified memory as an engineering starting point, not a measured minimum. The 15 GB weights need additional runtime/context/OS memory. Keep model downloads separate, pinned, checksummed, and resumable. Windows/Linux require a separately tested backend. The original BF16 model is approximately 54.7 GB. [Original files](https://huggingface.co/HemmingwayAI/Hemmingway-1.5/tree/main), [MLX](https://ml-explore.github.io/mlx/build/html/index.html).

A normal browser cannot directly load this Python/MLX checkpoint. WebLLM has its own runtime/model artifacts; no validated browser port of this exact checkpoint was found. Browser mode therefore needs a local companion or hosted service for this model. [WebLLM loading](https://webllm.mlc.ai/docs/user/basic_usage.html).

## Recommended product and economics

Build one UI with three explicit providers: local MLX for the current private setup; personal Hemmingway BYOK; and an operator-managed endpoint reserved for a licensed commercial service. Only local inference or operator-paid licensed inference allows an end user to supply **only a Pangram key**. Do not promise local inference on phones or modest laptops.

For low volume, a commercial hosted API agreement is likely simpler than operating a GPU. As a price reference, Runpod currently lists a dedicated A40 48 GB at $0.59/hour, approximately **$430.70 per 730-hour month**, and serverless A40/A6000 at $1.22/hour. A hypothetical 30-second serverless job costs $0.01017 before other costs; actual latency/capacity is unmeasured. Quantization is needed on 48 GB for weights larger than that. [Runpod pricing](https://www.runpod.io/pricing).

Keep original and candidate immutable, preserve provider/version/parameters, hash exact scanned text, invalidate displayed results after edits, and impose candidate/spend caps. Detection costs dominate the example writing cost. Do not sell unlimited iterations or guarantee a Human label. The vendor's model benchmark is not validation of this app, its quantization, or the user's material.
