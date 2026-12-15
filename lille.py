"""A local-only service-day experiment on one immutable, licensed GTFS archive.

This is a benchmark of two Nightline lookup policies, not a timetable for travel.
Source: Métropole Européenne de Lille, réseau Ilévia, 2026-12-14.
"""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
from statistics import median
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from timetable import WINDOW, search_days

ARCHIVE = "https://transport-data-gouv-fr-resource-history-prod.cellar-c2.services.clever-cloud.com/81995/81995.20261214.062154.103700.zip"
SHA256 = "cf4404d5f823796e42fc32d63a186826d89a8630743128fda2dd7eda0d27c6e0"
SOURCE = "https://transport.data.gouv.fr/datasets/ilevia-localisation-des-arrets-bus-metro-et-tram-gtfs?locale=fr"
START = date(2026, 12, 15)
DAYS = tuple(START + timedelta(days=n) for n in range(-1, 8))
HOURS = (0, 12, 23)
HORIZON = int(WINDOW.total_seconds())


def service_seconds(value):
    hh, mm, ss = map(int, value.split(":"))
    if not (0 <= hh < 48 and 0 <= mm < 60 and 0 <= ss < 60):
        raise ValueError("Time outside the study design")
    return (hh * 60 + mm) * 60 + ss


def feed(path):
    """Use the calendars of this pinned feed only. Never extract files to disk."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Wrong feed. Use the pinned 14 December archive.")
    with ZipFile(path) as z:
        def rows(table):
            with z.open(table + ".txt") as raw:
                yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))

        if {"calendar.txt", "frequencies.txt"}.intersection(z.namelist()):
            raise ValueError("Different calendar or frequency semantics")
        zone = ZoneInfo(next(rows("agency"))["agency_timezone"])
        # Within this week 'local noon minus 12h' is civil midnight.
        if len({datetime(d.year, d.month, d.day, h, tzinfo=zone).utcoffset()
                for d in DAYS for h in range(24)}) != 1:
            raise ValueError("This study does not model a time change")
        routes = {r["route_id"]: r["route_short_name"] for r in rows("routes")
                  if r["route_type"] == "1"}
        dates = {d.strftime("%Y%m%d"): d for d in DAYS}
        active = defaultdict(set)
        for r in rows("calendar_dates"):
            if r["date"] in dates:
                if r["exception_type"] != "1":
                    raise ValueError("Unexpected calendar exception")
                active[r["service_id"]].add(dates[r["date"]])
        trips = {t["trip_id"]: t for t in rows("trips")
                 if t["route_id"] in routes and t["service_id"] in active}
        groups = defaultdict(list)
        for r in rows("stop_times"):
            if r["trip_id"] in trips:
                groups[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"],
                                             r["departure_time"], r["pickup_type"]))
        if groups.keys() != trips.keys():
            raise ValueError("Incomplete metro schedule")
        for trip, stops in groups.items():
            t = trips[trip]
            line = routes[t["route_id"]]
            for _, stop, time, pickup in sorted(stops)[:-1]:
                if pickup in ("0", ""):
                    for day in sorted(active[t["service_id"]]):
                        yield (line, t["direction_id"], stop), day, time


def indexes(calls):
    """Two independent representations. One sorted continuum vs service-date buckets."""
    absolute = defaultdict(list)
    buckets = defaultdict(lambda: defaultdict(list))
    epoch = datetime.combine(START, datetime.min.time())
    for key, day, time in calls:
        hour, minute, second = map(int, time.split(":"))
        instant = datetime.combine(day, datetime.min.time()) + timedelta(
            hours=hour, minutes=minute, seconds=second)
        absolute[key].append(int((instant - epoch).total_seconds()))
        buckets[key][day.isoformat()].append((day - START).days * 86400 + service_seconds(time))
    for times in absolute.values():
        times.sort()
    for days in buckets.values():
        for times in days.values():
            times.sort()
    return absolute, buckets


def first(times, tick):
    pos = bisect_left(times, tick)
    if pos < len(times) and times[pos] <= tick + HORIZON:
        return times[pos]
    return None


def by_service_day(calendar, keys, tick):
    return min((value for key in keys if (value := first(calendar.get(key, ()), tick))
                is not None), default=None)


def compare(calls):
    absolute, buckets = indexes(calls)
    slots = []
    example = None
    for index, day in enumerate(DAYS[1:-1]):
        for hour in HOURS:
            for minute in range(60):
                now = datetime(day.year, day.month, day.day, hour, minute)
                tick = index * 86400 + hour * 3600 + minute * 60
                one = search_days(now, "calendar")
                many = search_days(now, "direct")
                counts = Counter()
                penalties = []
                for key in sorted(absolute):
                    wanted = first(absolute[key], tick)
                    old = by_service_day(buckets[key], one, tick)
                    new = by_service_day(buckets[key], many, tick)
                    if new != wanted or (old is not None and (wanted is None or old < wanted)):
                        raise ValueError(f"Reference mismatch at {now} for {key}")
                    if wanted is None:
                        counts["empty"] += 1
                    elif old == wanted:
                        counts["right"] += 1
                    elif old is None:
                        counts["missing"] += 1
                    else:
                        counts["later"] += 1
                        penalties.append(old - wanted)
                        if example is None:
                            example = {"line": key[0], "direction": key[1], "stop": key[2],
                                       "asked": now.isoformat(timespec="minutes"),
                                       "first": wanted-tick, "calendar": old-tick}
                slots.append({"day": day.isoformat(), "hour": hour, "minute": minute,
                              **{k: counts[k] for k in ("right", "later", "missing", "empty")},
                              "extra_seconds": penalties})
    return len(absolute), slots, example


def summarize(slots):
    sums = {key: sum(row[key] for row in slots) for key in ("right", "later", "missing", "empty")}
    delays = [d for row in slots for d in row["extra_seconds"]]
    return dict(sums, total=sum(sums.values()), median_seconds=median(delays) if delays else None)


def study(path):
    platforms, slots, example = compare(feed(path))
    totals = {str(h): summarize([r for r in slots if r["hour"] == h]) for h in HOURS}
    # Collapse seven days into minute-of-hour counts for the interactive graphic.
    minute_counts = {str(h): [summarize([r for r in slots if r["hour"] == h and r["minute"] == m])
                              for m in range(60)] for h in HOURS}
    return dict(sha256=SHA256, source=SOURCE, platforms=platforms, first_example=example,
                totals=totals, minutes=minute_counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out/lille.json"))
    args = parser.parse_args()
    result = study(args.archive)
    print(result["platforms"], result["totals"], result["first_example"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
