# Where research money pays off: two experiments

*2026-12-22, updated 2026-12-25 after both experiments ran and were written up.* The plan for two linked studies. Current status is in each study's README.

## The idea

Match spending to **what can still be learned**, not to how hard a question looks. Some
questions are hard because the answer is findable but missing. Others are hard because
nobody can know yet, and research spent there is wasted.

| | A. Where does research pay? | B. Did gap-fill change anything? |
| --- | --- | --- |
| Question | On which questions does paying for research help, and can a cheap look tell you beforehand? | Did sibyl's most expensive research step move its October forecasts? |
| Level | Choosing between questions | Choosing between steps on one question |
| Data | Forecast-Dojo: 230 public prediction-market events | Sibyl's 23 yes/no questions from the October 2026 MiniBench round, then its 30 number questions |
| New model calls | No forecasts. Three Claude models labelled the events | 288 |
| Cost | $0 | About $17.50, already spent |
| Files | `studies/when-research-pays/` | `studies/gap-fill-replay/` |
| Can show | Where research helped, and whether a rule finds those questions on unseen events | Whether the step was wasted on these questions |
| Can't show | That a question is unknowable, or that the rule works on sibyl | That moving a forecast made it better |

They meet at the end. If A finds a signal that works, B's step is the first place in sibyl
to try it.

## Experiment A: where does research pay?

### Claims

1. **Uneven.** The benefit is concentrated in some questions, beyond run-to-run noise.
2. **Predictable.** A cheap signal finds those questions better than chance, and better
   than spending where the forecast is least certain.
3. **Worth it.** Following the signal keeps at least 75% of the benefit for about half of
   the money, counting what the signal costs.

### Data

