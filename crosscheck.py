"""Rebuild all 151,200 Lille comparisons with SQLite and the Python standard library.

No imports from the timetable, GTFS parser or evaluation code. Input is limited to
the 14 December 2026 Métropole Européenne de Lille / Ilévia archive.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import statistics
from zipfile import ZipFile

SHA256 = "cf4404d5f823796e42fc32d63a186826d89a8630743128fda2dd7eda0d27c6e0"


def load(db, z):
    def records(file):
        with z.open(file + ".txt") as raw:
            yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))

    db.executescript("""
        CREATE TABLE svc(id TEXT, day TEXT);
        CREATE TABLE trip(id TEXT, service TEXT, route TEXT, dir TEXT);
        CREATE TABLE times(id TEXT, stop TEXT, seq INT, tm TEXT, pickup TEXT);
    """)
    metro = {r["route_id"] for r in records("routes") if r["route_type"] == "1"}
    db.executemany("INSERT INTO svc VALUES (?,?)", (
        (c["service_id"], c["date"]) for c in records("calendar_dates")
        if "20261214" <= c["date"] <= "20261222" and c["exception_type"] == "1"))
    db.executemany("INSERT INTO trip VALUES (?,?,?,?)", (
        (t["trip_id"], t["service_id"], t["route_id"], t["direction_id"])
        for t in records("trips") if t["route_id"] in metro))
    valid = {r[0] for r in db.execute("SELECT id FROM trip")}
    db.executemany("INSERT INTO times VALUES (?,?,?,?,?)", (
        (r["trip_id"], r["stop_id"], r["stop_sequence"], r["departure_time"], r["pickup_type"])
        for r in records("stop_times") if r["trip_id"] in valid))
    # All nine service dates are in December 2026, with a constant UTC offset.
    db.executescript("""
        CREATE INDEX idx ON times(id,seq);
        CREATE TABLE dep AS
        SELECT t.route || ':' || t.dir || ':' || t0.stop AS platform,
               CAST(s.day AS INT)-20261215 AS idx,
               (CAST(s.day AS INT)-20261215)*86400
               +3600*CAST(substr(t0.tm,1,2) AS INT)
               +60*CAST(substr(t0.tm,4,2) AS INT)+CAST(substr(t0.tm,-2) AS INT) AS instant
        FROM times t0 JOIN trip t ON t0.id=t.id JOIN svc s ON t.service=s.id
        WHERE EXISTS (SELECT 1 FROM times t1 WHERE t0.id=t1.id AND t1.seq>t0.seq)
              AND t0.pickup IN ('','0');
        CREATE INDEX ptime ON dep(platform,instant);
        CREATE INDEX pday ON dep(platform,idx,instant);
        CREATE TABLE p AS SELECT DISTINCT platform FROM dep;
        CREATE TABLE grid(d INT,h INT,m INT,t INT);
    """)
    db.executemany("INSERT INTO grid VALUES (?,?,?,?)", (
        (d, h, m, d*86400+h*3600+m*60) for d in range(7) for h in (0, 12, 23) for m in range(60)))


QUERIES = """
    SELECT g.h, g.m,
       (SELECT MIN(instant) FROM dep
        WHERE platform=p.platform AND instant BETWEEN g.t AND g.t+21600),
       (SELECT MIN(instant) FROM dep
        WHERE platform=p.platform AND idx=g.d AND instant BETWEEN g.t AND g.t+21600),
       (SELECT MIN(instant) FROM dep
        WHERE platform=p.platform AND idx BETWEEN g.d-1 AND (g.t+21600)/86400
              AND instant BETWEEN g.t AND g.t+21600)
    FROM grid g CROSS JOIN p
"""


def check(db, published):
    counts, delays = defaultdict(Counter), defaultdict(list)
    for hour, minute, reference, old, new in db.execute(QUERIES):
        if new != reference or (old is not None and (reference is None or old < reference)):
            raise ValueError("Service date lookup disagrees with the complete index")
        label = ("empty" if reference is None else "right" if old == reference else
                 "missing" if old is None else "later")
        for group in ((hour, minute), (hour, None)):
            counts[group][label] += 1
            if label == "later":
                delays[group].append(old - reference)
    if len(counts) != 183 or published["platforms"] != db.execute("SELECT COUNT(*) FROM p").fetchone()[0]:
        raise ValueError("Incomplete query grid")
    for (h, m), values in counts.items():
        ref = published["totals"][str(h)] if m is None else published["minutes"][str(h)][m]
        sample = delays[h, m]
        result = {k: values[k] for k in ("empty", "later", "right", "missing")}
        result.update(total=sum(values.values()),
                      median_seconds=statistics.median(sample) if sample else None)
        if ref != result:
            raise ValueError(f"Schedule mismatch at {h} / {m}")
    return sum(sum(c.values()) for (_, minute), c in counts.items() if minute is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("docs") / "lille.json")
    args = parser.parse_args()
    data = json.loads(args.report.read_text())
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != SHA256 or data["sha256"] != SHA256:
        raise ValueError("Use the pinned archive")
    with sqlite3.connect(":memory:") as conn, ZipFile(args.archive) as archive:
        load(conn, archive)
        print("SQLite matched all minutes and totals across", check(conn, data), "queries")
