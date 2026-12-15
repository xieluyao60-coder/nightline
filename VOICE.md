# The word before “now”

If the recognizer says **now**, a timetable tool can return a perfectly accurate departure to someone who said **no**. A trace starting at the tool would miss the substitution. This test replays an older, real speech recognizer's output. It does not test the accuracy of today's speech services.

## How many confirmations would you spend?

In [July–September 2009](evidence/voice/holdout.json) the public Let's Go annotations contain **72,318 turns** across **4,977 call folders**. The recognizer produced a bare `now` 1,331 times across 986 calls. The crowd reference said `no` in 97. It matched one of our two immediate-departure phrases in 1,217. The remaining 17 include four unintelligible segments.

| If ASR gives only `now` | Automatic lookups | Matching command | `no` acted on | Confirmations | Matching commands deferred |
|---|---:|---:|---:|---:|---:|
| Always act | 1,331 | 1,217 | 97 | 0 | 0 |
| Use one bit of context | 448 | 437 | 7 | 883 | 780 |
| Always confirm | 0 | 0 | 0 | 1,331 | 1,217 |

**What that bit means.** In the same call, was the immediately preceding clip recognized as an affirmation? Examples include `yes` and `correct`. The [rule](voice.py) acts on `now` if the answer is yes. Otherwise it offers an explicit on-screen choice. Missing indices break the connection. Each call starts with an empty history. The rule needs neither a recording nor a stored location.

**Where context helped.** Passing 448 turns at random would preserve about 33 of the 97 conflicts in expectation. This rule passed seven. It intercepted 29 of 31 in July, 28 of 31 in August and 33 of 35 in September. It still deferred **780 of the 1,217** matching commands. A cautious kiosk could instead ask everyone. This replay cannot tell us whether a caller would stay to answer.

## What happens to the rest of the turns?

We also tested a small exact-phrase menu for NOW, NEXT and PREVIOUS. For example, `right now` maps to NOW and `when is the next bus` to NEXT. The identical menu labels the reference. A transcript outside it earns no credit for a call, even if a person could interpret it the same way. This is a lexical test. It cannot measure the recovery of a full journey, location, destination, or time preference.

| Policy | Matching lookups / all lookups | Matches / all 4,818 reference commands |
|---|---:|---:|
| Direct | 4,341 / 4,484 (96.81%) | 90.10% |
| Context | 3,561 / 3,601 (98.89%) | 73.91% |
| Confirm every bare `now` | 3,124 / 3,153 (99.08%) | 64.84% |

Counting only invocations favors more refusals. We report the second column of rates to expose that cost. No confirmation earns a retroactive pass. No app, vehicle or person acted on these simulated decisions.

## How to check the result

The paper by [Gabriel Parent and Maxine Eskenazi](https://gabrielpa.rent/papers/amt-transcript.pdf) describes a deployed public bus information service in the Pittsburgh area. Workers first checked speech recognition output. Disputed intelligible clips went through a transcription step. The references can contain errors. The [released file](https://github.com/DialRC/LetsGoDataset/blob/8e7a60c0e20ef5550d0f653475875b3faed8999e/annotations/letsgo_transcript_2008_2009_v4.csv) has 257,653 data rows, five fewer than the number of turns reported in the paper. We use the released rows.

We explored [October 2008–March 2009](evidence/voice/explore.json) and validated on [April–June 2009](evidence/voice/validate.json). We inspected the file structure and aggregate label counts, then [froze the code](https://github.com/xieluyao60-coder/nightline/tree/defa2129df79e5827eb3950d48c7289a75453e39) before grading the last three months. We assume a session folder is one call and numeric clip indices give turn order. This split groups sessions by time. It cannot separate repeat callers. The rule does not use either confidence column.

The repository contains aggregate outputs only. To reproduce, review the [source license](https://github.com/DialRC/LetsGoDataset/blob/8e7a60c0e20ef5550d0f653475875b3faed8999e/LICENSE) and keep a local copy with the input. Use the pinned CSV and Python 3.10+.

```sh
python3 voice.py /path/to/letsgo_transcript_2008_2009_v4.csv holdout
python3 voice_check.py /path/to/letsgo_transcript_2008_2009_v4.csv
```

The second command checks the file hash, recomputes every aggregate and independently tests clip adjacency with a SQL join across all twelve months. Both commands run offline. No audio was downloaded. No individual turn, transcript, call identifier or location went to a model or to Sentry. The classifier is a small local rule. The [separate rail study](RAIL_PLAN.md) uses fictional prompts and translated board clocks with the Sentry SDK.

Let's Go Database © 2010–2011 Carnegie Mellon University. [Original authors and documentation](https://github.com/DialRC/LetsGoDataset/tree/8e7a60c0e20ef5550d0f653475875b3faed8999e) · [Copyright, conditions and disclaimer](https://github.com/DialRC/LetsGoDataset/blob/8e7a60c0e20ef5550d0f653475875b3faed8999e/LICENSE). We calculated new statistics without distributing the database. The examples in the interactive illustration are constructed.
