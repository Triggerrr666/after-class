"""After Class. Only the explicitly authorized structured skill creates the handoff ledger."""

import csv
import re
from datetime import date, timedelta
from pathlib import Path

CLOCK = r"(?<![0-9])([0-9]{1,2})[:：]([0-9]{2})(?![0-9])"
# The pasted note is attached to one entry of a known Monday–Sunday plan.
# Accept a bare weekday only for that indexed day of THIS plan. Never move
# an activity or infer when the sender wrote a relative calendar reference.
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
DAY_NAMES = {en: i for i, en in enumerate(WEEKDAYS)}
DAY_NAMES.update(
    {
        prefix + day: i
        for prefix in ("周", "星期", "礼拜")
        for i, day in enumerate("一二三四五六日")
    }
)
DAY_NAMES.update({prefix + "天": 6 for prefix in ("周", "星期", "礼拜")})
DAY_NAME = r"\b(?:" + "|".join(WEEKDAYS) + r")\b|(?:周|星期|礼拜)[一二三四五六日天]"
RELATIVE = (
    r"\b(?:tomorrow|yesterday|next week|last week|week after|previous week|"
    r"(?:next|last|following|previous|coming|this coming|past|every|each|not this) (?:\w+ ){0,2}(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
    r"\d{1,2}[/.-]\d{1,2})\b|明天|昨天|后天|(?:每|上|下|上个|下个|上一个|下一个)(?:周|星期|礼拜)|\d+月\d+日"
)
# Dates without an unambiguous year and locale are unsuitable for silently
# binding to a specific day. A matching weekday does not override them.
MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
EXPLICIT_DATE = (
    rf"\b(?:{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of )?{MONTH}"
    r"|\d{4}[-./]\d{1,2}[-./]\d{1,2}|mon|tue(?:s)?|wed|thu(?:rs?)?|fri|sat|sun)\b"
    r"|(?:\d{2,4}年)?\d{1,2}月\d{1,2}[号日]?|下个星期|下礼拜|下个礼拜"
)
OTHER_DAY = re.compile("|".join((RELATIVE, EXPLICIT_DATE, DAY_NAME)), re.I)


def different_day(text, day):
    for m in OTHER_DAY.finditer(text):
        index = DAY_NAMES.get(m[0].lower())
        if index is None or day is None or index != day:
            return True
    return False


UNCERTAIN = re.compile(
    r"[?？]|\b(?:unconfirmed|tentative(?:ly)?|might|may (?:be|change|need|end|finish|extend|move)|could (?:be|change|end|finish|move)|maybe|possibly|pending|TBC|TBD|to be confirmed|if|awaiting|not yet|either|or|up in the air|uncertain|unsettled|undecided|unsure|whether|not sure|not guaranteed)\b|也许|可能|未定|还没|待定|等通知|尚未|暂定|或者|待确认|再通知|不一定|还没定|不确定|未敲定|能否|待核实",
    re.I,
)
NORMAL = re.compile(
    r"\b(?:usual|same time|normal time|unchanged|on schedule|regular time|no change)\b|不变|照常|原时间|老时间|按原计划|[按照]原来?的?时间",
    re.I,
)
NEW_PLACE = re.compile(
    r"\b(?:new|different|alternate|alternative|replacement)\s+(?:[a-z-]+\s+)?(?:gate|room|entrance|exit|hall|address|location|point|venue|site|library|pool|gym)\b"
    r"|\b(?:location|venue|gate|pickup point|meeting point|pickup|pick-up)\b[^.;!?\n]{0,20}\b(?:changed|moved|relocated) to (?![0-9])"
    r"|\b(?:use|meet at|collect at)\b[^.;!?\n]{0,24}\b(?:gate|entrance|hall|gym|room|door)\b\s+instead\b"
    r"|(?:另一|别的|新开|换一家|改去|隔壁|其他|不同).{0,5}(?:图书馆|体育馆|游泳馆|门口)"
    r"|(?:场地|地点|位置|出口|校门|大门|接送点|地址|场馆|集合点).{0,6}(?:换|改|调整|变更|转移)"
    r"|(?:改到|换到|改去|移至|改在|变更为)(?!\s*\d{1,2}[:：]\d\d)[^。；，,]{0,10}(?:门|馆|楼|广场|中心|校区|校外|教室)",
    re.I,
)
# A scheduled clock cannot resolve an unavailable or unsettled meeting point.
# Check before dropping any staff instructions, even for a familiar gate.
PLACE_PENDING = re.compile(
    r"\b(?:gate|entrance|exit|lobby|park(?:ing)?|access|door|road|path|building|street|driveway|location|venue)"
    r"\b[^.?!;]{0,30}\b(?:closed|blocked|cancelled|unavailable|under repair|shut|construction|inaccessible|pending|unknown|still checking|to follow|to be confirmed|out of use)\b"
    r"|\b(?:where to (?:meet|go|collect|pick)|which (?:door|gate|entrance|exit)|roadworks?|detour|closures?|construction work|new location|new spot)\b"
    r"|(?:校门|门口|大门|[东西南北正侧]门|出口|入口|门厅|路口|道路|接送点|场地|位置|地点|地方).{0,12}"
    r"(?:修路|施工|封闭?|封锁|封路|维修|检修|改造|暂时关闭|关了|无法通行|不开放|另选|待定|不确定|再问|还在问|要问|待通知|未定)"
    r"|(?:哪儿|哪里|哪个门|何处|哪接|另找地方|碰面地点|接送位置|接人地点).{0,24}(?:碰面|接人|接娃|集合|接孩子|问|通知|再说|确认|找)"
    r"|修路|道路施工|道路封闭|围挡|封路|禁止通行|不能通行|不能走|绕行",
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
    r"|\b(?:please )?wait (?:for|until) (?:our |the )?(?:next |further |final )?(?:message|update|confirmation|notice|instructions)\b"
    r"|\b(?:cannot|can['’]t|unable to|won['’]t) (?:yet )?(?:confirm|guarantee|say|promise)\b"
    r"|(?:改|调整|更改)(?:了)?(?:接送|放学)?时间了?(?=[。！？！\s]|$)|(?:时间|安排)(?:有变|变了|又改了|变动了)(?=[。！\s]|$)"
    r"|\b(?:time|arrangements?|that|this|it) (?:has |have |will |just )?(?:been )?changed[.!\s]*$"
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
        or (mentioned and mentioned != expected)
    )


