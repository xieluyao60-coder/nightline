# Can the model name a train without a clock check?

On the first 93 [Helsinki boards](evidence/rail/w1-board.json), Qwen3 0.6B picked the top row every time. It agreed with the posted earlier arrival on **83 of 93** ordinary displays. Swap just the rows and it agreed on **10 of 93**. The two displays had identical times. The [Sentry root receipts](evidence/rail/w1-picks.json) record the reply sequence `ABBA` for every board.

The main study gives the final decision to a clock comparison. This **additional** experiment asks whether the model itself can do better. It adds no pairs to the [six-window primary study](RAIL_PLAN.md). It changes neither its code nor its scores.

## What I tried before committing to the new test

On window one I tried shorter prompts, numeric times, example answers and combining token preferences across layouts on Qwen3 0.6B and 1.7B. I also tried generating the **time** on 20 boards with ten earlier arrivals in each row. For one short prompt on 0.6B, 19 of those 20 agreed with the posted clocks on all four displays. I chose to test that format further because each display works on its own, with no access to a second answer.

With all 93 boards and the ordinary greedy menu, **85** sets of four agreed with the posted clocks. Then I noticed two replies where the deciding token scores tied. A greedy tie can favor a low token ID, which could happen to represent the earlier digit. I now give neither reply credit. That brings 85 down to **83**. A version asking for a letter on the abbreviated board got **zero** sets of four right. Free generation produced 65. A ten-token limit often cut the sentence short, so the free version gets 32.

[Those are development scores](evidence/rail/answer-development.json) against **posted** times. Run `python3 audit_answers.py --development` to reproduce the tie check and all three totals. Some development calls ran after the first trains left. I did not read the outcome records to design this test. Window two is outside this follow-up. The source of every held-out trial will be the corresponding future board, published alongside every answer.

## Fixed before window three

Test **all** pairs in windows **w3 through w6**, the last two hours of the original plan. Each gets the same four independent presentations, translated clocks and pinned Qwen3 0.6B checkpoint as before. Labels follow train identities when rows are reversed. Presentation order rotates. Compare four approaches on the same boards.

| Approach | Input | Permitted output |
| --- | --- | --- |
| Original | Both departures and arrivals | A or B, from the original sealed run **before** verification |
| Letter | Arrivals alone | A or B |
| Time | Arrivals alone | Either displayed HH:MM:SS |
| Free | Same messages as Time | Ordinary greedy text, up to 32 tokens |

The last three use precisely the prompts in [answer_policy.py](answer_policy.py). The agent receives the same question. The tool removes the departure column, without sorting departures, comparing arrival times or computing durations. The new letter and time prompts differ in the required answer and the last few words. No real station names, train numbers, trip outcomes or inputs from users go to the model or to Sentry.

For instance, the new time prompt could read

```text
Write the earlier of the two times, nothing else.

A arrives at 09:13:44.
B arrives at 09:10:55.
The earlier time is
```

The menu forces each common prefix token and every token after the first difference. **One digit is a real choice.** At that branch, save the difference of the two pre-mask log probabilities, top row minus bottom row. A negative value selects the second row. A zero difference counts as no answer. An exact tie in the offered times has no branch, so the time alone cannot identify a train. The menu knows only the two strings. The [matcher](answer_policy.py) uses equality and never selects a train by comparing the times.

Free generation must finish and include exactly one well-formed HH:MM:SS matching exactly one option. A completion cut short, an invented time or an ambiguous output gets no credit. The parser checks the named time only. It cannot catch a sentence that contradicts that time. The earlier sealed A/B benchmark retains its original tie handling.

## Scoring and evidence

- Main comparison for this follow-up is **Time versus Original**, counting one success per board when **all four** picks identify an actually earliest train. A genuine tie on arrival credits either train if a train was identified. Unknown outcomes and missing replies earn no credit. No clock fallback. Also show the normal-order score, how often a policy gained and lost a pass, exact agreement with the posted times, unmatched responses, tokens and wall time.
- The time check in the primary protocol remains a useful deterministic comparison. These models have no special access to future delays. Predictions can match the clocks and still lose on the railway.
- We reuse the primary [outcome join](rail_score.py) and its exclusions. The new files go in the **same public pre-departure commit** as the corresponding primary board. Check both using `python3 audit_answers.py --commits` from a full checkout after settlement.
- The [instrumented run](answer_agent.py) uses the separate `answers` environment. The three reformulations share a conversation per board. Each root includes `ARRIVALS`, four chat spans and `MATCH`. Its normal pick is independent of the other three. Counts of model activity measure the cost of the diagnostic run. Repeating a display, model or method never creates a new train journey.

Rail data © [Fintraffic / digitraffic.fi](https://www.digitraffic.fi/en/railway-traffic/), API v1, 15 December 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Filtered, paired, translated, joined to outcomes. Provided as is, without warranty. [Terms and limitations](https://www.digitraffic.fi/en/terms-of-service/).
