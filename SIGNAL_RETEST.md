# The first new test missed the target

[Plan](SIGNAL_PLAN.md) · [Frozen policy](https://github.com/xieluyao60-coder/nightline/tree/e5fb0e3) · [First test and key](https://github.com/xieluyao60-coder/nightline/blob/fc0238a/signal_cases.json) · [SDK receipts](docs/signal.json)

On the original 24 development pairs, Scope scored 125/216 and Signal scored 216/216. Here is the follow-up on 72 new pairs.

| First new test | Scope | Signal |
|---|---:|---:|
| Answered correctly | 451 | 567 |
| Picked the wrong tool | 125 | 0 |
| Blocked a valid question | 72 | 81 |
| Withheld a call correctly | 333 | 639 |
| Made an unsupported call | 315 | 9 |
| Both sides passed | 212/648 | **558/648 (86.1%)** |
| Pairs passed on all nine | 2/72 | 62/72 |
| Tokens | 89,720 | 57,527 |

Signal gained 368 model-pairs, lost 22 and stayed wrong on 68. A new gate with the raw reply would pass 437, a learned readout with the gate would pass 548 and the text score with the gate alone passed 558. The language models added **no** net wins over that last control.

Every checkpoint tripped over the same ten pairs. The agent accepted Mill-on-Sea and rejected nine valid questions, including “I checked the departure time for Hill. What’s one ticket worth?” The word *checked* made it look like a request about luggage. The root said `other_service`. No model span existed.

Run `python3 audit_signal.py` for the score and use the trace option to inspect a particular request. The initial offline pass and second captured pass agreed on all 2,592 decisions, token counts and 576 vectors. The second pass supplies the IDs and timings.

## Protocol for the next fresh test

The first 72 pairs are now regression examples. Publish this result and this plan before changing the gate. Keep the frozen 136 training phrases, coefficients, model manifests, tools, prompt, comparator and pair scoring from the first test. Change just how the service contract is applied to the question and its context. Run the following three versions in rotating order on every new question.

1. **Scope**, the previous published baseline.
2. **Signal**, the first revision above, unchanged.
3. **Signal v2**, the revised service check with the same first-step readout and score blend.

Freeze the revision before writing a second, disjoint bank of 72 fresh pairs with the [same balance and families](SIGNAL_PLAN.md). Include hyphenated or ambiguous names, ordinary inflections, unrelated background statements, indirect requests and unfamiliar products. Commit that bank and its answers before scoring. Check uniqueness against both the first test and the original development bank. No exclusions after seeing outputs.

Score all 648 model-pairs per arm and publish the worst model, both sides, net and gross transitions, offline controls, wall time and usage. Keep 584/648 as the threshold. Report the repeat run and the complete first result separately. As a sensitivity check, replay the new agent offline at the other two stations with the corresponding clocks and answers. Keep these paraphrase-free swaps separate from the primary score. Do not infer performance on real riders. Only synthetic prompts in the two locked tests may go to Sentry.
