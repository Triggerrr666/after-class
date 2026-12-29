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

    def test_scope_across_sentences(self):
        for t, place in (
            ("17:15 在西门接人。", "Library"),
            ("Main Gate pickup at 17:15.", "Pool"),
            ("上课地点改到东校区。17:15来接。", "北门"),
            ("The bus departs at 17:15.", "North Gate"),
            ("School fair at 17:15 today.", "North Gate"),
            ("Athletes arrive at 17:15, practice ends at 18:10.", "North Gate"),
            ("Warm-up 17:15, match ends 18:20.", "North Gate"),
        ):
            self.assertEqual(read(t, "17:15", place=place)[0], "ask", t)
        for votes in [("off", "off"), ("off", "ask"), ("off", None)]:
            self.assertEqual(
                read("The additional session is cancelled. Pickup as usual.", *votes)[
                    0
                ],
                "ask",
            )
        self.assertEqual(read("Kids arrive 15:00, finish 17:00.", "17:00")[0], "17:00")

    def test_scoped_window(self):
        from review import inspect_notice

        for note in (
            "Staff arrive at 15:00. Please collect between 16:15 and 16:45.",
            "志愿者15:10到场。请家长16:15到16:45来接。",
        ):
            result = inspect_notice(
                {"notes": [["club", note]], "usual": "16:00"},
                {"source": 0, "passes": [{"choice": "ask"}] * 2},
                "North Gate",
            )
            self.assertEqual(result[:2], ("ask", "window"))
            self.assertNotIn("15:", result[2])
            self.assertEqual(result[3], ["16:15", "16:45"])
        for t in (
            "Collect between 4:00 and 4:30 this afternoon.",
            "Collect between 4:00 and 4:30 p. m.",
        ):
            self.assertEqual(read(t, "ask", "ask"), ("ask", "outside"))

    def test_additional_sources_are_not_pickups(self):
        for t in (
            "A lost water bottle can be collected at 16:35.",
            "遗失物品请家长于16:35来认领。接娃时间不变。",
            "Students with a permit can walk. All others collect at 16:35.",
            "第一场16:35接，第二场16:58接。请看分场表。",
            "今天16:35领取队服，结束时间未定。",
        ):
            self.assertEqual(read(t, "16:35")[0], "ask", t)
        for t in (
            "Please send us the form by 16:10. Please pick up your child at 17:00.",
            "Pack a snack for today. Pickup is at 17:00.",
            "来取道具的家长15:00到场。今天17:00来接孩子。",
        ):
            self.assertEqual(read(t, "17:00")[0], "17:00", t)

    def test_non_driving_arrangements(self):
        for t in (
            "Our club will not meet today.",
            "No adult pickup today.",
            "今天没有课。",
            "今天家长不必来接孩子。",
        ):
            self.assertEqual(read(t, "ask", "off")[0], "off", t)
        for t in (
            "The shuttle has been cancelled.",
            "The parent meeting is cancelled.",
            "Club cancelled?",
            "今天的校车取消，等新通知。",
        ):
            self.assertEqual(read(t, "off", "off")[0], "ask", t)

    def test_age_is_not_known(self):
        for t in (
            "Practice called off for the under-10s only.",
            "The U12’s club is cancelled.",
            "Collection for 9-year-olds at 16:40.",
            "八岁以上今天不用来接。",
            "未满10周岁的孩子在北门16:40接。",
        ):
            for votes in (("ask", "off"), ("16:40",)):
                self.assertEqual(read(t, *votes), ("ask", "group"), t)

    def test_only_a_confirmed_ride_home_can_remove_trip(self):
        for t in (
            "Children will go home by school bus. No family pickup.",
            "校车统一送回家，家长不用来接。",
        ):
            self.assertEqual(read(t, "ask", "off"), ("off", "cancelled"), t)
            self.assertEqual(read(t, "16:00")[0], "ask", t)
        for t in (
            "Some children travel home by bus. No family pickup.",
            "Children can ride home on the bus. No family pickup.",
            "The bus was cancelled. All families should ignore the no pickup required notice.",
            "校车无法把孩子送回家。请忽略不用来接。",
        ):
            self.assertEqual(read(t, "ask", "off")[0], "ask", t)
