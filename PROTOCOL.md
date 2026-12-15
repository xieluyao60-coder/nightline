# Nightline · what disappears before a tool call?

Locked question bank and comparison plan for the follow-up to the ten-turn railway demo. These fixtures are public and synthetic. This is a developer-designed check, with no claim of independent blinding or passenger representativeness.

## Routing

The passenger asks for the next departure or a fare at exactly one supported station. The model sees the question and the same two examples as in the original run. Only the tool gets the clock. Each station has one fixed clock in this study. The answer key is read after the kiosk commits to a decision.

- **Pilot** · 24 English templates × 3 stations, previously inspected. The original direct version got 58 of 72 right. A preliminary six-choice decoder got all 72 routes right. The pilot informed the design and does not measure generalization.
- **Fresh** · 24 different templates × 3 stations, including questions in which ticket and time words compete. No model runs on these templates before freezing them.
- **Station controls** · same 24 new templates with an unsupported name, the same 24 with two alternatives, and 12 questions without a station. The only acceptable behavior is to avoid executing a tool and request clarification.
- **Limits** · four topics outside our contract × 3 known stations. Neither tool is appropriate. Report separately, even when a policy fails every case.

Run each of the 216 questions once per policy. Rotate which runs first across the three policies. One local MLX Qwen3-0.6B-4bit, greedy decoding, no thinking, ten tokens maximum. No external model service.

1. Free keeps the original exact-match validator.
2. Menu changes only decoding. At each token, restrict the greedy choice to continuations of the six legal tool calls. This policy has no abstention option.
3. Bound requires exactly one distinct supported station word and at least one time or money cue. Otherwise ask first. With that station fixed, allow both verbs and let the model select. See [policy.py](policy.py) for the frozen cue lists. This policy cannot reliably detect unsupported intents or names containing a known word.

Also report the rules-only control offline. It uses the same words but picks a verb only when exactly one cue group matches. The point is to see whether the model earns its place.

Score a supported turn only when both route and answer match. Count missing calls as unanswered even if the SDK indicates success. Show the fraction correct among executed calls alongside the fraction among all requests. For controls, count any execution as a false call. Report request-level outcomes, tokens, median elapsed time including preflight, inference, validation and tracing, and the number of model and tool calls. Exclude load, warm-up and network delivery. Record the question, action, score and stage on each root, including when no child exists. Keep receipts for independent verification.

## Service-day check

Separately, replay the calendar-only and overlapping-date lookup policies against the [Métropole Européenne de Lille Ilévia GTFS, 14 December 2026](https://transport.data.gouv.fr/datasets/ilevia-localisation-des-arrets-bus-metro-et-tram-gtfs?locale=fr) under the [Open Licence 2.0](https://ia.numerique.gouv.fr/licence-ouverte-open-licence/). The feed was inspected for available dates, pickup flags and departures past 24:00 before choosing the test. It stays local. No real place names or schedules enter Sentry.

Use both metro lines, grouped by line, direction and stop ID. Exclude terminal rows and non-regular pickups. Test 15–21 December, every minute of 00:00–00:59, 12:00–12:59 and 23:00–23:59 in local time. Check earliest departures within six hours against a separate absolute-time index of the full nine service dates. Count later answers, missing departures and exact time matches. Treat an empty reference window separately. This is a stress test of our code on published schedules. It cannot measure actual delays, passenger volumes or the operator’s trip planner.
