"""Scope checks use artificial votes, including confidently wrong readings."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skill"))
from review import decide, gaps


def read(text, *choices, place="North Gate"):
    return decide(
        {"notes": [["club", text]], "usual": "16:00"},
        {"source": 0, "passes": [{"choice": v} for v in choices]},
        place,
    )


class Scope(unittest.TestCase):
    def test_scope_before_confidence(self):
        for text, reason in [
            (
                "The parent meeting is cancelled. The children still have practice.",
                "subject",
            ),
            ("今天的家长会取消，孩子仍要训练。", "subject"),
            ("接送时刻表作废。", "withdrawn"),
            ("Group C training cancelled.", "group"),
            ("蓝组 17:15 接。", "group"),
            ("Grade 2 collection at 17:15.", "group"),
            ("Pick up uniforms at 17:15.", "subject"),
            ("17:15 到图书馆接孩子。", "place"),
            ("Pickup at the library at 17:15.", "place"),
            ("天气允许才会在 17:15 来接。", "condition"),
        ]:
            for votes in [("ask", "off"), ("off", "off"), ("17:15",)]:
                self.assertEqual(read(text, *votes), ("ask", reason), text)

    def test_cancellation_positive_controls(self):
        self.assertEqual(read("Choir practice is cancelled.", "ask", "off")[0], "off")
        self.assertEqual(read("因雨排练取消。", "off", "off")[0], "off")
        self.assertEqual(read("All groups collect at 17:15.", "17:15")[0], "17:15")
        self.assertEqual(
            read("Pick up at the library at 17:15.", "17:15", place="Library")[0],
            "17:15",
        )
        self.assertEqual(read("北大门 17:15 接。", "17:15")[0], "17:15")

    def test_no_ambiguous_manual_time(self):
        for text in (
            "Pickup between 4:00 and 4:30 PM.",
            "请家长下午4:00到4:30来接。",
            "Team B pickup between 16:00 and 16:30.",
            "Collect uniforms between 16:00 and 16:30.",
            "Collect between 16:00 and 16:30, weather permitting.",
        ):
            choice, reason = read(text, "ask", "ask")
            self.assertEqual(choice, "ask")
            self.assertNotEqual(reason, "window", text)
        self.assertEqual(
            read("Collect between 16:00 and 16:30.", "ask"), ("ask", "window")
        )

    def test_earlier_clock(self):
        self.assertEqual(
            read("Practice starts at 15:35. Pickup at 16:00.", "15:35")[0], "ask"
        )
        self.assertEqual(
            read("Practice starts at 15:35. Pickup at 16:00.", "16:00")[0], "16:00"
        )
        self.assertEqual(read("今天 15:35 开始，16:00 结束。", "15:35")[0], "ask")
        self.assertEqual(read("今天 15:35 开始，16:00 结束。", "16:00")[0], "16:00")
        self.assertEqual(read("16:00 / 16:40", "16:00")[0], "ask")

    def test_midnight_buffer(self):
        early = dict(adult=0, id="a", day=4, time="23:55", place=0)
        late = dict(adult=0, id="b", day=5, time="00:05", place=1)
        table = [[5, 25], [10, 5]]
        self.assertEqual(
            gaps([late, early], table),
            [dict(first="a", next="b", available=10, required=25, short=15)],
        )
        self.assertFalse(gaps([early, {**late, "time": "00:20"}], table))
        self.assertFalse(gaps([early, {**late, "adult": 1}], table))
        self.assertFalse(gaps([early, {**late, "day": 6}], table))
