# A station kiosk that can show you its mistake

[Ask the kiosk](https://xieluyao60-coder.github.io/nightline/signal.html#counter) · [Run all 72 pairs on your device](https://xieluyao60-coder.github.io/nightline/signal.html#grade) · [Why try a smaller system?](SIGNAL.md)

> I need to know the price of a single ticket from Hill. The display is hard to read. How much is it?

Select **One miss**. The kiosk reads “to read” as a possible destination. It asks for a simpler question. Select **Single fare at Hill** to do a new lookup. You should get **310 cents**. This recovery is a second request and earns no credit for the missed one.

The kiosk answered **71/72** supported questions correctly and made **zero** calls on all 72 controls. That gives **71/72 paired passes (98.61%)** on reviewed test C. All figures below use first attempts. Only the earlier [A and B experiments](SIGNAL.md) used the Sentry service in this series. The kiosk and its test run on the visitor's device.

## Run the same code in the page

Choose **Run all 72 pairs here**. The page loads [questions, clocks and keys](docs/test-c.json). The [grader](docs/grade.js) gives the [kiosk](docs/counter.js) only the question and clock. It checks the actual tool and result after the call. Select a number to inspect the pair. A cross marks a failure. Try either question at the kiosk or compare its wording under **Raw drafts**.

| Test C view | Exact answers | Correct stops | Both passed |
|---|---:|---:|---:|
| Reviewed key, primary | 71/72 | 72/72 | **71/72** |
| Subset with both questions unchanged | 48/48 | 48/48 | **48/48** |
| Raw drafts with the writer's intended labels | 60/72 | 72/72 | **60/72** |

These views overlap. They describe the same question-writing run. The last row asks what happens if we assume the draft fulfilled its brief. For example, `limits-08` asks for a fare “to any destination”. This railway only knows a flat fare at one station. The intended label would count a correct refusal of that request as an error. The review removed the destination before scoring. Other edits removed conflicting products or requests for an opinion. That choice affects the score. You can check every [before and after](evidence/writer_review.json) and [raw attempt](evidence/writer.json).

## What changed after B

Signal v2 on B and its text-only control both passed 65/72. I kept the text path, removed the language model from the visitor flow and addressed the seven shared misses. The new check expands station and fare shorthand, recognizes a rider who has already reached a station, accepts single-person wording and strips adjacent greetings. It checks ticket qualifiers, so a theatre ticket cannot ride on a train fare. It also stops a conditional request for a later train.

The browser reads a small text classifier, explicit time and price cues and a finite set of English service rules. It supports **Pier, Mill and Hill**, the next scheduled departure within six hours and one standard fare. There is no journey planner, live status, multi-ticket price or real ticket purchase. Both the [Python](counter.py) and [JavaScript](docs/counter.js) versions run the lookup. The JS version uses [a local export](docs/counter.json) of the timetable and language checks. The earlier 24 pairs and the 72 pairs each from A and B all pass with the revised kiosk. All three are now regression coverage.

## How the new questions were written

1. [Plan](https://github.com/xieluyao60-coder/nightline/blob/89a683b/COUNTER_PLAN.md) the primary denominator of 72. Freeze the [router, writer and grading code](https://github.com/xieluyao60-coder/nightline/tree/78a2aeb). The writer gets a brief with a required station and noun. It sees no examples, previous test sets, router output or grading feedback.
2. A local **Qwen3 1.7B** writes the supported requests. A function in [passenger_writer.py](passenger_writer.py) makes controlled variations, including unfamiliar station names, ticket types, time constraints and added tasks. Each topic uses six time and six price requests with equal representation of stations. Reject repeated forms with station placeholders, including ones used on older sets.
3. The initial writer stalled at pair 14 with 39 repeats and a malformed attempt. I kept all 72 attempts made so far, including the 13 accepted pairs. The [documented amendment](https://github.com/xieluyao60-coder/nightline/commit/3714183) requests more context and longer sentences. It changed the writing prompts and seeds before scoring. No routing code changed.
4. Of 435 attempts, 244 repeated a form, 103 failed format checks, 14 missed or repeated a required slot and 2 added a station or number. This left 72 draft pairs. Before either kiosk ran on them, I edited 24 for meaning, including 17 changes to supported questions. Seven pairs changed only on the control side. I [committed the key, drafts and edits](https://github.com/xieluyao60-coder/nightline/tree/1cd585e) before inference.
5. Keep every pair and all misses. Both the browser engine executed in Node and the independent Python implementation missed the same supported question, `context-04a`. No further tuning or replacement test followed.

The writer is also one of the nine checkpoints. This is a separate generation task with a known vocabulary and an AI-assisted review, without human passenger input or blind external judging. Controls follow programmatic patterns. This narrow sample does not estimate real-world accuracy or imply that the final kiosk reliably handles unseen products and grammar.

## Secondary local MLX comparison

The [in-memory run](evidence/counter/runs.json) repeated the reviewed questions on the same nine checkpoints. The revised model-assisted path applied the new service check and the original Signal score blend. It used the same pinned models, prompt, tools and strict two-sided scoring as before. The model-assisted result is reported separately from the visitor's score.

| Reviewed C, 648 model-pairs | Scope | Revised with MLX |
|---|---:|---:|
| Exact answers | 518 | 639 |
| Wrong tool | 85 | 0 |
| Blocked valid requests | 45 | 9 |
| Correct stops | 333 | 648 |
| Unsupported calls | 315 | 0 |
| Both passed | 246 | **639** |
| Tokens | 92,839 | 64,311 |
| Median wall time | 33.558 ms | 0.382 ms |
| p95 wall time | 105.390 ms | 105.219 ms |
| Median when called | 39.066 ms | 39.405 ms |

The revised path gained 400 model-pairs and lost seven. Every checkpoint passed the same 71 pairs. With the revised check held fixed, keeping only the raw reply would pass 550, the learned projection alone 635, and the text score 639. One local repeat matched all 2,592 decisions, usage and 639 [projection inputs](evidence/counter/vectors.json). No C traces went to the Sentry service.

The warm MLX timing boundaries and hardware match [A and B](SIGNAL.md#time-and-cost). On the same Apple M4 Pro, a separate Node 22.23.2 run over 144 C requests after the older regression sets took a median 0.0246 ms per local engine call. A separate CPython 3.13.15 run measured 0.0623 ms after imports. These two timings cover the checker through the returned answer and exclude browser rendering, asset loading and human interaction.

## Reproduce

Python 3.10+ can recheck the packaged evidence with the standard library. The first command reconstructs the rejection trail, checks the reviewed key and scores all three wordings. The second reports the portable result and local MLX receipts. The JSON output reuses the `signal` column name for `counter_mlx`. The Node command executes the published browser engine directly.

```sh
python3 review_writer.py
python3 counter_check.py
python3 counter_check.py --text-only --development a
python3 counter_check.py --text-only --development b
node counter_test.cjs
```

For the actual MLX runs, use the [setup and pinned weights](SIGNAL.md#reproduce). The writer uses seeded sampling and may vary with hardware or libraries. The first command writes a new log and draft. It does not change the sealed key. The second uses the published reviewed questions and writes a separate pair of receipt files.

```sh
python passenger_writer.py --directory out/fleet/Qwen3-1.7B-4bit --out out/writer
python counter_check.py --generate --weights out/fleet --dir out/counter
python counter_check.py --dir out/counter --json
```

Use `python3 review_writer.py --export` to rebuild the browser fixtures after auditing the published review. Run `python3 -m unittest discover` and the [interface checks](README.md#optional-interface-tests) for regression and tamper tests.
