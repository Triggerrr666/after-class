import json, unittest, sys, tempfile, csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "skill"))
from review import review, decide, clocks, gaps, neutral


def sample(text="Pickup at 15:10", a="15:10", b="15:10"):
    return decide(
        {"notes": [["club", text]], "usual": "15:20"},
        {"source": 0, "passes": [{"choice": a}, {"choice": b}]},
    )


class Review(unittest.TestCase):
    def test_spelling(self):
        self.assertEqual(clocks("9：03, 09:03, 12:42"), ["09:03", "12:42"])
        self.assertIsNone(clocks("12:03 to 12:99"))

    def test_negative(self):
        for t in [
            "Pickup at 18:99",
            "Pickup at 15:10 tomorrow",
            "15:10?",
            "有可能15:10",
            "请提前半小时来接",
            "3:10 pm",
            "星期四15:10",
            "取消了吗？",
        ]:
            self.assertEqual(sample(t)[0], "ask", t)

    def test_bad_vote(self):
        self.assertEqual(sample(a="15:00", b="15:00")[1], "unsupported")
        self.assertEqual(sample(b="15:00")[1], "split")
        self.assertEqual(sample(a=None)[1], "incomplete")
        self.assertEqual(sample("As usual", "15:20", "15:20")[0], "15:20")
        self.assertEqual(sample("15:10 pickup", "15:20", "15:20")[0], "ask")

    def test_explicit_role_for_a_single_time(self):
        for t in [
            "Doors open at 15:10.",
            "Check-in at 15:10.",
            "今天 15:10 入场。",
            "Do not pick up at 15:10.",
            "Please arrive at the new gate at 15:10.",
        ]:
            self.assertEqual(sample(t)[0], "ask", t)

    def test_range_or_correction(self):
        self.assertEqual(sample("Pick up between 15:10 and 15:40."), ("ask", "window"))
        self.assertEqual(sample("15:10–16:00 来接。"), ("ask", "window"))
        for t in [
            "Class is 15:10–16:00.",
            "Pick up between 15:10 and 13:15.",
            "Pick up 09:00–18:00.",
            "Pick up between 15:10 and 15:40 at the new gate.",
        ]:
            self.assertEqual(sample(t)[0], "ask")
            self.assertNotEqual(sample(t)[1], "window")
        text = "No pickup at 15:10. Please collect at 15:40 instead."
        self.assertEqual(sample(text)[0], "ask")
        self.assertEqual(sample(text, "15:40", "15:40")[0], "15:40")
        self.assertEqual(sample("Pickup changed from 15:40 to 15:10.")[0], "15:10")

    def test_origin(self):
        self.assertEqual(decide({"notes": [["group", "15:10"]]}, {})[1], "no_club")
        with self.assertRaises(ValueError):
            decide({"notes": [["club", "15:00"], ["club", "16:00"]]}, {"source": 0})

    def test_spreadsheet_text(self):
        self.assertEqual(neutral("  =1+1"), "'  =1+1")
        self.assertEqual(neutral("Violin"), "Violin")

    def test_whole_flow_with_constructed_votes(self):
        family = json.loads((BASE / "examples/week.json").read_text())
        truth = json.loads((BASE / "tests/answers.json").read_text())["week"]
        records = []
        for a in family["activities"]:
            idx = max((j for j, n in enumerate(a["notes"]) if n[0] == "club"), default=None)
            records.append(
                {
                    "source": idx,
                    "id": a["id"],
                    "passes": [{"choice": truth[a["id"]]}] * 2 if idx is not None else [],
                }
            )
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "dry.csv"
            plan = review(family, records, output)
            self.assertEqual({a["id"]: a["decision"] for a in plan["rows"]}, truth)
            self.assertEqual(
                plan["conflicts"],
                [{"first": "jazz", "next": "swim", "available": 10, "required": 25, "short": 15}],
            )
            with output.open() as f:
                self.assertEqual(len(list(csv.reader(f))), 13)
            plan["rows"][1]["adult"] = 1
            self.assertEqual(gaps(plan["rows"], plan["minutes"]), [])
            with self.assertRaises(ValueError):
                review(family, records[::-1], output)

    def test_adjacent_stops(self):
        a = {"id": "a", "day": 0, "adult": 0, "place": 0, "time": "10:00"}
        b = {**a, "id": "b", "place": 1, "time": "10:15"}
        self.assertEqual(gaps([a, b], [[5, 15], [30, 5]]), [])
        self.assertEqual(
            gaps([{**a, "place": 1}, {**b, "place": 0}], [[5, 15], [30, 5]])[0]["short"], 15
        )
        self.assertEqual(gaps([a, {**b, "time": "10:00"}], [[5, 15], [30, 5]])[0]["short"], 15)
        self.assertEqual(gaps([a, {**b, "day": 1}], [[5, 15], [30, 5]]), [])


if __name__ == "__main__":
    unittest.main()
