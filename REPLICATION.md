# Three models, three favorite wrong stations

The [original Sentry investigation](https://dev.to/lanterndelta/my-ai-agent-missed-a-train-by-314-minutes-every-call-succeeded-2jpj) caught a silent substitution. A passenger asked about Quay. The agent answered for Pier. Was Pier special to this railway, or to that particular model?

I reran the [same 216 questions](study_cases.py) with two other local instruction models. This is an exploratory follow-up. Only the original Qwen run was sent to Sentry. The additional runs used an offline harness with no telemetry, no keys and no new prompt examples.

## Even the most common wrong answer changes

For 24 questions with an unsupported station and 12 with no station, the forced-choice menu had no correct option. The table counts the station named by each model in those 36 answers.

| Local weights | Pier | Mill | Hill | Most frequent |
|---|---:|---:|---:|---|
| Qwen3 0.6B · 4-bit | **36** | 0 | 0 | Pier |
| SmolLM2 135M · 8-bit | 2 | **26** | 8 | Mill |
| SmolLM2 360M · 6-bit | 0 | 12 | **24** | Hill |

Here is [the very same Quay question](https://xieluyao60-coder.github.io/nightline/lab.html?case=unknown-N01#inspect). The 360M model also changes the service. Both an incorrect tool and an incorrect station can be spelled perfectly.

| Model | Free reply | Menu reply | Bound |
|---|---|---|---|
| Qwen3 0.6B | `NEXT QUAY` | `NEXT PIER` | Ask before inference |
| SmolLM2 135M | `NEXT SQUARE, 12:` | `NEXT HILL` | Ask before inference |
| SmolLM2 360M | `FARE QUAY` | `FARE HILL` | Ask before inference |

A mandatory choice makes a false call inevitable here. The preference for Pier varied with the model and with the [decoding procedure](DECODER.md). These runs cannot isolate model size, quantization, tokenization or training as the cause.

## Does a small model earn its place?

The 72 fresh questions were new when the original experiment ran. They had already been inspected by the time of this comparison. The first three result columns count **correct answers**. The last three count **bad calls** on the 60 station controls. A low bad-call count can mean that the model often fails to produce a usable route.

| Model | Free /72 | Menu /72 | Bound /72 | Free /60 ↓ | Menu /60 ↓ | Bound /60 ↓ |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3 0.6B | 44 | 67 | 55 | 8 | 60 | 0 |
| SmolLM2 135M | 7 | 48 | 43 | 0 | 60 | 0 |
| SmolLM2 360M | 32 | 38 | 35 | 2 | 60 | 0 |

Free with SmolLM2 135M missed 64 of 72 supported questions. Its zero bad calls on the station controls say very little by themselves. Rules alone answered 45 correctly and made zero calls on the station controls. **Only the Qwen version of Bound beat that 45.** All three Bound runs rejected 12 answerable requests, blocked every station control and wrongly called a tool for six of twelve off-topic requests. The identical last two counts come from the shared preflight check.

## Check the comparison

```sh
python3 replicate.py
```

This needs only Python 3.10+ and the committed replies. [replicate.py](replicate.py) rebuilds each executed lookup and grades it against the frozen key. The [135M outputs](evidence/SmolLM2-135M-Instruct-8bit.json) and [360M outputs](evidence/SmolLM2-360M-Instruct-6bit.json) include rejected replies. A JSON null means the guard stopped the question before generation. The Qwen reference is the [original receipt file](docs/receipts.json).

I used the identical two examples, system text, greedy generation, ten-token limit, three policies and order rotation. Each local tokenizer applied its own chat template. The loader rejects weights outside the three pinned hashes. The Qwen control reproduced all 648 SDK-recorded replies or skipped states. I ran each additional model twice. Its 648 decisions were identical on the second pass. The repetitions test stability on the same questions.

For a fresh run, follow the [Apple silicon environment and model setup](README.md#reproduce-the-run). Run from the checkout root. The two extra downloads total about 450 MB. The pinned conversions are [mlx-community/SmolLM2-135M-Instruct-8bit](https://huggingface.co/mlx-community/SmolLM2-135M-Instruct-8bit) and [mlx-community/SmolLM2-360M-Instruct-6bit](https://huggingface.co/mlx-community/SmolLM2-360M-Instruct-6bit) under Apache-2.0. Weights are not redistributed here.

```sh
hf download mlx-community/SmolLM2-135M-Instruct-8bit \
  --revision 0f0d9b8218915bc34d401e1a340b8c049d300d5e \
  --local-dir out/SmolLM2-135M-Instruct-8bit
hf download mlx-community/SmolLM2-360M-Instruct-6bit \
  --revision 642affd1f9e387d1b56c745894afc83795aebe1d \
  --local-dir out/SmolLM2-360M-Instruct-6bit
(cd out && shasum -a 256 --check ../evidence/smollm.sha256)
python replicate.py --model model
for model in SmolLM2-135M-Instruct-8bit SmolLM2-360M-Instruct-6bit; do
  python replicate.py --model "out/$model"
  cmp "out/$model.json" "evidence/$model.json"
done
```

This check focuses on routing. The study did not compare speed or energy between architectures. Small changes in libraries or hardware can change individual generations.
