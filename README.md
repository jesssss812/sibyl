# sibyl

A forecasting bot for [Metaculus](https://www.metaculus.com/). It fetches open questions,
researches them, asks an ensemble of models for a forecast, aggregates the answers, and
publishes a prediction with its reasoning.

## When is research worth paying for?

An AI forecaster can answer a question straight away for about $0.25, or research it first for
about $4. sibyl runs on a small budget, so I wanted to know where that $4 makes a difference, and
whether you can tell before paying it. I tested this on 230 prediction-market events, using AI
forecasts published by [Forecast-Dojo](https://arxiv.org/abs/2609.28876).

![Share of research's benefit kept against the cost of a forecast. The registered rule sits close to the line for choosing at random on both measures. Researching where models disagree sits above it.](studies/when-research-pays/benefit_against_cost.png)

- **The benefit is uneven.** Research helps a lot on a few questions and little on most. It makes
  some forecasts worse.
- **My rule for finding those questions failed.** I published it before testing it on 115 later
  events (the "registered rule" in the chart). It didn't clearly beat choosing at random.
- **One lead is worth testing next.** Research paid off more where several models disagreed before
  doing any. I only checked this after the test, so it isn't confirmed, and it only saves money if
  you run several models anyway.

A second study replayed one expensive step in sibyl itself, the extra searches it pays for after its
first round of research. They did move forecasts, but mostly on a few questions. Whether they made
them more accurate is still untested.

**[Read the short write-up of both studies](studies/README.md)**

## Attribution

sibyl is a fork of [nostreambot](https://github.com/No-Stream/metaculus-bot) by
No-Stream, used under the MIT license, which is itself built on the
[Metaculus bot template](https://github.com/Metaculus/metac-bot-template). nostreambot
placed 9th in Fall 2025 (top open-source) and 10th in Spring 2026; the forecasting engine,
the numeric PCHIP pipeline and the ensemble design are its work. The `LICENSE` file keeps
the original copyright alongside this fork's.

What is new here, relative to that upstream:

- **Reference-class retrieval** — surfacing resolved Metaculus questions similar to the
  one being forecast, as a base-rate anchor.
- **Open-vs-resolved guard** — refusing to treat an already-resolved question as open.
- **Zero-cost fixture backtest** — the whole eval path on a seeded fake model, so the
  harness can be validated without spending anything.
- **Ensemble agreement telemetry** — measuring how much the forecasters actually disagree,
  which is what conditional stacking routes on.
- **Claude web search** — a second search index alongside OpenAI's. The Anthropic slots
  went direct for a while after an exhausted key cost a run three forecasters; since
  2026-10-18 every model call goes through OpenRouter, the grant first.
- **Model tiers and the spend guard** — see below.
- **The free test lane** — the entire pipeline, end to end, at zero API spend.
- **Eval consolidation** — one entry point, and a paired `compare` that refuses to report
  a summary it cannot support.
- **This restructure** — ten purpose-named packages, proven equivalent to the original by
  a golden parity harness rather than by assertion.

## Quickstart

```bash
uv sync --dev
cp .env.template .env    # then fill in METACULUS_TOKEN and OPENROUTER_API_KEY
make test
```

Run the pipeline end to end at **zero API spend**, against the unscored
`bot-testing-area` tournament:

```bash
make e2e_free
```

A single mode, explicitly:

```bash
uv run python -m sibyl test --tier free --max-questions 3
```

## The cost rules

1. **Free is the default.** With `SIBYL_MODEL_TIER` unset every model slot is an
   OpenRouter `:free` slug. Spending requires asking, via `--tier prod` or
   `SIBYL_MODEL_TIER=prod`, which is what the production workflows set.
2. **Free models never publish to a scored tournament.** `tournament`, `minibench` and
   `cup` are refused on the free tier before anything is built. Only `test`, which
   publishes to the unscored sandbox, is allowed.
3. **Tests cannot spend.** An autouse guard in `tests/conftest.py` blocks every non-local
   socket for the whole suite. The live tests, which opt out, use `:free` models only.

`make e2e_free` costs nothing but it does **publish** — real comments on real questions,
in a tournament where nothing is scored. It also exits 0 even when free models drop out
(their shared upstream quotas rate-limit constantly), so read the log's
`SYSTEMATIC_FORECASTER_FAILURE` and `forecasters_dropped=` lines rather than the exit
status. Production runs still go red on a dropped forecaster.

## Where to look next

- [docs/README.md](docs/README.md) — the documentation index.
- [studies/README.md](studies/README.md) — the research studies, with code and results.
- [AGENTS.md](AGENTS.md) — the always-true rules, for humans and coding agents alike.
- [docs/architecture/overview.md](docs/architecture/overview.md) — how a forecast is actually produced.
- [docs/runbooks/operations.md](docs/runbooks/operations.md) — running it, and what the telemetry means.
- [docs/decisions/](docs/decisions/) — why things are the way they are.
- [docs/roadmap.md](docs/roadmap.md) — what is not done.

Licensed under the MIT License. See [LICENSE](LICENSE).
