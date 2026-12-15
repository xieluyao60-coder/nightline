"""Cross-check the headline command counts independently using clip adjacency in SQL."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sqlite3

from voice import DIGEST, replay

FOLDER = Path(__file__).parent / "evidence" / "voice"


def cross_check(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected annotation file")
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("""CREATE TABLE turns(
      call TEXT, slot INTEGER, heard TEXT, said TEXT, label TEXT, PRIMARY KEY(call,slot))""")
    with source.open(newline="", encoding="utf-8") as f:
        data = csv.DictReader(f)
        # No arbitrary utterances are needed for this check.
        keep = {"yes", "correct", "yeah", "yep", "right", "that is correct", "yes please", "now"}

        def public_categories():
            for r in data:
                heard = r["asr_output"].strip().lower()
                said = r["crowd_transcript"].strip().lower()
                yield (r["id"][2:14], int(r["id"][-7:-4]), heard if heard in keep else "-",
                       said if said in {"now", "right now", "no"} else "-", r["label"])

        con.executemany("INSERT INTO turns VALUES (?,?,?,?,?)", public_categories())
    # A left join on the *exact* preceding clip also tests gaps and session boundaries.
    sql = """
    WITH joined AS (
      SELECT substr(c.call,1,6) AS month, c.call AS call_key,
        CASE WHEN p.heard IN ('yes','correct','yep','yeah','right','that is correct','yes please')
             THEN 1 ELSE 0 END AS accept,
        CASE WHEN c.label='nonunderstandable' THEN '?' ELSE c.said END AS ref
      FROM turns c LEFT JOIN turns p ON c.call=p.call AND c.slot=p.slot+1
      WHERE c.heard='now'
    )
    SELECT month, count(*), count(DISTINCT call_key), sum(ref='no'), sum(accept AND ref='no'),
       sum(ref IN ('now','right now')), sum(accept), sum(accept AND ref IN ('now','right now')),
       sum(ref='?')
    FROM joined GROUP BY month ORDER BY month
    """
    months = {month: nums for month, *nums in con.execute(sql)}
    con.close()
    return months


def verify(source):
    months = cross_check(source)
    n = 0
    for phase in ("explore", "validate", "holdout"):
        saved = json.loads((FOLDER / (phase + ".json")).read_text(encoding="utf-8"))
        assert replay(source, phase) == saved
        for month, m in saved["months"].items():
            c = m["bare_now"]
            keys = ["turns", "calls", "NO", "affirm_NO", "NOW", "after_affirm", "affirm_NOW", "UNKNOWN"]
            assert [c.get(k, 0) for k in keys] == months.pop(month)
            n += m["population"]["turns"]
    assert not months and n == 257653
    print("12 months checked against the annotation file, including all 72,318 held-out turns.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    verify(p.parse_args().csv)
