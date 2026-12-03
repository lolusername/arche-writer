# Distribution, costs, and a possible paid product

arche-writer runs on the user's computer. Users supply their own credentials for the online services they choose. An operator-funded subscription is a proposal. The detector and hosted writer rates below were checked on December 2, 2026. Actual usage, commercial terms and sales remain open. [Released app](../README.md) · [Provider research](provider-research.md)

## Distribution and rights

| Route | Who supplies the writer | Commercial considerations |
| --- | --- | --- |
| On-device Hemmingway, shipped for Apple Silicon | The user downloads about 15 GB of weights separately. Local rewriting incurs no inference API fee. A Pangram key is needed for scans. | The weights carry CC BY-NC 4.0. Hemmingway says commercial use of the weights requires a separate written agreement. [Model card](https://huggingface.co/HemmingwayAI/Hemmingway-1.5) · [Terms](https://hemmingway.io/terms/) |
| Hosted Hemmingway, shipped as a personal API-key option | A user enters a Hemmingway key for writing and a Pangram key for scans. Each service bills or debits its own account. | Personal plan allowances and prepaid keys have different billing terms. [Hemmingway API](https://hemmingway.io/docs/) |
| Operator-funded Hemmingway, proposed | A hosted service would pay for writing. In this proposal each customer would pay Pangram directly. | Hemmingway requires written agreement for resale or rebranding of its service. The scope and price of any agreement remain open. [Partner terms](https://hemmingway.io/terms/) |
| Another licensed writer, proposed | A user or operator could supply a compatible endpoint. The released client supports an advanced endpoint setting. | The selected provider's rights and performance on this workflow need separate evaluation. [Writer configuration](development.md) |

The browser edition uses a local companion service and SQLite history. The paid proposal would add user accounts, separation of customers' documents and credentials, metering, billing and retention/deletion controls. Pangram's public API supports developer integrations. Its general terms restrict sale or transfer of service access, so the proposal assumes each customer supplies their own detector account. [Current architecture](api-contract.md) · [Pangram API](https://www.pangram.com/solutions/api) · [Pangram terms](https://www.pangram.com/terms-of-service)

## Cost of one document

Pangram's public realtime rate is $0.05 per 100 words for Pangram 4.1. These examples use the app's estimate for a 1,000-word original and equally long candidates, assuming no eligible cached receipt. The approved reservation includes a 10% buffer rounded up per scan. An automatic preview can reserve more if it allows longer candidates. Bulk pricing applies to a separate provider endpoint. [Pangram pricing](https://www.pangram.com/pricing) · [App pricing and reservation](../backend/src/prose_lab/pangram.py) · [Preview calculation](../backend/src/prose_lab/jobs.py)

| Workflow | Realtime scan estimate | Reservation for scans of exactly 1,000 words |
| --- | ---: | ---: |
| Local rewrite, no scan | $0.00 | $0.00 |
| Scan one candidate | $0.50 | $0.55 |
| Scan the original and one candidate | $1.00 | $1.10 |
| Scan the original and three candidates | $2.00 | $2.20 |

For the hosted writer, one prepaid call with 1,500 uncached input tokens and 1,500 billed output tokens costs **$0.00513**. The calculation is `1,500 × $0.72 / 1,000,000 + 1,500 × $2.70 / 1,000,000`. Billed output includes any thinking tokens. The writer can bill separately for each section it generates, two readings of the complete text, and further comparisons of changed passages in longer drafts. The app previews its maximum review count before the run. Any optional OpenAI or Anthropic factual review adds its own provider charges and may lead to a Pangram rescan. [Hemmingway prices](https://hemmingway.io/docs/) · [Workflow](methodology.md)

## A conditional paid pilot

The original proposal was **$9 per month for up to 100 bounded rewrites**, with customers funding their own scans. If 25 people subscribed, gross monthly revenue would be $225. To model writer expense, count API calls and their tokens. For instance, 100 calls at the token mix above cost $0.513 in total. If each of 100 workflows needed two such calls, the account's writer cost would be $1.026. At 25 fully used accounts, that second scenario costs $25.65 for writing. These figures precede licensing, hosting, payment fees, tax, refunds and support. Actual token and call counts per workflow have yet to be measured on a representative workload.

Self-hosting has a different cost basis. Runpod lists a 48 GB A40 Pod at $0.59/hour. At 730 billed hours that is $430.70 for compute alone. Its listed serverless A6000/A40 rate is $1.22/hour. An illustrative 30 billed seconds at that rate costs about $0.0102. The release has no Runpod deployment or measurement of model fit, startup time, throughput or concurrency on that hardware. [Runpod pricing](https://www.runpod.io/pricing)

## Free credits and other models

Hugging Face's current Inference Providers pricing lists **no included monthly credits for free accounts**. The listing covers its compute service. It does not establish that a hosted Hemmingway endpoint is available with a particular account. Hemmingway describes paid-plan and prepaid standard API keys. This plan assumes no recurring free production allowance. [Hugging Face inference pricing](https://huggingface.co/docs/inference-providers/pricing) · [Hemmingway API billing](https://hemmingway.io/docs/)

One candidate for a separate evaluation is Mistral-Small-3.2-24B-Instruct-2506. Its official card declares Apache 2.0 and estimates about 55 GB of GPU RAM for BF16 or FP16 inference. Whether it preserves source meaning or performs comparably on this rewrite-and-check workflow remains unmeasured. [Mistral model card](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506)

## Evidence for outcome claims

In the two-passage study, Codex edited the drafts and Pangram labeled both selected rewrites Human. The app later reached Human automatically on the same SQL passage, which had already helped shape its strategy. Separate local generations on a recovery lesson dropped a URL or introduced a number. These observations document specific outcomes. An estimate of customer success would require an independent evaluation. [Validation report](validation.md)

To estimate outcomes for customers, freeze representative unseen documents, quality criteria, configuration and budget before evaluation. Report how many documents were tried, how many preserved meaning and obtained the target label, and how much each run cost, including failed attempts. Record label and detector version for the exact final text. The software keeps earlier scores attached to earlier versions when a correction changes the text. [Methodology](methodology.md) · [API contract](api-contract.md)
