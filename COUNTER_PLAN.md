# Can the browser do this job?

[Code frozen before test B](https://github.com/xieluyao60-coder/nightline/tree/105b2d3) · [Questions and answer keys](https://github.com/xieluyao60-coder/nightline/blob/403bda8/retest_cases.json) · [All three SDK paths](docs/retest.json)

The original Scope, Signal and Signal v2 passed **260, 540 and 585 of 648** model-pairs on test B. The last score, 90.28%, clears the threshold set [before test A](SIGNAL_PLAN.md). The nine models shared 72 new pairs. Even the weakest passed 65 of 72, the same as the strongest. Run `python3 audit_retest.py --trace c3bef0ef` to see a correct train fare beside an incorrect theatre fare. All 3,888 decisions and token counts, including 1,197 projection inputs, matched in a second run.

The gate still blocked five valid questions and admitted two unsupported ones on **every** model. And using just the text score with that gate passed 65/72 too. This is a reason to try a cheaper deployment. These numbers will stay unchanged.

## One last test with a separate writer

Fix the seven service ambiguities using A and B as development material. Keep the language model readouts, signed score blend, original tool implementation and strict two-sided grading. Add a browser version that executes the text-only decision without sending questions anywhere.

Freeze the implementation and question generator before generating the third bank. Give a local Qwen3 1.7B checkpoint a separate writing task. It gets a writing brief and no examples, router, previous tests or outputs. It is also one of the nine models, so this is a change of writer, not an independent human test. Review for semantic validity before inference, publish the selection trail and commit the final key first.

Plan 72 new English pairs in the same station and intent balance. Generate the supported side and apply a fixed contrast to the named station, product, timing or task for the other side. Reject duplicates across prior banks, including station-only and punctuation changes. Keep all final pairs, including failures. The primary browser unit is **one pair**, with a target of at least 65/72. Count each browser decision once. Confirm the actual browser engine and Python agree. Run all nine MLX checkpoints as a secondary local comparison with in-memory SDK spans. One test, no further rounds. Report it separately from the Sentry service experiments.

### Generator amendment before scoring

The [first writing script](https://github.com/xieluyao60-coder/nightline/blob/78a2aeb/passenger_writer.py) exhausted its 40 attempts on item 14. The last 40 contained 39 repeated forms and one malformed response. The first 13 accepted items and all 72 attempts stay in the log. From the next attempt, request longer sentences and a more specific writing situation. The rejection rules, router, tests and score remain frozen. No output from either kiosk informed this change.
