"""Routing policies for Nightline. No labels, fixtures or expected times live here."""
import re
from dataclasses import dataclass

from timetable import FARES

POLICIES = ("free", "menu", "bound")
STATIONS = tuple(sorted(FARES))
ROUTES = tuple(f"{verb} {stop}" for verb in ("NEXT", "FARE") for stop in STATIONS)
# A domain check, deliberately transparent. A word can be a weak signal.
TIME = frozenset("next depart departs departing departure departures leave leaves leaving "
                 "earliest first catch soon when schedule timetable time".split())
MONEY = frozenset("fare fares pay paying price prices cost costs charge charged money "
                  "much cents expensive pricing".split())


@dataclass(frozen=True)
class Offer:
    routes: tuple[str, ...] | None  # None = unconstrained. Empty = ask first.
    reason: str


def evidence(question):
    words = frozenset(re.findall(r"[a-z]+", question.lower()))
    stops = sorted(s for s in STATIONS if s.lower() in words)
    return stops, bool(words & TIME), bool(words & MONEY)


def offer(question, policy):
    """Decide which calls are available before looking at any model output."""
    if policy == "free":
        return Offer(None, "open_text")
    if policy == "menu":
        return Offer(ROUTES, "six_calls")
    if policy != "bound":
        raise ValueError("Unknown policy")
    stops, time, money = evidence(question)
    if len(stops) != 1:
        return Offer((), "several_stations" if stops else "no_station")
    if not (time or money):
        return Offer((), "unclear_task")
    stop = stops[0]
    # Both verbs stay available. Only Qwen selects between them.
    return Offer((f"NEXT {stop}", f"FARE {stop}"), "one_station")


def rules_only(question):
    """Cheap offline control. Abstain when cue groups disagree or are absent."""
    stops, time, money = evidence(question)
    if len(stops) != 1 or time == money:
        return None
    return ("NEXT " if time else "FARE ") + stops[0]
