# When does paying for research pay off?

A forecast made after research costs far more than one made without it. This study asks
where that money helps, and whether a cheap look beforehand can tell you.

**Plan:** the claims, measures, rules and stages are in
[the plan](../../docs/plans/2026-12-22-where-research-pays.md), experiment A.

**Status (2026-12-24):** stages 1 to 4 are done. Stage 5, choosing one rule, is next. The
locked half has not been used to look for signals.

**Registered rule:** none yet. The later half of the events stays locked until one is
written here.

## What the open half showed

These results are for choosing a rule. They don't confirm one. Ranges are 95% and resample
groups of related events.

- **The benefit is very uneven.** The top half of events, picked on two tries and measured on
  the other two, holds 126% of the net benefit (103% to 192%). It can pass 100% because
  research made some forecasts worse. The top tenth holds 69%.
- **Two signals beat chance** (50%) on distance to the market. None is clearly better than
  uncertainty, whose range is very wide.

| Signal | Share held by its top half: market | Real outcomes |
| --- | --- | --- |
| Models disagree | 75% (51 to 94) | 73% (39 to 119) |
| Carries over | 71% (53 to 91) | 96% (66 to 167) |
| Tries disagree | 68% (41 to 83) | 69% (30 to 103) |
| Topic | 68% (43 to 105) | 70% (27 to 140) |
| Uncertainty | 50% (34 to 110) | 78% (46 to 226) |

- **Carries over is the only one above chance on both measures.** It costs nothing, because it
  reads only the question. Research on just its 58 "yes" events, of 105, keeps 79% of the
  benefit (52% to 100%) for about 62% of the money.
- **It is not only "skip football".** With sports left out, "yes" events still gain about three
  times as much as the others on distance to the market, though that range now just includes
  zero.

Predictions:

| Prediction | Result |
| --- | --- |
| 1. Big moves are earned | Held: gain divided by squared move is 0.96 on real outcomes (0.51 to 1.37) |
| 2. Less concentrated than experiment B | Not supported: the top tenth holds 69%, the same share |
| 3. Carries over beats chance | Held, on the open half |
| 4. Uncertainty is needed but not enough | Wrong: the uncertain half holds no more than its share |
| 5. Some research hurts reliably | Held: events hurt on two tries were still worse on the other two, and 21 of 115 were hurt on both |

## Files

| File | What it does |
| --- | --- |
| `download.py` | Fetches pinned versions of the data, checks them, and splits the events by date |
| `reproduce.py` | Recreates the paper's main table. It reads the locked half, and prints only averages over all 230 events |
| `reading_list.py` | Picks ten open events to read, with the answers in a separate file |
| `carry_over.csv` | The "carries over" label for each open event, made from the question text, and its group of related events |
| `explore.py` | Stage 4: how uneven the benefit is, the five signals and the predictions. Reads the open half only |
| `test_explore.py` | Checks those measures on made-up events whose answer is known |
| `data/` | Everything downloaded or generated. Not committed |

Run them in that order from the repo root, for example
`python studies/when-research-pays/download.py`.

Data: [Forecast-Dojo](https://arxiv.org/abs/2609.28876), CC-BY-4.0.
