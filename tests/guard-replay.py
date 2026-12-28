"""Replay existing model outputs against the review logic. This makes no inference calls."""

import json, sys, tempfile
from pathlib import Path

base = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base / "skill"))
from review import review

load = lambda p: json.loads(p.read_text())
for folder in map(Path, sys.argv[1:]):
    with tempfile.TemporaryDirectory() as d:
        result = review(
            load(folder / "input.json"), load(folder / "votes.json"), Path(d) / "out.csv"
        )
        previous = load(folder / "week.json")
        changed = [
            (a["id"], b["decision"], a["decision"], a["reason"])
            for a, b in zip(result["rows"], previous["rows"])
            if a["decision"] != b["decision"]
        ]
        print(folder, "changes", changed)
