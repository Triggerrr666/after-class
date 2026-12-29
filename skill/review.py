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
    rf"\bbetween\s+{SPAN}\s+and\s+{SPAN}|{SPAN}\s*(?:[-–—~～至]|to|through|到)\s*{SPAN}",
    re.I,
)
PICKUP_WORD = re.compile(
    r"\b(?:pick[- ]?up|collect|collection)\b|接人|接走|来接|接孩子|接送", re.I
)

# These are evidence checks on the latest notice. They cannot supply a time.
OTHER_OCCURRENCE = re.compile(
    r"\b(?:next|last|following|previous) (?:time|session|practice|lesson|rehearsal|meeting|class|match)\b"
    r"|\b(?:next month|day after|day before)\b|下(?:一)?(?:次|场|节|期|回)|上(?:一)?(?:次|场|节|期|回)|下个月",
    re.I,
)
PROVISIONAL = re.compile(
    r"\b(?:propos(?:e[ds]?|al)|draft|provisional(?:ly)?|suggested|options?|choose|considering"
    r"|approx(?:imately)?|around|estimated?|roughly|subject to|needs? approval|waiting (?:on|for)"
    r"|not (?:final|settled|confirmed|approved)|yet to (?:confirm|decide)|will confirm)\b"
    r"|建议|拟定|提议|草案|备选|方案|自选|任选|预计|大约|左右|暂按|商量|等回复|没定|未确认|稍后公布|待批",
    re.I,
)
# A time can be explicit yet still conditional on someone else's sign-off.
APPROVAL = re.compile(
    r"\b(?:requires?|needs?|awaits?|awaiting|pending|subject to|waiting (?:for|on)|until)\b"
    r"[^.!?;]{0,42}\b(?:approv(?:al|e|es|ed)|consent|confirmation|confirm(?:s)?|sign[- ]?off|go[- ]ahead|permission)\b"
    r"|\b(?:hasn['’]t|haven['’]t|not|never|yet to)\s+(?:been\s+)?(?:approve[ds]?|confirm(?:ed|s)?|signed off)\b"
    r"|(?:仍需|还需|须经|有待|尚待|等候?|等待|待|需经?|未获|没得到|尚未)(?:[^。！？，、；]{0,15})"
    r"(?:同意|批准|审批|确认|通过|点头|签字|核准|回复|拍板)"
    r"|(?:打算|计划|拟|考虑)(?:将|把|要|暂时)?(?:改|换|调整|推迟|提早|提前|延后)|未批|审批中",
    re.I,
)
LIMIT = re.compile(
    rf"\b(?:earliest|latest|before|after|by|until|no later than|no earlier than)\s+(?:at\s+)?{SPAN}"
    rf"|{SPAN}\s*(?:onwards?\b|at (?:the )?(?:earliest|latest)\b|之前|之后|以前|以后|前来接|后接)"
    rf"|(?<!changed )(?<!moved )(?<!rescheduled )\bfrom\s+{SPAN}"
    r"|最早|最晚|不早于|不晚于|不迟于|不超过|截至|起可",
    re.I,
)
GATE = re.compile(
    r"\b(north|east|south|west|side|main)\s+gate\b|([北东南西侧正])大?门", re.I
)
GATE_NAMES = dict(zip("北东南西侧正", "north east south west side main".split()))
PLACE_CONTRAST = re.compile(
    r"\b(?:not|instead of|rather than|no longer at)\s+(?:at\s+)?(?:the\s+)?"
    r"(?:[a-z-]+\s+){0,2}(?:gate|entrance|hall|room|door|gym|exit|lobby)\b"
    r"|(?:不是|不在|不要去|别去|不去).{0,8}(?:门|楼|馆|校区|教室|大厅)",
    re.I,
)


def place_mismatch(text, place):
    # Only compare labels in the small bilingual gate vocabulary. No geocoding.
    def gates(label):
        return {en.lower() or GATE_NAMES[zh] for en, zh in GATE.findall(label)}

    mentioned, expected = gates(text), gates(place)
    return bool(
        NEW_PLACE.search(text)
        or PLACE_CONTRAST.search(text)
        or len(mentioned) > 1
        or (mentioned and expected and mentioned != expected)
    )


