# When does paying for research pay off?

A forecast made after research costs far more than one made without it. This study asks
where that money helps, and whether a cheap look beforehand can tell you.

**Plan:** the claims, measures, rules and stages are in
[the plan](../../docs/plans/2026-12-22-where-research-pays.md), experiment A.

**Status (2026-12-27):** all seven stages are done. The registered rule failed its final test. The
[write-up](../README.md) covers this study and the gap-fill one.

## Final test

**The rule failed.** On the 115 locked events, "yes" events gained more from research than "no"
events, but not by enough to rule out luck on either measure. The test was run once, on 2026-12-25,
after the rule, labels and code were public. The full output is in `final_test_result.txt`.

| Average benefit | "Yes" (51) | "No" (64) | Gap | Needed |
| --- | --- | --- | --- | --- |
| Distance to the market | 0.143 | 0.080 | 0.063 (-0.017 to 0.143) | Range above zero |
| Real outcomes | 0.181 | 0.161 | 0.020 (-0.096 to 0.149) | Range above zero |

- **Following the rule would have saved money but lost too much.** It keeps 59% of the market
  benefit (33% to 82%) and 47% on real outcomes (22% to 75%), for 56% of the cost. Choosing
  events at random would do about as well for the money.
- **It wasn't shown to be better than uncertainty.** The top half by the rule holds 63% of the market
  benefit, against 59% by uncertainty. The difference could be anything from -13 to 26 points.
- **Second question:** also requiring the models to disagree costs less, $1.80 a forecast against
  $2.22. It keeps about the same benefit: 3 points less on the market (0 to 8 less) and 1 point less
  on real outcomes (6 less to 3 more).

### What we noticed afterwards

These come from looking at the locked half after the test. They are ideas for a new test, not
results of this one. `afterwards.py` prints every number here. Its ranges can differ by a point or two
from other scripts', because each draws its own resamples.

**Why it failed.** Research helped more in the locked half, and the increase was biggest among the "no"
events:

| Average benefit | "Yes": open half | Locked half | "No": open half | Locked half |
| --- | --- | --- | --- | --- |
| Distance to the market | 0.092 | 0.143 | 0.014 | 0.080 |
| Real outcomes | 0.148 | 0.181 | -0.027 | 0.161 |

- Four questions on Bulgaria's election averaged 0.420 on the market. They explain about a third of
  the rise among "no" events on that measure. Without them those events still average 0.057.
- Without that one election, the market gap would be 0.085 (0.019 to 0.158) and the verdict
  "promising, not confirmed". That is not a reason to change it: leaving out what hurt a rule, after
  seeing the result, makes any rule look better.
- A likely reason is that research helps wherever the news already holds the answer. That includes
  polls before an election, not only a published number.
- **Jess's rulings would not have changed the verdict.** After the test, Jess ruled on the 8 locked
  events a labeller had marked unclear, agreeing with the label used on 6. The other two, the days
  Claude goes down in April and whether Sheila Cherfilus-McCormick leaves office, would move from
  "yes" to "no". The gap would then be 0.057 on the market (-0.025 to 0.138) and 0.009 on real
  outcomes (-0.110 to 0.139). The registered labels and result stay as they were.

**Disagreement between models held up.** It was one of the five signals compared on the open half.
Its top half of events holds 75% of the market benefit in the open half (52% to 94%) and 83% in the
locked half (68% to 93%). On real outcomes it holds 73% (40% to 117%) and 81% (66% to 95%).
Researching only where disagreement is above 0.02, the cut-off fixed before the test, does this in
the locked half:

| | Cost per forecast | Market | Real outcomes | Random, same money |
| --- | --- | --- | --- | --- |
| Five models forecast every question and share the check | $2.42 | 84% (67 to 94) | 82% (66 to 95) | 58% |
| The same, scored on the average of the five | $2.42 | 79% (60 to 91) | 79% (62 to 94) | 58% |
| One forecast pays for the whole check | $3.35 | 84% (67 to 94) | 82% (66 to 95) | 83% |

- **It only saves money for someone who runs several models anyway.** For a single forecast, choosing
  at random does as well.
- **Part of it is built into the measure.** Benefit scores each model alone, so it includes the
  models' own spread, which is also the signal. Averaging the five forecasts first takes that out,
  and is the fairer test for anyone who has paid for all five.
- **It is not confirmed.** It wasn't the registered rule, and all five signals have now been checked
  on the locked half. It needs events nobody has looked at.

**Two open-half findings repeated, and one changed.**

- The benefit is uneven: the top tenth of events holds 46% (36% to 57%), against 69% in the open half.
- Research made some events worse. On distance to the market, 22 of 115 were worse on both halves of
  the tries, against 21 of 115. On real outcomes it was 30, against 32. This counts any loss, however
  small.
- Big moves were more than earned. Gain divided by squared move is 1.40 on real outcomes (1.10 to
  1.73), above the 1 we predicted and the 0.96 in the open half. Forecasts may have moved too little
  for what the research told them.

### Limits of the data

- **The two halves are not fully separate.** They are split by each event's last forecast date, so
  their dates overlap. 25 of the 115 locked events belong to groups that also appear in the open
  half, such as crypto prices. Without them the rule still fails, but narrowly: the market gap is
  0.083 (-0.002 to 0.170). It keeps 49% of the market benefit, against 38% at random for the same
  money. Models disagree keeps 81%, against 56%. The groups are narrow, so other events are related
  too, such as crypto prices in different weeks.
- **Some forecasts were dropped for their wording.** An answer counts only if its option names match
  the question's exactly. That removed 63 of 16,438 locked forecasts, and 42 of those differed only
  by a quote mark, space or dash. The code also needs a usable try, with and without research, in
  each half of the tries. Undoing either changes the locked market gap by less than 0.001. These
  counts came from a one-off check that isn't in the repo.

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
| 2. Less concentrated than experiment B | Not supported: the top tenth holds 69%, the same share as in B* |
| 3. Carries over beats chance | Held, on the open half |
| 4. Uncertainty is needed but not enough | Wrong: the uncertain half holds no more than its share |
| 5. Some research hurts reliably | Held: events hurt on two tries were still worse on the other two, and 21 of 115 were hurt on both |

\* A tenth of B's number questions is three. They hold about 69% when one pair of answers picks them and
both pairs measure them. The four ways of splitting the answers give 50% to 77%, so this is rough, and
the check isn't in the repo. [B's README](../gap-fill-replay/README.md) gives 77%, which picks and
measures on all the answers.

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
| `final_test_result.txt` | What the final test printed. The test refuses to run again while this file exists |
| `test_final_test.py`, `test_afterwards.py`, `test_reproduce.py` | Check the final test, the later numbers and the paper comparison in the same way |
| `made_up.py`, `conftest.py` | The made-up events, and the guard that keeps these tests off the network |
| `afterwards.py` | What the final test led us to notice, and the first-label numbers the rule was registered with |
| `chart.py` | Stage 7: draws the write-up's chart. It and `afterwards.py` stop unless they reproduce `final_test_result.txt` |
| `benefit_against_cost.png` | The chart |
| `data/` | Everything downloaded or generated. Not committed |

Run them in that order from the repo root, for example
`python studies/when-research-pays/download.py`. Everything is free. To run the tests:

```bash
uv run pytest studies/when-research-pays
```

`make test` does not run them: a finished study should not hold back changes to the bot. The
labellers' prompts and full answers are not in the repo, only the labels they gave.

Data: [Forecast-Dojo](https://arxiv.org/abs/2609.28876), CC-BY-4.0.
