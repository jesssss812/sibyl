# Did gap-filling change sibyl's October forecasts?

**Result (2026-12-23): yes, but most of the change was on a few questions.** Both the yes/no and the
number questions moved beyond chance. The hurricane question was also rerun as if the page it cites
had opened. With the official total on the page, gap-fill moved the forecast as much as before (+29
points). With only the page's table, which misled Sonnet, gap-fill pulled the forecast back down
(−23). These three tests cost $16.97, and a small check of the page reader's new warning cost $0.51.
None of them shows that the changes made forecasts more accurate.

| Test | Typical true shift (95% range) | Where it sits |
| --- | --- | --- |
| 23 yes/no questions | 5.7 points (1.1 to 9.6) | One question holds about 92% of the squared shift |
| 29 number questions | 5.8 points (2.6 to 8.5) | Three questions hold 77% |

The typical true shift is a root mean square, so the few large moves largely set its size. The middle
yes/no question moved 0.7 points and the middle number question 2.6, chance included.

After its first round of research, sibyl looks for gaps in what it found and pays for more
searches to fill them. In the October 2026 MiniBench round this gap-fill step was the largest
single cost: about $28 of $69.

The first test covers the round's 23 yes/no questions, which took about $12 of that $28. If their
forecasts are the same without gap-fill, that $12 cannot have improved them. A follow-up covers the
30 questions that ask for a number, which took the other $16.

## Results: yes/no questions

**By the rules set beforehand: moved beyond chance.** The two versions differ by 2.6 points on
average, where chance alone would give 1.4 (p = 0.001). The typical true shift is 5.7 points, with a
95% range of 1.1 to 9.6. sibyl's publishing limits do not change this. There is no consistent
direction: +1.3 points on average (−0.5 to +3.9). Answers to the same prompt varied by 1.8 points.
The replayed complete prompts land 1.7 points from Sonnet's October forecasts, so the replay behaves
like the original.

**One question drives the size.** On whether the Eastern Pacific hurricane season's energy total
would pass 350, Sonnet gave 42, 50 and 50% with gap-fill and 20, 25 and 18% without. Only the
gap-fill section gave a figure for the latest official total (342.4; rebuilt from the source it was
342.0) and reported a new storm system with a 90% chance of forming. All three answers with the
section used both.

**The other 22 questions barely moved.** The largest gap is 4.7 points and the typical true shift is
1.7 (range 0.9 to 2.3), which is real but under the 3-point line. Their gap-fill cost about $11 of
the $11.70. This split was made after seeing the results, so treat it as a description, not a test.

Still open: whether the changes made forecasts more accurate, and whether the hurricane question
could have been picked out before paying. The control has not been run, so part of the shift could
come from the longer prompt and not from what the section says. The hurricane outcome was
seen after this analysis was fixed: the official total reached 354.1 on October 29, so the question
probably resolved yes, the way gap-fill moved it.

## The test

Take the 23 yes/no questions from the round. Give one of October's forecasters, Claude Sonnet
5.5, the same briefing it had then, in two versions: complete, and with the gap-fill section
removed. Ask three times per version, because the same prompt gives a slightly different forecast
each time. That is 23 × 2 × 3 = 138 calls. No research is rerun and the model has no web access.

Sonnet is the cheapest of the three forecasters, and its October forecast was the median of the three
on 12 of the 23 questions.

## Is the test valid?

1. **Is this the text the forecasters saw?** Yes, taken from the run logs. The published
   comments are not usable: they change the headings and cut long briefings (12 of the 23 lost
   text). The logs hold the exact briefing for all 23, and match the research archive on the 17
   questions it covers. The rebuilt prompts also match the token counts October was billed for,
   on every question.
2. **Does another section repeat what gap-fill found?** No section was written from it. Gap-fill
   runs last, and everything above it, including the news summary, was finished first. Some facts
   do overlap: on a typical question, 23% of the links in the gap-fill section already appear
   earlier. That overlap is part of what is being tested.
3. **Could a shorter prompt alone move forecasts?** Possibly; the section is about a quarter of
   the prompt. This matters only if forecasts move, so the control waits for that result (see
   below).
