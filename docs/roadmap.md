# Roadmap

One line per open item, with a pointer to where the detail lives. No prose is copied
here: this is an index of things not done, not a design document.

`bottega:` paths are in the [bottega](https://github.com/jesssss812/bottega) repo, whose
`FUTURE.md` is the long-form design log this fork deliberately does not carry.

## Inherited from bottega's FUTURE.md

High-priority items, unchanged in status by the fork. See `bottega:FUTURE.md` for the
argument behind each.

- Frozen-triple numeric watch — the 3-member roster's fragile numeric lean vs. the full
  roster was accepted as a ship-and-watch bet. `bottega:FUTURE.md`
- Price the high→xhigh reasoning-effort premium — currently unmeasured on the one slot
  still paying it. `bottega:FUTURE.md`
- Gemini on the primary OpenRouter key — the `gemini-3.1-pro` blocklist entry is a
  workaround for Metaculus-side BYOK routing, now a documented setting rather than a code
  TODO. `bottega:FUTURE.md`, and the default of `OPENROUTER_PRIMARY_KEY_BLOCKED_MODELS`.
- Gap-fill v1 vs v2 comparison on ~20 prod questions — the gate v2 was meant to clear.
  `bottega:FUTURE.md`
- Summarizer effort and prompt were changed together and neither was measured. Measure
  them together or not at all. `bottega:FUTURE.md`
- Promote the core pipeline to strict type checking. `bottega:FUTURE.md`
- Fund `OPENROUTER_API_KEY` for a 64k-token Opus reservation before the next scheduled
  prod run: without a grant budget the Opus forecaster and stacker bill it.
  [decision](decisions/2026-10-14-one-forecast-route.md)
- First paid, unscored grant run: confirm the grant pays first, that responses carry the
  full charge (otherwise each grant call holds $2 until reconciled), and that
  `reconcile` closes the rest. [experiment-funding](runbooks/experiment-funding.md)
- Price direct-service attempts (AskNews, Exa, Google, Anthropic) from invoices; the
  ledger counts them at an estimated $0. [experiment-funding](runbooks/experiment-funding.md)
- Validate the 2026-10-08 model refresh on one paid, unscored run before a scored
  one, and decide whether the ablation `prod` lineup (`eval/ablation/run_stacker.py`,
  `eval/ablation/forecaster_lineup.py`) should follow it or stay frozen.
  [decision](decisions/2026-10-08-model-refresh.md)

## Deferred by the clean fork

Found during the restructure, deliberately not fixed under the plan's "no rewrites the
plan does not name" rule.

- **Ops scripts point at the wrong GitHub repo.** `sibyl/ops/{download_research,
  download_run_logs,download_raw_research,backfill_research_from_logs,sync_all}.py` all
  default `--repo` to `No-Stream/metaculus-bot`, the upstream nostreambot repo, rather
  than the operator's own. Every artifact download therefore targets a repo whose Actions
  artifacts the operator does not own. Inherited from bottega; likely a latent bug there
  too.
- **Cross-file test isolation leak, pre-existing.** Running
  `tests/unit/test_provider_flag_and_logging.py` before
  `tests/unit/test_research_orchestrator.py` leaves a process-global counter set, so a
  freshly constructed bot reports `alertable_count == 4`. Reproduces on bottega. Does not
  fire in full-suite collection order, so the suite is green. Probably the provider-health
  or prediction-market source-loss counter; `test_cli.py`'s reset fixture covers the CLI
  tests only.
- **Two lines of `value_extraction.py`'s JSON-repair error branch lost coverage** in the
  full-suite run, though the same test files give identical coverage in isolation. An
  ordering artifact rather than a lost test; see
  [decisions/0001-parity-contract.md](decisions/0001-parity-contract.md).
- **`forecasting/bot.py` imports `eval/performance/parsing.py`** for comment annotation —
  a dependency from the forecasting path onto the eval layer. Noted in the plan as
  known-and-left-alone.
- **The eval `compare` command reads only backtest data.** Ablation and performance runs
  write different shapes and cannot be compared with it yet.
- **docs/architecture-notes.md was never written.** [vision.md](strategy/vision.md) makes it the
  comprehension checkpoint gating repo surgery; the surgery happened first.
- **A golden scenario relies on the network guard.** `pipeline_conditional_stacking`
  does not stub `run_targeted_search`; its record (`search_failures=5`) holds only
  because the guard makes the real call fail. Stub it so parity never depends on egress.

## Free roster (repaired 2026-09-02 and 2026-12-24)

The first end-to-end run found two faults, both now fixed in `sibyl/config/models.py`:

- `qwen/qwen3-next-80b-a3b-instruct:free` had been **withdrawn** by OpenRouter and
  answered 404 on every question. Replaced.
- `gemma-4-31b-it:free` was 429 rate-limited every time because it served as a forecaster
  *and* all five utility slots. The forecasters became three distinct vendors
  (nemotron / minimax-m3 / glm-5.2), none of them the utility model, so the load spreads
  across four free pools instead of one.

Two tests enforce the shape that broke: no forecaster may share the utility model, and
forecaster vendors must be distinct. A third, `tests/live/test_free_tier.py`, checks the
roster against OpenRouter's live catalogue — the only check that catches a withdrawal,
since a withdrawn slug still ends in `:free`.

Verified by a second run: survivors went 1/3 -> 2/3 and gemma was never rate-limited.

By 2026-12-24 OpenRouter had withdrawn all three forecasters, so every free run failed. They
are now nemotron-3.5-super-vl, particle-1 and glm-5.3, and `make e2e_free_no_publish` went
from 0/3 survivors to 2/3 or 3/3: glm-5.3 was rate-limited in three of four runs that day.

**Still open:** two ablation defaults also point at withdrawn free models. With the leakage
detector gone (`DEFAULT_DETECTOR_MODEL` in `sibyl/eval/ablation/leakage_screen.py`), every
question that has research is dropped after the research is paid for; the stacker's backup
parser is `DEFAULT_PARSER_MODEL` in `sibyl/eval/ablation/run_stacker.py`. Choose replacements
before the next ablation run, and add both to the live catalogue test. Separately, resuming
from an ablation cache made before a roster change mixes old and new forecasters, because
`sibyl/eval/ablation/cli.py` loads it without `lineup_filter`.

**Still open, and not a roster bug:** each free model has one UPSTREAM pool shared by
everyone on OpenRouter's free tier, so any of them can be 429 rate-limited for a while. That
is a function of the hour, not of our configuration, and swapping models to chase it is a
treadmill. Two live questions follow from it:

- ~~Should the free tier treat a dropped forecaster as alertable?~~ **Decided 2026-09-02:
  no.** `alertable_total` excludes `forecasters_dropped` in the free tier only. The caveat
  — a green free run can have lost forecasters, so read the log rather than the exit code
  — is in [decisions/0003-model-tiers.md](decisions/0003-model-tiers.md), AGENTS.md and
  the README.
- `/api/comments/` returns 403 for the current `METACULUS_TOKEN` while `/api/posts/<id>/`
  succeeds, so the token is valid and that endpoint is specifically restricted. Nothing in
  the bot's publishing path needs it, but `sibyl/eval/performance/collector.py` fetches
  comments to score past forecasts, so performance analysis will hit the same wall until
  the token's scope is widened.

## Dependency advisories (inherited)

`osv-scanner.toml` suppresses five cryptography advisories, all on 46.0.6, all with fixes
that are unreachable while `asknews 0.13.54` caps `cryptography<46.0.7`. They go the
moment that cap lifts — re-run `make audit` at the next asknews or forecasting-tools bump
and prune whatever no longer fires. The backlog is inherited rather than introduced:
bottega's CI fails its audit job on the same lockfile. As of 2026-12-24 asknews 0.17.0 has
lifted the cap (`cryptography<50.0.3`), so upgrading asknews would clear all five.

It also suppresses four advisories that had no fixed release on 2026-12-24: three in orjson,
which only asknews requires, and one in pillow. Remove each once a fix is published.

The three aiohttp advisories found at the same time were NOT suppressed, because their
fix was reachable: bumped 3.14.1 -> 3.14.3, a lock diff touching that package alone.

2026-12-24: litellm went 1.92.2 -> 1.101.3 for the same reason. Two things to follow up.
Importing it now tries its GitHub price list three times with waits between, so a start
with GitHub unreachable takes about 10 s, and longer if GitHub asks it to wait.
`LITELLM_LOCAL_MODEL_COST_MAP=True` avoids that, but the bundled list lacks the newest models.
And `_skip_mcp_handler` in `sibyl/research/agentic/llm.py` may no longer be needed.

## Constraints worth knowing before changing things

- `forecasting-tools` is pinned to `==0.2.92`, and the six
  `tests/integration/test_framework_*.py` files pin live behaviour of that exact version.
  A version bump means re-reading them, not re-recording them.
- Two log lines are parsed telemetry contracts and keep the pre-fork
  donated/personal vocabulary on purpose: the `PAID PERSONAL-KEY FALLBACK` line and the
  end-of-run summary's `personal_key_fallback=` / `donated_404=` / `donated_key=` fields.
  Renaming them orphans every archived telemetry record. See
  `sibyl/telemetry/markers.py`.
- `eval/ablation/forecaster_lineup.py` re-exports the config roster's free lineup, so
  ablation results from either side of a roster change are not directly comparable. The
  comment on `FREE_FORECASTER_MODELS` there lists the changes.

## Evaluation study registration pending

The historical backtest harness now records frozen manifests, per-question results,
research hashes, endpoint plans, and explicit drop accounting. Legacy score and
comment-derived artifacts remain descriptive where they lack those identities.
The live performance collector still receives only each question’s latest forecast
and latest comment without an event-level join; its new
`forecast_comment_link_status=unverified_legacy` field makes that limit explicit.
Persist event IDs, timestamped forecast histories, variant IDs, and research
identities before using live data for a forward rank-prediction study.

The cheap-agreement study still needs a prespecified spread threshold, loss margin,
primary contrast, tail measure, multiplicity rule, and power calculation for the
bucket endpoint. Cross-tier disagreement alone cannot prove correlated error.
No router is enabled. Pooled scoring remains pending a versioned definition.

## After the first MiniBench round

- Measure the Sonnet 5.5 third forecaster against the Gemini era once the round resolves; the July screen suggests a same-vendor member may not replace Gemini's diversity. `docs/decisions/2026-10-18-first-minibench-round.md`
- Re-screen forecaster compositions offline once comment reads work again: `/api/comments/` returns 403 for the bot token, and the cached July dataset is gone. `docs/runbooks/performance-analysis.md`
- Count Anthropic 429s in the round's logs: Opus and Sonnet now start together on every question, on one grant route. `docs/runbooks/minibench-readiness.md`
- The polling loop has no supervisor: a sleeping or rebooted machine stops it silently. `sibyl/ops/minibench_loop.py`
- The polling loop stops when the grant less one full run budget falls below the floor, though a run spends one question at a time; on 2026-10-20 it stopped with $23 left and missed four questions. Size each run's budget to what is left (the round cap, the grant less the floor), and require only one question's peak in-flight holds (4 calls at $2, $8 measured) to start a run. `sibyl/ops/minibench_loop.py`
- `write-off` refuses a zero provider total, so the $2 hold on `grant-demo-20261017T003245Z` (a `:free` call that cost nothing) stays open. `docs/runbooks/experiment-funding.md`
- Date and conditional questions are skipped as unsupported types. `sibyl/forecasting/bot.py`
- Re-measure stacking on binary and multiple choice: it was switched off on 2026-05-29 on a tie (p=0.496) with an Opus 4.5 stacker, never re-tested on the current stack. Numeric stays off (median beat stacking on CRPS, p=0.042). `docs/architecture/overview.md`
- Price Opus 5.5 at `high` against `xhigh` with a paired run: an estimated $0.05–0.10 a question, about $3–6 a round, accuracy effect unknown. `sibyl/config/models.py`
- Test whether disagreement between models, before any research, finds the questions where research pays, on events nobody has looked at. Fix the cut-off first and score the average of the models' forecasts. It can only save money where several models forecast anyway, and sibyl would need to ask its three before research, not only after. `studies/when-research-pays/README.md`
- Put the chart of research's benefit against its cost at the top of the project `README.md`, the last step of the research plan. `docs/plans/2026-12-22-where-research-pays.md`
- A data file that a question cites directly is cut at its first 6,000 characters, so a long one in date order shows its oldest rows; only a file found through a page is shortened to its latest. `sibyl/research/resolution_source.py`
- Test whether a forecaster uses the opened data file: on the storm question a stated official total worked and a warning that it was missing did not. `sibyl/research/data_file.py`
- Most of gap-fill's effect on one forecaster's October answers sat on a few questions. Still open: whether a longer prompt alone explains part of that (the control was not run), and whether the questions it moves can be picked out before paying. `studies/gap-fill-replay/README.md`
- A chart's JSON that keeps its dates apart from its figures (Chart.js: `labels` beside `datasets[].data`) is cut at different places in each, so the latest figure can seem to belong to a later date. Lists in the same object are cut together. `sibyl/research/data_file.py`
- A cited page that redirects to a malformed address raises `ValueError` out of the page reader and costs the whole section; found in review, not reproduced. `sibyl/research/resolution_source.py`
- The v2 gap-fill's `fetch` tool reads pages through the same text extraction but neither opens their data files nor warns about them, so it can report a home-made total as a finding. `sibyl/research/agentic/tools.py`
- `OPENROUTER_API_KEY` had $3.48 left on 2026-10-18; a run without the grant needs about $1.40 per Opus request. `docs/runbooks/operations.md`

## Repo standardization

- Fold the five remaining "Agent-facing detail (relocated from `AGENTS.md`)" sections
  into the body of their docs, as was done for `docs/runbooks/operations.md`'s key routing. Each
  overlaps the prose above it. `docs/architecture/overview.md`, `docs/architecture/numeric-pipeline.md`,
  `docs/runbooks/performance-analysis.md`, `docs/architecture/probabilistic-tools.md`, `docs/architecture/research.md`
- The reference docs still name files from the pre-fork layout: `forecaster.py`,
  `forecaster_runners.py`, `constants.py`, `llm_configs.py`, `aggregation_pipeline.py`,
  `credit_telemetry.py` and about ten more, mostly in `docs/architecture/overview.md`. Map
  each to its `sibyl/` module, then extend `tests/unit/test_docs_paths.py` to check bare
  `.py` names, which it skips today. Code comments carry the same names; sweep those
  separately. `docs/architecture/`, `docs/runbooks/`
