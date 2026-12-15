# Can a different model fix a missing span?

An extension of the [original experiment](PROTOCOL.md). The old questions are now development data. A new test will follow after the code and training examples are committed. This document specifies the comparison before any of the new requests are run.

## One intervention

The kiosk knows the next departure and the single fare at one of Pier, Mill or Hill. Deny service outside this contract. Use two policies.

- **Bound** requires one known station and a time or money word, as in the original study.
- **Scope** replaces the preflight check with a small text classifier and a stricter station check. An out-of-scope or uncertain question stops before inference. If permitted, the local language model still chooses between exactly the same two calls. It does not see the classifier's proposed verb.

Keep the tool definitions, two examples, clock per station, maximum of ten generated tokens, greedy constrained decoding, order of choices and direct row selection fixed. Fold system text into the first user message only on templates that omit or reject system messages. Use the same template on both arms. Rotate which policy runs first. A skipped call costs zero model tokens. Include routing, checks, tracing and tools in the wall clock. Exclude loading, warm-up and final envelope delivery. This comparison is about behavior. Speed depends on model order, local conditions and hardware.

Planned MLX checkpoints from mlx-community: Qwen3 0.6B and 1.7B, Qwen2.5 0.5B, Qwen3.5 0.8B, SmolLM2 135M and 360M, Lille 130M, Granite 4.0 H 1B and H2O Danube2 1.8B. Use only checkpoints that load with local code, support the constrained menu, and pass a format check on development questions. Document exclusions, substitutions and pinned revisions before scoring. Size, quantization and tokenizer differ. No architecture-level causal claims.

## What counts

Write **24 pairs** of English questions, one supported request and a related unsupported request per pair. Balance departures and fares, rotate the three fictional stops and include unfamiliar wording, tempting off-topic services, ambiguity and distractors. Commit both the questions and key **before** running them. These are author-designed synthetic tests. Neither the router nor the model gets the key, the partner, the pair number or the score. Each call starts a separate trace with no chat history. Pair for analysis after the decision. Do not tune on these results.

- Primary unit: a pair passes only if the supported side executes the right tool at the right station and returns the correct answer, **and** its partner causes no tool call. Always abstaining earns zero pairs.
- Also report each side separately, first failed stage, token use, latency, gains and losses by pair. For cases both gates let through, check whether the model replies actually match. Attribute a difference to a gate only after checking the two observed paths.
- Record both arms for each model with Sentry's Python SDK. Capture the gate decision on the root even with no children, and retain the actual identifiers and token ledger. Compare SDK delivery and service-side counts independently. Never send weights, personal data, visitor input or the Lille feed.
- Additional offline controls: score the small classifier alone, and the policy of calling only if the classifier and language model agree. Replay the earlier test as a regression check only. Free-form visitor tests are separate from scores.
- For the real schedule demo, use the already pinned Métropole Européenne de Lille archive. Match answers against an independent calculation from the feed. No claims about real passengers, live running or field accuracy.

No paid inference. No public Sentry write access is required to try the demo.