4. **Could the model already know the outcomes?** No. The version used dates from 28 September
   2026, and the first question opened on 19 October. OpenRouter still serves that version.

## Analysis

Written before any results. Some wording in this and the later rules was clarified after the runs, and
one rounded figure corrected (55.6 to 55.7). No test or verdict rule changed. All shifts are in
probability points.

- **Chance:** how much the three answers to the same prompt differ.
- **Main test:** the average gap between the two versions, compared with the gap that appears
  when each question's six answers are dealt into two groups at random.
- **Size:** the typical true shift, meaning the gap left after subtracting what chance adds, with
  a 95% range from resampling the questions. It is a root mean square, so large moves count most.
  In simulations where every question shifts by the same amount, the range held the true value
  88% to 100% of the time.
- **Also reported:** the average direction, and the same test after sibyl's 5% to 95% publishing
  limits, which hide some small changes.

| Result | Rule | What it means |
| --- | --- | --- |
| Too small to matter | The top of the 95% range is below 3 points | For this forecaster, gap-fill was close to pure waste on these questions. |
| Moved beyond chance | Not the above, and p < 0.05 | The section changes forecasts. This does not show that it improves them. |
| Undecided | Neither | Report the range and claim nothing. |

If two or more questions are missing any of their six answers, no verdict is given
([rule 6](../../docs/strategy/eval-strategy.md)).

Three points is the line because a shift that size is worth little: about 0.4 points of log score
per question (on the usual 100 × ln scale), even if the forecast with gap-fill were exactly right.

**If forecasts moved,** run the control before crediting the content: swap in another question's
gap-fill section, so the length stays and the facts are irrelevant (69 calls, about $4).
**If undecided,** three more repeats may be added once (138 calls, about $8). Either needs its own go.

What the design can detect depends on how much Sonnet varies by chance, which is not yet known.
Simulated with `replay.py power`:

| Chance variation | No true shift: "too small" | True 5-point shift: "moved" |
| --- | --- | --- |
| 2 points | 100% | 100% |
| 4 points | 74% | 99% |
| 6 points | 39% | 70% |

## Follow-up: number questions

### Results

**By the rules below: moved beyond chance.** The versions differ by 4.9 points on average, where
chance alone would give 3.6 (p = 0.001). The typical true shift is 5.8 points (range 2.6 to 8.5).
Answers to the same prompt varied by 3.5 points, or about 0.12 spreads in the table further down. One
question was lost because an answer put its percentiles out of order, which the rules allow. All 120
calls succeeded and cost $7.25.

- **Concentrated again.** The three largest questions hold 77% of the squared shift: ships crossing
  Hormuz, deposits in the UN's Cali Fund, and dengue cases in Singapore. With this much noise, the top
  three would hold about 40% even if every question had shifted equally. The other 26, which took
  $14.56 of the $15.55, have a typical shift of 3.0 points (0.6 to 4.3; split made afterwards).
- **No single kind of finding explains the movers.** For Hormuz, gap-fill confirmed that the tracker
  was working and still showed zero ships. For the Cali Fund, it found no sign that pledged money had
  arrived, and the forecast moved back towards today's total.
- **"The cited page would not open" does not pick them out.** Those 13 questions shifted by 6.5
  points and the other 16 by 5.3.
- **The seven number questions about market prices did not move** (seen afterwards, so an idea to
  test, not a finding). On these, about a share, index, currency, oil or bond level, the typical true
  shift is 0.0 points (0.0 to 1.8). Their gap-fill cost $4.02. sibyl already has live price data for
  most of them. The yes/no questions do not fully agree: of the two about a price, one did not move
  and the other (Brent above $104) moved by 3.7 points.

The replayed complete prompts land 4.9 points from October's Sonnet, where chance variation alone
would give about 3.6. So the replay is close to October, but not a perfect copy of it.

### Rules

Written 2026-12-22, before the run.

