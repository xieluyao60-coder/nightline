"""Reconstruct every mechanical accept and semantic edit without running the writer."""
import argparse
from collections import Counter
import json

from counter_check import cases, portable, summarize
from passenger_writer import NOUN, contrast, reject
from retest_bank import prior, cases as second
from signal_bank import ROOT, FAMILIES, TIMES, development, parse, template
from verify import check


def recover():
    log = json.loads((ROOT / "evidence" / "writer.json").read_text())
    review = json.loads((ROOT / "evidence" / "writer_review.json").read_text())
    key = json.loads((ROOT / "counter_cases.json").read_text())
    used = development() | prior() | {template(t.case.question) for t in second()}
    drafts = {family: [] for family in FAMILIES}
    accepted, attempt = 0, 0
    for row in log:
        g, i = divmod(accepted, 12)
        group = FAMILIES[g]
        seed = (178900 + 40 * accepted + attempt if accepted < 13 or (accepted == 13 and attempt < 40)
                else 890010 + 100 * accepted + attempt)
        check((group, i, seed) == (row["family"], row["index"], row["seed"]), "Attempt order")
        verb = ("NEXT", "FARE")[i % 2]
        station = tuple(TIMES)[(i // 2 + g) % 3]
        slot = (g + i // 2 + i % 2) % len(TIMES[station])
        q = row["question"]
        no = contrast(group, i, verb, station, q)
        reason = reject(q, no, station, NOUN[verb], used)
        check(reason == row["reject"], "Incorrect filter result")
        if reason:
            attempt += 1
            continue
        used.update([template(q), template(no)])
        accepted += 1
        attempt = 0
        drafts[group].append([verb, station, slot, q, no])
    check(accepted == 72, "Incomplete draft")
    raw = parse(drafts)
    for name, change in review.items():
        group, num = name.split("-")
        item = drafts[group][int(num) - 1]
        check(item[3:] == change["original"] and change["reason"], "Wrong source for edit")
        item[3:] = change["reviewed"]
    check(drafts == key, "Unlogged edit")
    return raw, review, Counter(r["reject"] or "accepted" for r in log)


def report():
    raw, edits, filters = recover()
    final = cases()
    groups = {"reviewed": final, "unmodified": [t for t in final if t.phrase not in edits],
              "draft_with_intended_labels": raw}
    result = {label: summarize(portable(items)) for label, items in groups.items()}
    return dict(filters=filters, changed_pairs=len(edits),
                changed_supported=sum(v["original"][0] != v["reviewed"][0] for v in edits.values()),
                **result)


def browser_bank():
    """Only fixtures and their keys. Never export recorded predictions to the live grader."""
    raw, edits, _ = recover()
    bank = cases()
    pairs = []
    for i in range(0, len(bank), 2):
        yes, no = bank[i:i + 2]
        key = yes.phrase
        row = dict(key=key, when=yes.case.when, action=yes.route, answer=yes.case.expected,
                   questions=[yes.case.question, no.case.question])
        if key in edits:
            row["draft"] = [t.case.question for t in raw[i:i + 2]]
            row["reason"] = edits[key]["reason"]
        pairs.append(row)
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true", help="Write the browser bank to docs/test-c.json")
    if parser.parse_args().export:
        data = json.dumps(browser_bank(), ensure_ascii=False, indent=2)
        (ROOT / "docs" / "test-c.json").write_text(data + "\n", encoding="utf-8")
    else:
        print(json.dumps(report(), indent=2))
