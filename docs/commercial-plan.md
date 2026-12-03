# Distribution, costs, and a realistic paid product

Research checked November 20, 2026. This is a product plan, not an operating hosted service or a forecast of detector success. No purchases, provider-credit usage, or vendor outreach have been authorized or performed for this implementation.

## Decision

Ship a small application with a separate model installation, rather than a 15 GB installer. The first implemented runtime is Apple Silicon local inference. The same editor also runs in a local browser. The app does not need an OpenAI account, Codex subscription, or LM Studio.

Local Hemmingway use is subject to its noncommercial license. **Moving the model into a separate download does not remove that restriction.** Commercial distribution, monetization of access, and paid hosting need appropriate rights. [Official model card](https://huggingface.co/HemmingwayAI/Hemmingway-1.5)

The hosted Hemmingway API is a useful optional personal BYOK route. An end user would supply a second API key. An operator-funded integration could reduce the end user's setup to a Pangram key, but Hemmingway's terms require an appropriate written agreement for partner resale. Never place the operator key in the frontend or Electron bundle. [API documentation](https://hemmingway.io/docs/) · [Terms](https://hemmingway.io/terms/)

## Deployment options

| Route | End-user keys | Download/hardware | Operator inference expense | Commercial status |
|---|---|---|---|---|
| Local Hemmingway | Pangram only for scans | About 15 GB model; Apple Silicon; additional RAM beyond weights | None per request | Personal noncommercial mode; public weight license does not clear a paid product |
| Personal hosted Hemmingway | Pangram + user's Hemmingway key | No local weights | User pays writer directly | Client functionality; respect account and service terms |
| Operator-funded Hemmingway | Pangram + app login | Browser or small desktop client | Operator pays inference | Requires partner/commercial agreement and hosted accounts/billing/isolation |
| Appropriately licensed alternative | Pangram + app login, or local model | Depends on model/runtime | Depends on provider or device | Must verify model/provider rights and validate writing quality independently |

A browser cannot directly execute the existing Python/MLX checkpoint. The current browser edition talks to a local companion service. A public hosted edition needs tenant isolation, authenticated users, quotas, billing, deletion/retention controls, and an approved inference provider. The loopback service is not a deployable unauthenticated public API.

## Per-document illustration

Pangram currently lists $0.05 per 100 words for Pangram 4.1, with bulk 20% cheaper. Using started 100-word blocks, a 1,000-word text has a $0.50 realtime preview. Account pricing and actual provider word counts still govern billing. [Pangram pricing](https://www.pangram.com/pricing) · [Bulk billing rules](https://docs.pangram.com/api-reference/bulk-api)

| 1,000-word workflow | Pangram list-price preview |
|---|---:|
| Rewrite locally, no scan | $0.00 |
| Rewrite, then scan one candidate | $0.50 |
| Scan original and one candidate | $1.00 |
| Scan original plus three equally long candidates | $2.00 |

Hemmingway's hosted prices are $0.72 per million input tokens and $2.70 per million output tokens, with output including thinking tokens. An illustrative 1,500 input + 1,500 output tokens costs **$0.00513**, roughly half a cent. This is arithmetic for that token mix, not a measured rewrite latency, average token count, or detector pass rate. Additional thinking, context, retries, and longer output change it. [Hosted prices](https://hemmingway.io/platform/)

For ordinary documents, scans dominate that illustration. The app therefore defaults to an optional baseline, preserves exact-text/version caches, and makes additional attempts a bounded choice. It must never sell an unlimited scan loop.

## A conditional paid pilot

Subject to commercial clearance, a modest starting offer could be **$9/month for up to 100 bounded rewrites**, with users paying Pangram directly through their own keys. At the illustrative token mix, the writer expense is $0.513 per fully used account per month. That leaves $8.487 before hosting, payment fees, taxes, licensing minimums, support, refunds, fraud, and profit. It is not a net margin claim.

For example, 25 such subscribers would generate $225 gross revenue and about $12.83 of this illustrative writer usage. The remaining $212.17 must cover all the omitted expenses. A commercial agreement could materially change the economics. Start with a metered quota and real usage measurements; do not advertise unlimited words or guaranteed Human labels.

At low volume, a licensed per-token API is simpler than keeping a GPU running. Runpod's referenced A40 price of $0.59/hour would be about $430.70 for 730 hours before storage and other costs; serverless avoids a continuously idle worker but still bills runtime and related resources. No deployment has been sized or benchmarked for this app. [Runpod pricing](https://www.runpod.io/pricing)

## Free API and alternative-model findings

No dependable free production Hemmingway API was verified. Hugging Face currently provides free users $0.10/month in experimental inference credits, explicitly subject to change; that is not a business infrastructure plan and does not establish that Hemmingway is offered there. [Hugging Face inference pricing](https://huggingface.co/docs/inference-providers/pricing)

One model candidate for a separately evaluated commercial route is Mistral-Small-3.2-24B-Instruct-2506, whose official card declares Apache 2.0. Its card estimates about 55 GB GPU memory in BF16/FP16, so quantization or sufficient GPU memory is needed. **It has not been shown to match Hemmingway's results on our material or Pangram.** A permissive license is a rights starting point, not a writing-quality finding. [Official model card](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506)

## Evidence required before selling outcome claims

Freeze a representative panel and prompts before paid evaluation. Record originals, raw rewrites, edited rewrites, and exact final hashes separately. Report the denominator, original labels, quality failures, model/quantization/revision, and detector version. Count a success only for the exact final text scanned. If a candidate is edited, its previous score does not certify the edit.

The earlier reflection example had one local generation and Human labels for raw and corrected variants. It was not proof of a general first-pass success rate or a trained reinforcement-learning policy. Iteration here is documented, feedback-guided search with bounds; the model weights are not being trained.

No new evaluation spend is included in this implementation. Prepare a separate frozen scan preview and authorization before using real credits. Automated provider simulations validate software behavior, not Pangram efficacy.
