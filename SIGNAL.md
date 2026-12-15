# The reply said NEXT. The tool ran FARE.

[Replay the two passengers](https://xieluyao60-coder.github.io/nightline/signal.html?trace=c3bef0ef#desk) · [Inspect every override](https://xieluyao60-coder.github.io/nightline/signal.html#switches) · [Run the later on-device test](COUNTER.md)

> Any idea what a **train** ticket costs at Pier?

Lille 130M generated `NEXT PIER` on all three paths. The original agent returned MOSS, a train. The two revisions chose `FARE PIER` and returned 180 cents. The generated text still says NEXT. Look at the tool span to see what happened.

| Trace | Check | Model reply | Tool | Result | Wall |
|---|---|---|---|---|---:|
| [b13edf12](https://xieluyao60-coder.github.io/nightline/signal.html?trace=b13edf12#desk) | Scope | NEXT PIER | NEXT PIER | MOSS | 19.759 ms |
| [6d60235d](https://xieluyao60-coder.github.io/nightline/signal.html?trace=6d60235d#desk) | Signal | NEXT PIER | FARE PIER | 180 cents | 19.521 ms |
| [c3bef0ef](https://xieluyao60-coder.github.io/nightline/signal.html?trace=c3bef0ef#desk) | Signal v2 | NEXT PIER | FARE PIER | 180 cents | 19.328 ms |

Change **train** to **theatre**. [Signal stopped](https://xieluyao60-coder.github.io/nightline/signal.html?trace=efb5e469#desk) at `unknown_product` in 0.181 ms. [Signal v2 quoted 180 cents](https://xieluyao60-coder.github.io/nightline/signal.html?trace=688f085e#desk) in 19.856 ms. One correct answer and one unsupported lookup score **zero** for this pair. This regression cost v2 a point on every checkpoint.

## Two new tests, one unchanged comparator

The earlier [24 pairs](PAIRS.md) scored 125/216 with Scope. Development replay after the first change scored 216/216. Those questions helped design the change, so they no longer qualify as fresh evidence.

| Test | Frozen before writing | Questions locked before scoring | Scope | Signal | Signal v2 |
|---|---|---|---:|---:|---:|
| A | [Plan](SIGNAL_PLAN.md) · [e5fb0e3](https://github.com/xieluyao60-coder/nightline/tree/e5fb0e3) | [fc0238a](https://github.com/xieluyao60-coder/nightline/blob/fc0238a/signal_cases.json) | 212 | **558 (86.11%)** | — |
| B | [First result and next plan](SIGNAL_RETEST.md) · [105b2d3](https://github.com/xieluyao60-coder/nightline/tree/105b2d3) | [403bda8](https://github.com/xieluyao60-coder/nightline/blob/403bda8/retest_cases.json) | 260 | 540 | **585 (90.28%)** |

The pre-set bar was 584 of 648 model-pairs. A missed. After using A for development, v2 passed all 648 on A. The fresh score for v2 comes from B. On B, every model passed the same **65 of 72 distinct pairs**. One more failed pair on every model would take that to 88.89%. Treat this as a small controlled test, with considerable uncertainty about generalization.

Each test has 36 departure and 36 fare pairs. Each of six topics has two pairs per station per intent. The tests use fictional clocks including dates around midnight. A pass requires the correct verb, station and first train code, empty result or exact cents, **plus zero calls on the control**. Withholding both calls earns zero. The [bank checks](signal_bank.py) and [cross-test checks](retest_bank.py) remove exact repeats after folding case, punctuation and station slots. Similar sentence structures can still recur. The same AI-assisted author wrote A and B. No real rider messages were used.

| Change on the same test | Gained | Lost | Both passed | Both failed |
|---|---:|---:|---:|---:|
| A · Scope → Signal | 368 | 22 | 190 | 68 |
| B · Scope → v2 | 344 | 19 | 241 | 44 |
| B · Signal → v2 | 54 | 9 | 531 | 54 |

## What the agent changed

1. **Admission.** [Signal](signal_gate.py) checks for one station, one supported product and a request the tools can answer. Requests outside the service end on the agent root. [Signal v2](service_context.py) preserves name boundaries and separates a background statement from the actual request. On A, the word “checked” in [a question about a fare](https://xieluyao60-coder.github.io/nightline/signal.html?trace=99bf5277#desk) had looked like a baggage request. Another trace silently shortened [Mill-on-Sea](https://xieluyao60-coder.github.io/nightline/signal.html?trace=a01c69e8#desk) to Mill.
2. **Proposal.** All admitted paths use the same [pinned model files](evidence/checkpoints.json), chat templates, examples, menu order and greedy ten-token limit. The model can suggest NEXT or FARE at the known station. The MLX wrapper keeps a fixed set of 125 to 225 first-step log probabilities before the menu restricts the output. One model call supplies both the raw reply and these numbers.
3. **Decision.** A [ridge regression](fit_signal.py) per checkpoint maps the centered scores to a signed intent. It was trained on [136 older supported questions](signal_dev.py), with +1 for NEXT and −1 for FARE. A separate score combines explicit cues about money or time with the [existing text classifier](scope_gate.py). The final margin is 52% clipped projection plus 48% text score, rounded to six decimals. Positive selects NEXT, negative FARE and a tie keeps the reply. In `c3bef0ef` the components were −0.138093 and −0.985100. The margin was −0.544656. Scores are uncalibrated. The language model weights stayed fixed.
4. **Execution.** The chosen action runs against [the timetable](timetable.py). Only after the decision does the runner attach the key and outcome. Each arm gets its own trace and the starting arm rotates. No answer key, pair identity, neighboring request, expected result or clock enters the model prompt. The visitor kiosk is separate.

On B at least two paths called the model on 621 inputs, including 522 where all three called it. For each such input the observed replies and token counts matched. The two revised paths also produced identical first-step vectors on their 567 common calls. A changed result can come from the gate or the decision after generation.

| Keep the final gate and change only the selector | A | B |
|---|---:|---:|
| Raw model reply | 437 | 473 |
| First-step projection alone | 548 | 572 |
| Text score alone, repeated across rows | 558 | 585 |
| Combined, as executed | 558 | 585 |

The first three rows are offline comparisons. **The text score matched the combined score on both tests.** This prompted the [separate browser experiment](COUNTER.md). The model-assisted version offers a trace of a decision, with no measured advantage in paired passes over the cheaper selector here.

## What Sentry indexed

The [runner](signal_run.py) opens `gen_ai.invoke_agent` before the check. On admitted requests, `gen_ai.chat` holds the proposal and `gen_ai.execute_tool` holds the dispatched operation, arguments and result. Look at `nightline.gate`, `nightline.proposal`, `nightline.action`, `nightline.revised` and `nightline.outcome` on the root. A successful SDK status can still accompany a wrong action.

The sender matched HTTP success acknowledgements to 2,592 distinct trace IDs for A and 3,888 for B. I separately checked the following counts in **Explore → Agents** and **Explore → Traces** on December 15, 2026. Only the two synthetic batches were sent for this comparison. Each has one execution trace per question, checkpoint and arm.

| Environment and receipts | Root filter | Agent runs | Chats per model | NEXT | FARE | All spans |
|---|---|---:|---:|---:|---:|---:|
| [signal](docs/signal.json) | `nightline.batch:29b7cade0d` | 2,592 | 163 | 763 | 704 | 5,526 |
| [retest](docs/retest.json) | `nightline.batch:d5100e4594` | 3,888 | 229 | 1,026 | 1,035 | 8,010 |

For chats, select the environment, filter `gen_ai.operation.type:ai_client` and group by `gen_ai.response.model`. For roots, use the batch filter alone, select **Aggregates** and count spans by `nightline.variant` and `nightline.outcome`. Each row below totals 1,296. The first three columns account for the 648 supported requests. The last two account for all 648 controls.

| Test and version | Exact | Wrong tool | Blocked | Correct stop | Unwanted call |
|---|---:|---:|---:|---:|---:|
| A · Scope | 451 | 125 | 72 | 333 | 315 |
| A · Signal | 567 | 0 | 81 | 639 | 9 |
| B · Scope | 480 | 114 | 54 | 378 | 270 |
| B · Signal | 558 | 0 | 90 | 630 | 18 |
| B · Signal v2 | 603 | 0 | 45 | 630 | 18 |

On B add `nightline.variant:signal_v2`. Use **Add Group** to select the Boolean `nightline.revised` alongside `nightline.outcome`. Sentry showed **115 correct and one false call** with the flag set. The remaining roots were 488 correct, 45 unanswered, 630 withheld and 17 false calls. [Open the exception](https://xieluyao60-coder.github.io/nightline/signal.html?trace=95146f37#desk). SmolLM2 360M changed from a fare to a departure. The passenger wanted the train *after* the next one. Neither tool could answer that question.

The interactive page rebuilds the counts from recorded SDK fields. [audit_index.py](audit_index.py) compares a transcription of the service totals with those fields. This allows a local consistency check. It cannot authenticate remote ingestion. The project is private.

## Where B still failed

| Question fragment | v2 behavior | Trace |
|---|---|---|
| for just myself | Unknown product | [70243d05](https://xieluyao60-coder.github.io/nightline/signal.html?trace=70243d05#desk) |
| theatre ticket | Rail fare | [688f085e](https://xieluyao60-coder.github.io/nightline/signal.html?trace=688f085e#desk) |
| Just got to Mill | Interpreted Mill as a destination | [328e7729](https://xieluyao60-coder.github.io/nightline/signal.html?trace=328e7729#desk) |
| if I miss this one | Looked up the immediate train | [ee256a21](https://xieluyao60-coder.github.io/nightline/signal.html?trace=ee256a21#desk) |
| hill stn | Rejected the station | [b09eca62](https://xieluyao60-coder.github.io/nightline/signal.html?trace=b09eca62#desk) |
| Excuse me, got a sec? | Treated greetings as another question | [6dd697a7](https://xieluyao60-coder.github.io/nightline/signal.html?trace=6dd697a7#desk) |
| outta Mill | Rejected the station | [3c422bef](https://xieluyao60-coder.github.io/nightline/signal.html?trace=3c422bef#desk) |

Products, amenities, names and context each passed 11/12 on every model. Tool limits passed 12/12 and everyday speech 9/12. [Select any checkpoint](https://xieluyao60-coder.github.io/nightline/signal.html#scores) for its results. Two pre-planned offline station rotations scored **585/648 each** with v2. The raw selector with that gate scored 466 both times. Replacing a station is a sensitivity check. It adds no new wording to the primary sample.

## Time and cost

| Version | Calls | Tokens | Median ms | p95 ms | Median ms if called |
|---|---:|---:|---:|---:|---:|
| A · Scope | 891 | 89,720 | 29.033 | 102.962 | 36.468 |
| A · Signal | 576 | 57,527 | 0.179 | 101.990 | 36.594 |
| B · Scope | 864 | 87,536 | 29.073 | 103.491 | 36.739 |
| B · Signal | 576 | 58,074 | 0.182 | 103.000 | 37.067 |
| B · Signal v2 | 621 | 62,614 | 0.228 | 103.401 | 37.156 |

One warm timed pass per test on an Apple M4 Pro with CPython 3.13.15, MLX 0.32.5 and Sentry SDK 3.1.0. The wall clock covers request handling from trace setup through root closure, including the check, inference if needed, selection and tools. Loading, training, warm-up and delivery are excluded. More than half the v2 requests stop before inference. The median over all questions is sensitive to that mix. On B, v2 used 28.47% fewer tokens than Scope. Its median for called requests increased by 0.417 ms. No metered inference API was used. Hardware and power are excluded.

## Reproduce

Run the first three checks from a checkout using Python 3.10+ and the standard library. Each question is scored against its key. The audits recompute the actions, tool results and projections from [A vectors](evidence/vectors.json) and [B vectors](evidence/retest_vectors.json). The separate first local pass and captured repeat agreed on all 6,480 decisions, token counts and 1,773 projection inputs. The captured pass supplies the published IDs and times.

```sh
python3 audit_signal.py --trace 99bf5277
python3 audit_retest.py --trace c3bef0ef
python3 audit_index.py
```

For fresh MLX inference, follow [environment setup](README.md#reproduce-the-run) and obtain the nine [pinned checkpoints](PAIRS.md#reproduce) under `out/fleet`. These commands run in memory. No Sentry account is needed. New IDs and timings will vary.

```sh
python fit_signal.py --weights out/fleet --out out/readouts.json
cmp out/readouts.json evidence/readouts.json
python signal_run.py --weights out/fleet --out out/signal
python audit_signal.py --dir out/signal
python retest_run.py --weights out/fleet --out out/retest
python audit_retest.py --dir out/retest
for n in 1 2
do
  python retest_run.py --rotation "$n" --out "out/swap$n"
  python audit_retest.py --rotation "$n" --dir "out/swap$n"
done
```

Use `--development` on both runner and auditor to revisit the older 24 pairs with Signal, or A with Signal v2. Keep those replays separate from the fresh tests.
