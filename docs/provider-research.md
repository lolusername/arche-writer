# Provider research for arche-writer

The public documentation and implementation were checked on December 1, 2026. arche-writer uses Pangram to score text and Hemmingway to rewrite it. The optional factual review sends the original and selected version to a separately chosen OpenAI or Anthropic model. The November release checks describe which paths were exercised with real providers and which used test responses. [Validation report](validation.md) · [Workflow and methodology](methodology.md)

## Pangram contract

The app talks to `https://text.external-api.pangram.com` over HTTPS. It authenticates with the `x-api-key` header and sends JSON for task creation. [Pangram text API](https://docs.pangram.com/api-reference/ai-detection) · [Application client](../backend/src/prose_lab/pangram.py)

| Operation | What the app uses |
| --- | --- |
| Connect the account | `GET /models` returns the ordered selectors available to that key. `GET /balance` reports committed account credit using decimal USD strings for purchased, subscription-included and available balances. Connecting sends no document. [Model discovery](https://docs.pangram.com/api-reference/models) · [Credit balance](https://docs.pangram.com/api-reference/balance) |
| Submit a scan | `POST /task` sends the complete text, an available model selector and `public_dashboard_link: false`. The response supplies a task ID. [Submission contract](https://docs.pangram.com/api-reference/ai-detection) |
| Collect a result | `GET /task/{task_id}` reports the stage. On success the app checks the document label, detector version, returned text and three fractions. It keeps the full response with the saved version. A failure or inconsistent response leaves the scan unresolved. [Result contract](https://docs.pangram.com/api-reference/ai-detection) · [Receipt checks](../backend/src/prose_lab/pangram.py) |

`pangram-4` selects a series whose minor version can change. The document label is `Human`, `Mixed`, or `AI`. The three fractions describe shares of text. A value of 0.93 for `fraction_human` means the service marked 93% of the text Human. Each window's start and end are character offsets into the text Pangram returns, which may have normalized whitespace. The app checks the complete mapping before it uses a window to select a paragraph. [Text results](https://docs.pangram.com/api-reference/ai-detection) · [Paragraph selection](../backend/src/prose_lab/feedback.py)

The app uses its own HTTP client. It waits one second between pending polls, with a default polling window of 300 seconds. If it has a task ID after an interruption, it can resume by reading that task. If the submission itself had an ambiguous outcome, the reservation stays unresolved and the app avoids a second submission. [Task recovery](../backend/src/prose_lab/jobs.py) · [Client timeouts](../backend/src/prose_lab/pangram.py)

### Scan budget

Pangram lists **$0.05 per 100 words** for realtime Pangram 4.1 text analysis. The app estimates five cents per started 100 words, with a one-block minimum, for the discovered `pangram-4` selector. It adds 10% to each paid scan estimate and rounds the reservation up to a whole cent. For two equally long 1,000-word texts, the estimates add to $1.00 and the reservations add to $1.10. The provider's word count and the account's billing determine the charge. Pangram also offers a 20% discount through a separate bulk endpoint. arche-writer calls the realtime endpoint. [Provider pricing](https://www.pangram.com/pricing) · [Bulk billing units](https://docs.pangram.com/api-reference/bulk-api) · [App calculation](../backend/src/prose_lab/pangram.py)

Pangram advertises integration into other products. Its general terms limit the service license and restrict selling or transferring access. A service that pools one detector account for paying customers would need to establish the terms applicable to that arrangement. [API product](https://www.pangram.com/solutions/api) · [Terms, sections 5 and 10](https://www.pangram.com/terms-of-service)

## Hemmingway hosted contract

The built-in preset sends bearer-authenticated requests to `https://hemmingway.io/v1/chat/completions` using model `hemmingway-1.5`. The writer reads `choices[0].message.content` and records the finish reason, reported usage and request ID when available. [Hemmingway API documentation](https://hemmingway.io/docs/) · [Writer implementation](../backend/src/prose_lab/writer.py)

This example shows the shape of a first automatic rewrite request for a short section. Later strategies can use separate system and user messages. The application sets the generation token allowance from the section length and sends the seed for that section.

```json
{
  "model": "hemmingway-1.5",
  "messages": [
    {"role": "user", "content": "Rewrite the passage below in a natural voice. Stay with its subject. Preserve each claim, including its scope, qualifications, comparisons, names, numbers and citations. Use only information in the passage. Return the rewritten passage by itself.\n\n<source text>"}
  ],
  "max_tokens": 768,
  "temperature": 1.0,
  "seed": 418,
  "enable_thinking": false,
  "stream": false
}
```

Prepaid standard keys cost $0.72 per million uncached input tokens, $0.072 per million cached input tokens and $2.70 per million output tokens, including billed thinking tokens. The minimum credit purchase is $5. Eligible Plus, Pro and Max keys can instead draw on plan allowances. One prepaid request with 1,500 uncached input tokens and 1,500 billed output tokens costs **$0.00513** at these rates. An attempt can include multiple section requests, two comparisons of the full text and additional checks of changed passages in a long draft. The preview gives the maximum number of review calls for each attempt. The Pangram cap covers detector scans only. [Billing and keys](https://hemmingway.io/docs/) · [Implementation](../backend/src/prose_lab/writer.py)

Hemmingway's terms allow approved API partners to serve customers under a written agreement and require written agreement for resale or rebranding. Individual users configure their own writer key in the released app. [Hemmingway terms](https://hemmingway.io/terms/) · [Commercial plan](commercial-plan.md)

<details>
<summary>Provider response fields and request limits</summary>

- **Pangram.** The receipt can include `headline` and `prediction` alongside the short label. Each window includes its text, label, confidence, start character and end-exclusive character. Pangram 4 adds humanizer fields. Version 4.1 reports three window-level `class_probabilities` in the order Human, AI-Assisted and AI-Generated. The Python SDK's text example polls every 0.5 seconds, while this app's client waits one second. For an account-read rate limit, Pangram documents the `Retry-After` header. [Result fields](https://docs.pangram.com/api-reference/ai-detection) · [SDK timeouts](https://docs.pangram.com/sdk/python) · [Account reads](https://docs.pangram.com/api-reference/balance)
- **Hemmingway.** The provider caps a request body at 4 MB, output at 32,768 tokens including thinking, and request time at 13 minutes. The app uses non-streaming calls with lower output limits. For prepaid billing, `usage.prompt_tokens_details.cached_tokens` gives the discounted portion of `prompt_tokens`. Hemmingway says an omitted cache count means the entire prompt was billed at the ordinary input rate. [API limits and billing](https://hemmingway.io/docs/) · [Client settings](../backend/src/prose_lab/writer.py)

</details>

## Local model

The installer pins the community MLX conversion `cowWhySo/Hemmingway-1.5-MLX-4bit` to revision `d3b274563b7d1c82ccfcbe2a02d109906566901b`. Its card identifies upstream revision `f287c9aba3c870c567810ef3ae4198d445449e08` and affine 4-bit quantization with groups of 64. Its three weight files total 15,133,043,507 bytes (14.094 GiB). The app displays approximately 15.2 GB for the model download. Memory use during generation also includes the runtime, context and other allocations. [Pinned conversion card](https://huggingface.co/cowWhySo/Hemmingway-1.5-MLX-4bit/blob/d3b274563b7d1c82ccfcbe2a02d109906566901b/README.md) · [Installer settings](../backend/src/prose_lab/core.py)

The Mac build runs inference through Python and MLX on Apple Silicon. The installer checks downloaded files against receipts for the pinned revision. If a user selects an existing model folder, the writer records the selected path and identifies the revision as unverified for that generation. The browser editions use a local Python service, and the packaged Windows and Linux editions use an external writer for rewriting. [Model installer](../backend/src/prose_lab/installer.py) · [Writer provenance](../backend/src/prose_lab/writer.py) · [Distribution guide](../README.md)

Hemmingway publishes the weights under **CC BY-NC 4.0**, and its terms say commercial use of those weights needs a separate written agreement. Its Qwen base carries a different license, Apache 2.0. The applicable Hemmingway weight terms still matter when the model is downloaded separately. [Hemmingway model card](https://huggingface.co/HemmingwayAI/Hemmingway-1.5) · [Hemmingway terms](https://hemmingway.io/terms/) · [Qwen model card](https://huggingface.co/Qwen/Qwen3.8-27B)
