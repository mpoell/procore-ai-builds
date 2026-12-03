# Build 6: Procore AI credit sizing model

A credit sizing model for a 20-project general contractor on Procore AI. It uses Procore's published rates only, labels every other number as an assumption, and shows credits only: no price per credit appears unless the customer's order price is entered.

## How to run it

```
uv run model.py
```

This reads `inputs.csv`, checks that 3 projects at 30 GB index at 8,100 credits a month (it stops with an error if not), prints the results and writes them to `results.md`. Python 3.11 or newer, standard library only, no API calls.

To change an input, edit its row in `inputs.csv`. Each row has `name, low, base, high, unit, source_note`. For example, to use the customer's real data size, set `gb_per_project` to their low, typical and high GB per project. Then run the model again.

`price_per_credit` is blank by default. To get dollar figures, enter the price per credit from the customer's order in its `base` column. With a price set, the monthly and annual tables gain USD columns. With it blank, the output has no dollar figures.

To run against a different file: `uv run model.py path/to/other_inputs.csv`.

## The formula

```
monthly indexing   = projects x GB per project x 3 credits per GB per day x 30 days
monthly engagement = sum over workflows of (projects x volume per project x credits per task)
```

Cases: Low is 10 GB per project with low credits per task. Base low and Base high are 30 GB per project with low or high credits per task. High is 75 GB per project with high credits per task.

Year 1 applies the adoption ramp to engagement by quarter. Under "index all on day one", indexing is flat from Q1. Under "index in waves", the share of projects indexed follows the same ramp.

## Assumptions and sources

| Input | Low | Base | High | Unit | Source |
| --- | --- | --- | --- | --- | --- |
| Active projects | 20 | 20 | 20 | projects | The ask |
| Pilot projects | 3 | 3 | 3 | projects | The ask (Starter pilot) |
| GB per project | 10 | 30 | 75 | GB | Assumption; replace with the customer's admin view |
| Indexing rate | 3 | 3 | 3 | credits per GB per day | [Procore Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) |
| Days per month | 30 | 30 | 30 | days | Assumption |
| Submittal reviews | 30 | 30 | 30 | per project per month | Assumption; replace with pilot data |
| RFI drafts | 15 | 15 | 15 | per project per month | Assumption; replace with pilot data |
| Daily logs | 22 | 22 | 22 | per project per month | Assumption; replace with pilot data |
| Deep Search questions | 200 | 200 | 200 | per project per month | Assumption; replace with pilot data |
| Scheduled analyses | 4 | 4 | 4 | per project per month | Assumption; replace with pilot data |
| Credits per submittal review | 30 | | 75 | credits per task | Illustrative, from the [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) ranges, which Procore calls approximate and not a rate schedule |
| Credits per RFI draft | 20 | | 40 | credits per task | Illustrative, from the [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) ranges, which Procore calls approximate and not a rate schedule |
| Credits per daily log | 5 | | 15 | credits per task | Illustrative, from the [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) ranges, which Procore calls approximate and not a rate schedule |
| Credits per Deep Search question | 5 | | 15 | credits per task | Illustrative, from the [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) ranges, which Procore calls approximate and not a rate schedule |
| Credits per scheduled analysis | 50 | | 100 | credits per task | Illustrative, from the [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage) ranges, which Procore calls approximate and not a rate schedule |
| Adoption ramp, Q1 to Q4 | 25%, 50%, 75%, 100% | | | share of full use | Assumption |
| Projects indexed in waves, Q1 to Q4 | 25%, 50%, 75%, 100% | | | share of projects | Assumption; same ramp as adoption |
| Price per credit | blank | | | USD per credit | Fill in from the customer's order |

Sources:
- Procore, [Credit Usage and Pricing Policy](https://www.procore.com/ai/credit-usage)
- Procore Support, [How are AI credits managed?](https://support.procore.com/faq/how-are-ai-credits-managed)

## Results

Monthly credits at full adoption, 20 projects:

| Case | Indexing | Engagement | Total | Indexing share |
| --- | --- | --- | --- | --- |
| Low | 18,000 | 50,200 | 68,200 | 26% |
| Base low | 54,000 | 50,200 | 104,200 | 52% |
| Base high | 54,000 | 131,600 | 185,600 | 29% |
| High | 135,000 | 131,600 | 266,600 | 51% |

Indexing strategy, year 1 credits (difference is waves minus day one):

| Case | Index all on day one | Index in waves | Difference | Difference, % |
| --- | --- | --- | --- | --- |
| Low | 592,500 | 511,500 | -81,000 | -14% |
| Base low | 1,024,500 | 781,500 | -243,000 | -24% |
| Base high | 1,635,000 | 1,392,000 | -243,000 | -15% |
| High | 2,607,000 | 1,999,500 | -607,500 | -23% |

The full output, with the quarterly view, the Starter pilot and the Pro pool recommendation, is in `results.md`.

## What it says

1. The base case is about 104,000 to 186,000 credits a month at full use, and 1.0M to 1.6M credits in year 1.
2. In Base low, indexing is over half the bill in every quarter of year 1. Credits spent on indexing don't show up as work done, which makes this the renewal risk.
3. Indexing in waves cuts base year 1 by 243,000 credits.

## The question it raises

In real accounts, what drives consumption more: indexing or usage?

## What a real customer would need to provide

- GB by project, from the admin view
- Monthly workflow volumes, from a pilot
- Number of active users, to sanity-check the workflow volumes, especially search
- Which projects are active
