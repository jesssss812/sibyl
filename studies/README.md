# When is research worth paying for?

*Jess Sun, December 2026*

An AI forecaster can answer a question straight away for about $0.25, or research it first for about
$4. I build [sibyl](../README.md), a forecasting bot that runs on a small budget, so I wanted to know
where that $4 makes a difference, and whether you can tell before paying it.

**What I found:**

- **The benefit is uneven.** Research helps a lot on a few questions and little on most. It makes
  some forecasts worse.
- **My rule for finding those questions failed.** It looked good on the earlier events I used to
  choose it. On later ones, it didn't clearly beat choosing at random.
- **One lead is worth testing next.** Research paid off more where several models disagreed before
  doing any. I only checked this on the later events after the test, so it isn't confirmed.

![Share of research's benefit kept against the cost of a forecast. The registered rule sits close to the line for choosing at random on both measures. Researching where models disagree sits above it.](when-research-pays/benefit_against_cost.png)

## Study 1: choosing which questions to research

**The data.** [Forecast-Dojo](https://arxiv.org/abs/2609.28876) has AI forecasts of 230
prediction-market events, made with and without research, along with their costs. I used its five
strongest models. The forecasts were already published, so I paid for none.

**The measure.** Research helps if it brings a forecast closer to the market price. As a second check,
I used what really happened.

**The rule.** I read ten of the earlier events, guessed where research had helped, then looked at the
answers. That gave me an idea: pay for research only when the latest reported state would mostly carry
over to the answer. An approval rating next week is a yes. A soccer match is a no. I compared five
signals on the other 105 earlier events, and this was the only one to beat chance on both measures. It
kept 79% of the benefit for 62% of the money.

**The test.** I published the rule and what would prove it wrong, then ran it once on the 115 later
events:

| Way of spending | Cost per forecast | Benefit kept: market (95% range) | Real outcomes |
| --- | --- | --- | --- |
| Always research | $3.99 | 100% | 100% |
| My rule | $2.22 | 59% (33 to 82) | 47% (22 to 75) |
| Random, for the same money | $2.22 | 53% | 53% |
| Where models disagree (not confirmed) | $2.42 | 84% (67 to 94) | 82% (66 to 95) |

**Why it failed.** The questions my rule would skip gained far more in the later half than in the
earlier one, led by four on Bulgaria's election. My read is that research helps wherever the news
already holds the answer, and polls before an election count too.
[Hindcast](https://arxiv.org/abs/2607.14051) found something similar: searching Reddit helped only
when people there had already discussed the event.

**What held up on both halves.** The top tenth of events held 69% of the benefit in the earlier half
and 46% in the later one. Research made about one event in five worse, on two separate sets of tries.

## Study 2: one expensive step in my own bot

After its first round of research, sibyl looks for gaps and pays for more searches to fill them. In
October's MiniBench tournament on Metaculus, this step cost about $28 of the round's $69. If the
forecasts are the same without it, that money was wasted.

**The test.** I gave one of sibyl's three forecasters, Claude Sonnet 5.5, its October briefings again,
with and without that section. I asked several times each way, to separate real changes from chance.
This cost about $17.50.

**The result.** The step did move forecasts, but mostly on a few questions. One of the 23 yes/no
questions held about 92% of the movement (as squared change), and three of the 29 number questions
held 77%. This shows that forecasts moved, not that they got better.

**The one that moved.** That yes/no question asked whether the Eastern Pacific hurricane season's
energy total would pass 350. In October, sibyl couldn't open the official page. I replayed the
question as if it had:

| What sibyl got from the page | Chance of yes, without the extra step | With it |
| --- | --- | --- |
| Nothing, as in October | 21% | 47% |
| The table of storms | 93% | 70% |
| The table and the official total | 19% | 48% |

With only the table, the model added up the rows, got 355.6, and decided the line had already been
passed. The official total was 342.0. Warning it that the total was missing barely helped (86%).
Showing the total did (19%). The season did pass 350 later, so the misreading would have looked right.

sibyl now [opens the file that holds the total](https://github.com/jesssss812/sibyl/pull/13). I
haven't tested how that changes its forecasts.

## What I take from both

- **Most of the effect sits on a few questions,** and finding them beforehand is the hard part.
  Without a separate set of events to test on, my rule would have looked right.
- **Check what the research returned before buying more.** One missing number moved a forecast by more
  than 70 points.

## What's next

I'd like to test disagreement between models on events nobody has looked at, with the cut-off fixed in
advance. Asking five models without research costs about $1.16 a question. Researching it with all five
costs about $20.

## Limits

- The ranges are wide. My rule could still be a little better than random, or worse.
- The market price is a guide to what could be known, not the truth.
- In study 1, research meant a news archive, not the live web, and events were chosen partly because
  news about them existed.
- Study 2 covers one forecaster and one tournament round.

## How it was done

I chose the questions and the rule. Claude wrote the code, ran the analysis and drafted this page.
Three Claude models labelled each event separately, using only the question. The
[rule](https://github.com/jesssss812/sibyl/commit/4fe031e) and the
[labels and test](https://github.com/jesssss812/sibyl/commit/98f9a4e) were public before the
[result](https://github.com/jesssss812/sibyl/commit/c482e8d).

Full details, including everything I changed along the way:
[study 1](when-research-pays/README.md) and [study 2](gap-fill-replay/README.md).
