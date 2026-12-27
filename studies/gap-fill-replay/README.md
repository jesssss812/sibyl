# Did gap-filling change sibyl's October forecasts?

**Result (2026-12-22): yes, but most of the change was on one question.** Forecasts on the 23 yes/no
questions moved beyond chance, by a typical true shift of 5.7 points (95% range 1.1 to 9.6). One
question holds about 92% of the squared shift. The typical true shift is a root mean square, so that
question largely sets its size: the middle question moved 0.7 points, chance included. This does not
show that the change made forecasts more accurate.

After its first round of research, sibyl looks for gaps in what it found and pays for more
searches to fill them. In the October 2026 MiniBench round this gap-fill step was the largest
single cost: about $28 of $69.

This test covers the round's 23 yes/no questions, which took about $12 of that $28. If their
forecasts are the same without gap-fill, that $12 cannot have improved them. The
other $16 went to 30 questions that ask for a number, which this test leaves out.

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

Written before any results, though some wording was clarified afterwards. No test or verdict rule
changed. All shifts are in probability points.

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

## Limits

- It can show waste. It cannot show that a change made forecasts more accurate.
- It tests one forecaster. The published forecast is the median of three, and the others may use
  the section differently.
- "Too small" describes the questions together. One question could still have moved by several points,
  and three repeats cannot settle any single question.
- The control has not been run, so part of any shift could come from prompt length.
- The 95% ranges come from redrawing these questions, so they stand for other questions like them, not
  for the uncertainty about these ones. They do that poorly when one question holds most of the
  shift, as here: in a simulation of that pattern, the range held the wider value only about 60% of
  the time.
- These are 23 questions from one round, some on related events. That is not a general rule about
  gap-filling, or about research.

## Running it

From the repo root, using the project's Python. `<main>` is the main checkout, which is only read.

```bash
# Free
python studies/gap-fill-replay/replay.py prepare --backtests <main>/backtests
python studies/gap-fill-replay/replay.py dry-run      # a fake model, with the network blocked
python studies/gap-fill-replay/replay.py power
python studies/gap-fill-replay/replay.py analyze
uv run pytest studies/gap-fill-replay

# PAID: it cost $7.78 (expected: $7.84, or $9.54 if every answer were as long as October's longest)
SIBYL_MODEL_TIER=prod python studies/gap-fill-replay/replay.py run --max-usd 10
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
