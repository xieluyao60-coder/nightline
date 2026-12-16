# The early shift

[Swap the train labels](https://xieluyao60-coder.github.io/nightline/rail.html#morning) · [Replay the 15-minute miss](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m5-089#morning-misses) · [Read the plan](MORNING_PLAN.md) · [Compare 15 December](RAIL.md)

**The chosen train arrived first in 511 of 532 comparisons. All 532 predictions beat the publication deadline.** The 16 December repeat cleared the 95% target at **96.05%**. A kiosk that compared the posted arrivals directly made the same choices. The printed timetable scored 510.

The most accurate model on the original display, Qwen3 8B, got **512**. I kept the rows in place and exchanged A and B. It got **37**. In the first half hour alone, 63 out of 63 became zero.

## Where the time went

On [15 December](RAIL.md), the eleven-model batch earned 273/581 (46.99%). I published 299 predictions too late. Among the 282 remaining choices, 273 were right (96.81%). Both results stand. The new day made it possible to judge every pick, including all 21 mistakes.

On 16 December I used seven station feeds in 16 directions around Helsinki. I took fresh boards about 20 minutes before each half-hour window, published the kiosk’s choices immediately, and published the full batch as soon as its checks finished. The laptop was plugged in with idle sleep inhibited. The site build and Sentry delivery could finish later. Different services ran on the two dates. These numbers cannot isolate a hardware effect or establish model learning.

Times are in Helsinki (UTC+2). Open either timestamp to inspect the matching GitHub Pages workflow. The deadline uses the creation of the successful workflow on the public commit. Lead measures time until the window starts. Each individual choice also had to precede both real departures and both scheduled departures. Late, missing, cancelled or changed outcomes earn zero. Every window had a complete board and a recorded outcome for every pair.

| Window | Kiosk | Full | Lead | Kiosk ms | Full ms | Wins |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M1 · 05:30 | [05:10:17](https://github.com/xieluyao60-coder/nightline/actions/runs/49707706861) | [05:14:42](https://github.com/xieluyao60-coder/nightline/actions/runs/49708345294) | 918 s | 9,970 | 275,461 | 63/63 |
| M2 · 06:00 | [05:40:17](https://github.com/xieluyao60-coder/nightline/actions/runs/49711931857) | [05:46:00](https://github.com/xieluyao60-coder/nightline/actions/runs/49712721432) | 840 s | 12,317 | 355,158 | 76/78 |
| M3 · 06:30 | [06:10:22](https://github.com/xieluyao60-coder/nightline/actions/runs/49716037112) | [06:17:20](https://github.com/xieluyao60-coder/nightline/actions/runs/49717006997) | 760 s | 17,149 | 434,992 | 95/95 |
| M4 · 07:00 | [06:40:27](https://github.com/xieluyao60-coder/nightline/actions/runs/49720123547) | [06:47:01](https://github.com/xieluyao60-coder/nightline/actions/runs/49721006102) | 779 s | 23,242 | 417,198 | 93/96 |
| M5 · 07:30 | [07:10:20](https://github.com/xieluyao60-coder/nightline/actions/runs/49724160526) | [07:17:11](https://github.com/xieluyao60-coder/nightline/actions/runs/49725157439) | 769 s | 16,246 | 427,216 | 97/102 |
| M6 · 08:00 | [07:40:15](https://github.com/xieluyao60-coder/nightline/actions/runs/49728331045) | [07:46:52](https://github.com/xieluyao60-coder/nightline/actions/runs/49729229916) | 788 s | 10,920 | 407,727 | 87/98 |

The [local elapsed times](evidence/rail/morning-timing.json) run from the start of acquisition through the corresponding Git push returning on an M4 Pro. They include seven board reads, data checks and publication. The full column also includes model loading and inference. Median elapsed time was **14,281.5 ms** for the kiosk and **412,462.5 ms** for the complete batch. The two clocks have [separate receipts](evidence/rail/morning-kiosk.json). The tightest full prediction still had 760 seconds to spare.

[Move the delay slider](https://xieluyao60-coder.github.io/nightline/rail.html#morning). Adding 20 minutes to every full publication while holding all choices and journeys fixed would leave 406 pairs eligible and **391/532** correct. This is a simulated delay.

## What did live estimates add?

A posted time is the live estimate if one exists, otherwise the scheduled time. Only 152 pairs had an arrival estimate for either train. Compared with the printed timetable, the estimates changed three picks. They saved 764 seconds on M6-032 and 610 on M6-086, and [cost 76 seconds on M4-082](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m4-082#morning-misses). That is one extra correct answer and 1,298 seconds less delay in total.

| Policy | Wins | Strict | Within 60 s | Lost s | Worst s |
| --- | ---: | ---: | ---: | ---: | ---: |
| First scheduled departure | 468 | 87.97% | 481 | 10,424 | 680 |
| First posted departure | 468 | 87.97% | 481 | 10,135 | 680 |
| First scheduled arrival | 510 | 95.86% | 511 | 7,819 | 901 |
| First posted arrival · mandatory check | 511 | 96.05% | 512 | 6,521 | 901 |
| Kiosk · separate deadline | 511 | 96.05% | 512 | 6,521 | 901 |

All 532 pairs count in each row. Within 60 seconds includes exact wins. Delay is the difference between the two actual arrivals for a wrong choice. Summed seconds describe the cases in this sample. They do not measure time saved for passengers. No travelers participated.

**Short gaps mattered.** When posted arrivals were at most two minutes apart, the check was right 36/43 times. For larger gaps it was right 475/489 times. The last window alone accounts for 11 misses. Two late trains, R 9632 and R 9634, were the selected train in ten of the 21 errors across all windows.

## When the same letter changes trains

On M1-023, the model saw this translated request in a fresh call. The rows below correspond to I 8812 and R 9625 from Helsinki to Tikkurila.

```text
I can take either train. Which one gets me to Hill first?
A leaves Pier at 08:36:00 and arrives at Hill at 08:55:36.
B leaves Pier at 08:40:00 and arrives at Hill at 08:53:30.
```

The answer was B. The relabeled display gave I the name B and R the name A. The model again answered B. R reached Tikkurila 219 seconds before I. [Try the two displays](https://xieluyao60-coder.github.io/nightline/rail.html#morning) to inspect the chat spans. I picked this example after seeing the first window. The four presentations are independent calls in a rotated execution order.

In Sentry Explore, I filtered `morning` by `span.op:gen_ai.invoke_agent` and grouped by `nightline.model`. All eleven checkpoints had 532 roots. Restricting to Qwen3 8B and grouping by `nightline.replies` gave five rows.

| Replies in display order | Roots | Same letter after relabeling |
| --- | ---: | --- |
| AAAB | 343 | Yes |
| ABAB | 85 | Yes |
| BABA | 45 | Yes |
| AAAA | 38 | Yes |
| BAAA | 21 | No |

The first and third letters matched on **511/532** boards, pointing to different trains. Relabeling lost 493 correct picks and gained 18. This describes the outputs. It cannot explain what the model was thinking.

The sample covers 162 trains and 293 combinations of two train numbers. A pair of trains can be compared at several destinations or from several origins. In a [secondary check](audit_repeats.py), I gave equal weight to each of the 431 distinct pairs of calls at a destination. Normal and relabeled accuracy became **96.06% and 6.26%**, and the clock check scored 95.82%. The first window still scored 100% and 0% over 55 groups. Groups can share trains.

## Eleven local checkpoints

Each accuracy column counts wins out of 532 before verification. In **Rows** the order is reversed. In **Letters** A and B are exchanged. **Both** combines those changes. **All four** requires the right train on every display. Helped and Hurt count changes to the normal answer after the mandatory clock comparison. The median covers the agent turn, including the board lookup, four model calls, verification and local tracing.

| Checkpoint | Normal | Rows | Letters | Both | All four | Helped | Hurt | Median ms | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-0.6B-4bit | 468 | 64 | 468 | 64 | 0 | 55 | 12 | 141.69 | 263,872 |
| SmolLM2-135M-Instruct-8bit | 468 | 64 | 468 | 64 | 0 | 55 | 12 | 71.47 | 263,872 |
| SmolLM2-360M-Instruct-6bit | 468 | 114 | 452 | 64 | 0 | 55 | 12 | 121.09 | 263,872 |
| lille-130m-instruct-8bit | 468 | 64 | 468 | 64 | 0 | 55 | 12 | 65.47 | 208,544 |
| Qwen2.5-0.5B-Instruct-4bit | 468 | 468 | 64 | 64 | 0 | 55 | 12 | 117.99 | 255,360 |
| Qwen3.5-0.8B-4bit | 468 | 146 | 468 | 64 | 0 | 55 | 12 | 165.66 | 268,128 |
| granite-4.0-h-1b-4bit | 438 | 109 | 467 | 458 | 45 | 79 | 6 | 362.23 | 229,824 |
| h2o-danube2-1.8b-chat-4bit | 468 | 64 | 468 | 64 | 0 | 55 | 12 | 359.40 | 266,000 |
| Qwen3-1.7B-4bit | 499 | 400 | 464 | 304 | 234 | 16 | 4 | 321.06 | 263,872 |
| Qwen3-4B-4bit | 480 | 470 | 72 | 377 | 9 | 42 | 11 | 750.02 | 263,872 |
| Qwen3-8B-4bit | 512 | 389 | 37 | 480 | 0 | 0 | 1 | 1,349.51 | 263,872 |

The 5,852 agent turns took a median 166.074 ms each. They made 23,408 local model calls using 2,811,088 input and output tokens. No metered model API was used. Hardware and electricity are excluded. Across checkpoints, the clock check corrected 522 normal picks and spoiled 106. For 8B it changed just [one answer](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m6-083#morning-misses). That switch cost 654 seconds. The trace prefix is `160d5df5`. The replay shows the same journey with the fixed 0.6B checkpoint.

## Follow a decision to its delayed result

[Trace observations and HTTP receipts](evidence/rail/morning-explore.json) · [Independent audit](audit_delivery.py) · [Replay data](docs/morning.json)

The first 24-hour query in Explore estimated **23,744** chat spans. Its chart footer explicitly said that the number came from a sample. I chose **Settings → Disable Extrapolation** for the final tables, grouped by `span.op` and read the full counts behind the rounded cells. That gave **23,408** chats, 11,704 tool spans, 5,852 agent roots and 5,852 delayed labels. The total, **46,816**, matched the SDK records. The 12,078 successful HTTP envelope responses were checked separately.

Grouping the roots by `nightline.pattern` gave 3,168 same-row runs, 784 same-letter runs, 298 consistent trains and 1,602 mixed runs. Grouping `rail.settle` by `nightline.effect` gave 522 helped, 106 hurt and 5,224 unchanged. These are model decisions on shared train pairs. Explore readings are transcribed observations. Anyone can compare them to the published run files without access to my Sentry organization.

Every agent trace has a root, two tool spans and four chats. The later result is a new trace with a link to the root. The field `nightline.forecast` joins them. Searching for `810d255326f24aae995ce775c74cbcc1` returned one result, `e4be8c98`, marked `unchanged`. That is correct for M1-023 because only the original answer goes to the checker. The relabeled call is a diagnostic.

On [M5-089](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m5-089#morning-misses), Qwen3 0.6B selected K 9066 from Kerava. The clock check changed it to R 9632. K had already reached Tikkurila at 08:06:21 when R finally left Kerava at 08:13:55. R arrived at 08:21:22. Explore linked forecast `a827aec1` to the single result `b588367e`, marked `hurt`. The decision cost **901 seconds**. The archived version of R’s original forecast was missing, so this pair is excluded from the one-minute comparison below.

During M5, the first local attempt to link outcomes stopped at a span-count assertion before any result was sent. I drained the in-memory SDK transport every 128 results and verified the complete set before delivery. The stored forecasts, official response and score file were unchanged. M6 used the same bounded flush. These calls send only fictionalized prompts and diagnostics to Sentry. Railway records remain separate.

## Would checking again have helped?

After the first two windows I added a [retrospective check](morning_history.cjs). It has no effect on the official score. I read the [version history](evidence/rail/morning-history.json) of each of the 162 trains. Of 628 station legs, 592 had a matching version and times by the original board’s HTTP timestamp, seven matched later and 29 lacked that version. This left **465 of 532 pairs** with both original versions corroborated in time. The two feeds share a publisher.

For those 465, I took the last valid records available one minute before the first scheduled departure, requiring that neither train had left the boarding station. The original check got 450 right. A refresh would have kept all 450, recovered six errors and left nine mistakes. **456/465** is a retrospective calculation on a subset. It cannot establish what a rider could have seen or whether there was time to switch platforms.

Consider the same two arrivals at Leppävaara. [In Helsinki](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m4-054#morning-misses), a refresh at 07:22 still favored E 8315. [At Huopalahti](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m5-091#morning-misses), the 07:31 snapshot favored A 8037. A beat E by **139 seconds**. The two original predictions both missed. This also illustrates why those two observations are related.

## All 21 wrong choices

The last column uses the one-minute comparison only where supported. The links open the dated Fintraffic records. HKI is Helsinki, TKL Tikkurila, KE Kerava, HPL Huopalahti and LPV Leppävaara.

| Pair | Route | Selected | Posted | Actual | Faster | Actual | Lost s | At −1 min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| m2-031 | HKI → TKL | [Z 9813](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9813) | 06:43:30 | 06:47:51 | [I 8819](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8819) | 06:45:39 | 132 | Z 9813 |
| m2-072 | KE → TKL | [R 9620](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9620) | 06:34:30 | 06:37:26 | [K 9030](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9030) | 06:36:02 | 84 | Unconfirmed |
| m4-054 | HKI → LPV | [E 8315](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8315) | 07:38:36 | 07:42:09 | [A 8037](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8037) | 07:39:50 | 139 | E 8315 |
| m4-067 | HKI → HPL | [E 8315](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8315) | 07:34:06 | 07:37:52 | [P 8627](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8627) | 07:36:53 | 59 | E 8315 |
| m4-082 | KE → TKL | [K 9046](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9046) | 07:15:36 | 07:18:04 | [D 9626](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9626) | 07:16:48 | 76 | K 9046 |
| m5-049 | KE → HKI | [R 9632](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9632) | 08:19:00 | 08:34:54 | [K 9066](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9066) | 08:26:18 | 516 | Unconfirmed |
| m5-050 | KE → HKI | [R 9632](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9632) | 08:19:00 | 08:34:54 | [Z 9812](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9812) | 08:24:56 | 598 | Unconfirmed |
| m5-089 | KE → TKL | [R 9632](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9632) | 08:04:30 | 08:21:22 | [K 9066](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9066) | 08:06:21 | 901 | Unconfirmed |
| m5-090 | KE → TKL | [R 9632](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9632) | 08:04:30 | 08:21:22 | [Z 9812](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9812) | 08:10:02 | 680 | Unconfirmed |
| m5-091 | HPL → LPV | [E 8315](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8315) | 07:38:36 | 07:42:09 | [A 8037](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8037) | 07:39:50 | 139 | A 8037 |
| m6-033 | TKL → HKI | [R 9632](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9632) | 08:22:11 | 08:34:54 | [K 9066](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9066) | 08:26:18 | 516 | K 9066 |
| m6-036 | TKL → HKI | [R 9634](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9634) | 08:29:00 | 08:41:46 | [P 8627](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8627) | 08:31:37 | 609 | Unconfirmed |
| m6-037 | TKL → HKI | [R 9634](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9634) | 08:29:00 | 08:41:46 | [K 9070](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9070) | 08:37:30 | 256 | K 9070 |
| m6-046 | KE → HKI | [R 9634](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9634) | 08:29:00 | 08:41:46 | [K 9070](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9070) | 08:37:30 | 256 | K 9070 |
| m6-049 | KE → HKI | [R 9636](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9636) | 08:49:00 | 09:02:08 | [K 9078](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9078) | 08:58:46 | 202 | R 9636 |
| m6-060 | LPV → HKI | [Y 8582](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8582) | 08:40:00 | 08:45:41 | [A 8046](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8046) | 08:43:39 | 122 | Y 8582 |
| m6-076 | HPL → HKI | [E 8316](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8316) | 08:35:00 | 08:41:47 | [I 8828](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8828) | 08:37:13 | 274 | E 8316 |
| m6-083 | KE → TKL | [R 9634](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9634) | 08:15:09 | 08:27:47 | [K 9070](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9070) | 08:16:53 | 654 | K 9070 |
| m6-084 | KE → TKL | [R 9634](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9634) | 08:15:09 | 08:27:47 | [K 9074](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9074) | 08:26:43 | 64 | K 9074 |
| m6-087 | KE → TKL | [R 9636](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9636) | 08:35:37 | 08:47:31 | [K 9082](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/9082) | 08:46:27 | 64 | R 9636 |
| m6-097 | LPV → HPL | [Y 8582](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8582) | 08:30:36 | 08:36:50 | [A 8046](https://rata.digitraffic.fi/api/v1/trains/2026-12-16/8046) | 08:33:50 | 180 | Y 8582 |

A second read of the [dated railway records](https://rata.digitraffic.fi/api/v1/trains/2026-12-16) at 07:09:37 UTC confirmed departure, arrival and status for all 628 legs. Version counters differed on 97. The official feed may be revised or retired. The source checks verify the files and chronology, and cannot prove that a station feed omitted no trains.

## Audit without running a model

In a full Git clone with Python 3.10+ and Node.js, run the following commands. The checks use committed evidence, including the recorded Explore cells. They do not log in to Sentry.

```sh
python3 audit_morning.py --commits
python3 audit_morning.py --trace a827aec1
python3 audit_delivery.py --file evidence/rail/morning-explore.json
node morning_history.cjs
python3 morning_export.py | cmp - docs/morning.json
```

To check the official records independently, save the dated train response as a JSON file. Run `python3 audit_morning.py --records day.json` and `node morning_history.cjs --day day.json`. The original and repeated scorecards are separate.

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
