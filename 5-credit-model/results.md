# Procore AI credit sizing

20 active projects. Indexing rate of 3 credits per GB per day is Procore credit policy. Every other number comes from inputs.csv and is an assumption or an illustrative range, not a rate card.

Check: 3 projects at 30 GB index at 8,100 credits a month. Passed.

## Monthly credits at full adoption

Low: 10 GB per project, low credits per task. Base low and Base high: 30 GB per project, low or high credits per task. High: 75 GB per project, high credits per task.

| Case | Indexing | Engagement | Total | Indexing share |
| --- | --- | --- | --- | --- |
| Low | 18,000 | 50,200 | 68,200 | 26% |
| Base low | 54,000 | 50,200 | 104,200 | 52% |
| Base high | 54,000 | 131,600 | 185,600 | 29% |
| High | 135,000 | 131,600 | 266,600 | 51% |

### Engagement by workflow

| Workflow | Per project per month | Credits each | 20 projects, low | 20 projects, high |
| --- | --- | --- | --- | --- |
| Submittal reviews | 30 | 30 to 75 | 18,000 | 45,000 |
| RFI drafts | 15 | 20 to 40 | 6,000 | 12,000 |
| Daily logs | 22 | 5 to 15 | 2,200 | 6,600 |
| Deep Search questions | 200 | 5 to 15 | 20,000 | 60,000 |
| Scheduled analyses | 4 | 50 to 100 | 4,000 | 8,000 |
| **Total** |  |  | **50,200** | **131,600** |

## Credits per quarter (3 months), with the adoption ramp

Each figure is three months of credits.

The ramp scales engagement only. Indexing is flat from day one because it runs on the project data, not on usage (assumption). This is the index-all-on-day-one strategy.

| Case | Quarter | Adoption | Indexing | Engagement | Total | Larger side |
| --- | --- | --- | --- | --- | --- | --- |
| Low | Q1 | 25% | 54,000 | 37,650 | 91,650 | Indexing |
| Low | Q2 | 50% | 54,000 | 75,300 | 129,300 | Engagement |
| Low | Q3 | 75% | 54,000 | 112,950 | 166,950 | Engagement |
| Low | Q4 | 100% | 54,000 | 150,600 | 204,600 | Engagement |
| Base low | Q1 | 25% | 162,000 | 37,650 | 199,650 | Indexing |
| Base low | Q2 | 50% | 162,000 | 75,300 | 237,300 | Indexing |
| Base low | Q3 | 75% | 162,000 | 112,950 | 274,950 | Indexing |
| Base low | Q4 | 100% | 162,000 | 150,600 | 312,600 | Indexing |
| Base high | Q1 | 25% | 162,000 | 98,700 | 260,700 | Indexing |
| Base high | Q2 | 50% | 162,000 | 197,400 | 359,400 | Engagement |
| Base high | Q3 | 75% | 162,000 | 296,100 | 458,100 | Engagement |
| Base high | Q4 | 100% | 162,000 | 394,800 | 556,800 | Engagement |
| High | Q1 | 25% | 405,000 | 98,700 | 503,700 | Indexing |
| High | Q2 | 50% | 405,000 | 197,400 | 602,400 | Indexing |
| High | Q3 | 75% | 405,000 | 296,100 | 701,100 | Indexing |
| High | Q4 | 100% | 405,000 | 394,800 | 799,800 | Indexing |

## Indexing strategy, year 1

Index all on day one: all projects indexed from Q1 (current model). Index in waves: the share of projects indexed follows 25%/50%/75%/100% by quarter (assumption). Engagement follows the adoption ramp in both. Difference is waves minus day one.

| Case | Index all on day one | Index in waves | Difference | Difference, % |
| --- | --- | --- | --- | --- |
| Low | 592,500 | 511,500 | -81,000 | -14% |
| Base low | 1,024,500 | 781,500 | -243,000 | -24% |
| Base high | 1,635,000 | 1,392,000 | -243,000 | -15% |
| High | 2,607,000 | 1,999,500 | -607,500 | -23% |

## Starter pilot, 3 projects

Monthly credits at full adoption on the pilot projects.

| Case | Indexing | Engagement | Total | Indexing share |
| --- | --- | --- | --- | --- |
| Low (10 GB) | 2,700 | 7,530 | 10,230 | 26% |
| Base low (30 GB) | 8,100 | 7,530 | 15,630 | 52% |
| Base high (30 GB) | 8,100 | 19,740 | 27,840 | 29% |
| High (75 GB) | 20,250 | 19,740 | 39,990 | 51% |

## Annual pool recommendation, Pro, 20 projects

Year 1 assumes indexing all projects on day one.

| Basis | Low | Base low | Base high | High |
| --- | --- | --- | --- | --- |
| Year 1 with adoption ramp | 592,500 | 1,024,500 | 1,635,000 | 2,607,000 |
| Run rate at full adoption (12 x monthly) | 818,400 | 1,250,400 | 2,227,200 | 3,199,200 |

Recommend a year 1 pool centered on the base case: 1,024,500 to 1,635,000 credits (30 GB per project). The full range around it runs from 592,500 (low) to 2,607,000 (high). Plan to size up toward 1,250,400 to 2,227,200 at renewal once adoption is full. Indexing in waves would bring the base year 1 down to 781,500 to 1,392,000. Narrow the range with the customer's GB per project from their admin view and task volumes from the pilot.

Pricing comes from the customer's order. No price per credit is set in inputs.csv, so this model shows credits only.
