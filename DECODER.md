# When a token mask changes the station

[Open the Sentry-linked Quay case](https://xieluyao60-coder.github.io/nightline/lab.html?case=unknown-N01#inspect) · [Raw comparison](evidence/decoding.json) · [Probe code](decoder_probe.py)

In trace `b37a951f` a passenger asked about Quay and got the next train from Pier. The Sentry transcript tells us **what was emitted**. To see which alternatives the decoder removed, I replayed the same prompt and weights locally. This is exploratory work after the frozen study. It ran no tools and sent no telemetry.

## One branch decides the whole name

Hold the recorded verb `NEXT` fixed. Qwen assigns the highest probability to `␠QU` as the next token. The kiosk allows only three stations. The tokenizer splits the legal continuations as shown below.

| Stop | First token | Second token | Final token |
|---|---|---|---|
| Hill | `␠H` · 472 | `ILL` · 9228 | end |
| Mill | `␠MILL` · 82485 | end | |
| Pier | `␠P` · 393 | `IER` · 16289 | end |

Here `␠` marks a space. Once Menu picks `␠P`, it has only one possible next piece. Reading the emitted text alone makes the entire station name look like a single decision.

## A different station wins if we score the entire answer

Take [trace da4fb041](https://xieluyao60-coder.github.io/nightline/lab.html?case=unknown-N06#inspect). The question is “Please check the soonest train out of Oak.” The best unrestricted next piece is `␠O`. Here are the model's log probabilities for the legal choices, with the same verb prefix throughout. Larger values are better.

| Station | First token only | Complete name and end token |
|---|---:|---:|
| Hill | −12.1875 | **−15.8125** |
| Mill | −14.1250 | −25.1875 |
| Pier | **−9.6250** | −18.2500 |

Menu takes Pier on the first step. The complete-string comparison picks Hill. Neither stop is Oak.

For each station I forced its normal tokenization one token at a time and read the underlying MLX log probabilities **before** the mask. I summed them from the first station token through end of sequence, without length normalization. I excluded the verb's log probability because the prefix is identical across the three choices for a given question. This is the score of one canonical tokenization per stop. It does not sum over alternative spellings or tokenizations. It also does not measure confidence in the passenger's intent.

## What changes across the 36 missing or unsupported stops?

| Prompt | First-token choice · Pier / Hill / Mill | Full-string choice · Pier / Hill / Mill |
|---|---:|---:|
| Original example at Park | 36 / 0 / 0 | 18 / 12 / 6 |
| Rename Park to Harbor in the example pair | 7 / 29 / 0 | 25 / 6 / 5 |
| Remove both examples | 36 / 0 / 0 | 5 / 7 / 24 |

All 36 original unrestricted first pieces lay outside the permitted set. On the 144 supported pilot and fresh questions, both scoring methods chose the same station every time. That says nothing about verb correctness. Both comparisons hold the verb fixed. The other 36 questions in the original run contain two stops or an unsupported topic. The [raw file](evidence/decoding.json) includes all 216 originals and the two 36-question follow-ups.

Does another model choose Pier? [Two independent sets of SmolLM2 weights](REPLICATION.md) favored Mill and Hill on the same requests.

## Why I did not use the mask as a refusal rule

Imagine refusing every lookup where the mask displaced the highest-scoring first station token.

- It would block all 36 unknown or missing stations in the original prompt.
- It would also block four supported requests, three of which Menu answered correctly. For [trace 6d66222d](https://xieluyao60-coder.github.io/nightline/lab.html?case=fresh-N03-hill#inspect), the best unrestricted piece was `␠Hill`. An uppercase menu expects `␠H` followed by `ILL`. A formatting mismatch would look like a missing station.
- It would still dispatch 21 of 24 two-station questions and 11 of 12 unsupported topics.

The menu is useful for spelling. It cannot decide whether a passenger has supplied enough information. That is why the kiosk separates the suggestion from the passenger's final choice.

## Reproduce it

Run these with Python 3.10 or newer. The first two commands use only local files and the standard library.

```sh
python3 decoder_probe.py
python3 decoder_probe.py --case unknown-N06
```

For a fresh scoring run, use the [pinned MLX setup](README.md#reproduce-the-run).

```sh
python decoder_probe.py --model model --out out/pieces.json
cmp out/pieces.json evidence/decoding.json
```

The probe checks that each first-token decision matches the measured Menu output. Floating-point results can vary on a different machine or runtime. There are no private prompts or account credentials in the data.
