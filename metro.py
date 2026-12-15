"""Export a dated, compact metro timetable for the in-browser kiosk.

Input: Métropole Européenne de Lille, réseau Ilévia, 14 Dec 2026. Licence Ouverte 2.0.
Only regular boardings, line names, destinations, public stop names and the single fare.
"""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from lille import DAYS, HORIZON, SHA256, SOURCE, START, service_seconds

LICENSE = "https://ia.numerique.gouv.fr/licence-ouverte-open-licence/"


def extract(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Use the pinned Lille GTFS snapshot")
    with ZipFile(archive) as z:
        def rows(table):
            with z.open(table + ".txt") as raw:
                yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))

        routes = {r["route_id"]: r["route_short_name"] for r in rows("routes")
                  if r["route_type"] == "1"}
        stops = {r["stop_id"]: r["stop_name"].strip() for r in rows("stops")}
        fare, = [r for r in rows("fare_attributes") if r["fare_id"] == "TRAJET UNITAIRE"]
        calendar = defaultdict(list)
        dates = {d.strftime("%Y%m%d"): (d - START).days for d in DAYS}
        for s in rows("calendar_dates"):
            if s["date"] in dates:
                if s["exception_type"] != "1":
                    raise ValueError("Unexpected calendar removal")
                calendar[s["service_id"]].append(dates[s["date"]])
        trips = {t["trip_id"]: t for t in rows("trips")
                 if t["service_id"] in calendar and t["route_id"] in routes}
        calls = defaultdict(list)
        for c in rows("stop_times"):
            if c["trip_id"] in trips:
                calls[c["trip_id"]].append((int(c["stop_sequence"]), c["stop_id"],
                                            c["departure_time"], c["pickup_type"]))
        if trips.keys() != calls.keys():
            raise ValueError("Trip schedule missing")
        destinations = sorted({t["trip_headsign"] for t in trips.values()})
        platforms = defaultdict(lambda: defaultdict(list))
        for key, t in trips.items():
            end = destinations.index(t["trip_headsign"])
            for _, stop, time, pickup in sorted(calls[key])[:-1]:
                if pickup not in ("", "0"):
                    continue
                service = service_seconds(time)
                for day in calendar[t["service_id"]]:
                    instant = day * 86400 + service
                    if 0 <= instant <= 7 * 86400 - 60 + HORIZON:
                        k = (routes[t["route_id"]], t["direction_id"], stop)
                        platforms[k][day].append((service, end))
    patterns, pattern_id, entries = [], {}, []
    for (line, direction, stop), days in sorted(platforms.items()):
        schedule = {}
        for day, times in sorted(days.items()):
            # Deduplicate whole days. A departure encodes both time and actual destination,
            # which can differ from the line terminus when a train turns back early.
            pattern = tuple(t * len(destinations) + end for t, end in sorted(times))
            if pattern not in pattern_id:
                pattern_id[pattern] = len(patterns)
                patterns.append(pattern)
            schedule[str(day)] = pattern_id[pattern]
        entries.append(dict(line=line, direction=direction, id=stop, name=stops[stop], days=schedule))
    return dict(source=SOURCE, license=LICENSE, snapshot="2026-12-14", sha256=SHA256,
                start=START.isoformat(), end=DAYS[-2].isoformat(), timezone="Europe/Paris",
                single={k: fare[k] for k in ("fare_id", "price", "currency_type")},
                heads=destinations, platforms=entries, patterns=patterns)


def upcoming(data, platform, day, minute, *, calendar_only=False):
    """Reachable departures, 0–360 minutes ahead in local civil time."""
    from bisect import bisect_left
    if not (0 <= day < 7 and 0 <= minute < 1440):
        raise ValueError("Clock outside the displayed week")
    n = len(data["heads"])
    now = day * 86400 + minute * 60
    dates = [day] if calendar_only else range(day - 1, (now + HORIZON) // 86400 + 1)
    results = []
    for d in dates:
        key = platform["days"].get(str(d))
        if key is None:
            continue
        times = data["patterns"][key]
        i = bisect_left(times, (now - d * 86400) * n)
        if i < len(times):
            second, end = divmod(times[i], n)
            at = second + d * 86400
            if at <= now + HORIZON:
                results.append((at, end, d, second))
    return min(results, default=None)


def show(data, stop, day, minute):
    midnight = datetime.combine(START, datetime.min.time())
    for platform in data["platforms"]:
        if platform["name"] == stop:
            hit = upcoming(data, platform, day, minute)
            if hit is None:
                print(platform["line"], "no train in the next six hours")
                continue
            at, head, d, seconds = hit
            when = midnight + timedelta(seconds=at)
            clock = f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"
            print(platform["line"], data["heads"][head], when, "from", START + timedelta(days=d), clock)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out/metro.json"))
    args = parser.parse_args()
    d = extract(args.archive)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print("Wrote", len(d["platforms"]), "boarding points,", len(d["patterns"]), "daily patterns")
    show(d, "4 Cantons Stade Pierre Mauroy", 0, 0)
