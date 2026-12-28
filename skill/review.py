"""After Class. Only the explicitly authorized structured skill creates the handoff ledger."""

import csv
import re
from datetime import date, timedelta
from pathlib import Path

CLOCK = r"(?<![0-9])([0-9]{1,2})[:：]([0-9]{2})(?![0-9])"
OTHER_DAY = re.compile(
    r"\b(?:tomorrow|yesterday|next week|(?:mon|tue|wednes|thurs|fri|satur|sun)day|\d{1,2}[/.-]\d{1,2})\b|明天|昨天|后天|下周|下星期|星期[一二三四五六日天]|周[一二三四五六日天]|\d+月\d+日",
    re.I,
)
UNCERTAIN = re.compile(
    r"[?？]|\b(?:unconfirmed|tentative(?:ly)?|might|maybe|possibly|pending|TBC|TBD|to be confirmed|if|awaiting|not yet|either|or|up in the air)\b|也许|可能|未定|还没|待定|等通知|尚未|暂定|或者|待确认|再通知",
    re.I,
)
NORMAL = re.compile(
    r"\b(?:usual|same time|normal time|unchanged|on schedule|regular time|no change)\b|不变|照常|原时间|老时间|按原计划|[按照]原来?的?时间",
    re.I,
)
NEW_PLACE = re.compile(
    r"\b(?:new|different|alternate|alternative|replacement)\s+(?:[a-z-]+\s+)?(?:gate|room|entrance|exit|hall|address|location|point|venue|site)\b"
    r"|\b(?:location|venue|gate|pickup point|meeting point|pickup|pick-up)\b[^.;!?\n]{0,20}\b(?:changed|moved|relocated) to (?![0-9])"
    r"|\b(?:use|meet at|collect at)\b[^.;!?\n]{0,24}\b(?:gate|entrance|hall|gym|room|door)\b\s+instead\b"
    r"|(?:场地|地点|位置|出口|校门|大门|接送点|地址|场馆|集合点).{0,6}(?:换|改|调整|变更|转移)"
    r"|(?:改到|换到|改去|移至|改在|变更为).{0,10}(?:门|馆|楼|广场|中心|校区|校外|教室)",
    re.I,
)
START_ONLY = re.compile(
    r"\b(?:doors? open|registration|arrival|drop[- ]?off|kick[- ]?off|starts?|begins?|check[- ]?in|warm[- ]?up)\b"
    r"|(?:开门|集合|开场|签到|报到|上课|开始|入场|开赛|热身)",
    re.I,
)
PICKUP_LATER = re.compile(
    r"\b(?:pickup|pick-up|collection|finish|end)(?: time)?\b.{0,44}(?:will follow|separately|not confirmed|unknown|undecided)"
    r"|\b(?:will|we['’]ll)\b.{0,24}(?:text|send|announce|confirm).{0,26}(?:later|separately|when)"
    r"|另行通知|另行确认|稍后通知|另行公布|还不清楚|以通知为准|还未确定",
    re.I,
)
SPAN = r"[0-9]{1,2}[:：][0-9]{2}"
WINDOW = re.compile(
    rf"\bbetween\s+{SPAN}\s+and\s+{SPAN}|{SPAN}\s*(?:[-–—~～至]|to|through|到)\s*{SPAN}", re.I
)
PICKUP_WORD = re.compile(r"\b(?:pick[- ]?up|collect|collection)\b|接人|接走|来接|接孩子|接送", re.I)


def explicit_window(text, slots):
    # Only allow the human chooser for a single, ordered, same-day pickup window.
    # Ranges describing the duration of a class or a time change are ambiguous.
    if not slots or len(slots) != 2 or slots[0] >= slots[1] or hm(slots[1]) - hm(slots[0]) > 180:
        return False
    if len(re.findall(CLOCK, text)) != 2 or not PICKUP_WORD.search(text):
        return False
    if START_ONLY.search(text) or re.search(
        r"\b(?:instead|changed?|moved?|rescheduled|cancelled|canceled|not|no)\b|改|调整|取消|不要|不再|不是|原定|推迟|提前",
        text,
        re.I,
    ):
        return False
    return bool(WINDOW.search(text))


def ruled_out(text, value):
    spelling = r"0?" + str(int(value[:2])) + r"[:：]" + value[3:]
    rejection = (
        r"(?:\bnot\b|\bnever\b|\binstead of\b|\bno\b|不是|并非|不要|不用|请勿)"
        r"\s*(?:(?:pick[- ]?up|collect|arrive|come|meet)\s*)?(?:at\s*|在\s*)?"
    )
    return bool(re.search(rejection + spelling + r"(?!\d)", text, re.I))


UNSUPPORTED = re.compile(
    r"\b(?:\d{1,2}(?::\d{2})?\s*(?:a\.?m|p\.?m)\.?|earlier|later|minutes?|hour[s]?|different venue|new venue|moved to room)\b|提前\s*[零一二三四五六七八九十两半\d]|延后\s*[零一二三四五六七八九十两半\d]|换场|改地点|改地址|分钟|半小时|点半|一刻钟",
    re.I,
)


def hm(s):
    return int(s[:2]) * 60 + int(s[3:])


def clocks(text):
    seen = []
    for h, m in re.findall(CLOCK, text):
        if int(h) > 23 or int(m) > 59:
            return None
        t = f"{int(h):02}:{m}"
        if t not in seen:
            seen.append(t)
    return seen


