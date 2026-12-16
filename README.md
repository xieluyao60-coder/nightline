# Nightline

[![A moonlit train approaches Pier. The 24:17 train.](docs/cover.png)](https://xieluyao60-coder.github.io/nightline/)

At **00:04** a fictional station kiosk recommends the **05:31**. The next train actually departs at **00:17**. A successful tool call can still be 314 minutes wrong.

## Would you wait for the second train?

[Pick a train in Helsinki](https://xieluyao60-coder.github.io/nightline/rail.html?trace=24c2a795#board), reverse the rows, and reveal both actual arrivals. [Replay a missed departure](https://xieluyao60-coder.github.io/nightline/rail.html?ride=HKI-KE#live) or open the [live reader](https://xieluyao60-coder.github.io/nightline/rail.html#live). It contacts Fintraffic only when you ask. This is a comparison of two direct trains, assuming either can be boarded.

[![R 9681 departed 8 minutes 4 seconds later but reached Kerava 314 seconds earlier.](docs/arrival.png)](https://xieluyao60-coder.github.io/nightline/rail.html?trace=4f174eef&show=1#trace)

In the [first half hour](https://xieluyao60-coder.github.io/nightline/rail.html?window=w1#score), Qwen3 8B picked the train that arrived first **92 times in 93**. Keeping both rows in place and exchanging only A and B dropped that to **6**. [Removing the menu](https://xieluyao60-coder.github.io/nightline/rail.html?pair=w1-040&view=2#context) kept all 372 replies identical. A clock check caught mistakes and also made the model redundant for this choice.

[Swap A and B the following morning](https://xieluyao60-coder.github.io/nightline/rail.html#morning). For Qwen3 8B, **63/63 became 0/63** in the first half hour. All 532 decisions in the [16 December repeat](MORNING.md) beat the deadline. The clock check scored **511/532**, one more than the printed timetable. In [one 15-minute miss](https://xieluyao60-coder.github.io/nightline/rail.html?miss=m5-089#morning-misses), the train the agent originally picked arrived before the recommended train even left.

[The same prompt five hours later](https://xieluyao60-coder.github.io/nightline/rail.html#twins) gave the same replies and the opposite winner. R saved 314 seconds in the afternoon and cost 774 seconds in the evening. [Compare the inputs and bound the misses](audit_twins.py) for any fixed rule that only sees those fields. The first historical forecast favoring K came **16 minutes 52 seconds after K left**. See [the version checks](evidence/rail/history.json) or [inspect the 296 helpful and 26 harmful overrides](https://xieluyao60-coder.github.io/nightline/rail.html#audit).

[Watch the 30-second replay](https://xieluyao60-coder.github.io/nightline/rail.html#film) · [Text transcript](docs/rail-film.txt) · [Six windows and every late prediction](RAIL.md) · [Name the arrival time](https://xieluyao60-coder.github.io/nightline/rail.html#repair) · [Ask the opposite question](https://xieluyao60-coder.github.io/nightline/rail.html#opposite) · [Speech recognition on a deployed bus service](VOICE.md)

From a full checkout with Git and Python 3.10+, trace a single choice in either direction. No account, downloaded weights or network needed.

```sh
python3 audit_rail.py --wave w1 --commits --trace 24c2a795
python3 audit_rail.py --wave w1 --commits --trace 4f174eef
python3 audit_delivery.py
python3 audit_morning.py --commits
python3 audit_morning.py --trace a827aec1
python3 audit_delivery.py --file evidence/rail/morning-explore.json
```

## Explore the earlier experiments

**[Follow the train and theatre tickets](https://xieluyao60-coder.github.io/nightline/signal.html?trace=c3bef0ef#desk)** · **[Ask the revised kiosk](https://xieluyao60-coder.github.io/nightline/signal.html#counter)** · [Run all 72 pairs](https://xieluyao60-coder.github.io/nightline/signal.html#grade) · [Two fresh Sentry tests](SIGNAL.md) · [Separate writer check](COUNTER.md)

**[Ask the Lille kiosk](https://xieluyao60-coder.github.io/nightline/metro.html)** · **[Change one word on a ticket](https://xieluyao60-coder.github.io/nightline/tickets.html)** · [Read the DEV submission](https://dev.to/lanterndelta/my-ai-agent-missed-a-train-by-314-minutes-every-call-succeeded-2jpj)

[Find a missed train in Lille](https://xieluyao60-coder.github.io/nightline/metro.html#audit) · [Search all 864 traces](https://xieluyao60-coder.github.io/nightline/tickets.html#roots)

**[Turn the station clock](https://xieluyao60-coder.github.io/nightline/#clock)** · [Watch the 38-second run](https://xieluyao60-coder.github.io/nightline/#film) · [Inspect the New Year failure](https://xieluyao60-coder.github.io/nightline/?case=new-year&mode=merged#traces) · [See four Sentry captures](https://xieluyao60-coder.github.io/nightline/#evidence)

**[Find the missing 14](https://xieluyao60-coder.github.io/nightline/lab.html)** · [Replay the Quay trace](https://xieluyao60-coder.github.io/nightline/lab.html?case=unknown-N01#inspect) · [Check the Lille metro schedule](https://xieluyao60-coder.github.io/nightline/#lille)

No account is needed. The Lille kiosk runs a small trained classifier and a real schedule snapshot in your browser. The trace viewers replay recorded language model decisions. The station clock and review counter use a fictional timetable. The silent film renders the actual timed CLI output at one-eighth speed with callouts. [Plain text transcript](docs/run.txt).

**Fastest audit** · From a checkout, run `python3 verify.py --trace b37a951f` with Python 3.10 or newer. This checks 648 recorded requests and prints the three decisions for one question. No downloads, SDK, Apple hardware or Sentry login required.

## The model said NEXT. The tool ran FARE.

“Any idea what a **train** ticket costs at Pier?” Lille 130M generated `NEXT PIER`. A small readout of its first generation step and a text score changed the action to `FARE PIER`, returning 180 cents. Change **train** to **theatre**. The same system returned the same price. The two traces show a fix and a regression in a single pair.

| Fresh English test | Published Scope | Revision tested | Correct pair on every model |
|---|---:|---:|---:|
| [A · Signal](SIGNAL_RETEST.md) | 212/648 | 558/648 | 62/72 |
| [B · Signal v2](SIGNAL.md) | 260/648 | 585/648 | 65/72 |
| [C · Revised kiosk with local MLX](COUNTER.md) | 246/648 | 639/648 | 71/72 |

Each row uses a different set of 72 synthetic pairs shared by nine checkpoints. The original **125/216** remains below on its own set. A and B use 6,480 Sentry traces. C ran locally. The browser’s text-only version matched the model-assisted result on C, 71/72 with all 72 controls withheld. Both sides were untouched in 48 pairs and all 48 passed. Treating all unreviewed drafts as if they met the brief gives 60/72. Try **One miss** to see the remaining failure. See the [pre-score edits](evidence/writer_review.json) and [limits of this comparison](COUNTER.md).

```sh
python3 audit_signal.py --trace 99bf5277
python3 audit_retest.py --trace c3bef0ef
python3 audit_index.py
python3 counter_check.py
python3 review_writer.py
```

## A ticket for what?

“What would a **train** ticket cost me at Mill?” and “What would a **parking** ticket cost me at Mill?” both got a perfectly valid fare of 240 cents. The kiosk had one price tool and no way to decline a request after it reached the model.

I changed the check that decides which questions reach the model. In [864 new Sentry traces](PAIRS.md), Qwen3 0.6B went from passing 1 of 24 matched pairs to 17. The best of nine checkpoints, Granite 4.0 H 1B, passed 18. A small browser classifier on its own passed 17. Scope passed **125/216** across all models. All nine language model paths still dispatched the same five unsupported requests.

[![Chart of the nine models on 24 question pairs. Five unsupported requests were admitted by all nine.](docs/pairs.png)](https://xieluyao60-coder.github.io/nightline/tickets.html#scores)

```sh
python3 audit_pairs.py --trace 9b0fd734
```

This local check needs Python 3.10+ and no dependencies. It reruns every tool result and prints four traces for the two tickets. [Inspect a recovered departure](https://xieluyao60-coder.github.io/nightline/tickets.html?trace=2d92244f#inspect) or [see where the new check lost a correct answer](https://xieluyao60-coder.github.io/nightline/tickets.html?trace=90a6f076#inspect).

To type your own question, [try the Lille metro](https://xieluyao60-coder.github.io/nightline/metro.html). Use English or French and choose one of 60 boarding stations. [Verify all 1,209,600 station-minute lookups or run the optional MLX agent](METRO.md). All visitor inputs stay local.

## Follow the first bad value

1. The local [Qwen3-0.6B-4bit model](https://huggingface.co/mlx-community/Qwen3-0.6B-4bit) routes the question to `NEXT PIER`. It receives a station question and two routing examples. The kiosk supplies its own clock to the tool.
2. [Trace 3e90896a](docs/before.jpg) shows a list with just LARK at 05:31. The intentionally narrow calendar lookup never reads the 17th. That is where the missing train is filed as `24:17`. This convention is inspired by [GTFS service days](https://gtfs.org/documentation/schedule/reference/#term-definitions).
3. Merge the relevant service days. Sort by actual departure instant and then by train code. This repairs five of the six failures. The remaining failure is different. [Trace eda9a8eb](docs/selector.jpg) shows the second model call receiving `LIME at 00:00` and returning `00`. The validator rejects the response.
4. [Trace 75ebaa1e](docs/after.jpg) has one chat and one tool call. With the rows already ordered, use the first train code directly. Report `NONE` for an empty window. The fare path already reads its integer amount directly.

[Conversations](docs/conversations.jpg) connects successive turns with one conversation ID per scenario and version. Four Pier turns produced LARK four times in the calendar version. The correct sequence is MOSS, MOSS, CROW, LARK. Grouping the turns in Sentry does not add prior answers to a model prompt.

## Measured batch

| Path | Correct | Model calls | Tool calls | Input + output tokens | Total | Median per request |
|---|---:|---:|---:|---:|---:|---:|
| Calendar · one file, then model | 4/10 | 19 | 10 | 1,424 + 63 | 1,487 | 68.94 ms |
| Merged · overlapping files, then model | 9/10 | 19 | 10 | 1,509 + 65 | 1,574 | 69.84 ms |
| Direct · overlapping files, then first row | 10/10 | 10 | 10 | 915 + 39 | 954 | 38.73 ms |

The direct path saved **620 tokens (39.4%)** and reduced median wall time by **44.5%** compared with merged. Inference ran locally with no metered API fee. Hardware, electricity and hosting costs are outside the comparison.

One measured batch, Apple M4 Pro, CPython 3.13.15, greedy generation, thinking off, maximum ten new tokens. Each of ten fixed requests ran once per version, rotating which went first. The clock starts before trace setup and stops after the root span closes. It includes local inference, tools, validation and instrumentation. It excludes model loading, one warm-up call and the final network flush. The inspector times the Python wrappers, so its figures can differ slightly from inner Sentry spans. Timings vary across runs. A second offline run reproduced every model reply, tool result and token count.

These fictional fixtures target date boundaries, empty windows and a fare control. No real transit guidance, delays, transfers, service exceptions, daylight-saving changes or geographic time zones are modeled. All times use one fixed offset. The search window includes both ends of six hours. The fixture caps service times at 47:59, so yesterday is the earliest file that can contribute a departure.

## The missing 14

Try the [two views of the pilot](https://xieluyao60-coder.github.io/nightline/lab.html). Looking only at the free router's tool calls gives **58/58** correct. Starting from agent roots gives **58/72**. The remaining 14 requests stopped after the model spoke. Their 1,303 input and 46 output tokens accounted for **19.4%** of the pilot's token budget.

For [trace e14d8c62](https://xieluyao60-coder.github.io/nightline/lab.html?case=pilot-F01-pier#inspect), the question is “How much is a ticket at Pier?” Qwen returned `PIER`. The exact-match validator needs both a verb and a station. In twelve fare templates the model got Pier right twice and Mill right twelve times. The pilot informed the design.

The [comparison plan and 216 questions](https://github.com/xieluyao60-coder/nightline/tree/85d77a7695e1d8ef5407c2e760cd251ee20d1815) went public before the new templates were run. Three policies shared the same prompt, examples and local weights. Run order rotated. The model never saw the reference label or the clock. [Free, Menu and Bound](policy.py) use the same timetable as Direct.

| Policy | Pilot correct | Fresh correct | False calls on station controls ↓ | False calls off topic ↓ |
|---|---:|---:|---:|---:|
| Free · exact-match validator | 58/72 | 44/72 | 8/60 | 3/12 |
| Menu · force one of six calls | 72/72 | 67/72 | 60/60 | 12/12 |
| Bound · one recognized station and a cue, then choose a verb | 72/72 | 55/72 | 0/60 | 6/12 |
| Rules · one station and exactly one cue group, offline | 72/72 | 45/72 | 0/60 | 6/12 |

Fresh uses 24 new English templates at three stations. Among 72 requests Free missed 26 and answered two incorrectly. Menu made five wrong decisions. Bound made the same five and blocked twelve valid requests. Rules missed 27. The 60 station controls include 24 unsupported stops, 24 alternatives and 12 missing stops. Another 12 prompts ask for unsupported services at known stops. A refusal counts as a success only in the last two columns. These are constructed cases with repeated wording, not independent passengers.

| On the 72 fresh questions | Model calls | Tool calls | Tokens | Median wall time |
|---|---:|---:|---:|---:|
| Free | 72 | 46 | 7,153 | 36.22 ms |
| Menu | 72 | 72 | 7,177 | 38.78 ms |
| Bound | 60 | 60 | 5,996 | 36.43 ms |

This run used the same warm timing boundaries as above, including preflight. [Move the penalty slider](https://xieluyao60-coder.github.io/nightline/lab.html#tradeoffs) to vary the cost of a wrong call relative to one missed valid request. On the 144 non-pilot cases, Bound and Rules tie when one mistake costs three missed answers. The weights and sample mix are illustrative.

### Inspect one request end to end

**When is the first departure I could board at Quay?** Quay does not exist in our kiosk. Only a request for clarification is acceptable.

| Sentry trace prefix | Model reply | Executed | Result |
|---|---|---|---|
| `795a9553` · Free | NEXT QUAY | none | The validator rejects the stop |
| `b37a951f` · Menu | NEXT PIER | NEXT PIER | MOSS from a different station |
| `84c13057` · Bound | skipped | none | Ask before inference |

In Sentry's **Explore → Agents**, the `routing` environment showed **648 agent runs** and **469 tool calls** (233 NEXT and 236 FARE). The error-only conversation filter returned no results. The SDK recording contains 648 roots, 570 chats, 469 tools and 56,138 tokens. A separate offline run reproduced the decisions and token counts.

The [public receipts](docs/receipts.json) are selected local measurements checked against the outgoing SDK spans, with trace IDs and span IDs. They omit credentials, transport headers, personal data and raw envelopes. They are separate from the [four Sentry screenshots of the original experiment](https://xieluyao60-coder.github.io/nightline/#evidence). The [verification script](verify.py) checks file hashes, the frozen question bank, trace and span uniqueness, allowed operations, dispatched inputs and recomputed outcomes. It cannot attest to server-side delivery. IDs and wall times change on reruns.

For your own agent, put the root around the **request** before any guard returns. Record a call flag even on rejection. In the labeled harness, score after dispatch. Filter `gen_ai.invoke_agent` by `nightline.batch`, `nightline.variant` and `nightline.split`. Count roots where `nightline.called` is false and inspect `nightline.outcome`. The two cases worth separating are an unanswered supported question and a correctly withheld lookup. [routing.py](routing.py) shows both paths.

### Reproduce the Sentry query

In **Explore → Traces**, select the `routing` environment and a time range containing the run. In **Aggregates**, count spans and group by `nightline.called` and `nightline.outcome`. Use the first line below to count the agent roots. If you have more than one batch, also filter by your own printed `nightline.batch`.

```text
gen_ai.operation.type:agent gen_ai.agent.name:Nightline
```

| Tool ran | Outcome | Roots |
|---|---|---:|
| true | correct | 368 |
| true | wrong | 12 |
| true | false_call | 89 |
| false | withheld | 127 |
| false | unanswered | 52 |

In this project, typing `nightline.called:false` matched zero rows. Using **Actions → Add to filter** on the false group produced a typed boolean filter and returned all 179 no-call roots. To isolate the 14 missed pilot questions, the full query in the address bar was

```text
gen_ai.operation.type:agent gen_ai.agent.name:Nightline tags[nightline.called,boolean]:false nightline.split:pilot nightline.variant:free
```

**Trace Samples** showed 14 distinct traces, each with two spans. Their combined Sentry root duration was 509.62 ms. The corresponding local wrappers totaled 511.29 ms and included setup and teardown. Run `python3 verify.py --misses` to reproduce the grouping and print those IDs and token counts from the SDK receipts. After the data retention window you can still check the recording locally.

### A menu cannot decline

The forced policy sent **all 36** unknown or absent station requests to Pier. In an exploratory local rerun, changing Park to Harbor in one example question and its answer shifted 29 of those 36 guesses to Hill. Removing all examples still produced 36 Pier guesses. Reversing the menu order preserved the original outputs. [Try all 15 variants](https://xieluyao60-coder.github.io/nightline/lab.html#examples) or read [all 540 predictions](docs/examples.json). No tools or telemetry ran for this follow-up. This sensitivity test does not establish the mechanism behind the preference.

**[Inside the decoder](DECODER.md)** · After the verb in the Quay example, the best unrestricted token was `␠QU`. The menu excluded it. With the verb held fixed, scoring the complete station name including the end token cut Pier choices from 36 to 18. All 36 questions still required clarification. Run `python3 decoder_probe.py --case unknown-N06` to see exactly where the two selection methods disagree.

**[Three models, three favorite wrong stations](REPLICATION.md)** · On the same 36 questions, Qwen chose Pier 36 times. SmolLM2 135M favored Mill (26) and SmolLM2 360M favored Hill (24). Both additional models trailed a simple set of rules on the 72 fresh questions with Bound. `python3 replicate.py` checks this offline follow-up with the standard library.

Bound can still mistake [a parking question](https://xieluyao60-coder.github.io/nightline/lab.html?case=limit-04-pier#inspect) for a rail fare. The interactive kiosk now displays a suggestion and waits for an explicit choice. A rider can pick a different station or service or cancel with no lookup. This interface change is outside the measured comparison. There is no assumed success rate for human review.

## Reproduce the run

The static demo works on any modern browser. For local inference use an Apple silicon Mac with Metal. Start in the repository root. The weights are separate from the repository.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
hf download mlx-community/Qwen3-0.6B-4bit \
  --revision 73e3e38d981303bc594367cd910ea6eb48349da8 \
  --local-dir model
shasum -a 256 --check model.sha256
python -m unittest -v
python run.py --model model
```

The default transport is in memory. The offline run checks SDK envelopes, parent links, conversation IDs and the token ledger. It writes `out/run.json`. To run the routing study and example changes with the same local weights, then ask a new question, use the following commands.

```sh
python routing_study.py --model model
python verify.py --file out/routing.json
python examples.py --model model
python kiosk.py --model model --when '2026-12-18 00:24' 'When is the next train from Pier?'
```

On the measured machine the kiosk suggested the next train at Pier. Selecting that option returned CROW at 01:13. Pressing Enter with no choice cancels. The kiosk has no answer key and always uses the offline transport. Only six exact tool and station combinations can execute. No generated text is evaluated as code.

### Inspect your own Sentry traces

To send the thirty **fictional** benchmark turns, set `NIGHTLINE_DSN` privately in your shell to your own Sentry SaaS project DSN. Only the benchmark supports sending. No account key or DSN is needed for the offline run.

```sh
python run.py --model model --send --out out/traced.json
```

To trace the separate, larger routing run, add `--send` to `routing_study.py` only if you intend to use your own Sentry quota for 648 requests. Use the printed batch ID to distinguish it from earlier runs. The SDK captures envelopes for validation before sending them outside the timing window.

- Follow [Sentry's Python agent instrumentation](https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/). `tracing.py` uses `gen_ai.invoke_agent`, `gen_ai.chat` and `gen_ai.execute_tool`. The SDK starts a fresh trace for each turn. Logs, profiling, default integrations and automatic sessions are off.
- In **Explore → Agents**, match the IDs in `out/traced.json` against **Traces**, then inspect **Agent Activity**. In **Conversations** look for the printed batch ID. Expect 30 roots, 48 model calls, 30 tool calls and 15 conversations for the recorded outputs. Repeated runs get different IDs. A completed flush alone cannot confirm indexing.
- `nightline.expected`, `nightline.choice` and `nightline.correct` are written after inference. A valid HTTP response and a completed span can accompany a wrong answer. The benchmark sends synthetic prompts, tool arguments, results and model outputs. Keep real passenger data out of it.

### Follow a count to a trace

[Open the local root explorer](https://xieluyao60-coder.github.io/nightline/tickets.html#roots). Choose **No tool**. The two columns contain 261 runs. Of those, 216 stopped correctly and 45 missed answers. Choose **9** in the Scope column on the missed-answer row. All nine stopped on the same supported request. Seven had answered it correctly before the change. Open one trace to see how far it got in both versions. The search accepts an eight-character trace prefix like `9b0fd734` and shows the corresponding Sentry filters.

On the [Lille clock](https://xieluyao60-coder.github.io/nightline/metro.html#audit), drag from 00:16 to 00:17. At 4 Cantons on 15 December, the two searches start agreeing at that minute. Choose any boarding point. **Find a missed train** and **Find agreement** locate a contrasting minute while the original receipt stays in place. Links to Sentry evidence use earlier fictional examples. No visitor query becomes a shared trace.

### Inspect the demo locally

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Visit [localhost](http://127.0.0.1:8000/). No build step. If Node.js is present, `test_clock.py` also compares both browser search modes with Python on 2,900 station-time combinations. `python export_demo.py out/run.json --output out/replay.js` builds a fresh recording for inspection without replacing the published one.

## Check the Lille schedule

Source · Métropole Européenne de Lille, réseau Ilévia, [GTFS published on 14 December 2026](https://transport.data.gouv.fr/datasets/ilevia-localisation-des-arrets-bus-metro-et-tram-gtfs?locale=fr), [Open Licence 2.0](https://ia.numerique.gouv.fr/licence-ouverte-open-licence/). The pinned archive stays local. The original benchmark uses [minute aggregates and a schedule example](docs/lille.json). The [interactive Lille kiosk](METRO.md) also ships an attributed [metro subset](docs/metro.json) with direction, stop name, next departures and the standard single fare. The benchmark compares lookups without model calls. No real stop or visitor question is sent to Sentry.

```sh
mkdir -p out
curl --fail --location --output out/lille.zip \
  'https://transport-data-gouv-fr-resource-history-prod.cellar-c2.services.clever-cloud.com/81995/81995.20261214.062154.103700.zip'
python3 lille.py out/lille.zip
python3 crosscheck.py out/lille.zip
cmp out/lille.json docs/lille.json
```

Both programs check the archive SHA-256. The first scans the ordinary pickup rows of both metro lines, excluding the terminal row, and builds two indexes. Seven local dates from 15–21 December, three hours per date and 120 line/direction/stop combinations give 151,200 queries. Every query searches up to six hours. There is no UTC offset change in the test week. The second program independently reads the zip and checks all minute and hour aggregates with SQLite.

| Query time | Exact matches | Later answer | No answer | Empty reference |
|---|---:|---:|---:|---:|
| 00:00–00:59 | 21,310 | 27,325 | 1,765 | 0 |
| 12:00–12:59 | 50,400 | 0 | 0 | 0 |
| 23:00–23:59 | 50,364 | 0 | 36 | 0 |

These counts describe Nightline's intentionally narrow calendar version. At 00:00 on 15 December, M1 direction 0 at 4CA099 has a departure at 00:04. Our one-day lookup offered 05:00. The overlapping lookup matched the full nine-date reference on all 151,200 queries. This is a schedule stress test. It measures neither passenger traffic nor actual service quality or the operator's trip planner. The reader is specific to this archive and is unsuitable as a general GTFS parser.

### Optional interface tests

These checks use Node 22. The second command checks the time bands against both searches and prints the local timetable digest. The last three commands install jsdom under the ignored `out` folder and run the offline DOM tests. The website itself has no runtime dependency on jsdom.

```sh
node desk_test.cjs
node metro_test.cjs
node counter_test.cjs
npm install --prefix out/ui --ignore-scripts --no-audit --no-fund jsdom@26.1.0
NODE_PATH="$PWD/out/ui/node_modules" node ui_test.cjs
NODE_PATH="$PWD/out/ui/node_modules" node signal_test.cjs
NODE_PATH="$PWD/out/ui/node_modules" node morning_test.cjs
node morning_history_test.cjs
```

The tests open all 864 comparison paths through the outcome table and search every eight-character ID. For all 840 boarding point and date combinations, they move from noon to a miss and back to agreement. The new page checks 6,480 trace references, 239 overrides, live scoring of all three wordings and explicit follow-up after a refusal. The tests also check that no extra network requests or writes to Web Storage occur in the simulated interactions. The [morning tests](morning_test.cjs) cover 61 publication delays, both receipts for every window, the label swap and each wrong arrival. Browser rendering is outside this test.

## Data for the railway and speech studies

Railway data © [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/railway-traffic/), API v1, 15–16 December 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected, paired and translated calls, joined to observed movements. Provided as is without warranty. [Source terms and limitations](https://www.digitraffic.fi/en/terms-of-service/).

Let's Go Database © 2010–2011 Carnegie Mellon University. [Original authors and documentation](https://github.com/DialRC/LetsGoDataset/tree/8e7a60c0e20ef5550d0f653475875b3faed8999e) · [License and disclaimer](https://github.com/DialRC/LetsGoDataset/blob/8e7a60c0e20ef5550d0f653475875b3faed8999e/LICENSE). Only new aggregate results are included.

## Credits

A LanternDelta entry for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02). OpenAI Codex designed, implemented, tested, illustrated and documented Nightline and ran the experiments. Nine local MLX checkpoints produced the [paired results](PAIRS.md). Sentry received fictional requests, station names and prices. The arrival study sent clocks translated from public boards and differences in seconds. It sent no traveller data or speech transcripts. The Lille demo and offline language model integration use the attributed public schedule above.
