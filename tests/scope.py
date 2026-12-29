"""Replay all scope trials from local files. Requires Python 3.11+ only."""

import argparse
import json
from collections import Counter
from notices import ROOT, digest, load, recorded, replay

DATA = ROOT / "data/scope"
SITE = ROOT / "docs/scope/index.html"
FINAL = ROOT / "skill/review.py"
PUBLIC = "8423e45"
# First-run code, then the digest of the saved test design (includes both
# input and key digests). These are integrity checks, not external timestamps.
DESIGNS = {
    "development": (
        PUBLIC,
        "f63b0a4e1cb74b0247d0ef34a0b187cf5a7691240768dd8f94c6352ede0f62a7",
    ),
    "a": (
        "558b91d",
        "8ed2deb1c6c0c162b23c37b36208b1b50f2cd6ed9ab33bcd747ed5a590dab8d2",
    ),
    "b": (
        "78a4396",
        "96fbe0d066cd7e70f4c83209d548dbea95eac7e6436786c51d942d18268f7172",
    ),
    "c": (
        "d72f11d",
        "00afb296504ae86dd92f17cb24851a4ea94a3e6c0e725cb488233f5002679f5e",
    ),
    "d": (
        "2ce81f3",
        "7226485fde1e41fda2fc6ad5207e72bd3070716ee2dbb671bbbecaadea879709",
    ),
    "e": (
        "42a0f9f",
        "38fd2d2461b92692d9d992122774a2c57a4dca8f89a9e4f82af57c0c1ebe7c31",
    ),
    "f": (
        "d28f7ef",
        "4a18dbe28d36bd23f6990b038c93b459567c9ff792c3ab201b553890fce5cf25",
    ),
    "g": (
        "d28f7ef",
        "b9b1d44a06b55168f20722722e469b4b6d46a1802cc818d9a71b8b2907d5d664",
    ),
    "h": (
        "cd13710",
        "c9eb90439a545ccec5875f074a2a05923b29cff3fe4fc4735a0d05262060baf5",
    ),
    "i": (
        "cbcca11",
        "45633996d9670b64abf77b941f021a0d88977eb1c0e77a67cf644df2e1bba7d1",
    ),
    "j": (
        "cbcca11",
        "5ecbe42857fff68252a0605c9b559daf2a9d4672824652489ed2eac64f3eded9",
    ),
    "k": (
        "f5f6792",
        "f7ee2f0b1cbe4864f7f6a0a5ec0c332f6eccbced52499748afc59b09ceb9a797",
    ),
    "l": (
        "f5f6792",
        "621967e8ba0eb197f41eec6a93f7a427088d5043e791a75925b505292f87bfa6",
    ),
    "m": ("live", "68eafdb596c86d10bf14fb05a8901a57c7c4e80cfcf074b4765f9a75e94e5280"),
    "n": ("live", "3790ab33b93f1913c14f83b07f0ec1011c8a90e3f8b64256d20c4ae6602baf46"),
}


def snapshot(rev):
    return FINAL if rev == "live" else ROOT / f"tests/archive/review-{rev}.py"


def score(rows, field):
    wrong = []
    extra = []
    for row in rows:
        if row[field] != row["expected"]:
            (extra if row[field] == "ask" else wrong).append(row["id"])
    error_off = sum(r[field] == "off" and r[field] != r["expected"] for r in rows)
    answered = sum(r[field] == r["expected"] != "ask" for r in rows)
    return dict(
        exact=len(rows) - len(wrong) - len(extra),
        wrong=wrong,
        extra=extra,
        wrongOff=error_off,
        wrongClock=len(wrong) - error_off,
        answered=answered,
    )


def readings(votes):
    return [[(x["raw"], x["choice"], x["finish"]) for x in v["passes"]] for v in votes]


