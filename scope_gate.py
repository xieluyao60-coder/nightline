"""A portable intent model. Training only reads the previous development bank."""
from collections import defaultdict
from functools import lru_cache
import json
import math
from pathlib import Path
import random
import re
import unicodedata

from policy import Offer, STATIONS

ROOT = Path(__file__).resolve().parent
LABELS = ("NEXT", "FARE", "ASK")
# A commercial ticket or another form of transport must never default to a rail single.
EXCLUSIONS = """
parking cars car taxi taxis cab bus buses coach shuttle tram flight ferry plane airplane
bicycle bicycles bike rental hire luggage baggage lockers locker storage gate lounge
cafe coffee sandwich drink meal restaurant shop store hotel toilet bathroom toilets
wifi internet elevator lift escalator escalators exit platform track connection connections
transfer changes refund refunds cancel cancellation book booking reserve reservation office
counter kiosk machine machines opens open close closes closed closing hours validity expire
expires exchange discount discounts child children kids students student senior group dog pet
daypass pass passes return roundtrip monthly weekly season penalty fine fines delay delayed late
cancelled canceled disrupted strike weather accessible wheelchair arrival arrives arriving last
previous yesterday tomorrow tonight midnight duration distance route map address balance card
abonnement retard annule panne guichet remboursement rembourser toilettes velo consigne bagages
dernier derniere dernieres demain voiture arrive arrivee correspondance arret ascenseur retour
reduit reduction fermeture ouvre ferme quai sortie borne
""".split()
EXCLUSIONS = sorted(set(EXCLUSIONS))
MIN_SCORE = 0.57
MIN_GAP = 0.20
CONFLICT = re.compile(
    r"\b(?:or|either|versus|vs|ou|entre|between)\b|"
    r"\b(?:next|departure|leaving|when)\b.{0,35}\b(?:and|plus)\b.{0,28}\b(?:cost|price|fare|much)\b|"
    r"\b(?:cost|price|fare|much)\b.{0,35}\b(?:and|plus)\b.{0,28}\b(?:next|departure|leaving|when)\b"
)
EXTENDED_STOP = re.compile(r"\b(?:north|south|east|west|upper|lower|old|new|central|square|heights|park)\b")


def words(text):
    folded = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFKD", text)).lower()
    return re.findall(r"[a-z0-9]+", folded)


def vector(tokens):
    """L2-normalized binary word, consecutive word pair and character features."""
    atoms = {}
    for i, w in enumerate(tokens):
        atoms["w:" + w] = 2.5
        if i:
            atoms["b:" + tokens[i-1] + " " + w] = 1.5
        s = "^" + w + "$"
        for n in (3, 4):
            for j in range(len(s) - n + 1):
                atoms["c:" + s[j:j+n]] = 0.6
    scale = math.sqrt(sum(x * x for x in atoms.values())) or 1
    return {k: v / scale for k, v in atoms.items()}


def distribution(vec, weights, bias):
    logits = list(bias)
    for term, value in vec.items():
        if term in weights:
            for i, w in enumerate(weights[term]):
                logits[i] += w * value
    scores = [math.exp(z - max(logits)) for z in logits]
    return [v / sum(scores) for v in scores]


def examples():
    from study_cases import PILOT, CHALLENGE
    extra = json.loads((ROOT / "intent_examples.json").read_text(encoding="utf-8"))
    unique = {}
    for source in (PILOT, CHALLENGE, extra):
        for label, phrases in source.items():
            for phrase in phrases:
                tokens = tuple(w for w in words(focus(phrase.format(s="stopname", l="stopname")))
                               if w != "stopname")
                if unique.setdefault(tokens, label) != label:
                    raise ValueError("Conflicting training labels")
    return unique


def train():
    """Seeded multinomial logistic regression. No third-party training runtime."""
    samples = [(vector(t), LABELS.index(y)) for t, y in examples().items()]
    rng = random.Random(1701)
    weights = defaultdict(lambda: [0., 0., 0.])
    bias = [0., 0., 0.]
    for epoch in range(36):
        rng.shuffle(samples)
        lr = 0.72 / (1 + epoch * 0.055)
        for v, y in samples:
            p = distribution(v, weights, bias)
            error = [lr * ((i == y) - q) for i, q in enumerate(p)]
            for term, val in v.items():
                row = weights[term]
                for i, e in enumerate(error):
                    row[i] += e * val
            for i, e in enumerate(error):
                bias[i] += .09 * e
    return dict(labels=list(LABELS), n=len(samples), minimum=MIN_SCORE, gap=MIN_GAP,
                exclusions=EXCLUSIONS, focus=FOCUS.pattern, conflict=CONFLICT.pattern, extended=EXTENDED_STOP.pattern,
                weights={k: [round(x, 6) for x in row] for k, row in sorted(weights.items())},
                bias=[round(x, 6) for x in bias])


@lru_cache(maxsize=1)
def pocket():
    return json.loads((ROOT / "docs" / "intent.json").read_text())


def classify(tokens):
    text = " ".join(tokens)
    blocker = next((w for w in tokens if w in EXCLUSIONS), "")
    if blocker:
        return "ASK", "outside_service", blocker
    if CONFLICT.search(text):
        return "ASK", "clarify", ""
    model = pocket()
    p = distribution(vector(tokens), model["weights"], model["bias"])
    a, b, _ = sorted(range(3), key=lambda i: -p[i])
    if a == 2:
        return "ASK", "other_intent", ""
    if p[a] < model["minimum"] or p[a] - p[b] < model["gap"]:
        return "ASK", "uncertain", ""
    return LABELS[a], "in_scope", ""


FOCUS = re.compile(r"^[^?.!]+[.!]\s+((?:what|how|when|which|can|is|do|could|please|combien|quel|quelle|quand)\b.+)$", re.I)


def focus(question):
    """Keep a direct follow-up question after a declarative introduction."""
    match = FOCUS.match(question.strip())
    return match.group(1) if match else question


def check(question):
    """Authorize one station, independently propose a verb and keep that verb out of MLX."""
    tokens = words(question)
    stops = [s for s in STATIONS if s.lower() in tokens]
    if len(stops) != 1:
        return Offer((), "several_stations" if stops else "no_station"), None, ""
    if EXTENDED_STOP.search(" ".join(tokens)):
        return Offer((), "check_name"), None, ""
    stop = stops[0]
    label, reason, blocker = classify([w for w in words(focus(question)) if w != stop.lower()])
    if label == "ASK":
        return Offer((), reason), None, blocker
    return Offer((f"NEXT {stop}", f"FARE {stop}"), reason), f"{label} {stop}", ""


if __name__ == "__main__":
    model = train()
    (ROOT / "docs" / "intent.json").write_text(json.dumps(model, separators=(",", ":")) + "\n")
    print(model["n"], "training examples,", len(model["weights"]), "features")
