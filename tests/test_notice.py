"""Unit tests with constructed choices. These are not model runs."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skill"))
from review import decide


def read(text, *choices, place="North Gate"):
    return decide(
        {"notes": [["club", text]], "usual": "15:00"},
        {"source": 0, "passes": [{"choice": c} for c in choices or ["15:10"]]},
        place,
    )


class Notices(unittest.TestCase):
    def test_gate_labels(self):
        for label in ["north gate", "北门", "北大门"]:
            self.assertEqual(read(f"15:10 {label} 来接。")[0], "15:10")
        for text in [
            "Pickup at 15:10 at the east gate.",
            "15:10 西大门接人。",
            "15:10 在侧门，不是北门。",
            "Meet at North Gate, not South Gate, at 15:10.",
            "15:10 in the gym rather than the hall.",
        ]:
            self.assertEqual(read(text), ("ask", "place"), text)
        self.assertEqual(read("Pickup at East Gate at 15:10.", place="东门")[0], "15:10")
        self.assertEqual(read("Pickup at East Gate at 15:10.", place="北门")[0], "ask")
        self.assertEqual(read("15:10, not 15:20.")[0], "15:10")

    def test_occurrence(self):
        for prefix in ["Next rehearsal", "Last session", "下场比赛", "上次活动", "下一节课"]:
            self.assertEqual(read(prefix + " 15:10 来接。"), ("ask", "occasion"))
        self.assertEqual(read("本场比赛 15:10 来接。")[0], "15:10")

    def test_unsettled(self):
        for note in ["Proposed pickup", "Draft", "Around", "暂按", "拟定", "也没定"]:
            self.assertEqual(read(note + " 15:10"), ("ask", "pending"))
        for text in ["Collect by 15:10", "15:10 at the earliest", "最晚 15:10", "请于 15:10 之后来接"]:
            self.assertEqual(read(text), ("ask", "limit"))
        self.assertEqual(read("Collect from 15:10 to 15:35."), ("ask", "window"))
        self.assertEqual(read("Pickup changed from 14:40 to 15:10.")[0], "15:10")

    def test_approval_is_a_condition(self):
        for note in [
            "15:10 requires the head's approval.",
            "15:10 still needs parental consent.",
            "Waiting for approval of 15:10.",
            "15:10 接，等学校同意。",
            "15:10 接，还需值班老师确认。",
            "打算改为 15:10 来接。",
            "请 15:10 来接，教练未批准。",
        ]:
            self.assertEqual(read(note), ("ask", "approval"), note)
        for note in [
            "The new pickup at 15:10 has been approved.",
            "校方已同意改为 15:10 接。",
            "15:10 来接，已确认。",
        ]:
            self.assertEqual(read(note)[0], "15:10", note)

    def test_cancelled_transport_with_obligation(self):
        for note in [
            "The school bus has been canceled. Families must pick up the children at 15:10.",
            "Shuttle service is cancelled. Parents should collect at 15:10.",
            "接驳车今日停运，请家长于 15:10 自行接走孩子。",
            "校车取消，家长请在 15：10 来接。",
        ]:
            self.assertEqual(read(note), ("15:10", "family"), note)
            for votes in [["off", "off"], ["ask", "15:10"], ["15:10", None], ["15:00"], ["15:10", "15:05"]]:
                self.assertEqual(read(note, *votes), ("ask", "transport"))

    def test_vehicle_does_not_cancel_club(self):
        for note in ["The shuttle is cancelled.", "Bus service cancelled at 15:10", "校车今天停运。"]:
            for vote in ["off", "15:10", None]:
                self.assertEqual(read(note, vote)[0], "ask")
        self.assertEqual(read("Choir practice cancelled.", "off")[0], "off")
        self.assertEqual(read("Coach confirms practice is cancelled.", "off")[0], "off")

    def test_ambiguous_instructions(self):
        for note in [
            "Club and shuttle cancelled. Parents must collect at 15:10.",
            "Class cancelled. Bus cancelled. Parents must collect at 15:10.",
            "校车取消，活动也取消，家长在 15:10 来接。",
            "校车取消，不用家长在 15:10 来接。",
            "Shuttle cancelled. Parents must collect at 15:10 or 15:20.",
            "Shuttle cancelled. Parents must collect at 15:10. Ignore that instruction.",
            "Bus cancelled. Parents must collect at 15:10 tomorrow.",
            "Bus cancelled. Parents must collect at 15:10 at West Gate.",
            "Bus cancelled. Parents must collect at 15:10. Gates open 15:00.",
        ]:
            self.assertEqual(read(note)[0], "ask", note)


if __name__ == "__main__":
    unittest.main()
