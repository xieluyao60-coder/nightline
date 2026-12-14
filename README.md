# Nightline

[![A moonlit train approaches Pier. The 24:17 train.](docs/cover.png)](https://xieluyao60-coder.github.io/nightline/)

At **00:04** a fictional station kiosk recommends the **05:31**. The next train actually departs at **00:17**. A successful tool call can still be 314 minutes wrong.

**[Turn the station clock](https://xieluyao60-coder.github.io/nightline/#clock)** · [Watch the 38-second run](https://xieluyao60-coder.github.io/nightline/#film) · [Inspect the New Year failure](https://xieluyao60-coder.github.io/nightline/?case=new-year&mode=merged#traces) · [See four Sentry captures](https://xieluyao60-coder.github.io/nightline/#evidence)

No account is needed for the demo. The clock recomputes the timetable in JavaScript. The inspector replays thirty measured turns. The silent film renders the actual timed CLI output at one-eighth speed with callouts. [Plain text transcript](docs/run.txt).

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

The default transport is in memory. The offline run checks SDK envelopes, parent links, conversation IDs and the token ledger. It writes `out/run.json`. To ask a new question at Pier, Mill or Hill, run the direct path with no answer key. This command only uses the offline transport.

```sh
python kiosk.py --model model --when '2026-12-18 00:24' 'When is the next train from Pier?'
```

On the measured machine this routed to `NEXT PIER` and returned CROW at 01:13. A 0.6B model can misroute unfamiliar phrasing. Only six exact tool and station combinations can execute. No generated text is evaluated as code.

### Inspect your own Sentry traces

To send the thirty **fictional** benchmark turns, set `NIGHTLINE_DSN` privately in your shell to your own Sentry SaaS project DSN. Only the benchmark supports sending. No account key or DSN is needed for the offline run.

```sh
python run.py --model model --send --out out/traced.json
```

- Follow [Sentry's Python agent instrumentation](https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/). `tracing.py` uses `gen_ai.invoke_agent`, `gen_ai.chat` and `gen_ai.execute_tool`. The SDK starts a fresh trace for each turn. Logs, profiling, default integrations and automatic sessions are off.
- In **Explore → Agents**, match the IDs in `out/traced.json` against **Traces**, then inspect **Agent Activity**. In **Conversations** look for the printed batch ID. Expect 30 roots, 48 model calls, 30 tool calls and 15 conversations for the recorded outputs. Repeated runs get different IDs. A completed flush alone cannot confirm indexing.
- `nightline.expected`, `nightline.choice` and `nightline.correct` are written after inference. A valid HTTP response and a completed span can accompany a wrong answer. The benchmark sends synthetic prompts, tool arguments, results and model outputs. Keep real passenger data out of it.

### Inspect the demo locally

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Visit [localhost](http://127.0.0.1:8000/). No build step. If Node.js is present, `test_clock.py` also compares both browser search modes with Python on 2,900 station-time combinations. `python export_demo.py out/run.json --output out/replay.js` builds a fresh recording for inspection without replacing the published one.

## Credits

A LanternDelta entry for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02). OpenAI Codex helped design, implement, test, illustrate and document the project and run the experiments. Qwen produced the recorded decisions on local hardware. All schedules, passenger questions, train names and fares are synthetic.
