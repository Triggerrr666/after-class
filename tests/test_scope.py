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

    def test_unified_release_and_optional_extras(self):
        for t in (
            "今天不分班，16:50统一接人。",
            "这次不分组，请16:50来接。",
            "今天仅取消加练，请家长16:50来接。",
            "只取消家长会，16:50接孩子。",
        ):
            self.assertEqual(read(t, "16:50")[0], "16:50", t)
            self.assertEqual(read(t, "ask", "off")[0], "ask", t)
        for t in (
            "不分组，但仅限一年级16:50来接。",
            "只取消加练，请家长16:50来接。等老师批准。",
            "只取消加练，请家长16:50来接。地点改到西门。",
            "只取消加练，原定16:50来接，等新通知。",
        ):
            self.assertEqual(read(t, "16:50")[0], "ask", t)
        self.assertEqual(read("今天校车送到家，家长不用来接。", "off", "ask")[0], "off")
        self.assertEqual(
            read("今天校车可以送到家，家长不用来接。", "off", "ask")[0], "ask"
        )

    def test_ancillary_details_cannot_change_a_pickup(self):
        for t in (
            "Pickup at 16:30. Coaches will meet you at East Gate.",
            "今天16:30接孩子。老师在南门等大家。",
            "The coach says that pickup at 16:30 is wrong.",
            "请注意，16:30接人这个说法是错误的。",
        ):
            self.assertEqual(read(t, "16:30")[0], "ask", t)
        for t in (
            "Pickup now at North Gate; the hall closes 17:30.",
            "Pick up as usual. The coach leaves at 17:30.",
            "Please collect as usual. Hall closes 17:30.",
            "17:30 closes the booking period. Pickup as usual.",
        ):
            self.assertEqual(read(t, "16:00", "17:30")[0], "ask", t)
        for t in (
            "The usual place today.",
            "The usual classroom.",
            "Meet at the usual spot.",
            "Pickup at the usual place. Time to follow.",
            "今天接送地点不变。",
            "今天课照常，五点来接。",
        ):
            self.assertEqual(read(t, "16:00")[0], "ask", t)
        for t in (
            "Pickup moved to 16:30 from 16:00.",
            "Pickup changed from 16:00 to 16:30.",
            "Pickup time corrected. 16:30.",
            "Pickup at 16:30. Volunteers arrive at 15:30.",
        ):
            self.assertEqual(read(t, "16:30")[0], "16:30", t)
            self.assertEqual(read(t, "16:00")[0], "ask", t)
        for t in (
            "Choir is cancelled today; the children will watch a film in class instead.",
            "今天合唱排练取消，改为集体阅读。",
        ):
            self.assertEqual(read(t, "off", "off")[0], "ask", t)

    def test_explicit_replacements(self):
        self.assertEqual(read("来接的时间不是15:35，是15:10。", "15:10")[0], "15:10")
        self.assertEqual(
            read("上一条通知时间有误，今天15:10来接。", "15:10")[0], "15:10"
        )
        self.assertEqual(read("15:10来接这个时间有误。", "15:10")[0], "ask")
        for t, expected in (
            ("Staff use West Gate. Please collect at North Gate at 16:10.", "16:10"),
            ("Staff use West Gate. Collect at 16:10.", "ask"),
            (
                "Staff will meet you at West Gate. Collect at North Gate at 16:10.",
                "ask",
            ),
            (
                "Staff will use West Gate to bring students. Collect at North Gate at 16:10.",
                "ask",
            ),
        ):
            self.assertEqual(read(t, "16:10")[0], expected, t)

    def test_place_still_unsettled_beats_a_clear_time(self):
        for notice in (
            "The North Gate is still closed.",
            "We're checking where to meet.",
            "Roadworks by the gate today.",
            "北门修路，在哪儿碰面我再问问。",
            "现在不知道哪个门接人。",
            "校门口施工，接送点还在问。",
        ):
            for release in ("Pickup at 16:45.", "Collect between 16:30 and 17:00."):
                self.assertEqual(
                    read(release + " " + notice, "16:45"), ("ask", "place"), notice
                )
        self.assertEqual(
            read("Pickup 16:45 at North Gate. Staff use East Gate.", "16:45")[0],
            "16:45",
        )

    def test_activity_and_meeting_are_separate(self):
        for t in (
            "家长会取消，社团照常，请16:45来接。",
            "We won't have a snack break today. Collect your child at 16:45.",
        ):
            self.assertEqual(read(t, "16:45")[0], "16:45", t)
            self.assertEqual(read(t, "ask", "off")[0], "ask", t)
        for t in (
            "We've had to cancel our whole rehearsal.",
            "The van is bringing your child home. You can skip pickup.",
        ):
            self.assertEqual(read(t, "ask", "off")[0], "off", t)
        for t in (
            "The van can take your child home. You can skip pickup.",
            "You can skip pickup if the bus comes.",
            "You don't need to come to the parent meeting.",
        ):
            self.assertEqual(read(t, "ask", "off")[0], "ask", t)

    def test_an_off_vote_does_not_erase_a_competing_release(self):
        for t in (
            "No family pickup required. Update, please collect at 16:40.",
            "今天不用来接。更正，现在需要家长来。",
            "No pickup needed today. However, you must collect after the ceremony.",
        ):
            for votes in (("off", "off"), ("ask", "off")):
                self.assertEqual(read(t, *votes)[0], "ask", t)

    def test_event_end_and_later_handoff(self):
        for t in (
            "The lesson ends at 15:45. Please collect your child at 16:00.",
            "今天训练15:45结束。请16:00在北门接孩子。",
        ):
            self.assertEqual(read(t, "16:00")[0], "16:00")
            self.assertEqual(read(t, "15:45")[0], "ask")
        self.assertEqual(read("一场16:00接，另一场16:30接。", "16:00")[0], "ask")
        self.assertEqual(
            read("接送时间和地点不变，仍为16:00北门。", "16:00")[0], "16:00"
        )
        self.assertEqual(read("接送时间和地点不变，仍为16:40北门。", "16:40")[0], "ask")

    def test_places_and_session_only_changes(self):
        for name, label in (
            ("Library", "图书馆"),
            ("图书馆", "Library"),
            ("体育馆", "Gym"),
        ):
            t = f"Pick up at {label} at 17:05."
            self.assertEqual(read(t, "17:05", place=name)[0], "17:05")
            self.assertEqual(read(t, "17:05", place="West Gate")[0], "ask")
        self.assertEqual(
            read("Pickup at another library at 17:05.", "17:05", place="Library")[0],
            "ask",
        )
        self.assertEqual(
            read("去图书馆分馆17:05接孩子。", "17:05", place="Library")[0], "ask"
        )
        for t in (
            "今天的排练因礼堂维修取消，下周三恢复。",
            "今天社团课取消，补课时间另行通知。",
            "操场积水，今天的足球课取消，不用跑来接。",
        ):
            self.assertEqual(read(t, "off", "ask")[0], "off", t)
        for t in (
            "今天的排练因礼堂维修可能取消。",
            "今天一年级的课取消，补课时间另行通知。",
            "今天课取消，改为棋艺比赛。",
        ):
            self.assertEqual(read(t, "off", "off")[0], "ask", t)

    def test_separate_logistics(self):
        for t in (
            "The book swap starts at 16:10. Come for pickup at 17:05.",
            "Collect your child at 17:05. We'll share the photos later.",
        ):
            self.assertEqual(read(t, "17:05")[0], "17:05", t)
            self.assertEqual(read(t, "16:10")[0], "ask", t)
        note = "Practice is on, but the school bus will take all children home. No family pickup needed."
        self.assertEqual(read(note, "ask", "off")[0], "off")
        self.assertEqual(read(note.replace("all", "some"), "ask", "off")[0], "ask")

    def test_secondary_clause_keeps_context(self):
        for note, choice in (
            ("今天下午老师3:00到，请家长4:30来接。", "04:30"),
            (
                "This afternoon staff arrive at 3:00. Please collect your child at 4:30.",
                "04:30",
            ),
            ("Please collect your child at 4:30 p. m.", "04:30"),
            ("Please collect your child at 16:10, or meet staff at 16:40.", "16:10"),
            ("请家长16:10来接，老师说17:00才放学。", "16:10"),
            ("Please collect your child at 16:10. Staff update: 17:10.", "16:10"),
            (
                "Please collect your child at 16:10. Staff meeting at 16:40. Pickup subject to approval.",
                "16:10",
            ),
            (
                "Please collect your child at 16:10. Photos at 16:40. Use the East Gate.",
                "16:10",
            ),
            ("Please collect your child at 16:10. Group A photos at 15:00.", "16:10"),
            ("Please collect your child at 16:10. Photos at 15:00 tomorrow.", "16:10"),
        ):
            self.assertEqual(read(note, choice, choice)[0], "ask", note)
        for note in (
            "Please pick up as usual. Correction from staff: 17:10.",
            "照常接孩子。老师更正：17:10。",
        ):
            self.assertEqual(read(note, "16:00", "17:10")[0], "ask", note)

    def test_specific_handoff(self):
        for note in (
            "Photos at 15:45. Please collect your child at 16:10.",
            "Staff arrive at 15:45. Please collect your child at 16:10.",
            "Any questions? Please collect your child at 16:10.",
            "今天15:45合影，家长请16:10接孩子。",
        ):
            self.assertEqual(read(note, "16:10")[0], "16:10", note)
            for votes in (
                ("off", "off"),
                ("15:45",),
                ("ask", "16:10"),
                ("16:10", "15:45"),
            ):
                self.assertEqual(read(note, *votes)[0], "ask", note)
        self.assertEqual(
            read("Photos at 15:45. Please collect your child at 16:10.", "16:10")[1],
            "focused",
        )

    def test_negative_handoff(self):
        for text in (
            "Don't collect your child at 16:10. Photos finish at 17:10.",
            "Do not pick up your child at 16:10.",
            "Please don’t pick your child up at 16:10.",
            "别在16:10接孩子，老师17:10拍照。",
            "请勿在16:10接孩子。",
        ):
            self.assertEqual(read(text, "16:10", "16:10")[0], "ask", text)
        for text in (
            "Don't forget to collect your child at 16:10.",
            "别忘了16:10接孩子。",
        ):
            self.assertEqual(read(text, "16:10")[0], "16:10", text)

    def test_cancellation_does_not_override_an_imperative(self):
        for text in (
            "Practice has not been called off!",
            "Choir hasn't been cancelled.",
            "今天训练未取消。",
            "今天没有课间休息。",
            "今天不会停课。",
            "Practice has been cancelled. Please pick up your child immediately.",
            "今天训练取消，请马上来接孩子。",
            "No pickup needed. Please collect your child.",
            "今天不用来接。请立即来接。",
        ):
            for votes in (("off", "off"), ("off", "ask")):
                self.assertEqual(read(text, *votes)[0], "ask", text)
        for text in (
            "Practice has been called off!",
            "今天没有课。",
            "今天的足球课取消，不用跑来接。",
            "No family pickup required.",
        ):
            self.assertEqual(read(text, "off", "off")[0], "off", text)

    def test_item_is_not_a_child(self):
        for pickup in (
            "Please collect your child’s artwork",
            "Please pick up the keys",
            "Please collect the parcel",
            "Please pick up your child's folder",
        ):
            for end in (".", ". Any questions?"):
                note = pickup + " at 16:10" + end
                self.assertEqual(read(note, "16:10", "16:10")[0], "ask", note)
        for pickup in (
            "Please collect your child",
            "Please pick up",
            "Please pick your child up",
        ):
            self.assertEqual(
                read(pickup + " at 16:10. Any questions?", "16:10")[0], "16:10", pickup
            )

    def test_no_hidden_confirmation_or_invented_quote(self):
        from tempfile import TemporaryDirectory
        from review import review

        message = "The parent meeting is cancelled. Children still have practice."
        a = dict(
            id="x",
            name="Theatre",
            place=0,
            adult=0,
            day=0,
            usual="16:00",
            notes=[
                ["club", "Pickup at 16:00."],
                ["club", message],
                ["group", "Cancelled?"],
            ],
            held=True,
            reply=True,
            replyFromHold=True,
            approved=True,
            checkedText="Do not ask",
            attention="<b>fake</b>",
            sequence=["13:00", "14:00"],
            window=["14:00", "15:00"],
        )
        week = dict(
            weekOf="2027-01-11",
            minutes=[[5]],
            places=["North Gate"],
            adults=["Alex"],
            activities=[a],
        )
        votes = [dict(id="x", source=1, passes=[dict(choice="off")] * 2)]
        with TemporaryDirectory() as d:
            row = review(week, votes, Path(d) / "a.csv")["rows"][0]
            self.assertEqual(row["decision"], "ask")
            self.assertTrue(row["attention"] and row["attention"] in message)
            for name in (
                "held",
                "reply",
                "replyFromHold",
                "approved",
                "window",
                "checkedText",
                "sequence",
            ):
                self.assertNotIn(name, row)
            a["notes"][1][1] = (
                "Practice ends at 17:15, pickup from North Gate at 17:00."
            )
            conflict = review(week, votes, Path(d) / "contrast.csv")["rows"][0]
            self.assertEqual(conflict["decision"], "ask")
            self.assertEqual(conflict["sequence"], ["17:00", "17:15"])
            a["notes"] = [["group", "Off."]]
            row = review(
                week, [dict(id="x", source=None, passes=[])], Path(d) / "b.csv"
            )["rows"][0]
            self.assertNotIn("attention", row)

    def test_clock_changes_do_not_break_vetoes(self):
        # Synthetic votes test the reviewer alone. Each time is a fresh input.
        for minute in range(0, 60, 7):
            time = f"17:{minute:02}"
            clear = f"Photos at 15:45. Please collect your child at {time}."
            self.assertEqual(read(clear, time)[0], time)
            for caution in (
                " If the coach approves.",
                " Groups A and B only.",
                " Pickup at the East Gate.",
                " Time to be confirmed.",
                " Please collect your child at 18:10 instead.",
            ):
                self.assertEqual(read(clear + caution, time)[0], "ask", clear + caution)

    def test_short_context_lines(self):
        for note in (
            "Soloists: pickup at 16:30.",
            "Only soloists should be collected at 16:30.",
            "Please collect your child at 16:30. The older kids stay.",
            "Pickup at 16:30. Only if we get approval.",
            "Pick up at 16:30. We cannot confirm the arrangements.",
            "Please wait until our next message. Pickup 16:30.",
            "Pickup at 16:30\nNever mind. Time uncertain.",
            "Pickup is at 16:30. Your child is on a waiting list.",
            "Pickup could be 16:30, replacing 17:00.",
            "Please collect your child at 16:30. Soloists 17:30.",
            "Please collect your child at 16:30. This could change.",
            "Children will be released to their families at 16:30 if approved.",
            "家长16:30来接。独唱的同学17:30。",
            "今天16:30家长来接。还不一定。",
            "今天16:30来接。只针对演出的孩子。",
            "参加试训的孩子16:30来接。",
            "今天16:30接。\n还在排队，有名额就不必来了。",
            "请周五前交回执。家长16:30来接孩子。老师改时间了。",
        ):
            self.assertEqual(read(note, "16:30")[0], "ask", note)
        for note in (
            "Please return costume forms by Friday. Pick your child up at 16:30. Teachers meet at 15:00.",
            "请周五前交回执。\n家长16:30来接孩子。\n老师15:00开会。",
            "Hi all!\nPick your child up at 16:30.",
            "Parents may come to watch at 15:30. Please pick up at 16:30.",
            "All children can be picked up at 16:30.",
            "Children will be released to their families at 16:30.",
            "Doors open at 15:45. Meet your child at 16:30.",
            "Parents can come in to watch at 15:30. Children will be released to their families at 16:30.",
        ):
            self.assertEqual(read(note, "16:30")[0], "16:30", note)
            self.assertEqual(read(note, "15:30")[0], "ask", note)

    def test_immediate_and_optional_rides(self):
        for note in (
            "Practice is cancelled. Come to the school now.",
            "Practice cancelled. Collect your child right away.",
            "训练取消，请尽快赶到学校。",
            "训练取消，立即来接。",
        ):
            self.assertEqual(read(note, "off", "off"), ("ask", "urgent"), note)
        for note in (
            "Please collect at 16:30. You can also put your child on the bus.",
            "16:30来接。今天也可坐校车。",
            "Pick up at 16:30. It changed.",
        ):
            self.assertEqual(read(note, "16:30")[0], "ask", note)

    def test_weekday_matrix(self):
        en = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
        zh = list("一二三四五六日")
        for day in range(7):
            for mentioned in range(7):
                for text in [
                    en[mentioned] + " pickup at 16:30.",
                    "本周" + zh[mentioned] + "家长16:30来接孩子。",
                    "星期" + zh[mentioned] + "16:30来接。",
                    "礼拜" + zh[mentioned] + "家长16:30来接。",
                ]:
                    result = decide(
                        {"notes": [["club", text]], "day": day, "usual": "16:00"},
                        {"source": 0, "passes": [{"choice": "16:30"}]},
                        "North Gate",
                    )
                    self.assertEqual(
                        result[0], "16:30" if day == mentioned else "ask", text
                    )
                for text in [
                    f"Next {en[mentioned]} pickup at 16:30.",
                    f"Last {en[mentioned]} pickup at 16:30.",
                    f"{en[mentioned]}, April 19, pickup at 16:30.",
                    f"19 April, {en[mentioned]} pickup at 16:30.",
                    f"{en[mentioned]} 2027-05-24 pickup at 16:30.",
                    "下周" + zh[mentioned] + "16:30来接。",
                    "上个星期" + zh[mentioned] + "16:30来接。",
                    "3月10号周" + zh[mentioned] + "16:30来接。",
                ]:
                    self.assertEqual(
                        decide(
                            {"notes": [["club", text]], "day": day, "usual": "16:00"},
                            {"source": 0, "passes": [{"choice": "16:30"}]},
                            "North Gate",
                        )[0],
                        "ask",
                        text,
                    )
        self.assertEqual(read("Tuesday pickup at 16:30.", "16:30")[0], "ask")
        for note in (
            "Tuesday pickup at 16:30. Friday instead.",
            "这周二16:30接。下周二也是。",
        ):
            self.assertEqual(
                decide(
                    {"notes": [["club", note]], "day": 1, "usual": "16:00"},
                    {"source": 0, "passes": [{"choice": "16:30"}]},
                    "North Gate",
                )[0],
                "ask",
                note,
            )

    def test_earlier_release_is_ambiguous(self):
        for n in (
            "Robotics ends at 17:15. Pick up your child at 17:00.",
            "今天17:15放学，家长17:00来接孩子。",
            "Please collect at 17:00. Art finishes at 17:15.",
        ):
            self.assertEqual(read(n, "17:00"), ("ask", "sequence"), n)
            self.assertEqual(read(n, "17:15")[0], "ask", n)
        for time in ("16:45", "17:00"):
            self.assertEqual(
                read(f"Practice ends at {time}, pickup at 17:00.", "17:00")[0], "17:00"
            )
