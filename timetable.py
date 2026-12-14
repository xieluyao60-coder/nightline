"""A tiny, fictional railway. Every time is in the same fixed-offset timezone."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class Call:
    station: str
    train: str
    service_day: str
    clock: str

    def __post_init__(self):
        hour, minute = map(int, self.clock.split(":"))
        if not (0 <= hour < 48 and 0 <= minute < 60):
            raise ValueError("This fixture supports 00:00 through 47:59.")
        date.fromisoformat(self.service_day)

    @property
    def instant(self) -> datetime:
        h, m = map(int, self.clock.split(":"))
        return datetime.fromisoformat(self.service_day) + timedelta(hours=h, minutes=m)

    @property
    def row(self) -> dict:
        return dict(train=self.train, service=self.service_day, clock=self.clock,
                    at=self.instant.isoformat(timespec="minutes"))


# Intentionally unsorted. 24:17 means 00:17 the following civil day.
CALLS = (
    Call("PIER", "LARK", "2026-12-18", "05:31"),
    Call("PIER", "CROW", "2026-12-17", "25:13"),
    Call("PIER", "MOSS", "2026-12-17", "24:17"),
    Call("PIER", "PINE", "2026-12-18", "06:10"),
    Call("PIER", "OAK", "2026-12-19", "00:10"),
    Call("PIER", "BLUE", "2026-12-18", "24:24"),
    Call("HILL", "LIME", "2026-12-31", "24:00"),
    Call("MILL", "ROSE", "2026-12-19", "00:09"),
    Call("MILL", "SOOT", "2026-12-18", "23:32"),
)
FARES = {"MILL": 240, "HILL": 310, "PIER": 180}
WINDOW = timedelta(hours=6)
MODES = ("calendar", "merged", "direct")


@dataclass(frozen=True)
class Case:
    key: str
    session: str
    when: str
    question: str
    expected: str | None = None  # The offline kiosk has no answer key.


# Expected train codes are independent hand-checked fixtures, never prompt inputs.
CASES = (
    Case("after-midnight", "pier", "2026-12-18 00:04", "When's the next train from Pier?", "MOSS"),
    Case("exact-match", "pier", "2026-12-18 00:17", "Next train from Pier please.", "MOSS"),
    Case("missed-it", "pier", "2026-12-18 00:18", "I missed it. Next train from Pier?", "CROW"),
    Case("morning", "pier", "2026-12-18 01:14", "When's the next train from Pier?", "LARK"),
    Case("two-dates", "friday", "2026-12-18 23:58", "What's the next train at Pier?", "OAK"),
    Case("overlap", "friday", "2026-12-19 00:06", "When's the next train from Pier?", "OAK"),
    Case("new-year", "hill", "2027-01-01 00:00", "Next train from Hill please.", "LIME"),
    Case("tomorrow", "mill", "2026-12-18 23:54", "What's the next train at Mill?", "ROSE"),
    Case("closed", "quiet", "2026-12-18 12:00", "Next train from Hill please.", "NONE"),
    Case("ticket", "mill", "2026-12-18 23:55", "What does a ticket cost at Mill?", "240 cents"),
)


def search_days(now: datetime, mode: str):
    if mode not in MODES:
        raise ValueError("Unknown mode")
    day = now.date()
    if mode == "calendar":
        return [day.isoformat()]  # Intentional bug for the comparison.
    # Our 47:59 upper bound means yesterday is the earliest possible service day.
    first = day - timedelta(days=1)
    last = (now + WINDOW).date()
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def departures(station: str, now: datetime, mode: str, calls=CALLS):
    if station not in FARES:
        raise ValueError("Unknown station")
    days = search_days(now, mode)
    eligible = (c for c in calls if c.station == station and c.service_day in days
                and now <= c.instant <= now + WINDOW)
    ordered = sorted(eligible, key=lambda c: (c.instant, c.train))
    return days, [c.row for c in ordered]


def run_tool(action: str, now: datetime, mode: str):
    """No evaluation of generated code. Only these two exact tool names are accepted."""
    verb, station = action.split()
    if station not in FARES:
        raise ValueError("Unknown station")
    if verb == "FARE":
        return {"station": station, "cents": FARES[station]}
    if verb != "NEXT":
        raise ValueError("Unknown tool")
    days, rows = departures(station, now, mode)
    return {"station": station, "service_days": days, "departures": rows}


def selector_input(rows):
    return "\n".join(f"{r['train']} at {r['at'][11:]}" for r in rows) or "NONE"


def evaluate_answer(code, rows):
    """Never invent a departure on malformed output, and distinguish invalid from empty."""
    valid = [row["train"] for row in rows] or ["NONE"]
    return code if code in valid else "INVALID"
