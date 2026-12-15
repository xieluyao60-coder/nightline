"""Read a tiny projection from the normal MLX forward pass. No model edits."""
from functools import lru_cache
import json
from math import fsum, isfinite
from pathlib import Path

WEIGHTS = Path(__file__).parent / "evidence" / "readouts.json"
ANCHORS = """
NEXT FARE Next Fare next fare TRAIN PRICE train ticket rail metro departure ride trip
leaving board going wait now waiting time when where what minutes hour clock soon first
available catch earliest today stop station how much cost cents money charge amount total
cash pay which service person single one-way price budget expensive free buy booking
depart return answer check use call tool get lookup route assist travel transport transit
I We The A To For It You This Yes No Please Here There How What When Can From
departure_time ticket_price depart_time next_train single_fare get_fare get_departure
0 1 2 3 4 5 6 7 8 9 $ : [ { ( < / . - _
""".split()


def indices(tok):
    # A fixed vocabulary of possible completions, with no station names or labels from the test.
    return sorted({i for piece in ANCHORS for prefix in ("", " ")
                   for i in tok.encode(prefix + piece, add_special_tokens=False)})


class Observe:
    """Single-call adapter. Keep only selected first-step log probabilities."""
    def __init__(self, model, columns):
        self.model = model
        self.columns = columns
        self.values = None

    def chat(self, system, messages, *, allowed):
        sample = []

        def first(scores):
            sample.append(scores[0, self.columns])

        reply = self.model.chat(system, messages, allowed=allowed, observe_first=first)
        if len(sample) != 1:
            raise RuntimeError("Expected one first token")
        self.values = [float(x) for x in sample[0].tolist()]
        if len(self.values) != len(self.columns) or not all(map(isfinite, self.values)):
            raise RuntimeError("Invalid observation")
        return reply


def project(values, head):
    """Signed score. Positive favors NEXT, negative favors FARE."""
    if len(values) != len(head["coefficients"]):
        raise ValueError("Readout and observation differ in size")
    avg = fsum(values) / len(values)
    return head["bias"] + fsum((x - avg) * w for x, w in zip(values, head["coefficients"]))


@lru_cache(maxsize=1)
def weights():
    return json.loads(WEIGHTS.read_text())
