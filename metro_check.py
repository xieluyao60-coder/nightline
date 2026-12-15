"""Check the shipped JS lookup for every minute in the week against SQLite and raw GTFS."""
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
from zipfile import ZipFile

from crosscheck import load, SHA256

DOCS = Path(__file__).parent / "docs"
WEEK = 7 * 1440
LIMIT = (WEEK - 1) * 60 + 21600


def source(db, archive, data):
    """Start from stop_times, trips and service dates. No import of the exporter."""
    if sha256(archive.read_bytes()).hexdigest() != SHA256 or data["sha256"] != SHA256:
        raise ValueError("Unrecognized feed")
    with ZipFile(archive) as z:
        load(db, z)

        def read(table):
            with z.open(table + ".txt") as stream:
                yield from csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig"))

        stops = {r["stop_id"]: r["stop_name"].strip() for r in read("stops")}
        fare, = [r for r in read("fare_attributes") if r["fare_id"] == "TRAJET UNITAIRE"]
        if data["single"] != {k: fare[k] for k in ("fare_id", "currency_type", "price")}:
            raise ValueError("Fare changed")
        db.execute("CREATE TABLE dest(id TEXT PRIMARY KEY, head TEXT)")
        db.executemany("INSERT INTO dest VALUES (?,?)", (
            (r["trip_id"], r["trip_headsign"]) for r in read("trips") if r["route_id"] in ("ME1", "ME2")))
    keys = {"ME" + p["line"][1:] + ":" + p["direction"] + ":" + p["id"]: p
            for p in data["platforms"]}
    if set(keys) != {r[0] for r in db.execute("SELECT platform FROM p")} or len(keys) != 120:
        raise ValueError("Wrong platform grid")
    entries = defaultdict(list)
    for route, direction, stop, d, sec, head in db.execute("""
        SELECT t.route,t.dir,r.stop,CAST(s.day AS INT)-20261215,
               CAST(substr(r.tm,1,2) AS INT)*3600+CAST(substr(r.tm,4,2) AS INT)*60+
               CAST(substr(r.tm,-2) AS INT), dest.head
        FROM times r JOIN trip t ON t.id=r.id JOIN svc s ON t.service=s.id
             JOIN dest ON dest.id=t.id
        WHERE r.pickup IN ('', '0') AND EXISTS (
            SELECT 1 FROM times t1 WHERE t1.id=r.id AND t1.seq>r.seq)
    """):
        if 0 <= sec + d * 86400 <= LIMIT:
            entries[route+":"+direction+":"+stop, d].append((sec, head))
    count = 0
    for key, platform in keys.items():
        if platform["name"] != stops[platform["id"]]:
            raise ValueError("Stop name mismatch")
        for d in range(-1, 8):
            i = platform["days"].get(str(d))
            values = [] if i is None else data["patterns"][i]
            actual = [(v // len(data["heads"]), data["heads"][v % len(data["heads"])]) for v in values]
            if actual != sorted(entries[key, d]):
                raise ValueError(f"Schedule or destination mismatch at {key} on day {d}")
            count += len(values)
    return count


def week(db, data):
    """Compare the actual browser function with the full index, independent of service-day search."""
    db.execute("CREATE TABLE minutes(t INT)")
    db.executemany("INSERT INTO minutes VALUES (?)", ((i * 60,) for i in range(WEEK)))
    digest = sha256()
    n = gaps = missing = later = 0
    for p in data["platforms"]:
        key = "ME" + p["line"][1:] + ":" + p["direction"] + ":" + p["id"]
        for best, old in db.execute("""
            SELECT
             (SELECT MIN(instant) FROM dep WHERE platform=? AND instant BETWEEN t AND t+21600),
             (SELECT MIN(instant) FROM dep WHERE platform=? AND idx=t/86400 AND instant BETWEEN t AND t+21600)
            FROM minutes ORDER BY t
        """, (key, key)):
            digest.update(struct.pack("<ii", -1 if best is None else best, -1 if old is None else old))
            n += 1
            gaps += best is None
            missing += best is not None and old is None
            later += best is not None and old is not None and old > best
    return dict(comparisons=n, empty=gaps, later=later, missing=missing, sha256=digest.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    data = json.loads((DOCS / "metro.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(":memory:")
    print("Verified boardings, including destination", source(conn, args.archive, data), flush=True)
    reference = week(conn, data)
    print("SQLite", reference, flush=True)
    result = subprocess.check_output(["node", str(DOCS.parent / "metro_test.cjs")], text=True)
    if json.loads(result) != reference:
        raise ValueError("Browser lookup differs from the published archive")
    print("JavaScript result matches both clocks at every minute.")
