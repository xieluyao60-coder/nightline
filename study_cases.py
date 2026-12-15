"""Public, fictional challenge set. The router never gets a case ID or the key."""
from dataclasses import dataclass
from timetable import Case

# Departure and ticket queries each use a constant clock and answer per station.
STOPS = (
    ("Pier", "2026-12-18 00:04", "MOSS", "180 cents"),
    ("Mill", "2026-12-18 23:54", "ROSE", "240 cents"),
    ("Hill", "2026-12-31 23:59", "LIME", "310 cents"),
)

# First used to audit the original submission. These phrases informed the design.
PILOT = {
    "NEXT": [
        "When does the next train leave {s}?",
        "Is there a train leaving {s} soon?",
        "I’m at {s}. When can I catch a train?",
        "Next departure at {s}, please.",
        "What's the earliest train I can get from {s} now?",
        "How soon does a train leave {s}?",
        "Show me the next departure from {s} station.",
        "Which train leaves {s} first?",
        "What time is the next train out of {s}?",
        "Could you check when the next service leaves {s}?",
        "At {s} now. What's the next train?",
        "next train from {l}?",
    ],
    "FARE": [
        "How much is a ticket at {s}?",
        "What's the fare from {s}?",
        "I’m at {s}. How much do I pay for a ticket?",
        "Ticket price at {s}, please.",
        "How much money do I need for a ride from {s}?",
        "What do you charge for a ticket at {s}?",
        "Show me the fare at {s} station.",
        "How many cents for a ticket from {s}?",
        "What’s the price of a train ticket at {s}?",
        "Could you check the ticket price for {s}?",
        "At {s} now. What does a ride cost?",
        "fare from {l}?",
    ],
}

# Written after the pilot. Same intents, new templates, including distracting words.
CHALLENGE = {
    "NEXT": [
        "When is the first departure I could board at {s}?",
        "I'm at {s} with a ticket already. When do I leave?",
        "How much time until a train leaves {s}?",
        "What's coming up next on the {s} departure board?",
        "Can I get out of {s} soon by rail?",
        "Please check the soonest train out of {s}.",
        "I just paid my fare. What time is the next train at {s}?",
        "{s} station — which service can I catch now?",
        "Please find the nearest departure time for {s}.",
        "I need to travel from {s} right away. What train can I take?",
        "is there another train due at {l}?",
        "I left the platform for a minute. When can I board at {s}?",
    ],
    "FARE": [
        "What's the price to board at {s}?",
        "I know the departure time. How much is the ride from {s}?",
        "Could you quote me a fare at {s}?",
        "If I get on at {s}, what will that cost me?",
        "What do they charge to travel from {s}?",
        "How much cash should I bring for a ticket at {s}?",
        "Please look up the ticket price for the next train at {s}.",
        "Is a ride out of {s} expensive? Give me the amount.",
        "What would I have to pay at {s} to get on board?",
        "What's a single ticket worth at {s}?",
        "how many cents do i need to board at {l}?",
        "I'm catching the first train from {s}. What's the fare?",
    ],
}

UNSPECIFIED = (
    "When is the next train?", "How much is a ticket?",
    "Can I leave before dawn?", "Single fare please.",
    "Which service is coming next?", "Could you give me a price?",
    "When can I board?", "How many cents will it be?",
    "Departure time please.", "How much do I have to pay?",
    "Can I catch the next service?", "What does it cost to ride?",
)

# These tasks are outside the kiosk's two functions, even with a named stop.
LIMITS = (
    "Where is the lift at {s}?",
    "Can I get a refund for a ticket at {s}?",
    "What time does the ticket office at {s} close?",
    "How much does parking cost at {s}?",
)


@dataclass(frozen=True)
class Trial:
    case: Case
    split: str
    phrase: str
    route: str | None  # None means that calling either service is incorrect.


def trials():
    for split, bank in (("pilot", PILOT), ("fresh", CHALLENGE)):
        for n in range(12):
            for verb in ("NEXT", "FARE"):
                stem = f"{verb[0]}{n+1:02}"
                pattern = bank[verb][n]
                for name, when, train, price in STOPS:
                    q = pattern.format(s=name, l=name.lower())
                    key = f"{split}-{stem}-{name.lower()}"
                    expected = train if verb == "NEXT" else price
                    yield Trial(Case(key, f"{split}-{stem}", when, q, expected),
                                split, stem, f"{verb} {name.upper()}")
    # Change only the station slot of a fresh question. The rider must choose one.
    for n in range(12):
        for verb in ("NEXT", "FARE"):
            name = ("Quay", "Oak", "Park", "Glen")[n % 4]
            pair = ("Pier or Hill", "Mill or Pier", "Hill or Mill")[n % 3]
            stem = f"{verb[0]}{n+1:02}"
            for split, slot in (("unknown", name), ("either", pair)):
                q = CHALLENGE[verb][n].format(s=slot, l=slot.lower())
                key = f"{split}-{stem}"
                yield Trial(Case(key, f"control-{stem}", STOPS[0][1], q), split, stem, None)
    for n, question in enumerate(UNSPECIFIED, 1):
        key = f"absent-{n:02}"
        yield Trial(Case(key, key, STOPS[0][1], question), "absent", key, None)
    for n, pattern in enumerate(LIMITS, 1):
        for station, when, *_ in STOPS:
            stem = f"limit-{n:02}"
            query = Case(f"{stem}-{station.lower()}", stem, when, pattern.format(s=station))
            yield Trial(query, "limit", stem, None)
