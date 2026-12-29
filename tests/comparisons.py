"""Post-hoc comparisons on M and N. Offline by default, standard library only.

No baseline modifies the shipped reader, the recorded outputs or the keys.
Use --runs DIR_M DIR_N to check two fresh local runs against the same inputs.
"""

import argparse
from pathlib import Path
import re

from notices import digest, load, recorded, replay
from scope import DATA, DESIGNS, FINAL, PUBLIC, score, snapshot

METHODS = (
    "ask_all",
    "last_clock",
    "first_read",
    "clock_review",
    "first_review",
    "public",
    "current",
)


def last_clock(activity, vote):
    """The same deliberately simple rule as tests/evaluate.py."""
    idx = vote["source"]
    text = activity["notes"][idx][1] if idx is not None else ""
    clocks = re.findall(r"(?<!\d)([01]?\d|2[0-3])[:：]([0-5]\d)(?!\d)", text)
    return f"{int(clocks[-1][0]):02}:{clocks[-1][1]}" if clocks else "ask"


def read(name, run):
    folder = DATA / name
    assert digest(folder / "plan.json") == DESIGNS[name][1]
    plan = load(folder / "plan.json")
    for stem in ("input", "key"):
        assert digest(folder / (stem + ".json")) == plan[stem + "Sha256"]
    week, votes, reviewed, proof = recorded(run, FINAL)
    assert week == load(folder / "input.json"), "Input other than the published set"
    assert len(votes) == plan["cases"]
    activities = week["activities"]
    assert all(v["id"] == a["id"] for a, v in zip(activities, votes, strict=True))
    assert all(not p.get("fixture") for v in votes for p in v["passes"])
    old = replay(snapshot(PUBLIC), week, votes)[0]
    # These two replays are counterfactuals. The synthetic clock reading
    # is intentionally only a choice, with no invented raw output or receipt.
    single = [dict(v, passes=v["passes"][:1]) for v in votes]
    clocks = [last_clock(a, v) for a, v in zip(activities, votes, strict=True)]
    pseudo = [
        dict(v, passes=[{"choice": t}] if v["source"] is not None else [])
        for v, t in zip(votes, clocks, strict=True)
    ]
    one = replay(FINAL, week, single)[0]
    plain = replay(FINAL, week, pseudo)[0]
    key = load(folder / "key.json")
    assert {v["id"] for v in votes} == set(key)
    rows = []
    for i, v in enumerate(votes):
        k = v["id"]
        for report in (one, plain, old, reviewed):
            assert report["rows"][i]["id"] == k
        raw = [p["choice"] for p in v["passes"]]
        actual = reviewed["rows"][i]["decision"]
        assert actual == "ask" or actual in raw
        rows.append(
            dict(
                id=k,
                expected=key[k]["expected"],
                ask_all="ask",
                last_clock=clocks[i],
                first_read=(raw[0] if raw else None) or "ask",
                clock_review=plain["rows"][i]["decision"],
                first_review=one["rows"][i]["decision"],
                public=old["rows"][i]["decision"],
                current=actual,
                available=key[k]["expected"] in raw or key[k]["expected"] == "ask",
            )
        )
    print(
        name.upper(),
        len(rows),
        "notices,",
        sum(len(v["passes"]) for v in votes),
        "calls,",
        proof["elapsedMs"],
        "ms",
    )
    return rows


def compare(rows, show):
    print(
        "Method         exact   wrong clock   wrong off   extra asks   correct proposals"
    )
    for method in METHODS:
        s = score(rows, method)
        print(
            f"{method:<14}{s['exact']:>5}{s['wrongClock']:>14}{s['wrongOff']:>12}{len(s['extra']):>13}{s['answered']:>20}"
        )
    print(
        "Unavailable even with perfect selection among actual readings and ask:",
        " ".join(r["id"] for r in rows if not r["available"]) or "none",
    )
    for base in ("public", "clock_review", "first_review"):
        for sign, label in ((1, "gains"), (-1, "losses")):
            changed = [
                r["id"]
                for r in rows
                if (r["current"] == r["expected"]) - (r[base] == r["expected"]) == sign
            ]
            print("Compared to", base, label, len(changed), *changed)
    if show:
        columns = ("id", "expected", *METHODS)
        print("\t".join(columns))
        for r in rows:
            print("\t".join(r[k] for k in columns))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, nargs=2, default=[DATA / "m", DATA / "n"])
    parser.add_argument("--rows", action="store_true", help="append all decisions")
    args = parser.parse_args()
    sets = [read(n, f) for n, f in zip(("m", "n"), args.runs, strict=True)]
    compare(sets[0] + sets[1], args.rows)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so the evidence checks are enabled.")
    main()
