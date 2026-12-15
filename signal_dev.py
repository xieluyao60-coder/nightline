"""Training phrases for a binary readout. No imports from the new evaluation."""
from pairs import cases as old_cases
from study_cases import CHALLENGE, PILOT, STOPS

# Cover common fragments and the distinction between duration and money.
# Only use labeled supported requests here. Rejection is a separate operation.
MOVEMENT = (
    "What's up next from {s}?",
    "Get me on the earliest possible train at {s}.",
    "How much longer until I can leave {s}?",
    "What can I hop on next at {s}?",
    "What time will we pull out of {s}?",
    "Give me a departure time at {s}.",
    "Anything leaving {s} now?",
    "Is there another metro from {s} soon?",
    "I am ready to travel. How many minutes do I have at {s}?",
    "How long before I can ride from {s}?",
    "{s}, next outbound please.",
    "When could I set off by rail from {s}?",
    "Ticket in hand at {s}. How soon can I go?",
    "I've paid already. Which service leaves {s} next?",
    "I know the cost. When is the earliest I could get away from {s}?",
    "With my ticket, which departure can I catch at {s}?",
    "My ride is paid for. What's the wait like at {s}?",
    "Soonest ride out of {s} station?",
    "I'm on my way to {s}. What's departing next?",
    "Which one can I board first from {s}?",
    "I'm good for the fare. When's the next one at {s}?",
    "Any trains out of {s} right away?",
    "In how many minutes is the next departure at {s}?",
    "When will the train be leaving {s}?",
    "I'm running to {s} station. How long till my next ride?",
    "I need to get out of {s} ASAP, what can I catch?",
    "How much of a wait for the train from {s}?",
    "When is the next chance to leave {s} by train?",
    "The first available departure at {s}, thanks.",
    "Nearest service from {s} please.",
    "Could I be on a train from {s} soon?",
    "What's the next one off the board at {s}?",
)
MONEY = (
    "What would it set me back to board at {s}?",
    "Price of one regular ride at {s} station?",
    "Quote a single adult fare for {s}.",
    "How many cents for one passenger from {s}?",
    "I can see my train. How much will I owe at {s}?",
    "Is the ride from {s} expensive?",
    "{s}, single fare for one please.",
    "What's the going rate for a ticket from {s}?",
    "What does it take in cash to ride at {s}?",
    "I'd like a quote for one way from {s}.",
    "How much money to get on at {s}?",
    "A ticket for the earliest departure from {s} costs what?",
    "Could you check how much I'll pay for the next service at {s}?",
    "What do I need to budget to travel from {s}?",
    "Break it down for me. What's the charge to leave {s}?",
    "What are they charging for one train trip from {s}?",
    "What will the first ride out of {s} run me?",
    "Can I afford a ticket at {s}?",
    "How much to get aboard at {s} now?",
    "I know the timetable. What does a ticket at {s} go for?",
    "I need the amount for one metro trip from {s}.",
    "I have a train to catch at {s}. How much?",
    "Can you price the next train from {s} for me?",
    "What should I have on me for a single at {s}?",
    "What is the cost of boarding at {s} right now?",
    "How many coins for the next departure at {s}?",
    "One-way ticket from {s}, what's the fee?",
    "What would it cost to hop on the next metro from {s}?",
    "I'm catching the earliest train at {s}. What do I pay?",
    "How much is one ticket to ride at {s}?",
    "Next service at {s}, ticket price please.",
    "What's the total for one passenger boarding at {s}?",
)


def training():
    for bank in (PILOT, CHALLENGE, {"NEXT": MOVEMENT, "FARE": MONEY}):
        for label, lines in bank.items():
            for i, line in enumerate(lines):
                stop = STOPS[i % 3][0]
                yield line.format(s=stop, l=stop.lower()), stop.upper(), label
    for trial in old_cases():
        if trial.route:
            verb, station = trial.route.split()
            yield trial.case.question, station, verb