VEHICLE = re.compile(
    r"\b(?:bus|shuttle|van|transport|coach service)\b|班车|接驳车|校车|巴士", re.I
)
SERVICE_OFF = re.compile(
    r"(?:^|[.!,:，。！：;；])\s*(?:(?:the )?(?:school )?(?:bus|shuttle|van|transport)"
    r"(?: service)? (?:is |was |has been )?cancel(?:led|ed)\b"
    r"|(?:今日|今天)?(?:班车|接驳车|校车|巴士)(?:服务)?(?:今天|今日)?(?:已|将)?(?:取消|停运|停开))"
    r"(?=$|[.!,:，。！：;；])",
    re.I,
)
FAMILY_CLOCK = re.compile(
    rf"\b(?:parents?|guardians?|families)\s+(?:must |please |should |need to )?"
    rf"(?:collect|pick up)(?: (?:the |your )?(?:kids|children|students|child|them))? at {SPAN}(?!\d)"
    rf"|(?:请)?家长(?:请|务必)?(?:于|在)?\s*{SPAN}\s*(?:自行|亲自)?(?:来接|接人|接走|接孩子)",
    re.I,
)
CANCEL = re.compile(
    r"\bcancel(?:led|ed)\b|\bno (?:pickup|pick-up|rehearsal|practice|session|class)\b"
    r"|\b(?:meeting|practice|class|session) is off\b|取消|不用(?:来)?接|无需(?:家长)?(?:来)?接|停课|停运|停开",
    re.I,
)


# A visible clock or the word "cancelled" can belong to something else.
# These checks veto a suggestion. None of them supplies a pickup time.
LANDMARK = re.compile(
    r"\b(?:library|cafeteria|canteen|reception(?: desk)?|parking (?:lot|area)|"
    r"car park|pavilion|gym(?:nasium)?|office|foyer|lobby|auditorium|playground|"
    r"stadium|sports (?:hall|centre|center)|theat(?:re|er)|front desk|"
    r"(?:entrance|gate|room|door|exit|building)\s*[#-]?(?:[a-z]|\d{1,3}))\b"
    r"|\b(?:at|by|outside|inside|from|in|near|to) (?:the )?(?:[a-z-]+ ){0,3}"
    r"(?:hall|room|door|exit|gate|entrance|field|court|pool|building|campus)\b"
    r"|图书馆|接待处|服务台|体育馆|游泳馆|大厅|门厅|大堂|礼堂|停车场|车库|"
    r"食堂|餐厅|操场|球场|前台|办公室|教室|教学楼|校区|[一二三四五六七八九十\dA-Z]+号门",
    re.I,
)
SUBSET = re.compile(
    r"\b(?:groups?|teams?|grades?|cohorts?|squads?|juniors?|seniors?|beginners?|"
    r"advanced|varsity|kindergarten|under[- ]?\d+|u[- ]?\d{1,2}|years? \d+|"
    r"(?:class|section|lane|bus|route) (?:[a-z]|\d{1,2})|except|only for)\b"
    r"|(?:[甲乙丙丁一二三四五六七八九十上下大小高中低初高红橙黄绿蓝紫黑白单双快慢新老\dA-Z]|"
    r"基础|进阶|提高|竞赛|新手|初级|高级|周末|启蒙|实验|校)(?:年级|班|组|队|段)"
    r"|分组|分批|年级|仅限|只限|除外|其余|其他同学|其他孩子|留校生|走读生",
    re.I,
)
ALL_GROUPS = re.compile(
    r"\b(?:all|both|every) (?:groups?|teams?|grades?|squads?|cohorts?)\b"
    r"|(?:所有|全部|各|两|每)(?:个)?(?:组|班|队|年级)",
    re.I,
)
CONDITION = re.compile(
    r"\b(?:unless|weather permitting|permitting|depending on|depends on|conditional|"
    r"provided(?: that)?|contingent|only (?:in|when|once|after|upon|with)|in case of|"
    r"rain plan|in (?:wet|dry|fine|bad|good) weather|should it rain|otherwise|"
    r"undecided|to be decided|assuming|tentative|on standby)\b"
    r"|如果|若|假如|除非|视.{0,10}而定|取决于|才(?:会|能|可)|方可|允许的话|"
    r"雨天|晴天|下雨则|天气允许|天气好就|否则|另发|后续通知|等消息|再定|未敲定",
    re.I,
)
OTHER_TARGET = re.compile(
    r"\b(?:parent(?:s['’]?)?[- ](?:teacher|meeting|night|conference|briefing|session|workshop)|"
    r"staff meeting|photo (?:day|session)|award ceremony|fundraiser|ticket sales?|"
    r"uniforms?|equipment|kits?|jerseys?|orders?|costumes?|forms?|permission slips?|"
    r"certificates?|instruments?|school bags?|merchandise|lunch(?:es)?|snacks?|snack break|"
    r"photos?|pictures?|supplies|books?|gear|deliveries|pre[- ]?orders?)\b"
    r"|家长会|家长培训|家长讲座|家长说明会|家长座谈|教师会议|颁奖|合影|拍照|"
    r"领取|领队服|取物|取件|校服|队服|球衣|器材|装备|道具|奖状|证书|餐点|点心|报名费|缴费|交费",
    re.I,
)
CONTINUES = re.compile(
    r"\b(?:still (?:have|has|on|meet|held|attend|go|running)|goes ahead|will go ahead|"
    r"continues?|as planned|remains on|back on|will take place|will be held)\b"
    r"|仍(?:然)?(?:要|有|需|上|在|正常|进行)|继续|照常|正常(?:举行|开展|进行|上课)|恢复",
    re.I,
)
RETRACTED = re.compile(
    r"\b(?:withdrawn|revoked|retracted|invalid|void|on hold|no longer valid|do not use|"
    r"ignore (?:this|that) (?:time|notice)|disregard (?:this|that) time)\b"
    r"|撤销|撤回|作废|无效|请勿按|不要按|忽略(?:该|这个)时间|等新通知",
    re.I,
)
CANCELLABLE = re.compile(
    r"\b(?:rehearsal|practice|class|lesson|session|training|activity|activities|club|camp|"
    r"workshop|match|game|trip|outing|event|choir|concert|drama|swimming|performance|"
    r"tournament|competition|band|meeting|no (?:family )?pick[- ]?up|stay home)\b"
    r"|活动|社团|排练|彩排|训练|练习|课程?|比赛|演出|集训|兴趣班|合唱|球赛|课后班|"
    r"不用(?:来)?接|无需(?:家长)?(?:来)?接|无需到校|不用到校|不用出门|社(?:今天)?取消",
    re.I,
)


