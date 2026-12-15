# Can the trace tell us which tool to run?

The [24 original pairs](PAIRS.md) exposed two problems. A shared gate authorized five unrelated services or names on every model. Even when the right two buttons were available, a model could still press the wrong one. These 24 pairs, the older routing sets and the intent examples are development material now. The published 125/216 result stays on its original test.

## Lock order

1. Publish this plan.
2. Freeze the executable policies, training inputs, learned coefficients, scoring and checkpoint list **before writing** the new test. Work only from development data in this step. Keep all nine pinned checkpoints. Use no passenger data.
3. Write and commit the full new test with its answer key before either arm sees it. Reject duplicate questions after folding case, punctuation and the station slot. Check against development data too. Synthetic questions by the same AI-assisted author are a controlled stress test. This is neither blind external evaluation nor a sample of live traffic.
4. Score every item, including errors, once per arm and model. Repeat the entire run for reproducibility. Publish the first result even if the target is missed. Any later tuning requires another new test and separate report.

## Primary measure

Write **72 English pairs**, each with one supported request and one closely related request requiring clarification or a different service. Each family has six next-departure requests and six single-fare requests. Within each group of six, use each station twice. Assign fictional clocks and independently specified answers, including midnight boundaries. Include these six families.

- Passenger count, ticket products and special services
- Other modes, purchases and station amenities
- Extended, ambiguous, unknown and missing station names
- Time, destination, direction and other limits on the two tools
- Misleading background information and compound requests
- Conversational, indirect and abbreviated requests

A model-pair passes only if the supported side executes the exact tool at the right station and returns the right train code (or no service) or exact fare **and** the other side has no tool call. Count both members even if the first fails. Calling neither tool earns zero pairs. The target is **at least 584 of 648** on the new arm, above 90%. Report the worst checkpoint too. The 648 model-pairs share 72 prompts and their controls, so report how many of the 72 pass on all nine. No inference about a population from independent trials.

## Matched comparison

Run the published **Scope** implementation and the new **Signal** implementation on the same questions using separate fresh traces. Keep the same exact MLX files, model-specific chat templates, demonstrations, order of tool choices, ten-token limit, greedy menu, clocks, timetable and actual tools. Rotate arm order. A gate can stop the request before inference. Signal can also read evidence from the model's first decoding step to select the final tool. Preserve both the generated text and the action that actually ran. Never supply answer keys, pair information, past turns, model outcomes or fixture IDs to a routing decision.

Report correct answers, withheld controls, pair transitions in both directions, token counts and measured request wall time. Include SDK instrumentation, preflight, inference, selection and tools. Exclude cold loading, development training, warm-up and network delivery. Check results by model and family. Score a gate-only change with the raw generated verb and a text-only decision with the same new gate as offline comparisons. Distinguish an improved system from an improved language model. Retain every failed pair for inspection.

Only the marked fictional fixture may be exported to the contest Sentry project. Check actual SDK roots, child links, proposals, tool inputs, results and usage. Report HTTP delivery and service-side indexing separately. Keep the older published runs and the Lille public timetable demo separate.