The same test on the round's 30 questions that ask for a number (19 on a continuous scale, 11 with
whole-number answers), which took about $16 of the $28. Each version is asked twice, not three
times: 30 × 2 × 2 = 120 calls, about $7.37. A third round may be added once if
the result is undecided, with its own approval. Prompts are rebuilt and checked the same way, and all
30 match October's billed tokens.

**The measure.** These forecasts are a range, not one probability, so each answer becomes sibyl's
own forecast curve: for any cutoff, the chance of landing below it. The gap between two curves is
taken at every cutoff and averaged (root mean square), counting each cutoff by how likely the
forecasts say the outcome is to land near it. A gap of 3 points means the chance of landing below a
typical cutoff changes by 3 points. That is the yes/no test's unit, so everything else carries over:

- the same test against chance, the same correction for noise, the same 3-point line and the same
  three verdicts. Three points equals moving a bell-shaped forecast by a tenth of its standard
  deviation, worth about 0.5 points of log score even if the forecast with gap-fill were exactly
  right. No verdict if two or more questions are missing an answer.
- **Two extra numbers, chosen now** because the yes/no result raised them. They describe the result
  and do not change the verdict: the share of the squared shift held by the three largest questions
  (10% if every estimate were equal), and the typical shift on the 14 questions where a page the
  question cites would not open, against the other 16.

**What it can detect** (`numbers_replay.py power`; a spread is one standard deviation of the forecast):

| Chance variation | No true shift: "too small" | True 3-point shift: "moved" | True 9-point shift: "moved" |
| --- | --- | --- | --- |
| 0.1 spreads | 91% | 73% | 100% |
| 0.2 spreads | 12% | 23% | 100% |
| 0.4 spreads | 10% | 9% | 44% |

So it finds large shifts reliably when chance variation is 0.2 spreads or less, and may leave small
ones undecided. With no true shift, it wrongly
says "moved" about 5% of the time.

## Follow-up: the hurricane question with the page

### Results

Average chance of yes, with six answers in each cell (three in the October row):

| What the page reader showed | Without gap-fill | With gap-fill | Gap-fill's move |
| --- | --- | --- | --- |
| Page would not open, as in October | 21% | 47% | +26 (standard error 3) |
| Storm table | 93% | 70% | −23 (standard error 5) |
| Table and official total | 19% | 48% | +29 (standard error 3) |

- **With the right number on the page, gap-fill mattered just as much.** The official total alone
  did not move the forecast. Judging by the answers, what gap-fill added was the forecast of a new
  storm.
- **The table alone misled Sonnet.** It added up the rows, got 355.6, and took the 350 line as
  already passed. The official total was 342.0. The certificate fix by itself would probably have caused
  this on this question. The total did pass 350 later, so the wrong reading would have looked right.
- **Since then,** the certificate problem has been fixed (pull request 13). The page reader has also
  gained a warning for pages that load part of their data separately, and it fires on this page. It
  does not stop Sonnet from adding up the rows (tested below). The page reader now also opens the
  file itself when a page names one, so this page's official total is shown above its rows. How Sonnet
  reacts to that has not been tested.

All 24 calls succeeded and cost $1.94.

### Rules

Written 2026-12-22, before the run.

In October sibyl's page reader could not open the page the hurricane question resolves on, because
the Mac's list of trusted certificates was out of date. If the page had opened, how much would
gap-fill still have added?

The page is wound back to the forecast, because today's copy gives away the outcome. The rows come
from today's page, archived copies show finished storms are not revised, and the one active storm is
cut off using the National Hurricane Center's track. It is tested in two forms:

- **Storm table:** what the fixed reader would have shown. Its rows add up to 355.6, above the 350
  in the question, because they count all of a storm that was partly outside the basin.
- **Table and official total:** the page draws the total, 342.0, from a separate file the reader
  did not open at the time. This shows what a better reader would be worth.

Each form with and without gap-fill, six answers each: 24 calls, about $1.50. The result is
gap-fill's move in each form, next to October's +26 points. This is one question, so it gets a
standard error and no verdict. The gap-fill text stays as it was, although gap-fill might have
searched for something else had it seen the page.

### Follow-up: does the page reader's warning help?

Written 2026-12-23, before the run.

