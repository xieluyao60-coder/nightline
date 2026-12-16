# The early shift

Can Nightline get the complete batch out in time? [Six fresh windows](MORNING_PLAN.md) in the Helsinki morning repeat the [15 December test](RAIL.md). Yesterday's 273/581 remains in the record. This page will keep the repeat separate. Every board and prediction is public before any score is calculated.

## Two public clocks

For each window, the first commit contains the live board and the kiosk's decisions. The second adds all four answers from all eleven models and the mandatory clock check. Use the GitHub Pages workflow creation time for each matching commit. Neither commit time from the test machine nor the time the site finishes building is the deadline check.

The six batches cover 532 pairs on 162 trains. The kiosk and full batch have [separate receipts](evidence/rail/morning-kiosk.json). The [local elapsed times](evidence/rail/morning-timing.json) include all seven board reads, projection, checks and the Git pushes. Full-batch timings include model loading and inference. Timings exclude waiting for the site build and for delivery to Sentry.

## What was available before boarding?

After seeing the first two windows, I added an [archive check](morning_history.cjs) to investigate the misses. It cannot alter any score. Use the history of each train to check whether its exact original version and calls appear at or before the HTTP date on the board. Then, only for corroborated pairs with valid outcomes and calls, compare the last known estimates available one minute before the first scheduled departure. This retrospective check uses the railway’s version timestamps. It cannot establish what a passenger could have seen or whether there was time to switch platforms.

## Reproduce the code used for the forecasts

The [source snapshot](https://github.com/xieluyao60-coder/nightline/tree/3677411d0470336af700d4f5ade790639f4a10a4) was [recorded by GitHub](https://github.com/xieluyao60-coder/nightline/actions/runs/49705289472) at 02:53:00 UTC, before M1. It adds the morning telemetry environment and accepts M1–M6 on the command line. The earlier kiosk and evening audits pin exact source bytes, so the repeat executes this snapshot separately. The selection rules, prompts, model loader and scoring code are unchanged.

To replay M1 after publication from a clone with the pinned local checkpoints and dependencies, provide a JSON mapping from model name to absolute directory. The model run below is offline. A replay cannot establish when the original answers were public.

```sh
mkdir -p out/morning-source
git archive 3677411d0470336af700d4f5ade790639f4a10a4 -- '*.py' docs/arrivals.js publish_board.cjs evidence/checkpoints.json evidence/rail/extra.json | tar -xf - -C out/morning-source
cp evidence/rail/m1-board.json out/morning-source/evidence/rail/
node out/morning-source/publish_board.cjs m1 | cmp - evidence/rail/m1-kiosk.json
NIGHTLINE_RAIL_STUDY=morning python out/morning-source/rail_agent.py evidence/rail/m1-board.json --paths /absolute/path/to/paths.json --out out/m1-local.json
```

Railway data © [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/railway-traffic/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected and paired calls, converted clocks and subsequent comparisons. [Source terms and limitations](https://www.digitraffic.fi/en/terms-of-service/) apply.
