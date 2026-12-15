# Ask the Lille kiosk

[Try midnight at 4 Cantons](https://xieluyao60-coder.github.io/nightline/metro.html) · [Look up a single fare](https://xieluyao60-coder.github.io/nightline/metro.html?example=fare) · [Ask about parking](https://xieluyao60-coder.github.io/nightline/metro.html?example=parking) · [Essayer en français](https://xieluyao60-coder.github.io/nightline/metro.html?example=french)

At 00:00 on 15 December, a passenger at **4 Cantons Stade Pierre Mauroy** can catch an M1 at **00:04**. The archive files it at **24:04 on the 14th**. A query restricted to the 15th offers 05:00. The original bug adds **296 minutes** in this real schedule example.

## What works without a login

Choose a station or write one in the question. Try “When is the next train from Rihour?” or “Quel est le prix du ticket à Gare Lille Flandres ?” The browser runs a [small text classifier](scope_gate.py) and [two local tools](docs/dispatch.js). Select an individual direction to inspect both the service date and the station clock. The price tool reads the single-ticket record. It does not calculate a journey fare.

Only static files load from the site. Your question stays in this tab. Typed requests never enter the address bar, Web Storage or Sentry. The kiosk has no external scripts and its form cannot make a network submission. The clock uses local civil time in Lille within this one week. The classifier can misunderstand a request, so the receipt shows the selected station and service and offers manual choices after an abstention.

The weekday and date selector covers **15–21 December 2026**. The input feed is the [Métropole Européenne de Lille, réseau Ilévia, GTFS snapshot dated 14 December 2026](https://transport.data.gouv.fr/datasets/ilevia-localisation-des-arrets-bus-metro-et-tram-gtfs?locale=fr), under [Licence Ouverte 2.0](https://ia.numerique.gouv.fr/licence-ouverte-open-licence/). The browser uses [an adapted subset](docs/metro.json) of both metro lines. Ilévia and the city have no affiliation with this experiment. Schedules can change. Do not use this snapshot for current travel.

## Find a miss at your station

[Try the second clock](https://xieluyao60-coder.github.io/nightline/metro.html#audit). It compares the next departure from two date searches at each of the 1,440 local minutes in a day. At 4 Cantons on 15 December the single-date search gives a later result for 17 minutes, from 00:00 through 00:16. Try moving the slider across that boundary. The destination updates too, including short turns.

Choose **Find a missed train** or **Find agreement** to jump to a contrasting example. All 120 boarding points have at least one example of each during the week. In seven of the 840 combinations of boarding point and date, the two searches agreed all day. In those cases the comparison clock moves to a different day at the same point. **Back to my query** restores the original minute and direction. The ticket above never changes during this exploration.

For typed questions the browser also normalizes a few English and French constructions, such as “At what time” and “d’un ticket”. This only affects the Lille kiosk. The trained weights and the fictional evaluation are fixed. The link below a decision opens a related fictional Sentry recording. All timing and comparison work on the real timetable stays local.

## Rebuild and check a week

Download the pinned zip as described in [the original schedule check](README.md#check-the-lille-schedule). Python 3.10+ and Node 22 are sufficient. No package installation is required for these checks.

```sh
python3 metro.py out/lille.zip
cmp out/metro.json docs/metro.json
python3 metro_check.py out/lille.zip
node desk_test.cjs
```

The exporter keeps boarding points with regular pickup and drops the last row of each trip. It stores the actual headsign for each departure, including short turns. The comparison joins the raw tables independently in SQLite and checks **325,415** eligible rows including destinations and service times. The six-hour window can include a departure on the next calendar date.

The second check calls the **same JavaScript function** as the kiosk at every local minute of seven days, across 120 combinations of line, direction and boarding point at 60 named stations. It compares the SHA-256 of all paired answers against the independent SQL query, in a fixed order. Each pair is the first departure instant for the overlapping and single-day lookups, in seconds relative to local midnight on the 15th. Missing records are encoded as -1. Both are signed little-endian 32-bit integers.

| 1,209,600 queries | Exact | Later | Missing |
| --- | ---: | ---: | ---: |
| One service date | 1,176,757 | 31,042 | 1,801 |
| Overlapping service dates | 1,209,600 | 0 | 0 |

The earlier 151,200 checks covered only three hours per day and are contained in this grid. The reference had no empty six-hour windows here. This page tests my lookup code and a dated schedule. It does not evaluate live operations, delays or individual travel choices.

## Optional local language model

The browser needs no large model. To run a separate local MLX agent with this public schedule, use the [Apple silicon environment](README.md#reproduce-the-run). Run `python fleet.py Qwen2.5-0.5B-Instruct-4bit` and review the pinned download command it prints. After obtaining that checkpoint, try these commands.

```sh
python metro_agent.py --list
python metro_agent.py
python metro_agent.py --station Rihour --when "2026-12-18 23:58" "How much is a ticket?"
python metro_agent.py --station "Gare Lille Flandres" "How much does parking cost?"
python metro_smoke.py
```

The CLI takes a separate station argument and a question about that station. It gives the model a third option, ASK, and looks up a result only when the classifier and language model agree. It records operations with the Sentry SDK's in-memory transport. No station names, questions, model replies or schedule data from this path go to a Sentry server.

In the first integration check Qwen3 0.6B replied ASK to “How much is a ticket?” despite the classifier correctly proposing FARE. The same question failed at all 60 stations. Changing prompt examples helped some wordings and hurt others. On a development mix of 147 requests (including training examples and repetitions) I compared all nine checkpoints. Qwen2.5 0.5B answered the most supported questions under the agreement requirement, so I used it as the default for this optional path. It dispatched 64 of 74 supported requests correctly. Use `python metro_smoke.py --development` to audit [the development decisions](evidence/metro-development.json) or add `--weights out/fleet` to regenerate them.

[Two runs of the station check](evidence/lille-mlx.json) then completed the same three requests at each station. All 60 departures reached the timetable, all 60 fare requests returned the published single price and all 60 parking questions stopped before inference. The departure queries included all 120 boarding points. Each run used 14,220 tokens. Median elapsed time across 180 requests was 29.630 ms and 29.636 ms on an Apple M4 Pro. Timings cover the intent check through closing the local SDK root, after model warm-up and station selection.

These are three fixed phrases used for integration testing. Choosing the default on development cases makes their scores unsuitable for estimating generalization. The distinct [24-pair Sentry experiment](PAIRS.md) uses its original two-action menu and fictional railway throughout.
