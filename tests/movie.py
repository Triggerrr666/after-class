"""Check the saved recording, then build or verify the bilingual player.

The recording is a fresh run using the demo's input. The editor loaded the
week before the first relevant frame. Trim its 0.8 s startup and stop at 56 s.
"""

import argparse
import json
from notices import ROOT, digest, load, recorded
from scope import DATA, FINAL, readings

SOURCE = ROOT / "data/recording"
SITE = ROOT / "docs/scope"
PIN = {
    "reply.mp4": "dded573647a8d8c3a03041c1fcc3fceb9f6a42a2f335f76b5c0ea592da4068ef",
    "reply-poster.png": "d9358d78269811ec895f5a5f725df1aca9ba3ef8084bd903ae33b020a121441c",
}


def vtt(t):
    ms = round(t * 1000)
    return f"00:00:{ms // 1000:02}.{ms % 1000:03}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    for file, sha in PIN.items():
        assert digest(SITE / file) == sha
    week, votes, review, proof = recorded(SOURCE, FINAL)
    demo_week, demo_votes, demo_review, _ = recorded(DATA / "demo", FINAL)
    assert week == demo_week and review == demo_review
    assert readings(votes) == readings(demo_votes)
    assert sum(len(v["passes"]) for v in votes) == 8 and proof["reused"] == 0
    assert proof["elapsedMs"] == 2971
    repeat, other_votes, other_review, _ = recorded(SOURCE / "repeat", FINAL)
    assert repeat == week and other_review == review
    assert readings(other_votes) == readings(votes)
    assert all("16:55" not in json.dumps(v) for v in (week, votes, review))
    assert votes[0]["id"] == "stage"
    assert [x["raw"] for x in votes[0]["passes"]] == ["ask", "off"]
    cues = load(SOURCE / "cues.json")
    assert [c[3] for c in cues if c[3]] == [
        "notice",
        "local",
        "readings",
        "reply",
        "conflict",
        "review",
        "calendar",
    ]
    for i, item in enumerate(cues):
        item[0] = max(0, round(item[0] - 0.8, 3))
        assert (not i or cues[i - 1][0] < item[0]) and item[0] < 56
        assert item[1].strip() and item[2].strip()
    html = (ROOT / "web/reply.html").read_text(encoding="utf-8")
    assert html.count("__CUES__") == 1
    data = json.dumps(cues, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    files = {"reply.html": html.replace("__CUES__", data)}
    for j, lang in enumerate(("en", "zh"), 1):
        track = "WEBVTT\n\n"
        for i, cue in enumerate(cues):
            stop = cues[i + 1][0] if i + 1 < len(cues) else 56
            track += vtt(cue[0]) + " --> " + vtt(stop) + "\n" + cue[j] + "\n\n"
        files[f"reply-{lang}.vtt"] = track.rstrip() + "\n"
    for name, text in files.items():
        file = SITE / name
        if args.build:
            file.write_text(text, encoding="utf-8")
        assert file.read_text(encoding="utf-8") == text, "Rebuild with --build"
    print(
        "Recording matches the demo, 8 actual calls, 7 chapters and",
        len(cues),
        "bilingual cues.",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so the evidence checks are enabled.")
    main()
