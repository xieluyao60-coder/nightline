"""Take a timestamped, one-way projection of public Fintraffic boards.

Source © Fintraffic / https://www.digitraffic.fi/  (CC BY 4.0).
https://creativecommons.org/licenses/by/4.0/ . See RAIL_PLAN.md for changes.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from time import time

API = "https://rata.digitraffic.fi/api/v1/"
CREDIT = ("© Fintraffic / https://www.digitraffic.fi/ • CC BY 4.0 "
          "https://creativecommons.org/licenses/by/4.0/ • Filtered, paired, clocks converted. "
          "Provided as is, no warranty. https://www.digitraffic.fi/en/terms-of-service/")
NAMES = {"HKI": "Helsinki", "LEN": "Airport", "AVP": "Aviapolis", "TKL": "Tikkurila",
         "KE": "Kerava", "LPV": "Leppävaara", "HPL": "Huopalahti"}
CORRIDORS = (("HKI", "LEN"), ("HKI", "AVP"), ("HKI", "TKL"), ("HKI", "KE"),
             ("HKI", "LPV"), ("HKI", "HPL"), ("TKL", "KE"), ("HPL", "LPV"))
ROUTES = [(a, b) for x, y in CORRIDORS for a, b in [(x, y), (y, x)]]
EVIDENCE = Path(__file__).parent / "evidence" / "rail"


def epoch(value):
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.tzinfo is None or when.microsecond:
        raise ValueError("Expected whole seconds and timezone")
    return int(when.timestamp())


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, separators=(",", ":"))
        out.write("\n")


def board_url(station, ahead, back):
    if station not in NAMES or not (0 <= ahead <= 1440 and 0 <= back <= 1440):
        raise ValueError("Unknown station or horizon")
    return (API + f"live-trains/station/{station}?minutes_before_departure={ahead}"
            f"&minutes_after_departure={back}&minutes_before_arrival=0"
            "&minutes_after_arrival=0&train_categories=Commuter")


def fetch(url, directory, tag):
    """Hash the decompressed response. No account, API key or cookies."""
    if not url.startswith(API):
        raise ValueError("Only the public Fintraffic railway API is used")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (tag + ".json")
    if path.exists():
        raise FileExistsError(path)
    start = time()
    with tempfile.TemporaryDirectory() as tmp:
        headers = Path(tmp) / "headers"
        raw = subprocess.check_output([
            "curl", "-q", "--proto", "=https", "--compressed", "--max-time", "28", "-fsS",
            "-H", "Digitraffic-User: LanternDelta/Nightline 1.0", "-D", str(headers), url,
        ], timeout=35)
        received = time()
        dates = [line[5:].strip() for line in headers.read_text().splitlines()
                 if line.lower().startswith("date:")]
        served = int(parsedate_to_datetime(dates[-1]).timestamp())
    data = json.loads(raw)
    if not isinstance(data, list) or not data:
        raise ValueError("No trains")
    meta = dict(url=url, served=utc(served), received=utc(received),
                ms=round((received - start) * 1000, 1), sha256=sha256(raw).hexdigest(),
                records=len(data))
    with path.open("xb") as file:
        file.write(raw)
    write(path.with_suffix(".meta.json"), meta)
    return meta, data


def instant(row, field):
    return epoch(row[field]) if row.get(field) else None


def commercial(row):
    return row.get("trainStopping") and row.get("commercialStop")


def legs(train, a, b):
    """Match ordered calls. A ring service can visit a station twice."""
    rows = train["timeTableRows"]
    for i, depart in enumerate(rows):
        if depart["stationShortCode"] != a or depart["type"] != "DEPARTURE" or not commercial(depart):
            continue
        for j in range(i + 1, len(rows)):
            arrive = rows[j]
            code = arrive["stationShortCode"]
            if code == a:
                break
            if code == "LEN" and {a, b}.isdisjoint({"AVP", "LEN"}):
                break  # no long way round the airport for short radial trips
            if code == b and arrive["type"] == "ARRIVAL" and commercial(arrive):
                yield i, j, depart, arrive
                break


def project(train, a, b, start, counts):
    if train["trainCategory"] != "Commuter":
        return
    for i, j, dep, arr in legs(train, a, b):
        d = epoch(dep["scheduledTime"])
        if not start <= d < start + 45 * 60:
            continue
        if train["cancelled"] or dep["cancelled"] or arr["cancelled"]:
            counts["cancelled"] += 1
            continue
        if dep.get("actualTime") or arr.get("actualTime"):
            counts["already_observed"] += 1
            continue
        if dep.get("unknownDelay") or arr.get("unknownDelay"):
            counts["unknown_delay"] += 1
            continue
        number = train["trainNumber"]
        date = train["departureDate"]
        sid = f"{a}-{b}-{date}-{number}-{i}-{j}"
        planned = epoch(arr["scheduledTime"])
        etd, eta = instant(dep, "liveEstimateTime"), instant(arr, "liveEstimateTime")
        if d >= planned or (etd or d) >= (eta or planned) or (etd or d) < start - 60:
            counts["invalid_or_early"] += 1
            continue
        yield dict(id=sid, origin=a, stop=b, date=date, number=number,
                   line=train["commuterLineID"], version=train["version"],
                   leave=i, reach=j, dep=d, arr=planned, etd=etd, eta=eta)


def pair(offers, start, wave):
    """Adjacent scheduled departures, once for each lead train inside the half hour."""
    races = []
    for a, b in ROUTES:
        legs_here = sorted((r for r in offers if r["origin"] == a and r["stop"] == b),
                           key=lambda r: (r["dep"], r["number"], r["leave"]))
        for x, y in zip(legs_here, legs_here[1:]):
            if x["dep"] >= start + 1800 or y["dep"] - x["dep"] > 900:
                continue
            if (x["date"], x["number"]) == (y["date"], y["number"]):
                continue
            races.append(dict(id=f"{wave}-{len(races)+1:03}", left=x["id"], right=y["id"]))
    return races


def assemble(sources, start, wave):
    offers, skipped, receipts = [], Counter(), {}
    for station in NAMES:
        meta, records = sources[station]
        if not -2 <= epoch(meta["received"]) - epoch(meta["served"]) <= 100:
            raise ValueError(f"Stale response from {station}")
        if epoch(meta["received"]) >= start - 60:
            raise ValueError("Missed the pre-departure cutoff")
        receipts[station] = meta
        for a, b in ROUTES:
            if a == station:
                for t in records:
                    offers.extend(project(t, a, b, start, skipped))
    if len({r["id"] for r in offers}) != len(offers):
        raise ValueError("Duplicate leg")
    races = pair(offers, start, wave)
    if not races:
        raise ValueError("No pair")
    return dict(credit=CREDIT, wave=wave, start=utc(start), feeds=receipts,
                skipped=dict(skipped), offers=offers, races=races)


def cases(board):
    offers = {r["id"]: r for r in board["offers"]}
    for r in board["races"]:
        yield r["id"], (offers[r["left"]], offers[r["right"]])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wave", help="Short wave label")
    p.add_argument("start", type=epoch, help="UTC, e.g. 2026-12-15T12:00:00Z")
    p.add_argument("--out", type=Path, default=Path("out/rail"))
    args = p.parse_args()
    if not args.wave.isalnum() or not 90 < args.start - time() <= 1800:
        p.error("Use a short name and a start 2 to 30 minutes in the future")
    raw = args.out / "raw" / args.wave
    sources = {s: fetch(board_url(s, 80, 4), raw, s) for s in NAMES}
    board = assemble(sources, args.start, args.wave)
    write(args.out / f"{args.wave}-board.json", board)
    print(CREDIT)
    print(args.wave, board["start"], len(board["offers"]), "rides", len(board["races"]), "pairs")


if __name__ == "__main__":
    main()
