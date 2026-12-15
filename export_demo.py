"""Package one real run for the static explorer. Exclude arbitrary prompts, IDs and metadata."""
from argparse import ArgumentParser
from datetime import datetime
import json
from pathlib import Path
import re

from timetable import CASES, MODES, CALLS, FARES, run_tool, selector_input
from local_model import ROUTE, SELECT, EXAMPLES

HERE = Path(__file__).resolve().parent


def require(condition):
    if not condition:
        raise ValueError("Recording does not match the Nightline fixture")


def package(rows):
    cases = {c.key: c for c in CASES}
    matrix = {(c.key, mode) for c in CASES for mode in MODES}
    require(len(rows) == len(matrix) == len({r["trace"] for r in rows}))
    require(matrix == {(r["case"], r["mode"]) for r in rows})
    public = []
    for r in rows:
        case = cases[r["case"]]
        require(re.fullmatch("[0-9a-f]{32}", r["trace"]))
        require((r["question"], r["now"], r["expected"]) ==
                (case.question, case.when, case.expected))
        require(r["correct"] == (r["choice"] == case.expected))
        route, tool, *selector = r["events"]
        require(route["stage"] == "route" and route["text"] == tool["stage"])
        expected = run_tool(route["text"], datetime.fromisoformat(case.when), r["mode"])
        require(all(tool[k] == v for k, v in expected.items()))
        require(len(selector) == int("departures" in expected and r["mode"] != "direct"))
        require(sum(e.get("input", 0) + e.get("output", 0) for e in r["events"]) == r["tokens"])
        require(len(selector) == 0 or
                selector[0]["dialog"][-1]["content"] == selector_input(expected["departures"]))
        item = {k: r[k] for k in ("case", "mode", "choice", "ms", "tokens")}
        require(item["choice"] in {c.train for c in CALLS} | {"INVALID", "NONE", "240 cents"})
        item["id"] = r["trace"][:12]
        item["events"] = []
        for e in r["events"]:
            data = {k: e[k] for k in ("offset", "ms")}
            require(0 <= data["offset"] <= data["offset"] + data["ms"] <= r["ms"] + .002)
            if e["op"] == "chat":
                require(re.fullmatch("[A-Z0-9 ]{1,24}", e["text"]))
                data.update({k: e[k] for k in ("stage", "text", "input", "output")})
            else:
                require(e["op"] == "execute_tool")
                data.update(stage=tool["stage"], **expected)
            item["events"].append(data)
        public.append(item)
    return {"cases": [vars(c) for c in CASES], "rows": public,
            "calls": [vars(c) for c in CALLS], "fares": FARES,
            "prompts": {"route": ROUTE, "select": SELECT, "examples": EXAMPLES}}


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--output", type=Path, default=HERE / "docs/data.js")
    args = p.parse_args()
    result = package(json.loads(args.input.read_text(encoding="utf-8")))
    payload = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    args.output.write_text("const nightline = " + payload + ";\n", encoding="utf-8")