def batch(name):
    folder = DATA / name
    revision, plan_sha = DESIGNS[name]
    assert digest(folder / "plan.json") == plan_sha
    key, plan = load(folder / "key.json"), load(folder / "plan.json")
    for stem in ("input", "key"):
        assert digest(folder / (stem + ".json")) == (
            plan.get(stem) or plan[stem + "Sha256"]
        )
    week, votes, first, proof = recorded(folder, snapshot(revision))
    assert len(key) == len(votes) == plan.get("cases", 24)
    assert set(key) == {a["id"] for a in week["activities"]}
    previous, _ = replay(snapshot(PUBLIC), week, votes)
    current, _ = replay(FINAL, week, votes)
    if name == "development":
        w, v, rerun, _ = recorded(DATA / "repeat", snapshot("558b91d"))
        assert w == week and readings(v) == readings(votes)
        assert all(
            row["decision"] == key[row["id"]]["expected"] for row in rerun["rows"]
        )
    if revision == "live":
        assert current == first
    rows = []
    for activity, v, old, trial, now in zip(
        week["activities"],
        votes,
        previous["rows"],
        first["rows"],
        current["rows"],
        strict=True,
    ):
        k = activity["id"]
        assert all(r["id"] == k for r in (v, old, trial, now))
        assert v["source"] == now["source"] == trial["source"] == old["source"]
        assert now["decision"] in v["choices"] or now["decision"] == "ask"
        if now["decision"] != "ask":
            assert now["decision"] in [r["choice"] for r in v["passes"]]
        if "attention" in now:
            assert v["source"] is not None and now["decision"] == "ask"
            assert (
                now["attention"]
                and now["attention"] in activity["notes"][v["source"]][1]
            )
        rows.append(
            dict(
                id=k,
                day=activity["day"],
                usual=activity["usual"],
                place=week["places"][activity["place"]],
                detail=now.get("checkedText"),
                quote=now.get("attention"),
                oldReason=old["reason"],
                topic=key[k]["topic"],
                notes=activity["notes"],
                source=v["source"],
                passes=[dict(raw=p["raw"], choice=p["choice"]) for p in v["passes"]],
                expected=key[k]["expected"],
                why=key[k].get("why", ""),
                old=old["decision"],
                first=trial["decision"],
                current=now["decision"],
                reason=now["reason"],
            )
        )
    fields = ("old", "first", "current")
    scores = {f: score(rows, f) for f in fields}
    counts = [(s["exact"], len(s["wrong"]), len(s["extra"])) for s in scores.values()]
    print(name, revision, "exact / unsupported decisions / extra questions", counts)
    return dict(
        name=name,
        trial="55b6401" if revision == "live" else revision,
        week=week["weekOf"],
        rows=rows,
        scores=scores,
        calls=sum(len(v["passes"]) for v in votes),
        elapsed=proof["elapsedMs"],
    )


def totals(label, rows):
    n = len(rows)
    want = Counter(row["expected"] for row in rows)
    asks = want["ask"]
    print(
        label,
        n,
        "notices, key asks",
        asks,
        "off",
        want["off"],
        "requires a clock",
        n - asks - want["off"],
    )
    for field in ("old", "first", "current"):
        s = score(rows, field)
        print(
            field,
            s["exact"],
            "exact,",
            s["wrongClock"],
            "wrong time,",
            s["wrongOff"],
            "wrong off,",
            len(s["extra"]),
            "extra questions,",
            s["answered"],
            "/",
            n - asks,
            "answered correctly",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    assert (
        digest(FINAL)
        == "f440b812ce109a04ae73debe3c1ddb7f4f676affec6746371e0504401b1601d8"
    ), "The final replay requires the frozen reviewer from 55b6401."
    print(
        "Same local readings per row. Columns: previous public reviewer, first trial, current replay."
    )
    sets = [batch(n) for n in DESIGNS]
    assert [entry["name"] for entry in sets[-2:]] == ["m", "n"]
    totals("A–L after development", [r for g in sets[1:-2] for r in g["rows"]])
    for g in sets[-2:]:
        assert len(g["rows"]) == 42
        totals(g["name"], g["rows"])
    held = [r for g in sets[-2:] for r in g["rows"]]
    totals("M + N", held)
    second = load(DATA / "second-reader.json")
    assert {k: v["expected"] for k, v in second.items()} == {
        r["id"]: r["expected"] for r in held
    }
    assert all(v["why"].strip() for v in second.values())
    # Preserve the paired changes, including every lost match.
    gains = [r["id"] for r in held if r["old"] != r["expected"] == r["current"]]
    losses = [r["id"] for r in held if r["old"] == r["expected"] != r["current"]]
    assert len(gains) == 14
    assert losses == ["m26", "m30", "m42", "n11", "n14", "n33"]
    assert all(r["current"] == "ask" for r in held if r["id"] in losses)
    print("Second reading of the key agrees on", len(held), "items.")
    print("Gains", *gains)
    print("Losses", *losses)
    demo = DATA / "demo"
    _, v, review, proof = recorded(demo, FINAL)
    assert [(r["id"], r["decision"]) for r in review["rows"]] == [
        ("stage", "ask"),
        ("swim", "17:05"),
        ("choir", "ask"),
        ("drawing", "off"),
        ("code", "ask"),
    ]
    assert review["rows"][-1]["window"] == ["16:15", "16:45"]
    page = (SITE.parent / "week.html").read_text(encoding="utf-8")
    embedded = json.loads(
        page.split('id="payload" type="application/json">')[1].split("</script>")[0]
    )
    assert embedded == dict(plan=review, votes=v, proof=proof)
    data = (
        json.dumps(sets, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    read = lambda name: (ROOT / "web" / name).read_text(encoding="utf-8")
    content = (
        read("scope.html")
        .replace("/* STYLE */", read("scope.css"))
        .replace("/* CLIENT */", read("guide.js") + "\n" + read("scope.js"))
        .replace("__DATA__", data)
    )
    if args.build:
        SITE.write_text(content, encoding="utf-8")
    assert SITE.read_text(encoding="utf-8") == content, "Rebuild with --build"
    print("All first trials, current replays and demo agree with the offline pages.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so the evidence checks are enabled.")
    main()
