"""Verify live-run files, replay the three reviewers and build the offline comparison.

Run with Python 3.11+ and no third-party packages. No inference or network.
"""
import argparse
import csv
import hashlib
import json
import runpy
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/notice"
OLD = ROOT / "tests/archive/review-bc61905.py"
FIRST = ROOT / "tests/archive/review-b3ecb6a.py"
FINAL = ROOT / "tests/archive/review-8423e45.py"
PAGE = ROOT / "docs/notices/index.html"
SETTINGS = {
    "model": "Spark-X2.6-1.7B-Q4_K_M",
    "harness": "c0a82c0daec68be692b8feb52cf0c1d5a4240a30",
    "settings": {"temperature": 0, "topP": 1, "topK": 1, "presencePenalty": 0},
    "seed": 42, "maxTokens": 32, "thinking": False, "reused": 0, "mode": "local",
    "skill": "StructuredSkillExecutor", "gateway": "createEdgeModelGateway",
    "operation": "review",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(script, week, votes):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "review.csv"
        plan = runpy.run_path(str(script))["review"](week, votes, path)
        return plan, path.read_bytes()


def recorded(folder, script):
    proof = load(folder / "proof.json")
    assert all(proof[k] == v for k, v in SETTINGS.items())
    assert proof["checks"] == {"dates": None, "template": None, "content": None}
    hashes = {r["name"]: r["sha256"] for r in proof["inputs"] + proof["outputs"]}
    assert set(hashes) == {"input.json", "votes.json", "week.json", "review.csv"}
    for name, sha in hashes.items():
        assert digest(folder / name) == sha, name
    sources = {x["name"]: x["sha256"] for x in proof["executor"]}
    assert sources["review.py"] == digest(script)
    assert sources["operations.json"] == digest(ROOT / "skill/operations.json")
    week, votes = load(folder / "input.json"), load(folder / "votes.json")
    result, csv_bytes = replay(script, week, votes)
    assert result == load(folder / "week.json")
    assert csv_bytes == (folder / "review.csv").read_bytes()
    with (folder / "review.csv").open(encoding="utf-8", newline="") as stream:
        entries = list(csv.DictReader(stream))
    assert len(entries) == len(votes) and all(r["Approval"] == "unreviewed" for r in entries)
    for a, v in zip(week["activities"], votes, strict=True):
        source = max((i for i, n in enumerate(a["notes"]) if n[0] == "club"), default=None)
        assert source == v["source"]
        assert (0 if source is None else 1) <= len(v["passes"]) <= (0 if source is None else 2)
        assert all(not p.get("reused") for p in v["passes"])
    return week, votes, result, proof


def score(rows, col):
    errors = [r for r in rows if r[col] != r["key"]]
    wrong = [r["id"] for r in errors if r[col] != "ask"]
    extra = [r["id"] for r in errors if r[col] == "ask"]
    pairs = sum(all(row[col] == row["key"] for row in rows[i:i+2]) for i in range(0, len(rows), 2))
    return {"exact": len(rows)-len(errors), "wrong": wrong, "extra": extra, "pairs": pairs}


def batch(name, script):
    folder = DATA / name
    week, votes, result, proof = recorded(folder, script)
    key, plan = load(folder / "key.json"), load(folder / "plan.json")
    assert digest(folder / "input.json") == plan["sample_sha256"]
    assert digest(folder / "key.json") == plan["key_sha256"]
    assert len(key) == plan["cases"] == len(votes)
    assert list(key) == [v["id"] for v in votes]
    old = replay(OLD, week, votes)[0]
    if name == "updated":
        w0, v0, old_run, _ = recorded(DATA / "original", OLD)
        assert w0 == week and old_run == old
        # Timing will vary. Compare all model text, parsed choices, finish states and tokens.
        def readings(records):
            return [[{k: v for k, v in p.items() if k != "ms"} for p in a["passes"]] for a in records]
        assert readings(v0) == readings(votes)
    rows = []
    for before, after, v in zip(old["rows"], result["rows"], votes, strict=True):
        k = key[v["id"]]
        passes = v["passes"]
        rows.append({
            "id": v["id"], "notes": after["notes"], "source": v["source"],
            "raw": [p["raw"] for p in passes], "old": before["decision"],
            "first": (passes[0]["choice"] if passes else None) or "ask",
            "review": after["decision"], "reason": after["reason"], "key": k["expected"],
        })
    stats = {col: score(rows, col) for col in ("first", "old", "review")}
    print(name, len(rows), "notes", sum(len(v["passes"]) for v in votes), "calls", proof["elapsedMs"], "ms")
    for col, s in stats.items():
        print(" ", col, s["exact"], "exact •", s["pairs"], "pairs • incorrect", s["wrong"], "• extra asks", s["extra"])
    return {"name": name, "rows": rows, "stats": stats, "ms": proof["elapsedMs"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="write the verified comparison page")
    args = parser.parse_args()
    assert digest(OLD) == "fe22a2a866b535a4ad048731d526b43b44886e639f080dfe4a1e91898d908c67"
    assert digest(FIRST) == "bdd3fc4bb53820f819420ea6f90ec836e2b05dce50ffc44fb3c3c61c2089e7fe"
    runs = [batch("check", FINAL), batch("followup", FIRST), batch("updated", FIRST)]
    assert [(r["stats"]["old"]["exact"], r["stats"]["review"]["exact"]) for r in runs] == [
        (28, 35), (27, 31), (20, 24)
    ]
    assert runs[0]["stats"]["review"]["wrong"] == []
    assert runs[0]["stats"]["review"]["extra"] == ["r15a"]
    assert runs[1]["stats"]["review"]["wrong"] == ["f08b"]
    for name in ("week", "pairs", "boundary-after", "notice/updated", "notice/followup"):
        folder = ROOT / "data" / name
        plan, _ = replay(FINAL, load(folder / "input.json"), load(folder / "votes.json"))
        old = load(folder / "week.json")
        diffs = [(a["id"], b["decision"]) for a, b in zip(old["rows"], plan["rows"], strict=True)
                 if a["decision"] != b["decision"]]
        assert diffs == ([("f08b", "ask")] if name == "notice/followup" else []), diffs
    data = json.dumps(runs, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = ROOT / "web/notices.html"
    if not template.exists():
        raise FileNotFoundError(template)
    html = template.read_text(encoding="utf-8").replace("__RUNS__", data)
    if args.build:
        PAGE.parent.mkdir(exist_ok=True, parents=True)
        PAGE.write_text(html, encoding="utf-8", newline="\n")
    assert PAGE.read_bytes() == html.encode("utf-8")
    page = (PAGE.parent / "week.html").read_text(encoding="utf-8")
    payload = json.loads(page.split('id="payload" type="application/json">')[1].split("</script>")[0])
    for field, file in (("plan", "week"), ("proof", "proof"), ("votes", "votes")):
        assert payload[field] == load(DATA / "check" / (file + ".json"))
    print("All recorded decisions, unreviewed ledgers, 48 earlier rows and both offline payloads verified.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so that assertions are enabled.")
    main()
