# Does the four-view result depend on the prompt?

This supplement keeps the [primary protocol](RAIL_PLAN.md) fixed. In the development sample, Qwen3 0.6B frequently selected the first row in every display. The larger checkpoint often changed its answer less predictably. Two obvious concerns are the constrained decoder and the decision to translate real clocks to a fictional station. Test both on **every pair in the first prospective half hour**. The other five windows are outside this diagnostic.

| Panel | Board shown | Decoding |
|---|---|---|
| Original forecast | Pier → Hill with shifted clocks | A/B menu |
| Plain | Same as original | Free greedy output |
| Local menu | Actual stations and Helsinki times | A/B menu |
| Local plain | Actual stations and Helsinki times | Free greedy output |

Use the two ends of the Qwen3 scale in this study, 0.6B and 8B. Keep the same four displays and ten-token cap. Labels stay A and B. Replace Pier and Hill with the public origin and destination, and shift the clock back to Helsinki in both local panels. This changes names and clock together. It cannot isolate the effect of a single city name or digit.

Only an exact uppercase `A` or `B` after trimming outer whitespace counts. An invalid reply is `?`. Keep the whole denominator. Report identical four-reply sequences, invalid replies and whether all four choices identify the same train. This is an offline sensitivity check on the **inputs**. It receives no actual arrivals and adds no entries to Sentry or the primary model leaderboard. The original forecast is fixed before running this check.

Run `python3 rail_controls.py --audit` to read the posted comparison once available. The [source](rail_controls.py) can also repeat the local calls with the two pinned checkpoints. See the [data attribution and limitations](RAIL_PLAN.md#data-rights).