VEHICLE = re.compile(
    r"\b(?:bus|minibus|shuttle|van|transport|coach service)\b|班车|接驳车|校车|大巴|巴士",
    re.I,
)
SERVICE_OFF = re.compile(
    r"(?:^|[.!,:，。！：;；])\s*(?:(?:the )?(?:(?:school|museum|club|team|return) )?(?:bus|shuttle|van|transport)"
    r"(?: service)? (?:is |was |has been )?cancel(?:led|ed)\b"
    r"|(?:今日|今天)?(?:班车|接驳车|校车|巴士)(?:服务)?(?:今天|今日)?(?:已|将)?(?:取消|停运|停开))"
    r"(?=$|[.!,:，。！：;；])",
    re.I,
)
FAMILY_CLOCK = re.compile(
    rf"\b(?:parents?|guardians?|families)\s+(?:must |please |should |need to )?"
    rf"(?:collect|pick up)(?: (?:the |your )?(?:kids|children|students|child|them))? at {SPAN}(?!\d)"
    rf"|\b(?:please )?pick (?:the |your )?(?:kids|children|child|students) up at {SPAN}(?!\d)"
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
    r"(?:entrance|gate|room|door|exit|building)(?!s\b)\s*[#-]?(?:[a-z]|\d{1,3}))\b"
    r"|\b(?:at|by|outside|inside|from|in|near|to) (?:the )?(?:[a-z-]+ ){0,3}"
    r"(?:hall|room|door|exit|gate|entrance|field|court|pool|building|campus)\b"
    r"|图书馆|接待处|服务台|体育馆|游泳馆|泳池|大厅|门厅|大堂|礼堂|停车场|车库|"
    r"食堂|餐厅|操场|球场|前台|办公室|教室|教学楼|校区|[一二三四五六七八九十\dA-Z]+号门",
    re.I,
)
SUBSET = re.compile(
    r"\b(?:groups?|teams?|grades?|cohorts?|squads?|juniors?|seniors?|beginners?|"
    r"advanced|varsity|kindergarten|(?:under|over|u)[- ]?\d{1,2}(?:['’]?s)?|years? \d+|"
    r"ages? \d{1,2}|aged \d{1,2}|\d{1,2}[- ]year[- ]olds?|"
    r"(?:class|section|lane|bus|route) (?:[a-z]|\d{1,2})|except|only for|all others|everyone else|other families|children with|students with|those (?:with|who)|walkers|riders|bus riders|remaining children)\b"
    r"|(?:[甲乙丙丁一二三四五六七八九十上下大小高中低初高红橙黄绿蓝紫黑白单双快慢新老\dA-Z]|"
    r"基础|进阶|提高|竞赛|新手|初级|高级|周末|启蒙|实验|校)(?:年级|班|组|队|段)"
    r"|(?:[一二三四五六七八九十\d]+周?岁|低龄|幼儿|学龄前|未满|年龄段)"
    r"|\b(?:older|younger|some|certain|selected|other|remaining) (?:children|pupils?|kids?|students?|participants?|families|parents?)\b"
    r"|(?<!all )\b(?:soloists|performers|helpers|spectators|reserves|non[- ]?participants|substitutes)(?:\b|:)"
    r"|只针对|只适用|仅针对|仅适用|仅供|部分(?:同学|学生|孩子|家长)|分组|分批|分场|分别接|分时段|分年级|走读|寄宿生|其余家长|其他家长|年级|仅限|只限|除外|其余|其他同学|其他孩子|留校生|走读生"
    r"|\b(?:participants?|students?|children|pupils?|kids?|families) (?:who|whose|taking|attending|assigned|doing|enrolled|registered|participating|playing|performing|in the)\b"
    r"|(?:参加|报名|参与|负责|表演|选了|选修|没参加|没有参加|不参加|有.{1,6}证|已签|独唱|独舞|演出|未签)[^，。；]{0,14}的(?:同学们?|孩子|家长|小朋友|学生|人员)(?!也不用来)"
    r"|\b(?:only|just for|limited to) (?:[a-z]+ )?(?:[a-z]+ers|[a-z]+ists|children|families|students|participants)\b",
    re.I,
)
ALL_GROUPS = re.compile(
    r"\b(?:all|both|every) (?:groups?|teams?|grades?|squads?|cohorts?)\b"
    r"|(?:所有|全部|各|两|每)(?:个)?(?:组|班|队|年级)|不分(?:组|班|队|年级)",
    re.I,
)
CONDITION = re.compile(
    r"\b(?:unless|weather permitting|permitting|depending on|depends on|conditional|"
    r"provided(?: that)?|contingent|only (?:in|when|once|after|upon|with)|in case of|"
    r"rain plan|in (?:wet|dry|fine|bad|good) weather|should it rain|otherwise|"
    r"undecided|to be decided|assuming|tentative|on standby|wait(?:ing)?[- ]?list(?:ed)?|if available|as long as|in the event|one day this week|date (?:will follow|to follow|to be confirmed))\b"
    r"|如果|若|假如|除非|视.{0,10}而定|取决于|才(?:会|能|可)|方可|允许的话|"
    r"雨天|晴天|下雨则|天气允许|天气好就|否则|另发|后续通知|等消息|再定|未敲定|审核中|还在审|待审核|候补|审批后|才生效|不确定|还在排队|有名额|没排上|排上的话|如有空位|有空位|(?:能|可以|要|去|来|办|上课|参加|下雨)的话|一旦|要是",
    re.I,
)
OTHER_TARGET = re.compile(
    r"\b(?:parent(?:s['’]?)?[- ](?:teacher|meeting|night|conference|briefing|session|workshop)|"
    r"staff meeting|photo (?:day|session)|award ceremony|fundraiser|ticket sales?|"
    r"uniforms?|equipment|kits?|jerseys?|orders?|costumes?|forms?|permission slips?|"
    r"certificates?|instruments?|school bags?|merchandise|lunch(?:es)?|snacks?|snack break|"
    r"photos?|pictures?|supplies|books?|gear|deliveries|pre[- ]?orders?|artwork|keys?|wallets?|belongings|lost property)\b"
    r"|\b(?:pick up|collect)\s+(?:(?:your|the|my|their)\s+)?(?:child|children|kids?|students?)['’]"
    r"|\b(?:pick up|collect) (?:the|your|their) (?!(?:child|children|kids?|students?|pupils?|son|daughter|group|class|team)\b)[a-z]+"
    r"|接(?:孩子|学生|小朋友|娃)的(?:书|画|物品|作业|东西|包|水杯)"
    r"|家长会|家长培训|家长讲座|家长说明会|家长座谈|教师会议|颁奖|合影|拍照|"
    r"来领|领取|找回|认领|失物|遗失|水壶|领队服|取物|取件|校服|队服|球衣|器材|装备|道具|奖状|证书|餐点|点心|报名费|缴费|交费",
    re.I,
)
CONTINUES = re.compile(
    r"\b(?:still (?:have|has|on|meet|held|attend|go|running)|goes ahead|will go ahead|"
    r"continues?|as planned|remains on|back on|will take place|will be held)\b"
    r"|仍(?:然)?(?:要|有|需|上|在|正常|进行)|继续|照常|正常(?:举行|开展|进行|上课)|恢复",
    re.I,
)
RETRACTED = re.compile(
    r"\b(?:never mind|withdrawn|revoked|retracted|invalid|void|on hold|no longer valid|do not use|incorrect|wrong|mistaken|"
    r"not correct|in error|inaccurate|mistake|"
    r"ignore (?:this|that) (?:time|notice)|disregard (?:this|that) time)\b"
    r"|撤销|撤回|作废|误发|已过期|无效|错误|有误|不对|写错|印错|请勿按|不要按|忽略(?:该|这个)时间|等新通知",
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


# Identify a direct family instruction in a separate sentence. Never discard
# an ordinary competing schedule, unresolved permission or group restriction.
NO_FAMILY = re.compile(
    r"\b(?:no one (?:from your (?:family|household) )?needs to come (?:for pick[- ]?up|to collect)|"
    r"your family (?:does not|doesn['’]t) need to (?:collect|pick up))\b"
    r"|(?:家里|家长)(?:不用|无需)(?:安排|派)(?:家长|人)?(?:来)?接(?:孩子)?(?:了)?(?=[。！,，]|$)"
    r"|\b(?:you can skip pick[- ]?up|you (?:do not|don['’]t) need to (?:come for pick[- ]?up|collect your child|pick up your child))\b(?=\s*(?:[.!]|$))"
    r"|(?:您|你)家孩子.{0,20}(?:已经?|刚刚).{0,16}接走了?[，,。]\s*(?:您|你)(?:不用|无需)再来"
    r"|\bno (?:(?:adult|family|parent|parental|guardian) )?pick[- ]?up"
    r"(?: (?:is )?(?:needed|required|necessary)| (?:today|this (?:time|week))\b|[.!]|$)"
    r"|\b(?:parents?|families|guardians?) (?:do not|don['’]t|won['’]t) need to (?:collect|pick up)\b"
    r"|(?:家长)?(?:不用|不必|无需|不需要)(?:家长)?(?:过来|来|去|跑来|到学校|到校|到场|到校门口|来学校|到社团)?接(?:送|孩子|人|学生|走)?(?=[了啦哦。！；，,\s]|$)",
    re.I,
)
CALLED_OFF = re.compile(
    r"\b(?:we(?:['’]ve| have)? had to|we (?:must|have to)|we regret (?:having )?to) cancel (?:today['’]s |the |our )?(?:whole |entire )?(?:club|practice|class|session|training|rehearsal)\b|"
    r"\b(?:club|practice|class|session|training|rehearsal) (?:won['’]t|will not|cannot) (?:run|meet|take place|go ahead)\b|(?:今天|今日)(?:没有|不上)(?:课程?|社团|训练)(?=了?[。！!，,；;\s]|了?$)"
    r"|\b(?:called off|(?:club|workshop|lesson|rehearsal|practice|class|session|training) (?:is |has been )?(?:called off|cancell?ed|off today)|"
    r"no (?:after[- ]school )?(?:club|activity|training|lesson|workshop|meeting|game|match)(?: today| this week|[.!]|$))\b"
    r"|(?:活动|班|社团|课|排练|比赛|训练).{0,8}?(?:暂停|停办|不办|停一[天次]|不上|停上|停训|停练)|停课|停训",
    re.I,
)
PICKUP_USUAL = re.compile(
    r"\b(?:pick[- ]?up|collect(?:ion)?)\b.{0,20}\b(?:usual|regular|normal|unchanged|as planned)\b"
    r"|\b(?:usual|regular|normal) (?:time for )?pick[- ]?up\b"
    r"|(?:按|还是|照|与)(?:照)?(?:原来?|平时|以往|往常)(?:的)?(?:时间|时刻|安排)?(?:来)?接"
    r"|(?:接送?|接孩子|接人|放学)(?:的)?(?:时间|地点|和|都|与|平时|保持|安排){1,6}(?:不变|照旧|一样)"
    r"|(?:照常|照旧)(?:来)?接|(?:接娃|接人|接孩子|接送).{0,10}(?:照常|平时|老时间|照旧)"
    r"|(?:按|照)(?:平常|惯例|往常)(?:的)?(?:时间)?(?:来)?接",
    re.I,
)
INCIDENTAL = re.compile(
    r"^(?:please )?(?:pack|bring|return|submit|hand in|drop off|remember) .{0,35}\b(?:forms?|slips?|snack|lunch|equipment|books?|fees?|permission|kit|bags?)\b"
    r"|^(?:please )?(?:let us know|reply|rsvp|respond|sign up|send (?:us )?(?:your |the )?(?:form|repl|answer))\b"
    r"|^(?:we['’]ll|we will|they will|the staff will) (?:unload|collect|put away) (?:the |their )?(?:kit|equipment|props?)\b"
    r"|^(?:the )?(?:coach|staff|volunteers?|teachers?) (?:gets? back|returns?|arrives?)\b"
    r"|^(?:来取|归还|缴纳|领取|领取或归还)(?:道具|图书|队服|物品|装备|费用)"
    r"|^(?:遗失|失物|丢失|水壶|领取失物)|^(?:请|烦请)?.{0,9}(?:回复名单|交费|缴费|交回执|交报名表)"
    r"|^(?:staff|volunteers?|teachers?|coaches?)\b.*\b(?:use|enter|arrive|meet|report)\b"
    r"|^(?:team |class |club )?(?:photo|portrait|uniform distribution|staff meeting)\b"
    r"|^if you (?:can|cannot|can['’]t|do not|don['’]t) (?:stay|attend|watch)\b"
    r"|^(?:今天|本次)?(?:帮忙|负责|布置|参观|志愿|工作人员|教师|老师|教练|拍照|集体照|合影|上课改到|上课地点)"
    r"|^(?:今天|本次)?(?:只|仅)取消(?:加练|加课|额外训练|家长会)",
    re.I,
)
NON_PICKUP = re.compile(
    r"\b(?:setup|set[- ]?up|briefing|volunteers?|delivery|presentation|lunch|breakfast|rehearsal begins|"
    r"(?:call|take) (?:the )?(?:register|roll)|sign[- ]?in|photo|portrait|ticket|sign[- ]?up|parent meeting|doors? open|drop[- ]?off|arrival)\b"
    r"|通知发出|回执|答疑|报平安|来领|缴费|截止|布展|布置|帮忙|志愿者|集合|签到|家长会|拍照|领用|上课|取票|进场|进校|送到|报到|开始|入场",
    re.I,
)
CHILD_ACTION = re.compile(
    r"\b(?:pick[- ]?up|pick (?:the |your )?(?:kids|children|child|students) up|collect|collection|"
    r"get (?:the |your )?(?:kids|child|children)|dismissal|finish(?:es)?|end(?:s)?|let out)\b|接娃|接回|来接|接孩子|接人|接走|接送|放学|离校|结束|散场|家长.{0,15}接",
    re.I,
)


# Only an explicit cancellation can separate a future make-up lesson or a
# venue problem from today's decision. Never drop an alternative arrangement.
def closure_context(text):
    if clocks(text) or re.search(
        r"如果|除非|可能|考虑|预计|等批准|待定|补课也|活动改|改为|改上|换到|另有安排|但是|仅|只取消|不取消|没(?:有)?取消|未取消|暂定",
        text,
    ):
        return text
    if not re.search(
        r"(?:活动|课程?|社团|训练|排练|兴趣班|比赛)(?:因[^。；，,]{1,10}(?:维修|积水|停电))?(?:整体|全部|正式|确定|已|现)?取消",
        text,
    ):
        return text
    # The removed phrases contain no clock and cannot offer a new collection.
    text = re.sub(
        r"[，,。]\s*(?:补课(?:的)?时间(?:另行通知|待通知)|下周[一二三四五六日天]?(?:恢复|再见))[。！!]?\s*$",
        "",
        text,
    )
    incident = (
        r"(?:球场|体育馆|礼堂|场馆|活动室|操场|泳池|教室)(?:积水(?:太深)?|维修|停电)"
    )
    return re.sub(
        rf"^因?{incident}[，,。]|因{incident}(?=(?:整体|全部|正式|确定|已|现)?取消)",
        "",
        text,
    )


def relevant_notice(text):
    """An unrelated staff instruction must not override a separate family pickup."""
    text = closure_context(text)
    # A narrowly scoped add-on can be cancelled while the regular release
    # remains explicit. Keep any condition or qualifier outside this prefix.
    text = re.sub(
        rf"^(?:今天|今日|本次)?(?:只|仅)取消(?:加练|加课|额外训练|家长会)[，,]\s*(?=(?:请|家长|请家长)?\s*{SPAN}\s*(?:来接|接娃|接人|接孩子))",
        "",
        text,
    )
    text = re.sub(
        rf"^(?:今天|今日|本次)?(?:取消的是家长会|家长会取消)[，,](?=(?:社团|训练|课|排练|活动)照常[，,]\s*(?:请|麻烦|请家长)?\s*{SPAN}\s*(?:来接|接人|接孩子))",
        "",
        text,
    )
    parts = [
        s.strip()
        for s in re.split(r"(?<=[。！？!；;])|(?<=\.)\s+|[\n\r]+", text)
        if s.strip()
    ]
    if len(parts) < 2:
        return text
    # Only omit a clearly incidental sentence when a separate, positive
    # pickup instruction exists. Keep the entire raw note on screen.
    focus = [
        s
        for s in parts
        if (CHILD_ACTION.search(s) and clocks(s)) or PICKUP_USUAL.search(s)
    ]
    if len(focus) != 1 or re.search(
        r"\b(?:if|unless|except)\b|如果|除非|仅限", focus[0], re.I
    ):
        return text
    kept = []
    for sentence in parts:
        # A separate staff entrance is incidental only when the release
        # sentence itself names a gate. Never remove an invitation to meet.
        staff_gate = GATE.search(focus[0]) and re.fullmatch(
            r"(?:staff|volunteers?|teachers?|coaches?) (?:will |must |should )?(?:use|enter (?:through|via)) (?:the )?(?:north|east|south|west|main|side) gate(?: during [a-z-]+)?[.!;]?",
            sentence,
            re.I,
        )
        if staff_gate:
            continue
        # Event logistics and photo delivery can have their own time, distinct
        # from a separate, explicit family release. Keep all other sentences.
        if re.fullmatch(
            rf"(?:the )?(?:book|kit|uniform|gear) swap (?:starts|begins) at {SPAN}[.!;]?"
            r"|we(?:['’]ll| will) (?:share|send|post|upload) (?:the )?(?:photos|pictures)(?: of (?:the )?(?:finished |completed )?[a-z]+)? (?:later|afterwards)[.!;]?"
            r"|we(?:['’]ll| will) have (?:the )?(?:books|uniforms|kits) (?:bagged|packed)(?: up)? (?:before you arrive|by the time you arrive)[.!;]?",
            sentence,
            re.I,
        ) and (
            PICKUP_USUAL.search(focus[0])
            or (RELEASE.search(focus[0]) and clocks(focus[0]))
        ):
            continue
        if (
            re.fullmatch(
                r"(?:we (?:won['’]t|will not) have (?:(?:the|a) )?(?:usual )?|no )(?:snack|lunch) break(?: today)?[.!;]?",
                sentence,
                re.I,
            )
            and clocks(focus[0])
            and RELEASE.search(focus[0])
        ):
            continue
        if (
            sentence == focus[0]
            or not INCIDENTAL.search(sentence)
            # Staff may be correcting the family time, or announcing a release.
            or (
                clocks(sentence)
                and (
                    RELEASE.search(sentence)
                    or CORRECTION.search(sentence)
                    or re.search(
                        r"\b(?:update|change)\b|订正|更新|变更", sentence, re.I
                    )
                )
            )
            or CHILD_ACTION.search(sentence)
            or NEW_PLACE.search(sentence)
            or PLACE_CONTRAST.search(sentence)
            or GATE.search(sentence)
            or LANDMARK.search(sentence)
            or (
                CANCEL.search(sentence)
                and not re.search(
                    r"^(?:今天|本次)?(?:只|仅)取消(?:加练|加课|额外训练|家长会)",
                    sentence,
                )
            )
            or CALLED_OFF.search(sentence)
            or NO_FAMILY.search(sentence)
            or UNSUPPORTED.search(sentence)
            or APPROVAL.search(sentence)
            or PROVISIONAL.search(sentence)
            or VEHICLE.search(sentence)
            or PICKUP_LATER.search(sentence)
            or OTHER_DAY.search(sentence)
            or RETRACTED.search(sentence)
            or CONDITION.search(sentence)
            or re.search(
                r"\b(?:children|students|families|kids)\b|孩子|学生|[?？]",
                sentence,
                re.I,
            )
        ):
            kept.append(sentence)
    return " ".join(kept) if len(kept) < len(parts) else text


def cancellation_only_today(text):
    """Keep a farewell or future reschedule apart from an explicit closure today."""
    if not re.search(r"\btoday\b|今天|今日|本周|这周", text, re.I):
        return False
    return any(
        (CALLED_OFF.search(p) or NO_FAMILY.search(p))
        and re.search(r"\btoday\b|今天|今日|本周|这周", p, re.I)
        and not OTHER_DAY.search(p)
        and not OTHER_OCCURRENCE.search(p)
        for p in re.split(r"[.!?。！？,，;；]", text)
    )


def scope_issue(text, slots, place):
    """Ask who and what a clock applies to before offering even a manual time window."""
    # Seeing just one group is not enough. The input has no membership field.
    # Remove collective phrases before testing for restrictions.
    group_text = ALL_GROUPS.sub("", text)
    collective = (
        len(slots) == 1
        and ALL_GROUPS.search(text)
        and re.search(r"统一|全部|都|共同|\b(?:same|together|everyone)\b", text, re.I)
        and not re.search(
            r"\b(?:except|only|unless|different|separate)\b|仅|除|另外|分开|单独|其他|其余|分别",
            text,
            re.I,
        )
    )
    if (
        not collective
        and SUBSET.search(group_text)
        and not (
            VEHICLE.search(text)
            and not slots
            and not OTHER_TARGET.search(text)
            and not NO_FAMILY.search(text)
        )
    ):
        return "group"
    if OTHER_TARGET.search(text):
        return "subject"
    if CONDITION.search(text):
        return "condition"
    withdrawal_text = re.sub(
        r"^(?:更正[:：]\s*)?(?:上条|上一条|之前的?|原来(?:的)?|上午|早上)(?:通知|消息|时间|时刻|的时间){1,2}(?:写错了?|有误|印错了?)[。！；，,]\s*",
        "",
        text,
    )
    if len(slots) <= 1 and RETRACTED.search(withdrawal_text):
        return "withdrawn"
    return site_issue(text, place)


def site_issue(text, place):
    if place:
        # Remove the saved label and its supported gate translations. Treat an
        # additional landmark as a reason to ask, never silently replace the stop.
        # Translate only an entire saved label. A different branch or a
        # qualifier such as "new" remains a reason to ask.
        aliases = (
            ("library", "图书馆"),
            ("pool", "swimming pool", "游泳馆", "泳池", "游泳池"),
            ("gym", "体育馆"),
        )
        names = next(
            (g for g in aliases if place.strip().casefold() in g), (place.strip(),)
        )
        remaining = text
        for name in sorted(names, key=len, reverse=True):
            remaining = re.sub(re.escape(name), "", remaining, flags=re.I)
        if re.search(
            r"\b(?:other|another|new|different) (?:library|pool|gym)\b|分馆|分校|分部",
            text,
            re.I,
        ):
            return "place"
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
    if (
        len(re.findall(CLOCK, text)) != 2
        or not PICKUP_WORD.search(text)
        or DENIED.search(text)
    ):
        return False
    if START_ONLY.search(text) or re.search(
        r"\b(?:instead|changed?|moved?|rescheduled|cancelled|canceled|not|no)\b|改|调整|取消|不要|不再|不是|原定|推迟|提前",
        text,
        re.I,
    ):
        return False
    return bool(WINDOW.search(text))


DENIED = re.compile(
    r"\b(?:do not|don['’]t|cannot|can['’]t|never|not|no|instead of|shouldn['’]t|mustn['’]t)\s+"
    r"(?:(?:come|arrive|be there)(?: to| for)?\s+)?"
    r"(?:pick (?:your |the )?(?:kids|child|children|students) up|pick[- ]?up|collect|arrive|come|meet)\b"
    r"|(?:别(?!忘)|不要(?!忘)|请勿|不能|不可|不用|不必|无需|禁止)(?:再|来|在|于|到|现在|[0-9：:\s]){0,16}接(?:人|回|孩子|娃|走|学生)?",
    re.I,
)


def ruled_out(text, value):
    spelling = r"(?<!\d)0?" + str(int(value[:2])) + r"[:：]" + value[3:] + r"(?!\d)"
    rejection = (
        r"(?:\bnot\b|\bnever\b|\binstead of\b|\bno\b|不是|并非|不要|不用|请勿|别)"
        r"\s*(?:(?:pick[- ]?up|collect|arrive|come|meet)\s*)?(?:at\s*|在\s*)?"
    )
    if re.search(rejection + spelling, text, re.I):
        return True
    return any(
        DENIED.search(part) and (not clocks(part) or re.search(spelling, part))
        for part in re.split(SPLIT_PHRASES, text)
    )


UNSUPPORTED = re.compile(
    r"\b(?:\d{1,2}(?::\d{2})?\s*(?:[ap]\.?\s*m)\.?|afternoon|evening|tonight|noon|midnight|morning|earlier|later|minutes?|hour[s]?|different venue|new venue|moved to room)\b|提前\s*[零一二三四五六七八九十两半\d]|延后\s*[零一二三四五六七八九十两半\d]|换场|改地点|改地址|分钟|半小时|点半|一刻钟|凌晨|早上|上午|中午|下午|傍晚|晚上|今晚|明早|明晚",
    re.I,
)


# Bind the model's clock to its use in the notice. A clock in a different
# clause, including a start, form deadline or departure, is weak evidence.
TRIP = re.compile(
    r"\b(?:arriv(?:e[sd]?|ing|al)|warm[- ]?up|leaves?|departure|depart(?:s|ing)?|board(?:s|ing)?|"
    r"opens?|check[- ]?in|drop[- ]?off|start(?:s|ing)?|begins?|kick[- ]?off|registration)\b"
    r"|发车|出发|到场|签到|到校|集合|开始|开赛|入场|热身|开场|检录|开门",
    re.I,
)
RELEASE = re.compile(
    r"\b(?:pick[- ]?up|collect(?:ion)?|(?:get|meet) (?:the |your )?(?:kids|child|children)|released to (?:their |the )?(?:parents?|families|guardians?)|dismiss(?:ed|al)?|meet at|finish(?:es)?|"
    r"(?:school|practice|class|club|session|lesson|show|rehearsal|match|activity) ends?|end time|"
    r"(?:kids|children|students) (?:are|will be) out|let out|pick (?:the |your )?(?:kids|children|students|child|them) up)\b"
    r"|接回|接娃|接人|接孩子|接走|来接|接送|离校|下课|放学|结束|散场|准时接|门接|馆接|池接|家长.{0,12}接"
    r"|[:：]\d\d\s*接(?:[。，；！]|$)",
    re.I,
)
CORRECTION = re.compile(
    r"\b(?:instead|not at|replac\w*|changed|revised|moved|rescheduled|typo|old|"
    r"disregard|correct\w*|now|rather than)\b|改|调整|作废|更正|旧|原|不是|不要|印错|写错",
    re.I,
)
SPLIT_PHRASES = r"[.!?。！？,，;；\n\r]"
CLAUSES = re.compile(r"(?<=[。！？!?,，;；])|(?<=\.)\s+|[\n\r]+|(?i:\s+(?=because\b))")


def usual_supported(text):
    """An unchanged door or room says nothing about an unchanged time."""
    remaining = re.sub(
        r"\b(?:usual|regular|normal|same) (?:pickup |meeting )?(?:point|place|gate|classroom|room|location|spot|door|address)\b"
        r"|\b(?:place|location|venue|gate|room|door|spot) (?:is )?(?:unchanged|the same|as usual)\b"
        r"|(?:场地|地点|接送点|大门|校门|地址|位置)(?:仍然|依然|还是|保持)?(?:不变|照旧|照常|和往常一样)",
        " ",
        text,
        flags=re.I,
    )
    if re.search(
        r"[零一二三四五六七八九十两\d]点(?:整|半|一刻|\d|接|来|[一二三四五六七八九十]|[。！ ，,]|$)",
        remaining,
    ):
        return False
    return bool(
        PICKUP_USUAL.search(remaining)
        or re.search(
            r"\b(?:usual|regular|same|normal) time\b|原时间|原来的时间|平时的?时间|老时间",
            remaining,
            re.I,
        )
        or re.fullmatch(
            r"\s*(?:as usual|unchanged|no change|on schedule|照常|不变|按原计划)[.!。！]?\s*",
            remaining,
            re.I,
        )
    )


def clock_issue(text, value, slots):
    if not slots:
        return None  # A separate check requires an explicit usual pickup.
    spelling = r"(?<!\d)0?" + str(int(value[:2])) + r"[:：]" + value[3:] + r"(?!\d)"
    chosen = re.compile(spelling)
    clauses = [p for p in re.split(SPLIT_PHRASES, text) if chosen.search(p)]
    if not clauses:
        return "unsupported"
    for phrase in clauses:
        if re.search(
            r"\b(?:gates?|hall|building|room|centre|center|office|doors?|desk|venue|site|shop|pool)\s+(?:will )?(?:clos\w+|shut\w*)\b"
            r"|闭馆|关门|闭园|清场|闭校|锁门",
            phrase,
            re.I,
        ):
            return "not_pickup"
        if TRIP.search(phrase) or NON_PICKUP.search(phrase) or VEHICLE.search(phrase):
            # "Practice starts 15:30 and ends 16:30" can still support 16:30.
            if (
                not re.search(
                    rf"(?:\b(?:pick[- ]?up|collect|finish(?:es)?|ends?|dismissal)(?: (?:is|at)){{0,2}}|结束|放学)\s*{spelling}"
                    rf"|{spelling}\s*(?:来接|接走|接人|下课|结束|放学|散场)",
                    phrase,
                    re.I,
                )
                or len(clocks(phrase)) <= 1
            ):
                return "not_pickup"
        if re.search(
            rf"(?:\bfrom|instead of|replacing|原定|原来|从)\s*{spelling}"
            rf"|{spelling}\s*(?:开场|签到|集合|开始|只是开始|改为|改到|调整为|作废|是旧|印错|写错)",
            phrase,
            re.I,
        ):
            return "not_pickup"
    if VEHICLE.search(text) and not any(RELEASE.search(p) for p in clauses):
        return "transport"
    handoff = re.compile(
        r"\b(?:pick[- ]?up|collect(?:ion)?|pick (?:the |your )?(?:kids|children|students|child|them) up)\b"
        r"|来接|接娃|接孩子|接学生|接人|接走|接回|门接",
        re.I,
    )
    # When the club states both an end and a later family collection, an
    # explicit pickup has priority. The model must select that exact clock.
    if (
        len(slots) > 1
        and any(
            handoff.search(p) and clocks(p) and value not in clocks(p)
            for p in re.split(SPLIT_PHRASES, text)
        )
        and not any(handoff.search(p) for p in clauses)
        and not CORRECTION.search(text)
    ):
        return "multiple"
    direct = any(handoff.search(p) for p in clauses)
    if len(slots) > 1 and not (
        CORRECTION.search(text) or re.search(r"\bnot\b|不要", text, re.I)
    ):
        others = [
            p
            for p in re.split(SPLIT_PHRASES, text)
            if any(c != value for c in clocks(p))
        ]
        if not all(
            START_ONLY.search(p)
            or NON_PICKUP.search(p)
            or TRIP.search(p)
            or (
                direct
                and not handoff.search(p)
                and re.search(
                    r"结束|下课|开场|\b(?:ends?|finish(?:es)?|dismissal)\b", p, re.I
                )
            )
            for p in others
        ):
            return "multiple"
    # Accept a direct child release, an explicit correction of that release,
    # or a short clock-only confirmation. Do not infer pickup from an event name.
    if (
        len(slots) == 1
        and RELEASE.search(text)
        and any(
            re.fullmatch(rf"\s*(?:时间|时刻)(?:是|为|[:：])?\s*{spelling}\s*", p)
            for p in clauses
        )
    ):
        return None
    if any(RELEASE.search(p) for p in clauses):
        return None
    # A passive verb needs an inclusive subject. Bare team roles do not
    # establish membership (e.g. "sopranos can be picked up").
    if any(
        re.search(
            r"\b(?:all [a-z]+|everyone|everybody|your child) (?:can|will|must|should|may) be (?:picked up|collected)\b",
            p,
            re.I,
        )
        for p in clauses
    ):
        return None
    if (
        len(slots) == 1
        and RELEASE.search(text)
        and any(
            re.search(r"(?:最终|接送|放学|确定).{0,4}时间|\bfinal time\b", p, re.I)
            for p in clauses
        )
    ):
        return None
    if (
        RELEASE.search(text)
        and any(
            CORRECTION.search(p)
            or re.fullmatch(
                rf"\s*(?:(?:现在)?是|it is|it['’]s)?\s*{spelling}\s*", p, re.I
            )
            for p in clauses
        )
        and CORRECTION.search(text)
    ):
        return None
    if re.fullmatch(
        rf"\s*(?:今天)?\s*{spelling}\s*(?:确定了?|准时|confirmed)?(?:[，,]\s*(?:not|不是)\s*{SPAN})?[。.!！]?\s*",
        text,
        re.I,
    ):
        return None
    if NORMAL.search(text) and any(
        re.search(r"exit|离场|接", p, re.I) for p in clauses
    ):
        return None
    return "not_pickup"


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


# Resolve a time in a longer note only if there is a unique family clause
# and each other clock belongs to a separate, recognisable task. No voting
# across messages. Do not promote a time the local reader did not select.
DIRECT_CHILD = re.compile(
    r"\b(?:pick (?:your |the )?(?:child|children|kids|students|them) up|"
    r"(?:collect|pick up|meet) (?:your |the )?(?:child|children|kids|students)|"
    r"(?:parent|guardian|family|student) pick[- ]?up|"
    r"(?:please )?(?:come for |be .{1,30} for )?(?:pick[- ]?up|collect(?:ion)?)(?=\s+(?:is|at|from|by|as|today|will be|\d)|\s*[,.!?]|$)|"
    r"(?:children|students) (?:will be |are )?released to (?:their |the )?(?:families|parents|guardians))\b"
    r"|接(?:孩子|人|娃|学生|小朋友|回)|(?:门|馆|池|家长).{0,18}(?:来|到|准时)?接(?:[。，、！\s]|$)|家长.{0,25}来接",
    re.I,
)
# A competing clock requires a separate purpose, not just a role like "staff".
LOGISTICS = re.compile(
    r"\b(?:put .{1,28} away|lock up|tidy up|pack (?:up|away)|unload|clean[- ]?up|"
    r"come out|opens?|closes?|closing|photos?|photographs?|roll call|sound check|(?:bus|shuttle|van) (?:gets? back|returns?)|"
    r"(?:come(?: in)?|arrive) to (?:watch|help)|(?:staff|teachers?|volunteers?|coaches?) (?:will |must )?(?:meet|meeting|report|leave|return|have a meeting)s?)\b"
    r"|(?:工作人员|老师|教师|志愿者).{0,8}(?:开会|到场|报到|进场|到岗|集会|会议|收拾)|"
    r"摄影|合影|拍照|上岸|换装|借书|还书|签到|答疑|回执|闭馆|关门|出炉|唱完|演完|开门|开馆|彩排开始",
    re.I,
)
ADMIN = re.compile(
    r"\b(?:submit|bring|hand in|return|sign|send|pay|complete|fill out)\b.{0,35}\b(?:forms?|fees?|slips?|paperwork|reports?|replies|books?)\b"
    r"|(?:带|交|填写|签|还|缴).{0,12}(?:单|表|费|回执|图书|书本)",
    re.I,
)
QUALIFIER = re.compile(
    r"\b(?:except|unless|depending|without|wrong|not|nor|never|instead|"
    r"permission|with consent|only|previous|still checking|might|can['’]t|cannot|may(?! (?:come(?: in)?|arrive) to (?:watch|help)))\b"
    r"|只限|未确认|之前|之后|不|勿|别按|另行|改到|视情况|仅限|只针对|有条件",
    re.I,
)
BACK_REFERENCE = re.compile(
    r"^(?:but|however|otherwise|alternatively|or|if not|unless|then|that|this|it|except|update)\b"
    r"|^(?:不过|但是?|否则|不然|或者|要不|如果|除非|届时|该安排|这一时间|这个时间|此时|上面|以上)",
    re.I,
)
PEOPLE_MOVING = re.compile(
    r"\b(?:stay|remain|leaving|leave|released?|later|earlier|dismissal|collected)\b"
    r"|留下|留校|留堂|晚走|先走|晚点|早退|提前走|接送|放人|散学",
    re.I,
)


def separate_task(part, vote, day):
    """A form deadline may have its own day. A competing release may not."""
    clocks_here = clocks(part)
    if (
        vote in clocks_here
        or WINDOW.search(part)
        or DIRECT_CHILD.search(part)
        or PICKUP_USUAL.search(part)
    ):
        return False
    if re.fullmatch(r"(?:any questions|questions|有问题吗)[?？]", part, re.I):
        return True
    if any(r.search(part) for r in (QUALIFIER, UNCERTAIN, DENIED, PEOPLE_MOVING)):
        return False
    # Only an explicit non-child object can disambiguate another "collect".
    other = re.sub(
        r"\b(?:collect|pick up) (?:the |your )?(?:framed )?(?:drawings|artwork|photos|books|costumes|uniforms|equipment)\b",
        "",
        part,
        flags=re.I,
    )
    if re.fullmatch(
        r"(?:staff|coaches?|teachers?|volunteers?) (?:will )?(?:meet|have a meeting) at "
        + SPAN
        + r"[.!,;]?",
        part,
        re.I,
    ):
        return True
    if RELEASE.search(other):
        return False
    if ADMIN.search(part):
        return not CORRECTION.search(part)
    if different_day(part, day) or OTHER_OCCURRENCE.search(part) or LIMIT.search(part):
        return False
    if not clocks_here:
        return True
    return (
        len(clocks_here) == 1
        and not CORRECTION.search(part)
        and any(r.search(part) for r in (LOGISTICS, TRIP, START_ONLY, NON_PICKUP))
    )


def focused_handoff(activity, record, place, raw, reason):
    """Review one literal instruction only after checking its full context."""
    if reason not in {
        "subject",
        "not_pickup",
        "multiple",
        "limit",
        "pending",
        "start_only",
        "occasion",
        "transport",
    }:
        return
    votes = [p.get("choice") for p in record["passes"]]
    if (
        not votes
        or votes[0] in (None, "ask", "off")
        or any(v != votes[0] for v in votes[1:])
    ):
        return
    vote = votes[0]
    if any(
        test.search(raw)
        for test in (
            PLACE_PENDING,
            NEW_PLACE,
            PLACE_CONTRAST,
            RETRACTED,
            APPROVAL,
            CONDITION,
            CANCEL,
            CALLED_OFF,
            NO_FAMILY,
            PICKUP_LATER,
            PROVISIONAL,
            UNSUPPORTED,
        )
    ) or SUBSET.search(ALL_GROUPS.sub("", raw)):
        return
    if place_mismatch(raw, place) or site_issue(raw, place):
        return
    parts = [p.strip() for p in CLAUSES.split(raw) if p.strip()]
    if len(parts) < 2:
        return
    anchors = [
        i
        for i, p in enumerate(parts)
        if (DIRECT_CHILD.search(p) or PICKUP_USUAL.search(p))
        and (
            clocks(p) == [vote]
            or (not clocks(p) and vote == activity["usual"] and usual_supported(p))
        )
    ]
    if len(anchors) != 1:
        return
    index = anchors[0]
    chosen = parts[index]
    if any(
        test.search(chosen)
        for test in (OTHER_TARGET, QUALIFIER, DENIED, VEHICLE, WINDOW)
    ):
        return
    if VEHICLE.search(raw) and not re.search(
        r"\b(?:meet|collect|pick up) your (?:child|children|kids)\b|您家.{0,16}家长接|家长.{0,20}接孩子",
        raw,
        re.I,
    ):
        return
    for i, part in enumerate(parts):
        if i == index:
            continue
        if i > index and BACK_REFERENCE.search(part):
            return
        if not separate_task(part, vote, activity.get("day")):
            return
    outcome, _ = evaluate(activity, record, place, raw, chosen, clocks(chosen))
    if outcome == vote:
        return chosen


def blocking_span(text, reason):
    """Point to a literal part of the original notice. Never rewrite its words."""
    tests = {
        "group": (SUBSET,),
        "sequence": (END_CLOCK,),
        "condition": (CONDITION,),
        "approval": (APPROVAL,),
        "place": (PLACE_PENDING, NEW_PLACE, PLACE_CONTRAST, LANDMARK, GATE),
        "pending": (PICKUP_LATER, PROVISIONAL, UNCERTAIN),
        "withdrawn": (RETRACTED,),
        "occasion": (OTHER_DAY, OTHER_OCCURRENCE),
        "subject": (OTHER_TARGET, CANCEL, CALLED_OFF),
        "limit": (LIMIT,),
        "start_only": (START_ONLY, NON_PICKUP),
        "outside": (UNSUPPORTED,),
        "urgent": (URGENT,),
        "transport": (
            OPTIONAL_RIDE,
            VEHICLE,
        ),
        "not_pickup": (NON_PICKUP, START_ONLY, TRIP),
    }
    for test in tests.get(reason, ()):
        match = test.search(text)
        if match and len(match[0].strip()) >= 2:
            return match[0]
    return None


def decide(activity, record, place=""):
    return inspect_notice(activity, record, place)[:2]


# An instruction to come right away needs direct contact, regardless of
# the usual time, activity status or what a model labelled "off".
URGENT = re.compile(
    r"\b(?:come|arrive|return|collect|pick up|pick .{0,20} up|get here|please report)\b"
    r"[^,;!?.\n]{0,40}\b(?:right away|immediately|asap|as soon as possible|now|at once)\b"
    r"|\b(?:immediately|urgently|please now)\s+(?:come|arrive|collect|pick up)\b"
    r"|(?:赶快|赶紧|立即|马上|尽快|速来|立刻|现在就).{0,12}(?:来|接|到校|回校|赶到|到场)",
    re.I,
)
OPTIONAL_RIDE = re.compile(
    r"\b(?:can (?:also |still )?|may |optional |choose |opt (?:in|for)|offer(?:ing)? ).{0,35}"
    r"\b(?:bus|shuttle|van|ride|walk|transport|drive)\b|"
    r"\b(?:bus|shuttle|van|ride|transport)\b[^.?!]{0,32}\b(?:optional|alternative|available on request)\b"
    r"|(?:可以|可选|也可|自愿|有需要).{0,10}(?:坐车|乘车|班车|校车|接驳车|自行回家)",
    re.I,
)


# A family cannot rely on a proposed release before the stated end.
# A correction may legitimately replace a time, so check explicit end and
# pickup roles, not the relative order of every two clocks in the note.
END_CLOCK = re.compile(
    rf"\b(?:ends?|finishes?|wraps? up|is over)\b\s*(?:at\s*)?{SPAN}"
    rf"|(?:下课|结束|放学|散场|练到|上到|排练到)(?:时间)?(?:是|在|到|为)?\s*{SPAN}"
    rf"|{SPAN}\s*(?:下课|结束|放学|散场)",
    re.I,
)


def conflicting_release(text):
    times = clocks(text)
    if not times or len(times) < 2:
        return False
    for part in CLAUSES.split(text):
        if not PICKUP_WORD.search(part) and not DIRECT_CHILD.search(part):
            continue
        for time in clocks(part):
            if ruled_out(part, time):
                continue
            for hit in END_CLOCK.finditer(text):
                end = clocks(hit[0])[0]
                if end > time and not ruled_out(text, end):
                    return (time, end)
    return False


def inspect_notice(activity, record, place):
    """Return exactly the text and optional window checked for this decision."""
    idx = next(
        (
            i
            for i in reversed(range(len(activity["notes"])))
            if activity["notes"][i][0] == "club"
        ),
        None,
    )
    if idx is None:
        return "ask", "no_club", None, None
    if record["source"] != idx:
        raise ValueError("Mismatched source")
    raw_text = activity["notes"][idx][1]
    if URGENT.search(raw_text):
        return "ask", "urgent", raw_text, None
    if OPTIONAL_RIDE.search(raw_text):
        return "ask", "transport", raw_text, None
    if clocks(raw_text) is None:
        return "ask", "bad_clock", raw_text, None
    text = relevant_notice(raw_text)
    if conflicting_release(text):
        return "ask", "sequence", text, None
    slots = clocks(text)
    answer, reason = evaluate(activity, record, place, raw_text, text, slots)
    if answer == "ask":
        clause = focused_handoff(activity, record, place, raw_text, reason)
        if clause:
            return record["passes"][0]["choice"], "focused", clause, None
    return answer, reason, text, (slots if reason == "window" else None)


def evaluate(activity, record, place, raw_text, text, slots):
    if PLACE_PENDING.search(raw_text) or place_mismatch(text, place):
        return "ask", "place"
    if (
        different_day(text, activity.get("day")) or OTHER_OCCURRENCE.search(text)
    ) and not (not slots and cancellation_only_today(text)):
        return "ask", "occasion"
    if APPROVAL.search(text):
        return "ask", "approval"
    if UNCERTAIN.search(text) or PICKUP_LATER.search(text) or PROVISIONAL.search(text):
        return "ask", "pending"
    issue = scope_issue(text, slots, place)
    if issue:
        return "ask", issue
    # A 12-hour window should never produce a 24-hour manual time selector.
    if UNSUPPORTED.search(
        re.sub(
            r"^(?:更正[:：]\s*)?(?:上午|早上)通知(?:写错了?|有误|印错了?)[，,。]\s*",
            "",
            text,
        )
    ):
        return "ask", "outside"
    if WINDOW.search(text) and not re.search(
        r"改|调整|moved|changed|rescheduled", text, re.I
    ):
        return "ask", "window" if explicit_window(text, slots) else "interval"
    # "Moved to X from Y" names an old clock, not an open-ended start.
    limits = re.sub(
        rf"\b(?:changed|moved|rescheduled)\s+to\s+{SPAN}\s+from\s+{SPAN}",
        "",
        text,
        flags=re.I,
    )
    if LIMIT.search(limits):
        return "ask", "limit"
    if len(slots) == 1 and (START_ONLY.search(text) or NON_PICKUP.search(text)):
        # The only clock might be for arrival even if a later clause says
        # "pick up as usual". Require pickup to be explicit at that clock.
        direct = [
            s for s in re.split(r"[.!?。！？,，;；]", text) if re.search(CLOCK, s)
        ]
        if not all(CHILD_ACTION.search(s) and not NON_PICKUP.search(s) for s in direct):
            return "ask", "start_only"
    votes = [r.get("choice") for r in record["passes"]]
    if not votes or len(votes) > 2:
        return "ask", "incomplete"
    # A repeated off vote alone must never remove an appointment.
    negative = re.search(
        r"\b(?:not|never|(?:is|was|are|were|has|have|had|did)n['’]t|no longer)\s+"
        r"(?:(?:been|being|actually|really|yet|officially|going to be)\s+)*(?:cancel|called off|off\b)"
        r"|(?:没有|没|不|未|并非|不会|并不|不必|不用)(?:被|再|打算|正式|真的)?(?:取消|暂停|停课|停练|停训|停办)|取消了?提前",
        text,
        re.I,
    )
    no_family = NO_FAMILY.search(text)
    cancel = CANCEL.search(text) or CALLED_OFF.search(text) or no_family
    # "Cancelled, please collect now" is an urgent request, not a day off.
    # Only remove the actual exemption (e.g. "no family pickup required").
    other = NO_FAMILY.sub("", text)
    if (
        cancel
        and (no_family or (not slots and not VEHICLE.search(text)))
        and (
            DIRECT_CHILD.search(other)
            or re.search(
                r"\b(?:please |must |need to |now |immediately |come to )(?:come (?:to |for )?)?(?:collect|pick[- ]?up|get (?:your|the))\b"
                r"|(?:请|赶快|需要|赶紧|务必|立即|马上|尽快|提前|现在|仍要|还是要|记得).{0,16}接(?:人|孩子|走|回|娃|学生)?",
                other,
                re.I,
            )
        )
    ):
        return "ask", "subject"
    if no_family and (
        slots
        or re.search(
            r"\b(?:however|update|actually|change of plan|correction|still need|do need|must collect)\b"
            r"|更正|补充|实际|变动|仍需|需要接|还得|还是要|现在要|现在需要|请务必",
            text,
            re.I,
        )
    ):
        return "ask", "subject"
    if cancel and VEHICLE.search(text):
        # "Practice is on, but the bus will take all children home" affirms
        # the ride. Other contrasts may reverse an earlier instruction.
        ride_text = re.sub(
            r"^(?:the )?(?:club|practice|class|training) is on,?\s+but\s+(?=(?:the )?(?:school )?(?:bus|van|shuttle) will take all )",
            "",
            text,
            flags=re.I,
        )
        if (
            not slots
            and no_family
            and not negative
            and not SERVICE_OFF.search(text)
            and not SUBSET.search(ALL_GROUPS.sub("", text))
            and re.search(
                r"\b(?:all|every) (?:families|parents?|guardians?|students?|children)\b|所有家长|全体家长"
                r"|\b(?:is|will be) (?:bringing|taking) your child (?:all the way )?home\b"
                r"|\bwill (?:travel|go|ride|be taken|be brought|be driven|take (?:all )?(?:the |your )?(?:child|children|students|kids)) (?:directly )?home\b|(?:孩子|学生|统一|直接|校车).{0,5}送(?:回|到)家",
                text,
                re.I,
            )
            and not re.search(
                r"\b(?:except|instead|but|not|unless|some|only|can(?! skip pick[- ]?up)|may|could|optional|failed|unable|ignore|disregard|previous|used to|excluding)\b|除外|但是|不过|改由|仍需|还要|部分|仅|可以|可选|自愿|不能|无法|未能|忽略|原计划|原定",
                ride_text,
                re.I,
            )
            and "off" in votes
            and all(v in ("ask", "off") for v in votes)
        ):
            return "off", "cancelled"
        # A cancelled ride is distinct from a direct family release. Keep a
        # usual time only with an explicit family instruction and a model vote.
        if (
            not slots
            and SERVICE_OFF.search(text)
            and not negative
            and not re.search(
                r"\b(?:except|never|not|no|ignore|disregard|do not|unless)\b|不按|不再|别|勿|取消接|不用|无需|禁止",
                text,
                re.I,
            )
        ):
            if (
                PICKUP_USUAL.search(text)
                and usual_supported(text)
                and re.search(r"\b(?:parents?|families|guardians?)\b|家长", text, re.I)
                and all(v == activity["usual"] for v in votes)
            ):
                return activity["usual"], "family"
        # Never turn a cancelled vehicle into a cancelled appointment. Require
        # one explicit family instruction plus the same time in every reading.
        remainder, removed = SERVICE_OFF.subn("", text)
        if (
            removed == 1
            and not (
                CANCEL.search(remainder)
                or NO_FAMILY.search(remainder)
                or CALLED_OFF.search(remainder)
            )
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
        if (
            PICKUP_USUAL.search(text)
            or NORMAL.search(text)
            or (
                no_family
                and re.search(
                    r"\b(?:but|except|instead|except for)\b|但是|改由|仍需|还要|除外",
                    text,
                    re.I,
                )
            )
            or (
                not no_family
                and re.search(
                    r"\b(?:extra|additional|optional)\b|\bonly (?:the )?(?:early|late|extra|morning|afternoon|first|last)\b|加练|加课|仅取消|只取消",
                    text,
                    re.I,
                )
            )
        ):
            return "ask", "subject"
        if not no_family and re.search(
            r"(?<!no )(?<!without )\b(?:instead|replac\w*|switch\w* to|students? (?:stay|remain)|children (?:stay at school|remain))\b"
            r"|改为|改成|换成|代替|改上|留校|改看|另有安排",
            text,
            re.I,
        ):
            return "ask", "subject"
        if not no_family and (CONTINUES.search(text) or not CANCELLABLE.search(text)):
            return "ask", "subject"
        if slots and CHILD_ACTION.search(text) and not no_family:
            return "ask", "subject"
        if "off" in votes and all(v in ("off", "ask") for v in votes):
            return "off", "cancelled"
        return "ask", "unclear"
    # A clock in a discarded staff-only sentence can induce a retry. Keep
    # the usual pickup only if the model itself chose it, it is explicitly
    # restated, and no replacement time, negation or cancellation remains.
    if (
        text != raw_text
        and not slots
        and PICKUP_USUAL.search(text)
        and usual_supported(text)
        and votes[0] == activity["usual"]
        and "off" not in votes
        and not DENIED.search(text)
        and not re.search(
            r"\b(?:not|never|no|skip|ignore|instead)\b|不按|不要|取消|请勿|别按",
            text,
            re.I,
        )
    ):
        return activity["usual"], "same"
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
    if (
        len(slots) == 1
        and v == slots[0] == activity["usual"]
        and re.search(r"(?:接送|接孩子|接人)时间(?:和地点|、地点)?(?:都)?不变", text)
        and not OTHER_TARGET.search(text)
        and re.search(
            rf"(?:仍为|还是|依然是)\s*{SPAN}\s*(?:[东西南北正侧]大?门)?[。！!]?\s*$",
            text,
        )
        and not ruled_out(text, v)
    ):
        return v, "same"
    if v not in slots and not (v == activity["usual"] and usual_supported(text)):
        return "ask", "unsupported"
    issue = clock_issue(text, v, slots)
    if issue:
        return "ask", issue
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
        decision, reason, checked, window = inspect_notice(
            a, v, week["places"][a["place"]]
        )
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
        for name in (
            "held",
            "reply",
            "replyFromHold",
            "approved",
            "attention",
            "sequence",
        ):
            rows[-1].pop(name, None)
        if decision == "ask" and v["source"] is not None:
            note = a["notes"][v["source"]][1]
            if reason == "sequence":
                rows[-1]["sequence"] = list(conflicting_release(checked))
            attention = blocking_span(note, reason)
            if attention:
                rows[-1]["attention"] = attention
        rows[-1].pop("checkedText", None)
        if checked is not None and checked != a["notes"][v["source"]][1]:
            rows[-1]["checkedText"] = checked
        if window is not None:
            rows[-1]["window"] = window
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