def decide(activity, record):
    idx = next(
        (i for i in reversed(range(len(activity["notes"]))) if activity["notes"][i][0] == "club"),
        None,
    )
    if idx is None:
        return "ask", "no_club"
    if record["source"] != idx:
        raise ValueError("Mismatched source")
    text = activity["notes"][idx][1]
    slots = clocks(text)
    if slots is None:
        return "ask", "bad_clock"
    if NEW_PLACE.search(text):
        return "ask", "place"
    if OTHER_DAY.search(text) or UNSUPPORTED.search(text):
        return "ask", "outside"
    if UNCERTAIN.search(text) or PICKUP_LATER.search(text):
        return "ask", "pending"
    if WINDOW.search(text) and not re.search(r"改|调整|moved|changed|rescheduled", text, re.I):
        return "ask", "window" if explicit_window(text, slots) else "interval"
    if len(slots) == 1 and START_ONLY.search(text):
        return "ask", "start_only"
    votes = [r.get("choice") for r in record["passes"]]
    if not votes or len(votes) > 2:
        return "ask", "incomplete"
    # A repeated off vote alone must never remove an appointment.
    negative = re.search(
        r"\b(?:not|never|isn['’]t|wasn['’]t|no longer)\s+(?:been\s+)?cancel|没有取消|没取消|不取消|并未取消|取消了?提前",
        text,
        re.I,
    )
    cancel = re.search(
        r"\bcancel(?:led|ed)\b|\bno (?:pickup|pick-up|rehearsal|practice|session|class)\b|\b(?:meeting|practice|class|session) is off\b|取消|不用来接|停课",
        text,
        re.I,
    )
    # "No pickup at 16:40" can revoke a time without cancelling the activity.
    if (
        cancel
        and not negative
        and not re.search(r"\bno pick[- ]?up\s+(?:at\s+)?" + SPAN, text, re.I)
    ):
        if "off" in votes and all(v in ("off", "ask", None) for v in votes):
            return "off", "cancelled"
        return "ask", "unclear"
    if None in votes:
        return "ask", "incomplete"
    if len(votes) == 2 and votes[0] != votes[1]:
        # Allow a recovery only if the original clock was absent in the text and
        # the new reading points to a single, explicit alternative.
        if (
            len(slots) == 1
            and votes[0] not in slots
            and votes[1] == slots[0]
            and not NORMAL.search(text)
            and votes[0] not in ("ask", "off", None)
        ):
            v = votes[1]
        else:
            return "ask", "split"
    else:
        v = votes[0]
    if v is None:
        return "ask", "incomplete"
    if v == "off":
        return "ask", "no_cancel"
    if v == "ask":
        return "ask", "unclear"
    if v not in slots and not (v == activity["usual"] and NORMAL.search(text)):
        return "ask", "unsupported"
    if ruled_out(text, v):
        return "ask", "rejected"
    return (v, "same" if v == activity["usual"] else "changed")


def neutral(s):
    # Spreadsheet applications should see the title as text.
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def gaps(rows, minutes):
    result = []
    active = sorted(
        (a for a in rows if a["time"]), key=lambda a: (a["day"], a["adult"], a["time"], a["id"])
    )
    for a, b in zip(active, active[1:]):
        if (a["day"], a["adult"]) != (b["day"], b["adult"]):
            continue
        need = minutes[a["place"]][b["place"]]
        have = hm(b["time"]) - hm(a["time"])
        if have < need:
            result.append(
                {
                    "first": a["id"],
                    "next": b["id"],
                    "required": need,
                    "available": have,
                    "short": need - have,
                }
            )
    return result


def review(week, votes, ledger):
    monday = date.fromisoformat(week["weekOf"])
    rows = []
    if [v["id"] for v in votes] != [a["id"] for a in week["activities"]]:
        raise ValueError("Each activity needs exactly one corresponding record, in order")
    for a, v in zip(week["activities"], votes):
        decision, reason = decide(a, v)
        rows.append(
            {
                **a,
                "date": (monday + timedelta(days=a["day"])).isoformat(),
                "time": None if decision in ("off", "ask") else decision,
                "reason": reason,
                "decision": decision,
                "source": v["source"],
                "votes": [p["choice"] for p in v["passes"]],
            }
        )
        # A timing window is computed from the selected source, never from a
        # user-supplied metadata field or a model guess.
        rows[-1].pop("window", None)
        rows[-1].pop("held", None)
        if reason == "window":
            rows[-1]["window"] = clocks(a["notes"][v["source"]][1])
    conflicts = gaps(rows, week["minutes"])
    counts = {
        "clock": sum(r["time"] is not None for r in rows),
        "ask": sum(r["decision"] == "ask" for r in rows),
        "off": sum(r["decision"] == "off" for r in rows),
        "conflictPairs": len(conflicts),
    }
    with Path(ledger).open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "Activity ID",
                "Activity",
                "Date",
                "Usual",
                "Proposal",
                "Evidence note",
                "Reason",
                "Pair conflict",
                "Approval",
            ]
        )
        for r in rows:
            conflict = any(r["id"] in (p["first"], p["next"]) for p in conflicts)
            w.writerow(
                [
                    r["id"],
                    neutral(r["name"]),
                    r["date"],
                    r["usual"],
                    r["decision"],
                    "" if r["source"] is None else str(r["source"] + 1),
                    r["reason"],
                    "yes" if conflict else "no",
                    "unreviewed",
                ]
            )
    return {
        "weekOf": week["weekOf"],
        "adults": week["adults"],
        "places": week["places"],
        "minutes": week["minutes"],
        "rows": rows,
        "conflicts": conflicts,
        "counts": counts,
    }
