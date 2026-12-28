"""Check the decisions, including deferrals. The runner never opens the key."""

import hashlib, json, sys
from pathlib import Path

base = Path(__file__).resolve().parents[1]
read = lambda path: json.loads(path.read_text())
key = read(base / "tests/boundaries-key.json")


def result(folder):
    ledger = read(folder / "week.json")
    proof = read(folder / "proof.json")
    assert proof["mode"] == "local"
    assert read(folder / "input.json") == read(base / "examples/boundaries.json")
    for item in proof["inputs"] + proof["outputs"]:
        assert hashlib.sha256((folder / item["name"]).read_bytes()).hexdigest() == item["sha256"]
    assert [r["id"] for r in ledger["rows"]] == list(key)
    return {r["id"]: r for r in ledger["rows"]}


for name in sys.argv[1:]:
    items = result(Path(name))
    wrong = [k for k, r in items.items() if r["decision"] != key[k]["expected"]]
    risky = [k for k in wrong if items[k]["decision"] != "ask"]
    missed = [k for k in wrong if k not in risky]
    print(
        name,
        "matched",
        len(items) - len(wrong),
        "of",
        len(items),
        "incorrect actions",
        len(risky),
        risky,
        "extra deferrals",
        len(missed),
        missed,
    )