With only the storm table and no gap-fill, Sonnet averaged 92.5% because it added up the rows. With
the official total it averaged 18.8%. This repeats the storm-table version with the page reader's new
warning above each cited page's text, worded as the reader words it on October's archived copies. Six
answers, about $0.45, with a limit of $0.68.

- **The warning works** if the six answers average below 55.7%, halfway between those two results.
- **Also reported:** how many answers still treat 350 as already passed.

**Result: the warning is not enough.**

| What the page reader showed, without gap-fill | Average | Six answers |
| --- | --- | --- |
| Storm table | 92.5% | 91, 93, 90, 92, 93, 96 |
| Storm table with the warning | 86.3% | 82, 93, 84, 88, 86, 85 |
| Storm table and official total | 18.8% | 13, 15, 26, 20, 21, 18 |

Five of the six answers mention the warning, and all six still use their own sum of 355.6 as strong
evidence that 350 has been passed. Showing the official number works; saying that it is missing does not. The
six calls cost $0.51.

The storm table's six earlier answers are reused rather than asked again. It is one question and one
model, so it shows whether the warning can work, not how often it will.

## Limits

- It can show waste. It cannot show that a change made forecasts more accurate.
- The number test has two answers per version, so it can miss small shifts, and one question can
  look large by chance.
- It tests one forecaster. The published forecast is the median of three, and the others may use
  the section differently.
- "Too small" describes the questions together. One question could still have moved by several points,
  and three repeats cannot settle any single question.
- The control has not been run, so part of any shift could come from prompt length.
- The 95% ranges come from redrawing these questions, so they stand for other questions like them, not
  for the uncertainty about these ones. They do that poorly when one question holds most of the
  shift, as here: in a simulation of that pattern, the range held the wider value only about 60% of
  the time.
- These are 53 questions from one round, some on related events. That is not a general rule about
  gap-filling, or about research.

## Running it

From the repo root, using the project's Python. `<main>` is the main checkout, which is only read.

```bash
# Free. `prepare` comes first in each group, and the hurricane one also needs the yes/no one.
python studies/gap-fill-replay/replay.py prepare --backtests <main>/backtests
python studies/gap-fill-replay/replay.py dry-run      # a fake model, with the network blocked
python studies/gap-fill-replay/replay.py power
python studies/gap-fill-replay/replay.py analyze

python studies/gap-fill-replay/numbers_replay.py prepare --backtests <main>/backtests
python studies/gap-fill-replay/numbers_replay.py dry-run
python studies/gap-fill-replay/numbers_replay.py power
python studies/gap-fill-replay/numbers_replay.py analyze

python studies/gap-fill-replay/fixed_page.py prepare
python studies/gap-fill-replay/fixed_page.py analyze

uv run pytest studies/gap-fill-replay

# PAID. They cost $7.78 (yes/no), $7.25 (numbers), $1.94 (hurricane) and $0.51 (warning).
SIBYL_MODEL_TIER=prod python studies/gap-fill-replay/replay.py run --max-usd 10
SIBYL_MODEL_TIER=prod python studies/gap-fill-replay/numbers_replay.py run --max-usd 9.2
SIBYL_MODEL_TIER=prod python studies/gap-fill-replay/fixed_page.py run --max-usd 2.5
SIBYL_MODEL_TIER=prod python studies/gap-fill-replay/fixed_page.py run-warning --max-usd 0.68
```

A paid command refuses to start unless `SIBYL_MODEL_TIER=prod` asks for it, and each one needs the
operator's go for that run. It charges one key only, `SIBYL_EXPERIMENT_OPENROUTER_API_KEY`; if that key
is refused, the call fails rather than moving to another key. It stops once the next call could pass
`--max-usd`, counting everything earlier runs spent, and a call whose charge is unknown as the $0.25
held for it. An answer several times longer than any in October could still take it over. The same
command resumes, and never asks again for a saved answer, even one that could not be read.

Prompts, answers and the study's own spend ledger go to `results/`, which git ignores, so `prepare`
and `analyze` need files this repo does not hold. `make test` does not run the study's tests: a
finished study should not hold back changes to the bot.