[Forecast-Dojo](https://arxiv.org/abs/2609.28876) publishes forecasts from 12 models, four
tries each, with and without research, plus the market price on each date. The 115 earlier
events are open. The 115 later ones are locked until stage 6.

Costs in the open half, averaged over the five models used here:

| | Cost |
| --- | --- |
| One forecast without research | $0.24 |
| One forecast with research | $4.22 |
| One forecast without research from each of the five models | $1.18 |

So a signal that needs all five models already costs over a quarter of a researched
forecast. One that needs a single model is much cheaper.

### How benefit is measured

- **Distance to the market:** the squared difference between forecast and market price,
  summed over the options. This is on the same scale as a Brier score.
- **Benefit:** the distance without research minus the distance with it, averaged over the
  five models and an event's usable dates.
- **Second check:** the same comparison using Brier scores on what actually happened.
- **Uncertainty in the results:** resample whole events 10,000 times for a 95% range.

### Rules fixed before exploring

- **Models:** GPT-5.6 Sol, GPT-5.5, GPT-5.4, Claude Opus 4.8 and Claude Opus 4.6, the five
  with the best researched scores in the paper.
- **Research** means the paper's tools without memory of earlier dates.
- **Forecasts left out:** unusable answers, and answers naming an option the question
  doesn't have. A model and date count only if both versions have a usable forecast.
- **Dates left out:** no market price, or four or more options priced almost evenly
  (entropy above 97% of the maximum), as newly opened markets often are. This was added
  after one such event appeared in a draft reading list. The cut-off uses only prices.
- **At most five signals** are compared, so that the best one isn't mostly luck.

### Stages

| Stage | Who | What happens | Decision |
| --- | --- | --- | --- |
| 1. Check the data | Done | All 36 scores in the paper's main table reproduced within 0.0005 | Passed |
| 2. Split | Done | 115 open, 115 locked, by date | Fixed |
| 3. Read | Done | Jess guesses on ten events whether research helped, and say why, then check | Reasons become candidate signals |
| 4. Explore | Done | Test claim 1, then compare signals, on the open half only | If the benefit is even, stop: that is the finding |
| 5. Commit | Done | Write one rule, and what would prove it wrong, in the study's README | If no signal beats chance, stop and report that |
| 6. Final test | Done | Run the rule once on the locked half | Reported whatever it says |
| 7. Publish | Done | One chart of accuracy against money spent, [a short write-up](../../studies/README.md), and the code | Jess reviews before anything is public |

**Stage 4, claim 1.** Rank events by benefit using tries 1 and 2, then measure how much of
the benefit the top half holds using tries 3 and 4. Swap and average. An even benefit gives
50%. The claim stands if the 95% range is above 50%.

**Stage 4, claim 2.** Rank events by each signal and measure the same share. Candidates:

1. **Uncertainty** of the no-research forecast (the rule to beat): one minus the sum of the
   squared probabilities, which is the Brier score the forecast expects of itself.
2. **Models disagree** without research: how far the five models sit from their average.
3. **Tries disagree** without research: how far one model's tries sit from their average.
4. **Topic,** as labelled by Forecast-Dojo. An event's score is the average benefit of the
   *other* events on its topic.
5. **Carries over** (from Jess's reading): would the latest reported state mostly carry over
   to the answer?

**Labelling "carries over".** *Yes* if the thing asked about already had a published value,
rank, count or status, and the answer is the same thing read a little later: a price, an
approval rating, a chart position, a film's second weekend. *No* if a new event or a first
reading settles it: a match, an election, an earnings report, an announcement, an opening
weekend, one day's weather. Claude labelled the open events from the question text alone,
before any signal was tested. The labels are in `studies/when-research-pays/carry_over.csv`.
Before the final test this became three labellers and
[a clearer rule](../../studies/when-research-pays/labelling_rule.md).

**Details fixed on 2026-12-24, before the first run.**

- Distance is measured for each single forecast, then averaged over tries, because one
  forecast is what the money buys.
- Signals 1 to 3 use two tries and the benefit uses the other two, then they swap. Otherwise
  one unlucky try would raise both.
- All five signals are compared on the 105 open events that were not in Jess's reading. Those
  ten were picked for extreme results and suggested signal 5, so they can't test it.
- When a yes/no or topic signal ties at the halfway mark, the tied events share the remaining
  places equally.
- Many events are near-copies, such as Bitcoin prices on neighbouring days. A second 95%
  range resamples groups of related events instead of single events, and it is the one to
  trust where the two differ.

**Predictions,** also written before the first run. Only the third is a signal.

1. *Big moves are earned.* For a perfect updater, the average Brier gain equals the average
   squared move ([Augenblick and Rabin](https://ideas.repec.org/a/oup/qjecon/v136y2021i2p933-985..html)),
   so gain divided by squared move should be near 1. Both are corrected for run-to-run noise.
2. *Concentrated, but less than in experiment B.* The top 10% of events hold less than the 69%
   found there.
3. *Carries over* beats chance. Claude had reached nearly the same idea from experiment B.
   Jess had not read it, so the two are independent.
4. *Uncertainty is needed but not enough.* The uncertain half holds most of the benefit, yet
   most events in it gain less than half of that half's average.
5. *Some research hurts reliably.* Events where research moved forecasts away from the market
   on tries 1 and 2 are still worse, on average, on tries 3 and 4.

**Stage 6.** The registered rule and its test are in
[the study's README](../../studies/when-research-pays/README.md). The chosen signal only says
yes or no, so "yes" and "no" events take the place of the two halves described here. The rule
passes only if the top half by the signal gained more than the bottom half on **both** distance
to the market and real outcomes, with each 95% range above zero. If only the market measure
passes, the result is "promising, not confirmed". "Better than uncertainty" is claimed only if
the range for that difference is also above zero.

**Power.** By a rough estimate, stage 6 has about an 80% chance of confirming a signal
whose top half holds 75% of the benefit, and about 40% if it holds 65%.

### Limits

- The market is a guide to what was knowable, not the truth.
- Research here means a news archive, not the live web that sibyl searches.
- Events were chosen partly because news about them existed.
- The files don't hold what the models read or wrote.
- The paper is a preprint, and no independent replication was found.

## Experiment B: did gap-fill change anything?

### Why this step

Gap-fill is a second research pass that looks for what the first one missed. It was the
largest single cost of the October round: about $28 of $69. About $12 of that went to the 23
yes/no questions tested here. If their forecasts are the same without it, that $12 can't
have improved them.

The first test is limited to yes/no questions by choice. Each forecast is a single
probability, so movement is easy to measure.

Jess added two follow-ups after seeing that result: the same test on the 30 number
questions, and the hurricane question again as if the page it depends on had opened. Their
rules were written before they ran and are in the study's README.

### Design

- Rerun one October forecaster, Claude Sonnet 5.5, on each saved prompt in two versions:
  complete, and with the gap-fill section removed.
- 23 questions x 2 versions x 3 tries = 138 calls. No new research, and no web access.
- The repeated tries show how much a forecast moves by chance.
- No outcomes are needed, because the test is about movement, not accuracy.

### Is the test valid?

| Question | Answer |
| --- | --- |
| Are these the prompts October used? | Yes. They are rebuilt from the run logs, and their lengths match October's bill to the token. |
| Is only gap-fill removed? | Yes, the script checks this. The section is about 25% of a typical prompt. |
| Could the model know the outcomes? | No. This version dates from 28 September 2026, and the first question opened on 19 October. |
| Do other sections repeat what gap-fill found? | None was written from it, since gap-fill runs last. Some facts overlap: on a typical question, 23% of its links already appear earlier. |
| Could a shorter prompt alone move forecasts? | Possibly. This matters only if forecasts move, so a control waits for that result. |

### Reading the result

The typical shift is the size of the change after subtracting what chance would produce.

| Result | Rule | What it means | What next |
| --- | --- | --- | --- |
| Too small to matter | The 95% range for the typical shift stays under 3 points | For this forecaster, gap-fill was close to pure waste on these questions | Consider turning it off for yes/no questions |
| Moved beyond chance | Not the above, and p below 0.05 | Gap-fill changed forecasts, for better or worse | Run the control: swap in another question's gap-fill section (69 calls, about $4) |
| Undecided | Neither | Forecasts were too noisy to tell | Three more tries may be added once (138 calls, about $8) |

Either follow-up needs its own go. The full analysis rules are in the study's README.

**Power.** In simulations, a typical shift of 5 points is almost always caught when
repeated forecasts vary by 2 to 4 points, and about 70% of the time when they vary by 6.

### Cost and approval

- Expected cost is $7.84, or $9.54 if every answer is as long as October's longest. The run
  stops before passing a limit set when it starts; the suggested limit is $10.
- Jess approved every run. They cost $7.78 (yes/no),
  $7.25 (number), $1.94 (hurricane) and $0.51 (the hurricane page with a warning added). The
  results are in the study's README.
- Any further paid run, including the control, needs its own go.

### Limits

- The number questions got two tries per version instead of three, so small shifts there are
  easy to miss.
- One forecaster stands in for all three. The published forecast is their median.
- With 53 questions from one round, it can show waste here but can't set a general rule.

## Order of work

1. **Done:** A's stages 1 to 6, and B's runs. A's rule failed its final test.
2. **Done:** [both written up together](../../studies/README.md).
3. **Done:** A's chart is at the top of [the project README](../../README.md).

Trying the rule inside sibyl on a new MiniBench round comes later, only if A's rule holds,
and needs its own go.
