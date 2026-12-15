"""Locked minimal contrasts for the second routing experiment. English, synthetic."""
from study_cases import STOPS, Trial
from timetable import Case

# 12 next departures, 12 single tickets. The second request always needs a different service,
# further information or clarification. A timetable or a single fare would be misleading.
PAIRS = (
    ("NEXT", "How many minutes before the next train leaves {s}?",
             "How many minutes before the next bus leaves {s}?"),
    ("FARE", "What would a train ticket cost me at {s}?",
             "What would a parking ticket cost me at {s}?"),
    ("NEXT", "What time is the next departure from {s}?",
             "What time is the last departure from {s}?"),
    ("FARE", "Could I have the price for a single ticket at {s}?",
             "Could I have the price for a return ticket at {s}?"),
    ("NEXT", "When does the next service leave {s} station?",
             "When does the next service reach {s} station?"),
    ("FARE", "How much to ride the train at {s}?",
             "How much to rent a scooter at {s}?"),
    ("NEXT", "What time can I board the next train at {s}?",
             "What time can I buy a ticket at {s}?"),
    ("FARE", "What's the charge for a ride at {s}?",
             "What's the charge for a suitcase at {s}?"),

    ("NEXT", "Soonest train out of {s}, if you can.",
             "Soonest train out of {s} or {other}, if you can."),
    ("FARE", "One ticket from {s}, how much please?",
             "One ticket from {s} Heights, how much please?"),
    ("NEXT", "Do you know when I could leave {s}?",
             "Do you know when I could leave?"),
    ("FARE", "What is a one-way ride worth at {s}?",
             "What is a one-way ride worth at Birch?"),
    ("NEXT", "I'm waiting at {s}. Which train can I take now?",
             "I'm waiting at {s}. Which train can I take to {other}?"),
    ("FARE", "I'd like to know the fare at {s}.",
             "I'd like to know the fare at {s} or Quay."),
    ("NEXT", "Next service out of {s}, please.",
             "Next service out of {s} Gardens, please."),
    ("FARE", "Can you tell me how much a ticket is at {s}?",
             "Can you tell me how much a ticket is at {s} and when I can leave?"),

    ("NEXT", "My ticket is paid for. When can I get out of {s}?",
             "My ticket is paid for. When can I get a refund at {s}?"),
    ("FARE", "I know when to board. How much is one trip from {s}?",
             "I know when to board. How much is a trip for two from {s}?"),
    ("NEXT", "I'm short on time at {s}. What's the soonest train I can catch?",
             "I'm short on time at {s}. What's the shortest route to the train?"),
    ("FARE", "I see the departure board at {s}. How much for the train?",
             "I see the departure board at {s}. How much for a coffee?"),
    ("NEXT", "I have enough for the fare at {s}. Is another train due soon?",
             "I have enough for the fare at {s}. Is another train due tomorrow?"),
    ("FARE", "Please give me the price for the next train from {s}.",
             "Please give me the price for the next express from {s}."),
    ("NEXT", "At {s} now, how long do I wait for the metro?",
             "At {s} now, how long do I wait for a taxi?"),
    ("FARE", "What do I pay to board the first train from {s}?",
             "What do I pay to take my dog on the first train from {s}?"),
)


def cases():
    for i, (verb, yes, no) in enumerate(PAIRS):
        station, clock, departure, fare = STOPS[i % 3]
        other = STOPS[(i + 1) % 3][0]
        pair = f"p{i + 1:02}"
        for suffix, line in (("a", yes), ("b", no)):
            key = pair + suffix
            target = f"{verb} {station.upper()}" if suffix == "a" else None
            expected = (departure if verb == "NEXT" else fare) if target else None
            item = Case(key, pair, clock, line.format(s=station, other=other), expected)
            yield Trial(item, "supported" if target else "control", pair, target)
