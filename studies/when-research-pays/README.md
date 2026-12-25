# When does paying for research pay off?

A forecast made after research costs far more than one made without it. This study asks
where that money helps, and whether a cheap look beforehand can tell you.

**Plan:** the claims, measures, rules and stages are in
[the plan](../../docs/plans/2026-12-22-where-research-pays.md), experiment A.

**Status (2026-12-24):** stages 1 to 5 are done. Stage 6, the final test, is next. The locked
half has not been used to look for signals.

## Registered rule

Written on 2026-12-24, before the locked half was labelled or tested. Nothing in this section
changes after that.

**The rule: pay for research only when the latest reported state would mostly carry over to
the answer.** That means the question asks about something with an already published value,
rank, count or status, read a little later. The signal is Jess's, from the reading in stage 3.

**How it will be tested**

1. Claude labels every locked event yes or no from its question text alone, using the
   labelling rule in the plan. The same kind of question gets the same label as in the open
   half. Related events are grouped at the same time.
2. The labels are saved before any locked result is read.
3. The test compares the average benefit of "yes" events with that of "no" events, on
   distance to the market and on real outcomes. Benefit uses all four tries.
4. The 95% ranges resample groups of related events 10,000 times.

The plan describes comparing the top half with the bottom half. This signal only says yes or
no, so the test compares those two groups instead.

**What would prove it wrong**

| Result | Verdict |
| --- | --- |
| "Yes" events gain more on both measures, with both ranges above zero | The rule holds |
| Only the market range is above zero | Promising, not confirmed |
| Anything else | The rule fails |

"Better than uncertainty" is claimed only if the range for that difference is also above zero.
The result is reported whatever it says.

**What to expect.** In the open half, "yes" events gained more by 0.054 on distance to the
market (0.006 to 0.112) and 0.141 on real outcomes (0.055 to 0.228). If the locked half looked
the same, the rule would hold about 60% of the time. The true chance is probably lower, because
this was the best of five signals on the data used to choose it.

### Second question

**Does also requiring the models to disagree keep nearly as much benefit for less money?** This
has no pass mark, and it can't change the verdict above.

- **The combined rule:** research only if the event is a "yes" *and* the models disagree by
  more than 0.02. Disagreement comes from one forecast without research from each of the five
  models. It is the squared distance of each from their average, summed over the options, then
  averaged over the models and the event's dates.
- **Why 0.02:** it is the middle value over the 105 open events, rounded. It stays fixed.
- **What will be reported:** the benefit kept on both measures and the cost per forecast, next
  to the main rule's, with a 95% range for each difference. Each of the four tries takes a turn
  as the check, and the benefit uses the other three.
- **Cost** assumes all five models forecast every question, so they share the cost of the
  check. With only one forecast per question, the check costs more than it saves.

This combination was found after seeing the open results, so it is more likely than the main
rule to look good by luck. In the open half:

| Rule | Benefit kept: market | Real outcomes | Cost per forecast |
| --- | --- | --- | --- |
| Always research | 100% | 100% | $4.30 |
| Carries over | 79% (52 to 100) | 106% (76 to 178) | $2.67 |
| Carries over and models disagree | 75% (51 to 96) | 95% (67 to 170) | $2.19 |

## Changes before the test

Made on 2026-12-25, before any locked result was read. The rule, the test and the verdicts above
are unchanged. Only the labelling is.

- **Three labellers instead of one:** Claude Opus 5.6, Claude Opus 5.5 and Claude Sonnet 5.6. Each
  labelled every event separately from the question text. The label used is the one at least two
  gave.
- **A clearer labelling rule.** On the open half all three agreed on 92 of 105 events. The other 13
  were unclear in the original wording: counts over a new period, conditions that may end, and
  thresholds. [The labelling rule](labelling_rule.md) now has a ruling for each, following what most
  labellers had said. With it, all three agreed on all 105, which is partly because the rulings were
  written for those events.
- **The locked half:** all three agreed on all 115 events, 51 "yes" and 64 "no". At least one labeller
  marked 8 of them as not clearly settled by the rule. All three are Claude models, so this shows
  the wording is clear to them, not that people would agree as often.
- **Groups of related events** were set by one labeller, Opus 5.6, along with its labels.

**The new wording makes the open result look better,** so it is worth knowing why. It moved two open
events: the count of ships Iran targets became a "no", and the S&P 500's losing streak a "yes".
Research did more harm on the ships event than on any other. Opus 5.6 had already seen that when it
wrote the rulings. The other two labellers had not, and both had called it a "no" from the start.

| Open half | Gap between "yes" and "no": market | Real outcomes |
| --- | --- | --- |
| First labels (`carry_over.csv`) | 0.054 (0.006 to 0.112) | 0.141 (0.055 to 0.228) |
| New labels (`labels_open.csv`) | 0.078 (0.032 to 0.140) | 0.175 (0.096 to 0.265) |

## What the open half showed

These numbers use the first labels.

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
| `carry_over.csv` | The first "carries over" label for each open event, made from the question text, and its group of related events |
| `explore.py` | Stage 4: how uneven the benefit is, the five signals and the predictions. Reads the open half only |
| `test_explore.py` | Checks those measures on made-up events whose answer is known |
| `labelling_rule.md` | The rule all three labellers followed |
| `labels_open.csv`, `labels_locked.csv` | Every labeller's label for each event under that rule, and the event's group |
| `final_test.py` | Stage 6: tests the registered rule. `open` rehearses it, and `locked` runs it once |
| `test_final_test.py` | Checks the final test on made-up events whose answer is known |
| `data/` | Everything downloaded or generated. Not committed |

Run them in that order from the repo root, for example
`python studies/when-research-pays/download.py`.

Data: [Forecast-Dojo](https://arxiv.org/abs/2609.28876), CC-BY-4.0.