def scope_issue(text, slots, place):
    """Ask who and what a clock applies to before offering even a manual time window."""
    # Seeing just one group is not enough. The input has no membership field.
    # Remove collective phrases before testing for restrictions.
    group_text = ALL_GROUPS.sub("", text)
    if SUBSET.search(group_text) and not (
        VEHICLE.search(text) and not slots and not OTHER_TARGET.search(text)
    ):
        return "group"
    if OTHER_TARGET.search(text):
        return "subject"
    if CONDITION.search(text):
        return "condition"
    if len(slots) <= 1 and RETRACTED.search(text):
        return "withdrawn"
    if place:
        # Remove the saved label and its supported gate translations. Treat an
        # additional landmark as a reason to ask, never silently replace the stop.
        remaining = re.sub(re.escape(place.strip()), "", text, flags=re.I)
        if GATE.search(place):
            remaining = GATE.sub("", remaining)
        if LANDMARK.search(remaining):
            return "place"
    return None


def explicit_window(text, slots):
    # Only allow the human chooser for a single, ordered, same-day pickup window.
    # Ranges describing the duration of a class or a time change are ambiguous.
    if (
        not slots
        or len(slots) != 2
        or slots[0] >= slots[1]
        or hm(slots[1]) - hm(slots[0]) > 180
    ):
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
    r"\b(?:\d{1,2}(?::\d{2})?\s*(?:a\.?m|p\.?m)\.?|earlier|later|minutes?|hour[s]?|different venue|new venue|moved to room)\b|提前\s*[零一二三四五六七八九十两半\d]|延后\s*[零一二三四五六七八九十两半\d]|换场|改地点|改地址|分钟|半小时|点半|一刻钟|凌晨|早上|上午|中午|下午|傍晚|晚上|今晚|明早|明晚",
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


