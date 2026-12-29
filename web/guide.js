'use strict';
const guide = {
  sequence: [
    'A pickup appears to come before the activity ends. Check both times with the club.',
    '接送时刻似乎早于活动结束时间。请向社团核对两个时刻。',
  ],
  urgent: [
    'This may need a response now. Read the whole notice and contact the club directly before using this plan.',
    '这条消息可能需要立即处理。请先读完通知，直接联系社团核实。',
  ],
  focused: [
    'The highlighted time comes from the family pickup instruction. Check the other details in this note before confirming.',
    '标出的时刻出自家长接送安排。确认前，再核对一下这条通知的其他内容。',
  ],
  group: [
    'Different groups can have different arrangements. This plan does not know which group applies.',
    '不同分组的安排可能不同。这里没有孩子所在组的信息。',
  ],
  subject: [
    'This notice may concern a separate event or an item to collect. Check whether your child needs a ride.',
    '通知可能说的是另一件事或领取物品。请核实孩子的活动和接送安排。',
  ],
  condition: [
    'The arrangement depends on a condition or another update. Confirm it first.',
    '接送安排还取决于某个条件或后续通知，请先核实。',
  ],
  multiple: [
    'The notice gives more than one possible time. Confirm which applies to this pickup.',
    '通知里有多个时刻，请确认哪一个适用于这次接送。',
  ],
  withdrawn: [
    'A prior instruction was withdrawn. Check for a replacement before leaving.',
    '原通知已撤回或作废，出发前请确认新安排。',
  ],
  not_pickup: [
    'This time may refer to a different task or the start of an activity. Confirm the pickup time.',
    '模型选出的时间可能是旧通知或活动开始的时间。',
  ],
  approval: [
    'A change still needs approval. Ask for the final decision before leaving.',
    '改动还需要批准，出发前请确认最终决定。',
  ],
  occasion: [
    'A time may refer to another session. Confirm this date before using it.',
    '时刻可能属于另一场活动，请先核对这一次的日期和时间。',
  ],
  limit: [
    'The notice gives a time limit. Ask when the pickup should happen.',
    '这条通知给的是时间界限，具体什么时候接还需核实。',
  ],
  transport: [
    'Check whether your child has a ride or still needs to be collected.',
    '请核对孩子是否已安排车辆，还需不需要家长接。',
  ],
  family: [
    'The ride was cancelled. The club still asks families to collect. Confirm who can go.',
    '接送车取消了，社团仍要求家长来接。请先确认谁能去。',
  ],
  place: [
    'The meeting place may have changed. Check the location and update the travel plan before using this pickup.',
    '通知可能更改了接送点。请核实地点，更新路程后再安排。',
  ],
  start_only: [
    'The time may be for another task or the start of an activity. Ask when to collect.',
    '这个时刻可能是其他安排或活动开始时间，请确认何时来接。',
  ],
  interval: [
    'A time interval needs clarification. Ask the club for a pickup time.',
    '这条通知给出了一段时间，请向社团确认具体接送时间。',
  ],
  window: [
    'The club gives a pickup window. Pick a time yourself or leave it for follow-up.',
    '通知允许在一段时间内接送，请自行选定时刻或保留待核对。',
  ],
  reply: [
    'You entered this after speaking to the club. Review it separately from the original notice.',
    '这是你向社团核实后手动记录的安排，需单独复核。原通知保留不变。',
  ],
  picked: [
    'You chose a time within the window. Confirm the arrangement before export.',
    '你在允许的时段内选择了时间。请核实安排后再导出。',
  ],
  held: [
    'You put this suggestion on hold. Ask the club before adding it to your calendar.',
    '你已搁置这条建议，请先向社团确认。',
  ],
  no_cancel: [
    'No clear cancellation in the notice. Verify with the club.',
    '原文没有明确取消，请联系社团。',
  ],
  rejected: ['The notice explicitly rejects this time.', '建议的时间已被通知明确否定。'],
  no_club: ['Only chat messages. Ask the organizer for a time.', '只有群友消息，请和组织者确认。'],
  pending: ['There is a question or an unresolved change.', '时间还在讨论中，请联系组织者。'],
  bad_clock: ['The announced clock time is invalid.', '通知里有无效的时间。'],
  outside: [
    'A change is outside this planner’s same-day, 24-hour format.',
    '可能涉及跨日、相对时间或场地变化，请人工核对。',
  ],
  incomplete: ['The model did not return a usable choice.', '模型未能给出可用的答案。'],
  split: ['The two readings disagree. Ask before making a plan.', '两次判断不一致，请先核对。'],
  unclear: ['No firm pickup time could be confirmed.', '无法确定接送时间。'],
  unsupported: ['The time is missing from the notice.', '建议时间缺少原文依据。'],
  cancelled: [
    'A family pickup may no longer be needed. Check directly with the organizer.',
    '这次可能无需家长接送。请直接向社团核实。',
  ],
  changed: [
    'The latest club notice changes the usual time. Check it before accepting.',
    '最新通知与平时时间不同，请先核对。',
  ],
  same: ['The club notice supports the usual time.', '最新通知与平时的时间一致。'],
};
