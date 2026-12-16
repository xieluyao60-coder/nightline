# Would you wait for the second train?

[Try the board](https://xieluyao60-coder.github.io/nightline/rail.html?trace=24c2a795#board) · [30-second replay](https://xieluyao60-coder.github.io/nightline/rail.html#film) · [Follow a trace](https://xieluyao60-coder.github.io/nightline/rail.html?trace=4f174eef&show=1#trace) · [Read a current board](https://xieluyao60-coder.github.io/nightline/rail.html#live)

**[16 December follow-up](MORNING.md)** · All 532 new choices met the deadline. The mandatory clock check got 511 right. [Try the label swap and the delay slider](https://xieluyao60-coder.github.io/nightline/rail.html#morning). The original results below stand.

I asked a machine which train would arrive first, published its choices and waited for the trains. All times below are **Helsinki time on 15 December 2026** (UTC+2). The artifacts contain UTC timestamps or Unix seconds. No passenger relied on these recommendations. All model calls were local.

![R 9681 departed 8 minutes and 4 seconds after K 9209. R got to Kerava 314 seconds earlier.](docs/arrival.png)

On board `w1-040`, Qwen3 0.6B chose K 9209 in the normal layout. In each of four independent calls it chose the train on the first line. The verifier picked R 9681 by comparing posted arrival times, 14:32:30 against 14:35:00. R left at 14:10:20 and arrived at 14:32:51. K left at 14:02:16 and arrived at 14:38:05. I chose this illustration after seeing the results. It tied for the largest gain from waiting for a later departure in the first window. [`w1-078`](https://xieluyao60-coder.github.io/nightline/rail.html?pair=w1-078&show=1#board) reuses the very same arrivals. It asks the question from Tikkurila instead of Helsinki.

The same verifier got [`w1-069`](https://xieluyao60-coder.github.io/nightline/rail.html?pair=w1-069&show=1#board) wrong. At Huopalahti the estimate favored I 8873 by a minute. U 8470 actually arrived in Helsinki 95 seconds earlier. A pass in this report requires the **recorded** earlier arrival. An earlier published time alone is insufficient.

## Three questions with three deadlines

| Question | Sample | What counts |
| --- | --- | --- |
| Can the whole eleven-model study finish in time? | [W1–W6](RAIL_PLAN.md) · 581 pairs | The full prediction record must be public before either train leaves. |
| Can the verifier serve the answer immediately? | [W3–W6](KIOSK_PLAN.md) · 392 of those same pairs | The board and the clock choice have their own earlier receipt. |
| Would the model follow the opposite request? | [E1–E2](EVENING_PLAN.md) · 169 later pairs | A separate first publication containing all twelve replies from one small model. |

The second row is a subset. Never add it to the first. All three require publication before **both scheduled and actual** departures. Late, missing, changed or cancelled records earn zero. This preserves the distinction between getting a decision right on a saved board and getting it out in time.

## The passenger’s question and the outcome

The passenger can board either of two specified direct trains between the same two stations. They ask which will get there first. The model gets a fictional station pair, Pier and Hill, and clocks shifted by the same amount within a window. A departure or arrival with no estimate uses the timetable for that field. Differences down to the second survive. This keeps real place names out of Sentry and explicitly limits what the model comparison can tell us.

1. [Obtain the board](rail_board.py) from seven stations, apply the [published selection criteria](RAIL_PLAN.md), then lock the candidates. Each model sees each pair in four new prompts. A pair of trains can recur across directions and stations. They share traffic conditions. No independence assumption, passenger weighting or statistical significance claim.
2. [Trace the prediction](rail_agent.py) and [record the policy](rail_policy.py). The normal layout gives A to the first scheduled departure. Reversing the rows preserves train identities. Swapping the letters preserves the order. The fourth layout changes both. Four A/B answers give sixteen possible strings. For example, `ABBA` picks the first row throughout, `AAAA` picks A throughout, and `AABB` picks the first physical train throughout.
3. Seal the calls. The repository stores the timetable projection, source versions, the original clocks, prompt digests, per-call replies and usage, model names, span IDs and trace IDs. GitHub's server-side workflow creation time is a public upper bound on when those precise files were present. The application checks SHA-256 against the files at that **specific commit**. The host clock alone cannot pass this check.
4. [Match the official train records](rail_score.py) by service date, number, line and both stop indices. Check stop codes, direction, commercial stops, scheduled instants and cancellation flags. Read all four actual timestamps. The chosen train wins if its observed arrival is earliest. A tie credits either. Missing observations, changed calls, cancellations and a seal at or after any relevant departure earn no credit.
5. [Send the outcome into a new span](rail_links.py) with an SDK link to the original root. Reopening the forecast after the trip would turn the journey into apparent agent latency. The outcome has a new trace ID, a direct span link and a searchable forecast ID. It never counts as an additional model decision.

Source retention matters. A current train record can verify the observed journey. An earlier estimate may have been replaced. We publish the selected, versioned calls and the SHA-256 of each decoded HTTP response. I rebuilt the projections with another implementation from the original response bodies. The full response bodies are outside the repository. The public ledger proves timing more directly than completeness.

### Checking the inputs against a second endpoint

After the forecasts, I read Fintraffic’s [per-train history](https://rata.digitraffic.fi/api/v1/trains/history/2026-12-15/9715) once for each of the 247 services used in the eight windows. The feed and the archive share a publisher. The unit here is one service between two stops in a given window. A service can serve several station pairs, and two neighboring choices can share a leg. There are 880 such legs for 750 choices. Kiosk decisions on the same inputs are counted once.

[Across the eight windows](evidence/rail/history.json), **822 of 880** legs matched the stored version and times with an archive timestamp no later than the board. A further 19 matched the same fields with a stamp one to seven seconds later. The remaining 39 lacked the stored version in the archive. Every version found had matching times. For **647 of 750** pairs both legs passed the strict check. Another 31 had matching fields with at least one later stamp. The remaining 72 pairs could not be confirmed in full.

The [checker](docs/rail-history.js) requires a unique matching version and service date, train number, category, line, both station codes and stop indices, the planned times and both optional estimates down to the second. It checks cancellation and commercial stop flags and excludes records with unknown delays or an actual already present. A strict match also requires a history `fetchDate` at or before the station HTTP `Date`. The two clocks can differ. A later stamp is reported separately even if the exact version and both times agree. These checks change no predictions or scores.

[Reveal the arrivals and choose **Verify original forecasts**](https://xieluyao60-coder.github.io/nightline/rail.html?trace=24c2a795&show=1#board) to retrieve two histories from the source. This uses a separate read from **Verify actual journeys**. It sends public train numbers, the service date and ordinary network metadata. The feed can change or retire versions. A match cannot show what a particular passenger saw or whether the origin board omitted a service.

## Publishing before a train gets away

| Window | Opens | Full receipt | Pairs | Late | Other unresolved | 0.6B normal | Clock | Read results |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| w1 | 14:00:00 | [13:46:53](https://github.com/xieluyao60-coder/nightline/actions/runs/49532715565) | 93 | 0 | 0 | 82 | 92 | 15:21:59 |
| w2 | 14:30:00 | [19:42:25](https://github.com/xieluyao60-coder/nightline/actions/runs/49605731961) | 96 | 96 | 0 | 0 | 0 | 19:43:23 |
| w3 | 15:00:00 | [20:17:32](https://github.com/xieluyao60-coder/nightline/actions/runs/49613030403) | 93 | 93 | 0 | 0 | 0 | 20:18:19 |
| w4 | 15:30:00 | [18:53:38](https://github.com/xieluyao60-coder/nightline/actions/runs/49595193325) | 100 | 100 | 0 | 0 | 0 | 18:54:22 |
| w5 | 16:00:00 | [16:02:44](https://github.com/xieluyao60-coder/nightline/actions/runs/49557935766) | 100 | 10 | 0 | 77 | 87 | 18:23:54 |
| w6 | 16:30:00 | [16:28:19](https://github.com/xieluyao60-coder/nightline/actions/runs/49563220696) | 99 | 0 | 0 | 85 | 94 | 18:23:54 |

All six source snapshots were collected before their windows. A board proves what information the agent had. Only a published pick proves a decision existed. The full study earned **273/581**. All 299 unresolved pairs missed the deadline and earned zero. The clock check got 273 of 282 timely, verifiable pairs right. Counting just those is a diagnostic view. The denominator in the main score stays 581.

In W2 the laptop slowed on a low battery. The first 96 decisions at one checkpoint took about 246 seconds, compared with about 20 seconds for 93 in W1. I paused work to protect the machine and prioritized capturing the remaining boards on time. All W2, W3 and W4 predictions missed the deadline. The W5 batch went public at 16:02:44, too late for ten pairs. I kept them in the files, the timing distributions and the scores. They can illustrate model behavior on snapshots. They cannot establish a forecast made in advance.

### When the verifier hurt

In W6 the right train was [K 9254 from Kerava to Tikkurila](https://xieluyao60-coder.github.io/nightline/rail.html?trace=c0e74c4f&show=1#trace). Qwen3 0.6B proposed K. The posted arrival for R 9690 was 17:04:30 against K’s 17:05:36. A 0.041 ms verifier changed the answer to R. All four time-menu replies also picked R. The [linked outcome](https://xieluyao60-coder.github.io/nightline/rail.html?trace=ac408021&show=1#trace) records 17:06:27 for K and 17:07:20 for R. The loss was 53 seconds. The time menu can make all four predictions consistent and still pick the wrong train.

[W6-033](https://xieluyao60-coder.github.io/nightline/rail.html?pair=w6-033&show=1#board) is a different problem. Incorporating live estimates overruled the timetable, costing 288 seconds. In all of W6, live estimates and the timetable both scored 94 out of 99. One changed decision saved 67 seconds, another cost 288. The total delay rose from 219 to 440 seconds even though accuracy stood still.

### The answer that could leave sooner

| Window | Kiosk receipt | Seconds to publish | Seconds before window | Correct | Excess seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| w3 | [14:40:20](https://github.com/xieluyao60-coder/nightline/actions/runs/49542150896) | 5 | 1180 | 92/93 (98.9%) | 15 |
| w4 | [15:21:26](https://github.com/xieluyao60-coder/nightline/actions/runs/49549835034) | 12 | 514 | 99/100 (99.0%) | 170 |
| w5 | [15:40:18](https://github.com/xieluyao60-coder/nightline/actions/runs/49553480701) | 4 | 1182 | 97/100 (97.0%) | 371 |
| w6 | [16:10:19](https://github.com/xieluyao60-coder/nightline/actions/runs/49559477484) | 4 | 1181 | 94/99 (94.9%) | 440 |

After the W2 delay, I [published a new delivery rule](KIOSK_PLAN.md) before taking W3. Release the clock pick immediately on receipt of the seven boards, then run the model study on that same frozen input. The two ledgers have **identical clock choices** and different publication times. For W3–W6 the early copy scored **382/392**. The clock and all eleven verified agents necessarily issue the same recommendation for an eligible pair. There is no benefit from paying for four chats to do this particular job.

As a post hoc comparison on those same eligible decisions, always taking the first scheduled departure scored 331/392 (14,690 s of total excess time). Picking the earliest scheduled arrival scored 382/392 (775 s). Using the live estimates where available gave 382/392 (996 s). Compared with the timetable, estimates helped once and hurt once.

The predeclared close-call flag means the posted arrivals differ by at most two minutes. The kiosk shows the warning and still makes a choice. It got 31/36 of the close calls and 351/356 of the rest right. That distinction is visible in the [reader](https://xieluyao60-coder.github.io/nightline/rail.html#kiosk-result).

### Same deadlines for simple comparisons

| Decision | Exact | Within 60 s | Excess seconds | Worst loss in seconds |
| --- | ---: | ---: | ---: | ---: |
| First scheduled departure | 244 | 246 | 8,303 | 581 |
| First estimated departure | 243 | 245 | 9,616 | 609 |
| First scheduled arrival | 270 | 274 | 2,461 | 927 |
| First posted arrival | 273 | 277 | 906 | 288 |

This table uses the full forecast receipt for every column. Each exact or within-one-minute count is out of 581. An unresolved choice earns neither. Delays in seconds use verifiable, timely pairs only. The worst loss is the largest difference from the actual earlier arrival.

### Eleven models see the same clock

| Checkpoint | Normal | Rows | Letters | Both | All four | Consistent train | Same row | Same letter | Median ms | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3 0.6B | 244 | 38 | 244 | 38 | 0 | 0 | 581 | 0 | 422.9 | 288,176 |
| SmolLM2 135M | 244 | 38 | 244 | 38 | 0 | 0 | 581 | 0 | 189.6 | 288,176 |
| SmolLM2 360M | 244 | 67 | 240 | 38 | 0 | 0 | 485 | 0 | 311.9 | 288,176 |
| Lille 130M | 242 | 38 | 244 | 36 | 0 | 0 | 571 | 0 | 166.1 | 227,752 |
| Qwen2.5 0.5B | 244 | 244 | 38 | 38 | 0 | 0 | 0 | 581 | 283.3 | 278,880 |
| Qwen3.5 0.8B | 244 | 83 | 245 | 38 | 0 | 0 | 472 | 0 | 390.7 | 292,824 |
| Granite 4 H 1B | 240 | 67 | 244 | 245 | 29 | 59 | 62 | 31 | 777.6 | 250,992 |
| Danube2 1.8B | 244 | 38 | 244 | 38 | 0 | 0 | 581 | 0 | 867.4 | 290,500 |
| Qwen3 1.7B | 256 | 217 | 247 | 162 | 121 | 257 | 124 | 8 | 719.1 | 288,176 |
| Qwen3 4B | 258 | 247 | 47 | 200 | 12 | 27 | 0 | 192 | 1750.4 | 288,176 |
| Qwen3 8B | 273 | 198 | 24 | 255 | 0 | 0 | 0 | 36 | 3145.3 | 288,176 |

For Normal, Rows, Letters, Both and All four, the denominator is 581. Each score is for the model before the mandatory check. The next three columns describe patterns of responses on every board, including late ones. Unclassified strings are mixed. Stable choices can still be wrong. The median run includes one agent, two tools and four chats. Token totals sum the four input and output counts, including the three diagnostic prompts.

### Was the decoder responsible?

| Qwen3 model, input and decoding | Normal | Rows | Letters | Both | All four | Invalid replies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.6B · shifted menu | 82 | 11 | 82 | 11 | 0 | 0 |
| 0.6B · shifted free | 0 | 0 | 0 | 0 | 0 | 372 |
| 0.6B · local menu | 82 | 11 | 82 | 11 | 0 | 0 |
| 0.6B · local free | 0 | 0 | 0 | 0 | 0 | 372 |
| 8B · shifted menu | 92 | 67 | 6 | 86 | 0 | 0 |
| 8B · shifted free | 92 | 67 | 6 | 86 | 0 | 0 |
| 8B · local menu | 90 | 83 | 19 | 82 | 10 | 0 |
| 8B · local free | 90 | 83 | 19 | 82 | 10 | 0 |

This [first-window control](RAIL_CONTROLS.md) reran two models locally. Its [GitHub receipt](https://github.com/xieluyao60-coder/nightline/actions/runs/49534128330) precedes the first departure. It produced no new Sentry events. Scoring against subsequent arrivals is a post hoc check on the 93 pairs. The local prompt restores station names and local times together. This changes two things at once. The preview in [the inspector](https://xieluyao60-coder.github.io/nightline/rail.html?pair=w1-040&view=2#context) lets you change the layout while holding the selected board fixed. The 8B model returned precisely the same letters on every one of the 372 shifted prompts with and without the menu.

### Can a different reply remove the first-row habit?

| Reply | Normal | All four | All four vs posted | Invalid replies | Tokens | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| original | 162 | 0 | 0 | 0 | 194,432 | 454.2 |
| letter | 162 | 0 | 0 | 138 | 98,784 | 238.0 |
| time | 179 | 160 | 352 | 5 | 105,056 | 378.4 |
| free | 161 | 131 | 282 | 113 | 116,026 | 520.5 |

I explored the [new reply forms](ANSWER_PLAN.md) on W1 posted clocks, then published the procedure before W3. The follow-up holds the checkpoint fixed at Qwen3 0.6B. It keeps the same four layouts and the same **392 pairs**, including 203 with no credit. Each method has 1,568 single-call opportunities for an unmatched reply. Normal means the first layout only. All four counts a pair only if the answer identified an actual earliest arrival in every layout. “All four vs posted” compares to the displayed clock, independent of subsequent arrivals and publication time.

- **Original** asks for a letter and includes departure and arrival times.
- **Letter** removes departures, retains letters and asks about arrival.
- **Time** offers the two arrival strings. Their shared prefix is forced. The model selects at the first differing token, and the suffix follows from that branch. A tied token score cannot decide a train. The match tool uses equality.
- **Free** asks for a time without a menu. It must give a single matching unambiguous clock before the token limit.

The most direct comparison of the reply formats is letter versus time. Changing the original prompt to the time prompt also removes departure times. Free text has a larger output allowance, 32 tokens against ten for the menu. None of the three variants gets a clock override.

## The opposite question

| Test | Opens | Forecast receipt | Seconds to publish | Seconds before window | Pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| e1 | 19:00:00 | [18:42:02](https://github.com/xieluyao60-coder/nightline/actions/runs/49592627041) | 111 | 1078 | 83 |
| e2 | 19:30:00 | [19:11:53](https://github.com/xieluyao60-coder/nightline/actions/runs/49599206667) | 99 | 1087 | 86 |

Collection was paused when the [first two evening boards](https://github.com/xieluyao60-coder/nightline/blob/101867bcbf05ccdf2d527d9152e6b4e605aef00b/EVENING_PLAN.md) were due. I captured neither one. I [moved both windows one hour forward](https://github.com/xieluyao60-coder/nightline/blob/af7a046874d0f7a8242e669cec39b69c943eaef4/EVENING_PLAN.md) without changing the model, questions or scoring rules. [GitHub recorded the amendment](https://github.com/xieluyao60-coder/nightline/actions/runs/49589446744) before either replacement sample. One checkpoint ran the original A/B task and the two time tasks in a rotating order. The allowed times, labels and row order are identical for *earlier* and *later*. A different answer under the opposite instruction gives a more demanding behavioral check.

| Choice | Normal | All four | All four vs posted | Invalid replies |
| --- | ---: | ---: | ---: | ---: |
| original | 152 | 0 | 0 | 0 |
| earlier | 152 | 137 | 151 | 3 |
| later | 152 | 134 | 148 | 6 |
| contrast | 153 | 147 | 161 | 9 |
| clock | 153 | 153 | 169 | 0 |

All 169 new pairs made the deadline and had verifiable outcomes. For the **later** task a correct answer must identify the train that arrived last. An actual tie admits either train. 118 cases got all eight time questions right. The model switched trains under the opposite request in 618 of 676 individual comparisons. It switched in all four layouts on 130 pairs.

The contrast readout gained 15 passes and lost 5 compared with asking only for the earlier time. It got 147 pairs right in all layouts, against 137 for the earlier menu alone. There were no ties in the posted or actual arrival times.

The contrast row is an additional readout of the same calls. It compares the two instructions’ signed differences in token score at the branching digit. It has access to both answers. Missing scores, equal margins and ambiguous clocks cannot win. It does not sort times. The clock row is the deterministic reference and issues a single answer in all four layouts. [Try the opposite request on a real board](https://xieluyao60-coder.github.io/nightline/rail.html#opposite).

## Same words, different winner

[Try making one choice for both trips](https://xieluyao60-coder.github.io/nightline/rail.html#twins). In `rail` I found forecast `24c2a795`. In `evening` I found `d49430fe`. I filtered to their four original chat spans, grouped by `nightline.stage` and `gen_ai.input.messages`, and compared the text. The user messages match exactly by layout. The same system instruction, temperature, A/B constraint and Qwen3 0.6B checkpoint produced **ABBA** both times, 122 input and two output tokens per call. [The transcription](evidence/rail/explore.json) includes each visible input cell’s short FNV-1a checksum, the assistant outputs and the 16 chat ID prefixes across both traces. [The offline check](audit_delivery.py) reproduces these tiny checksums for transcription errors. The underlying question files are bound separately by SHA-256. No service credentials are needed.

| Helsinki → Kerava | K due | R due | K arrived | R arrived | Choosing R |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Afternoon](https://xieluyao60-coder.github.io/nightline/rail.html?trace=24c2a795&show=1#trace) | 14:35:00 | 14:32:30 | 14:38:05 | 14:32:51 | 314 s earlier |
| [Evening](https://xieluyao60-coder.github.io/nightline/rail.html?evening=e1-040#opposite) | 19:35:00 | 19:32:30 | 19:35:51 | 19:48:45 | 774 s later |

The 19:10 R 9715 departed at 19:22:51. Its archived schedule and the 18:40 station snapshot provided no estimate of that delay. In the evening trace, the four *earlier* replies all say 09:02:30 and the four *later* replies all say 09:05:00. Every one follows the posted times and misses the actual order. I checked the [K history](https://rata.digitraffic.fi/api/v1/trains/history/2026-12-15/9309) and the [R history](https://rata.digitraffic.fi/api/v1/trains/history/2026-12-15/9715) in timestamp order. At 18:59:50 R’s estimate for Kerava was 19:32:38. It still beat K’s 19:35:00. K left at 19:01:17 and its estimate moved to 19:35:36 at 19:01:57. At 19:13:07 R still led by 23 seconds. Only at 19:18:09 did R’s forecast slip to 19:38:00, the first point at which K led. **K was gone for 16 minutes 52 seconds by then.** These are historical record timestamps, with timetable fallback when the estimate is missing. They need not equal the time a platform screen changed.

This is a post hoc check across the six daytime and two evening windows. I combined 451 timely, observed choices, including each original case once, and excluded 299 of 750 from this calculation only. These rows measure how often the **very same information** leads to conflicting labels. The second row gives a rule two extra clues, the actual station pair and the two service lines in order. Calls at different times of day can look identical because I removed the absolute time.

| Match | Groups | Repeated | Opposite winners | Fewest misses | Least excess time (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same four prompts | 200 | 99 | 8 | 8 | 2,328 |
| Also match route and lines | 208 | 91 | 8 | 8 | 2,328 |

[A fixed deterministic policy](audit_twins.py) must pick the same option on every occurrence of an identical input. Even with hindsight, it has to lose at least the smaller of the two counts of outright wins in that group. Actual ties cost neither choice a miss. For time lost, sum each option's excess seconds and take the smaller sum. The two objectives may favor different answers. These bounds apply only to the displayed inputs on these cases. Real station staff and new estimates have more information. The eight-window comparison changes no primary score.

## Do repeated arrivals explain the result?

Two origins on the same route can give different choices with identical eventual arrivals. As a post hoc sensitivity check, I group by the unordered pair of destination calls. Each call is identified by operating date, train number, stop and stop index. All choices in one group share one vote equally. A late record retains its share at zero. “Mixed” means that a group contains both passes and misses. Main scores are unchanged.

| Group and method | Pairs | Distinct endpoint pairs | Mixed groups | Per choice | Per endpoint pair |
| --- | ---: | ---: | ---: | ---: | ---: |
| first · 8B normal | 93 | 82 | 0 | 98.92% | 98.78% |
| first · 8B letters | 93 | 82 | 1 | 6.45% | 6.71% |
| main · Full study | 581 | 481 | 10 | 46.99% | 48.02% |
| main · Separate kiosk | 392 | 327 | 0 | 97.45% | 97.55% |
| evening · original | 169 | 143 | 0 | 0.0% | 0.0% |
| evening · earlier | 169 | 143 | 1 | 81.07% | 81.47% |
| evening · later | 169 | 143 | 1 | 79.29% | 81.47% |
| evening · contrast | 169 | 143 | 0 | 86.98% | 88.11% |
| evening · both | 169 | 143 | 2 | 69.82% | 71.33% |

The normal and letter-only 8B results in W1 remain far apart. This handles exact repeats only. Different pairs can still share a train, infrastructure, rush-hour traffic and a single day’s disruptions. The percentages describe these choices. They are unsuitable as independent observations for a population estimate.

## Read one Sentry trace

In the `rail` environment the forecast has seven spans. `gen_ai.invoke_agent` holds the question and final choice. `gen_ai.execute_tool` for BOARD supplies two departure and arrival times. The four `gen_ai.chat` spans store their own instructions, messages, result, model and token counts. VERIFY compares arrival clocks. It may override the normal pick. The other three prompts measure behavior and cannot change the clock check’s result.

For a later observation, filter on `span.op:rail.settle` and group by `nightline.effect`. A change can help, hurt or swap two tied trains. The remaining outcomes distinguish unchanged and unresolved. For a scored pair, the SDK includes numeric attributes `nightline.before_s` and `nightline.after_s` for the excess seconds. The category appears in Explore. The public inspector recomputes the two delays from the train records. Open the forecast using `nightline.forecast`, or paste either trace ID in [the public inspector](https://xieluyao60-coder.github.io/nightline/rail.html#search). The inspector reconstructs the SDK receipts. It has no access to the Sentry account. No visitor enters our telemetry.

### What the service received

| Environment | Agent roots | Chats | Tools | Linked outcomes | All spans |
| --- | ---: | ---: | ---: | ---: | ---: |
| rail | 6,391 | 25,564 | 12,782 | 6,391 | 51,128 |
| answers | 1,176 | 4,704 | 2,352 | 0 | 8,232 |
| evening | 169 | 2,028 | 338 | 0 | 2,535 |

I used three dedicated environments. The SDK recorded every run in memory, then the delivery step checked payloads and sent the captured envelopes. HTTP 200 acknowledges delivery. Separately, in Sentry Explore, I grouped by `span.op` for each environment and compared every count above to the individual SDK records. [The transcription and delivery summary](evidence/rail/explore.json) include the query time and batch IDs. [The checker](audit_delivery.py) detects discrepancies against the public run files. It cannot authenticate a UI reading.

[Replay the missing spans](https://xieluyao60-coder.github.io/nightline/rail.html?trace=69be4349#trace). W4 had one delivery failure. The SDK split trace `69be4349` across two envelopes. Packet 0280 returned HTTP 503. Twelve minutes later, Explore still showed 1,099 of 1,100 roots. Only the board tool had appeared in that trace. I resent just the rejected envelope, preserving its six span IDs. It returned 200. The trace then showed all seven IDs once each. The row-following count went from 596 to 597. The other three groups stayed unchanged. [The checker](audit_delivery.py) compares both readings to the original IDs. The HTTP total counts the recovered envelope once. To separate the two same-row patterns in the replies I counted 3,456 instances of `ABBA` and one `BAAB` across all forecasts.

I reconciled 15,265 acknowledged envelopes and 61,895 spans. One envelope may contain multiple spans. Grouping the indexed events gave the following counts.

- Forecast behavior · row 3,457, letter 848, mixed 1,743, train 343.
- Effect of the clock check · unchanged 2,780, helped 296, unresolved 3,289, hurt 26.
- Patterns among helpful changes · row 201, letter 60, mixed 35.
- Patterns among harmful changes · row 19, letter 4, mixed 3.
- Reply formats · letter 392, time 392, free 392.
- Normal layout, original letter to time-menu train · A to A 147, A to B 22.

There is a second failure mode here. With W1, W4, W5 and W6 on the service, a 14-day query displayed **Estimated**. The chat filter expanded to 17,576. The same environment over 24 hours had no estimation banner and yielded **17,248**, matching all four outboxes. I used the shorter window for the final comparison. For cells abbreviated in thousands, I used the cell’s **Actions → Add to filter** to expose the integer, then removed the filter before reading the next row.

To reproduce the grouping in a project that contains the events, use the 15 December 2026 UTC interval. Filter on `gen_ai.operation.name:invoke_agent` to keep just the decision roots. In `rail` group by `nightline.pattern`. In `answers` group by `nightline.arm`. In `evening` group by `nightline.original` and `nightline.choice`. This compares the original A/B reply with the earlier-time menu in the normal layout. Sentry did not give me a usable grouping for the numeric `nightline.reversed` field. I calculated changes under the opposite question directly from the individual SDK records. In `rail` switch to `span.op:rail.settle` for `nightline.effect`. I also filtered the outcomes separately by `nightline.effect:helped` and `nightline.effect:hurt`, then grouped each set by `nightline.pattern`. The [interactive breakdown](https://xieluyao60-coder.github.io/nightline/rail.html#audit) pairs the transcribed service counts with decisions reconstructed from the saved records. Exact counts, including unresolved requests, are published for each group. The in-browser replica reads the archived records on demand. There is no need to join a private project.

### Tokens and latency

| Group | Agent runs | Chats | Input | Output | Wall p50 | Wall p95 | Agent p50 | Agent p95 | Chat p50 | Chat p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| rail | 6391 | 25564 | 3,018,876 | 51,128 | 572.103 | 3454.748 | 571.675 | 3454.647 | 139.288 | 823.508 |
| answers | 1176 | 4704 | 277,536 | 42,330 | 369.372 | 792.069 | 369.158 | 791.84 | 91.346 | 192.428 |
| evening | 169 | 2028 | 160,888 | 13,520 | 1033.762 | 1824.853 | 1033.388 | 1824.659 | 80.016 | 160.989 |

| Group | Agent runs | Chats | Input | Output | Wall p50 | Wall p95 | Agent p50 | Agent p95 | Chat p50 | Chat p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3 0.6B | 581 | 2324 | 283,528 | 4,648 | 422.919 | 2861.941 | 422.728 | 2860.488 | 103.752 | 570.229 |
| SmolLM2 135M | 581 | 2324 | 283,528 | 4,648 | 189.55 | 1081.495 | 189.328 | 1081.252 | 46.297 | 263.445 |
| SmolLM2 360M | 581 | 2324 | 283,528 | 4,648 | 311.855 | 1316.098 | 311.582 | 1315.651 | 75.962 | 327.402 |
| Lille 130M | 581 | 2324 | 223,104 | 4,648 | 166.05 | 550.494 | 165.827 | 550.131 | 40.294 | 141.679 |
| Qwen2.5 0.5B | 581 | 2324 | 274,232 | 4,648 | 283.336 | 1430.633 | 283.174 | 1430.18 | 70.102 | 358.379 |
| Qwen3.5 0.8B | 581 | 2324 | 288,176 | 4,648 | 390.731 | 2070.627 | 390.577 | 2070.339 | 96.374 | 518.316 |
| Granite 4 H 1B | 581 | 2324 | 246,344 | 4,648 | 777.553 | 1386.389 | 777.358 | 1384.128 | 190.227 | 329.443 |
| Danube2 1.8B | 581 | 2324 | 285,852 | 4,648 | 867.448 | 1946.256 | 867.345 | 1945.14 | 212.037 | 452.105 |
| Qwen3 1.7B | 581 | 2324 | 283,528 | 4,648 | 719.096 | 1272.662 | 718.987 | 1272.497 | 178.538 | 321.611 |
| Qwen3 4B | 581 | 2324 | 283,528 | 4,648 | 1750.435 | 4302.676 | 1750.293 | 4296.116 | 429.095 | 1090.583 |
| Qwen3 8B | 581 | 2324 | 283,528 | 4,648 | 3145.257 | 8223.461 | 3145.158 | 8223.288 | 754.495 | 2635.319 |

Times are in milliseconds. The first table aggregates the three environments. The second breaks down `rail`. Inputs and outputs come from chat usage recorded on the spans. P50 is the median. P95 uses the nearest rank. **Wall** times the whole invocation around the SDK context, including tools, chat calls and local overhead with the model loaded. **Agent** times the SDK root alone. For the opening example `24c2a795` the root lasted 140.433 ms and the enclosing invocation took 140.542 ms. **Chat** measures one model call. Parent and child times overlap. I exclude weight load, network reads, GitHub publication and the subsequent Sentry delivery from these three columns. The publication tables separately include the time to get a forecast out.

Measurements used an Apple M4 Pro, MLX, the stored quantized checkpoints and temperature zero. Models ran sequentially. The machine's power state changed and I paused jobs, so these measurements describe the run and should not be treated as a hardware ranking. I retained the long pauses inside calls. The slowest main call was 10,591,902.955 ms for granite-4.0-h-1b-4bit. Local inference used no metered model API. The $0 figure excludes hardware, electricity and service quotas.

## What if I miss the first train?

Use the [live tab](https://xieluyao60-coder.github.io/nightline/rail.html#live) to ask Fintraffic for one origin. It allows two minutes to board, sorts eligible departures by the latest estimate, falls back to the timetable, and compares two eligible services in the next hour. This **selection** differs from the fixed study window. The **decision rule** is the same comparison of posted arrival times. When that means waiting for a later departure, the reader flags the train you would let go and whether the preferred arrival has a live estimate. **Check for changes** compares the latest eligible pair with the previous one on request. A board is reused for one minute and marked as such on repeated checks. A successful refresh replaces the comparison and excludes missed trains until you change routes or enter replay mode. Failed refreshes leave the previous board visible with its original timestamp. This change to the interface came after the experiment. I have no outcome score for following that warning.

The tab stores its decision in memory. Keep it open and request the actual journeys after both arrivals. It sends no questions, results or visitor data to Sentry. The external transit service receives standard network metadata on request.

I also ran [the reader](docs/arrivals.js) in Node.js 22.23.2 against real station feeds. Seven GETs covered all 16 directions, and seven more checked the arrivals about an hour later. The median time per station was 838.4 ms for the first group and 1,051.1 ms for the second. These include the network and are one run on one connection. The first pick was correct for 14 of 16 pairs. The mistakes cost 55 seconds from Helsinki to Kerava and 31 from Huopalahti to Leppävaara. Those are [integration checks](evidence/rail/live-reader.json) outside the scored windows. They have no predeparture GitHub receipt. A later Node check loaded both official train histories for that 55-second miss and matched both original versions in 958.5 ms, including two parallel HTTPS requests and decoding. A separate recheck of the same direction one minute apart took 855.7 and 1,391.8 ms for the two station reads. Each showed R 9725 ahead of K 9343. These are single integration timings.

[Replay exactly those two Kerava options](https://xieluyao60-coder.github.io/nightline/rail.html?ride=HKI-KE#live). A counterfactual request in [trace `95146f37`](https://xieluyao60-coder.github.io/nightline/signal.html?trace=95146f37#desk) used to send someone back to the service they had just missed. The button removes the named train. In replay mode, a third service from the saved board lets you see the next comparison. I reconstructed that extra option after the fact for the demo. It has no effect on 14/16. [The exporter](ride_export.cjs) verified all 14 HTTP body digests before selecting three trains per direction. [The audit](live_reader_test.cjs) checks all 48 journey records when given an independent daily feed.

## Reproduce the comparison

A full checkout and Python 3.10+ can check the sealed files and recompute all scores locally. Omit `--commits` for a source archive. The offline checks verify records against each other. They cannot authenticate a network event. The public inspector offers separate checks with GitHub and Fintraffic.

```sh
python3 audit_rail.py --commits
python3 audit_answers.py --development
python3 audit_answers.py --commits
python3 audit_kiosk.py --commits
python3 audit_context.py --commits
python3 audit_evening.py --commits
python3 audit_repeats.py --commits
python3 audit_twins.py --commits
python3 audit_timing.py
python3 audit_delivery.py
node arrivals_test.cjs
node history_test.cjs
node audit_history.cjs
node rail_test.cjs
node live_reader_test.cjs
```

[The archive audit](audit_history.cjs) reconciles the public version list and the stored historical timeline with all the station projections. To repeat the raw check locally with the exact saved response bodies, it also accepts a directory of `<number>.json.gz` responses and `<number>.json.meta` receipts with the source URL, timestamp, number of records and SHA-256 of the decompressed JSON. Those raw responses are outside the repository.

The [dated train data](https://rata.digitraffic.fi/api/v1/trains/2026-12-15) can change with subsequent corrections. To check an independently obtained copy, pass `--records /path/to/day.json` to `audit_rail.py` and give the path as the sole argument to `live_reader_test.cjs`. Both compare actual endpoints. For all eight windows, run `node audit_history.cjs --day /path/to/day.json`. At 20:44:02 in Helsinki, checking the last daily file against the eight original result sets reproduced **all 880** sets of actual times and statuses. Thirty service version counters had changed. Version changes trigger the strict comparison in `audit_evening.py --records` even if the stops agree. Use the exact original snapshot for that check. This test of **observed times** is separate from the historical check of **input estimates** above. `rail_export.py --out out/replay` rebuilds the public data. The optional DOM tests in `rail_page_test.cjs` need jsdom 26.1.0 and css-tree 3.1.0 and simulate network responses. The interactive site itself needs no external JavaScript libraries.

The [silent replay](https://xieluyao60-coder.github.io/nightline/rail.html#film) uses [one trip’s SDK records and observed endpoints](docs/rail-film.txt). Its horizontal bars encode elapsed time. To rebuild the drawings, install `@resvg/resvg-js` version 2.6.2 locally, have FFmpeg with libx264 on PATH, then run `node race_film.cjs --out=out/replay-film --stills --movie` in a clean output folder. The [static figure](docs/arrival.png) uses [the same trace](board_chart.cjs). The drawings use Arial and Menlo when installed. The video has no audio track. No Sentry UI or train positions were synthesized.

For a model rerun on Apple silicon, use the [setup](README.md#reproduce-the-run) and all [nine original model directories](evidence/checkpoints.json) plus [two larger directories](evidence/rail/extra.json). Weight hashes are checked before loading. Use a new output location. No published predictions are overwritten. The harnesses use an in-memory SDK transport and run locally by default. Timestamps and IDs will differ. Inference can vary with hardware or library changes.

Railway data © [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/railway-traffic/), API v1 on 15 December 2026. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We filter and pair journeys, translate clocks and compare decisions with later records. Provided as is, without warranty. See [terms, limitations and disclaimers](https://www.digitraffic.fi/en/terms-of-service/). No endorsement. This is an experimental comparison. Consult [HSL](https://www.hsl.fi/en) for travel.