def decide(activity, record, place=""):
    idx = next(
        (
            i
            for i in reversed(range(len(activity["notes"])))
            if activity["notes"][i][0] == "club"
        ),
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
    if place_mismatch(text, place):
        return "ask", "place"
    if OTHER_DAY.search(text) or OTHER_OCCURRENCE.search(text):
        return "ask", "occasion"
    if APPROVAL.search(text):
        return "ask", "approval"
    if UNCERTAIN.search(text) or PICKUP_LATER.search(text) or PROVISIONAL.search(text):
        return "ask", "pending"
    issue = scope_issue(text, slots, place)
    if issue:
        return "ask", issue
    # A 12-hour window should never produce a 24-hour manual time selector.
    if UNSUPPORTED.search(text):
        return "ask", "outside"
    if WINDOW.search(text) and not re.search(
        r"改|调整|moved|changed|rescheduled", text, re.I
    ):
        return "ask", "window" if explicit_window(text, slots) else "interval"
    if LIMIT.search(text):
        return "ask", "limit"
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
    cancel = CANCEL.search(text)
    if cancel and VEHICLE.search(text):
        # Never turn a cancelled vehicle into a cancelled appointment. Require
        # one explicit family instruction plus the same time in every reading.
        remainder, removed = SERVICE_OFF.subn("", text)
        if (
            removed == 1
            and not CANCEL.search(remainder)
            and not re.search(
                r"\b(?:not|never|no|unless|except|ignore|disregard|invalid|wrong)\b"
                r"|不|别|无需|禁止|勿|作废|忽略|有误",
                text,
                re.I,
            )
            and len(re.findall(CLOCK, text)) == 1
            and FAMILY_CLOCK.search(text)
            and all(v == slots[0] for v in votes)
        ):
            return slots[0], "family"
        return "ask", "transport"
    # "No pickup at 16:40" can revoke a time without cancelling the activity.
    if (
        cancel
        and not negative
        and not re.search(r"\bno pick[- ]?up\s+(?:at\s+)?" + SPAN, text, re.I)
    ):
        if CONTINUES.search(text) or not CANCELLABLE.search(text):
            return "ask", "subject"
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
    if len(slots) > 1:
        # With multiple clocks reject a bare list and a selected opening time.
        if not re.search(
            r"\b(?:instead|not|replac\w*|changed|revised|moved|rescheduled|typo|old|"
            r"disregard|correct\w*|now|from|to|finish\w*|end\w*|starts?|sign in|begins?)\b"
            r"|改|调整|作废|更正|旧|原|不是|不要|结束|开始|开场|散场|签到",
            text,
            re.I,
        ):
            return "ask", "multiple"
        chosen = r"0?" + str(int(v[:2])) + r"[:：]" + v[3:]
        if re.search(
            rf"(?:\b(?:starts?|begins?|kick[- ]?off|sign[- ]?in|check[- ]?in|registration|opens?)"
            rf"(?: (?:is|at|for)){{0,2}}|开场|签到|集合|开始|从|\bfrom)\s*{chosen}(?!\d)"
            rf"|{chosen}\s*(?:开场|签到|集合|开始|只是开始|改为|改到|调整为|作废|是旧)",
            text,
            re.I,
        ):
            return "ask", "start_only"
    if ruled_out(text, v):
        return "ask", "rejected"
    return (v, "same" if v == activity["usual"] else "changed")


def neutral(s):
    # Spreadsheet applications should see the title as text.
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


def gaps(rows, minutes):
    result = []
    active = sorted(
        (a for a in rows if a["time"]),
        key=lambda a: (a["adult"], a["day"], a["time"], a["id"]),
    )
    for a, b in zip(active, active[1:]):
        if a["adult"] != b["adult"]:
            continue
        need = minutes[a["place"]][b["place"]]
        have = (b["day"] - a["day"]) * 1440 + hm(b["time"]) - hm(a["time"])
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
        raise ValueError(
            "Each activity needs exactly one corresponding record, in order"
        )
    for a, v in zip(week["activities"], votes):
        decision, reason = decide(a, v, week["places"][a["place"]])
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
