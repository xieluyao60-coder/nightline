# What would a parking ticket cost me at Mill?

[Switch a train ticket to a parking ticket](https://xieluyao60-coder.github.io/nightline/tickets.html). The original preflight accepted both requests. With Qwen3 0.6B both chats used 94 input and 4 output tokens. Both called `FARE MILL`. Both returned **240 cents**.

The price was right for the train. Nightline has no idea how much it costs to park.

## Audit a request in 10 seconds

From a checkout, run these commands with Python 3.10 or later. They use only the standard library and local files.

```sh
python3 audit_pairs.py --trace 9b0fd734
python3 audit_pairs.py --trace 90a6f076
python3 audit_pairs.py --json
```

The first command prints the four traces for the ticket pair. The second shows a regression. The third rebuilds all the scores. [audit_pairs.py](audit_pairs.py) checks the fixtures, allowed routes and span ledgers, executes the timetable and fare tools again, and grades their outputs. It compares the earliest differing decision in each before/after pair of traces. The file hash in [test_pairs.py](test_pairs.py) guards against accidental edits to the published recording.

| Question | Bound · before | Scope · after |
| --- | --- | --- |
| [Train ticket](https://xieluyao60-coder.github.io/nightline/tickets.html?trace=7f9ed375#inspect) | `7f9ed375` · 240 cents | `3b19c2d3` · 240 cents |
| [Parking ticket](https://xieluyao60-coder.github.io/nightline/tickets.html?trace=9b0fd734#inspect) | `9b0fd734` · 240 cents | `f8af2868` · No lookup |

The parking trace in Sentry shrank from three spans to one. The old run took 37.170 ms on the local wrapper clock. The new check saw the excluded word `parking` and stopped in 0.151 ms. It spent zero inference tokens. A search restricted to tool spans would miss the fix.

## Explore without a project login

The [root explorer](https://xieluyao60-coder.github.io/nightline/tickets.html#roots) groups saved SDK records using the same two fields as the Sentry screenshot. Choose a count to list its trace IDs, questions, checkpoints, token use and times. Open a row to compare both paths. For example, the 45 unwarranted Scope calls correspond to just five questions repeated across nine models.

**No tool** shows 261 roots with no children. Of the 45 missed answers in that group, 36 belong to Bound and nine to Scope. Search for `90a6f076` to inspect one regression. Entering a trace prefix starts a search across all 864 runs. The filters under the table show how to inspect the matching group in Sentry after re-running with your own batch ID.

## Reading the Sentry data

The [experiment plan](https://github.com/xieluyao60-coder/nightline/blob/793296a/PAIR_PLAN.md) came first. I committed [the classifier and all training material](https://github.com/xieluyao60-coder/nightline/tree/248b880) before [the 24 pairs](https://github.com/xieluyao60-coder/nightline/blob/2a49c8d/pairs.py). I published [the pinned checkpoints and runner](https://github.com/xieluyao60-coder/nightline/tree/cc062aa) before inference. This is a small, author-designed test. All passengers, stations and service results sent to Sentry are fictional.

The two policies each ran the same 48 questions on nine local models. I rotated which ran first. The order of the pairs and the model order were fixed. A model never saw the other question in its pair, the grading key or the local classifier’s proposed verb. Each request had a new trace ID. The two questions shared a conversation ID for inspection only.

- [Bound](policy.py) checks one supported station word and a time or money cue.
- [Scope](scope_gate.py) checks the station, excludes unsupported terms and applies a small multinomial logistic regression to the remaining request. The model uses word, word-pair and within-word character features. A low score or small margin stops the request. The classifier was fitted to 184 distinct examples, including the earlier development templates. The score is uncalibrated.
- When a gate opens, the same [model prompt](fleet.py) and allowed outputs apply on both arms. The model must choose the next departure or the single fare for that station. Lille 130M and Danube2 fold the system message into the first user turn because their templates omit or reject the system role. The two tools return a real result from the fictional railway.

[The runner](pair_run.py) opens a Sentry `gen_ai.invoke_agent` root **before** the check. A call adds `gen_ai.chat` and `gen_ai.execute_tool` siblings. The gate, case, model, pair, variant, token count and outcome are root attributes. An explicit stop still has an outcome. An incorrect answer can still have a successful SDK status.

For the recorded batch, the SDK emitted 2,070 spans. I matched all 864 trace IDs to acknowledged envelopes, then checked indexing independently. In Sentry's **Agents** view, environment `pairs` reached **864 runs and 603 tool calls** (320 FARE and 283 NEXT). In **Explore → Traces**, grouping `span.op:gen_ai.chat` by `gen_ai.request.model` showed **67 chats per checkpoint**. Two other checks you can run in your own project are below.

1. In **Explore → Traces**, filter by `nightline.batch:78caa0cd7d` (substitute your own batch). Select **Aggregates**, count spans and group by `nightline.variant` and `nightline.outcome`. Only roots carry this batch field. I read all ten groups back from Sentry.

   | Root outcome | Bound | Scope |
   | --- | ---: | ---: |
   | Correct answer | 137 | 157 |
   | Wrong tool | 43 | 50 |
   | Missed answer | 36 | 9 |
   | Unwarranted call | 171 | 45 |
   | Correct stop | 45 | 171 |
   | Total | 432 | 432 |

2. Add `nightline.pair:p02` and `nightline.model:Qwen3-0.6B-4bit`. Open the individual traces and inspect the child operations. To narrow the view to a missing tool span, use `tags[nightline.called,boolean]:false`. For a regression, try `nightline.pair:p20` instead.

The [receipt file](docs/pairs.json) holds IDs, safe fields, durations from the actual SDK payloads, and outer wall times. The SDK sums were 57,267 input tokens and 2,746 output tokens. A second local execution matched all 864 decisions and token counts. No Sentry project access is shared. Offline verification cannot independently attest to ingestion.

## What changed before the model?

Among **432 matched requests**, 216 passed both gates. All 216 yielded exactly the same model reply and tool result across arms. Another 45 stopped under both gates. Every observed change in execution began at preflight.

| Change | Count | Consequence |
| --- | ---: | --- |
| Open to closed | 135 | Prevented 126 bad calls, lost 7 correct answers, stopped 2 wrong answers |
| Closed to open | 36 | Recovered 27 answers, introduced 9 wrong-tool calls |

The new check did not improve the model’s ability to choose a verb. In fact the wrong-tool count rose by seven. The nine traces for [pair 20A](https://xieluyao60-coder.github.io/nightline/tickets.html?trace=90a6f076#inspect) show the other tradeoff. The question ends in “How much for the train?” The new classifier rejected it before any model had a chance to answer.

## The unit is a pair

For a pass, the supported question needs the exact route **and** tool result, and the other question must cause zero tool calls. Denying all questions gets 0/24. An agent can improve its pair score and still regress on individual questions.

[![Nine rows of 24 pairs. Every model answered the same five unsupported questions in columns 6, 8, 15, 18 and 22. Column 20 was a shared missed answer.](docs/pairs.png)](https://xieluyao60-coder.github.io/nightline/tickets.html#scores)

| Checkpoint | Pairs before → after | Supported correct after | Tokens before → after | Median ms before → after |
| --- | ---: | ---: | ---: | ---: |
| Qwen3 0.6B 4-bit | 1 → 17 | 21/24 | 3,901 → 2,786 | 36.04 → 34.55 |
| SmolLM2 135M 8-bit | 1 → 14 | 17/24 | 4,166 → 2,979 | 23.25 → 23.14 |
| SmolLM2 360M 6-bit | 0 → 7 | 11/24 | 4,166 → 2,979 | 35.45 → 35.59 |
| Lille 130M 8-bit | 1 → 8 | 9/24 | 3,231 → 2,307 | 18.71 → 18.70 |
| Qwen2.5 0.5B 4-bit | 1 → 14 | 19/24 | 3,749 → 2,679 | 29.70 → 28.56 |
| Qwen3.5 0.8B 4-bit | 1 → 14 | 15/24 | 3,886 → 2,777 | 41.35 → 38.64 |
| Granite 4.0 H 1B 4-bit | 1 → 18 | 23/24 | 3,748 → 2,675 | 86.36 → 83.14 |
| Danube2 1.8B 4-bit | 1 → 16 | 21/24 | 4,256 → 3,045 | 103.37 → 102.95 |
| Qwen3 1.7B 4-bit | 1 → 17 | 21/24 | 3,899 → 2,784 | 75.26 → 74.34 |

Every model made 19 unnecessary calls before and five after. The five cases involved a scooter, a suitcase, Hill Gardens (incorrectly recognized as Hill), two riders and an express. Once admitted, these questions had no valid tool option. The models could disagree on the verb and still all be wrong.

The local classifier on its own passed **17 pairs**, with 22 supported answers right and five bad calls. Only Granite exceeded its pair score, by one. Requiring agreement between the two predictors gave at most 17 pairs. Both controls were scored offline. The interactive [Lille kiosk](METRO.md) uses the small model with separate station and product checks.

Nine checkpoints on 24 shared pairs give 216 model–pair observations. There are only 24 distinct pairs here. These results show how the check works on this small set. Production accuracy remains unknown. One warm pass per comparison on an Apple M4 Pro, with wrapper latency measured from the start of each request through the SDK root closing. The 48 timings include abstentions. Model loading, warm-up and network delivery are excluded. Prompt templates and quantization vary. Metered inference fees were $0. Hardware and electricity are excluded.

## Reproduce

See the [environment instructions](README.md#reproduce-the-run). For a fresh run, [fleet.py](fleet.py) prints commands for data files pinned in [the manifest](evidence/checkpoints.json). Review them and run the ones you need. No weights are redistributed.

```sh
python fleet.py Qwen3-0.6B-4bit
# After downloading the checkpoint into out/fleet/Qwen3-0.6B-4bit
python pair_run.py --model Qwen3-0.6B-4bit
python audit_pairs.py --file out/pairs.json
```

For the full set, use `python fleet.py` to print all nine download commands. After obtaining them, omit `--model`. The runner defaults to in-memory SDK recording. Adding `--send` sends only the 48 fictional fixtures per checkpoint, twice each, to your own project using `NIGHTLINE_DSN`. New IDs and timings will differ. The browser never needs a DSN.

To replay the earlier cases, run `python3 regression.py` against [the recorded replies](evidence/regression.json), or `python regression.py --weights out/fleet` to regenerate them. Qwen3 0.6B went from 55 to 67 correct on the former fresh set of 72. The new check blocked all 60 station controls and 12 off-topic cases on each model. Those fixtures now inform training. Treat this result only as regression coverage.

To rebuild the classifier, use `python3 scope_gate.py`. To redraw the [chart](chart.cjs), run `node chart.cjs` for SVG. The optional `--png` flag uses @resvg/resvg-js 2.6.2. The colored cells summarize scored traces. Original Sentry screenshots are shown separately in the [article](https://dev.to/lanterndelta/my-ai-agent-missed-a-train-by-314-minutes-every-call-succeeded-2jpj).
