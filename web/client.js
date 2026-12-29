'use strict';
const $ = (id) => document.getElementById(id);
const { plan, proof, votes } = JSON.parse($('payload').textContent);
const { adults, places, minutes, weekOf } = plan;
const esc = (x) =>
  String(x).replace(
    /[&<>"']/g,
    (s) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[s],
  );
const paint = (id, h) => {
  $(id).innerHTML = h;
};
const say = (s) => {
  $('live').textContent = s;
};
const times = (s) => Number(s.slice(0, 2)) * 60 + Number(s.slice(3));
const dayAt = (i) => new Date(Date.parse(weekOf + 'T00:00Z') + 86400000 * i);
const people = ['#164cb4', '#096e61', '#944177', '#824804', '#424eaf', '#803734'];
const paper = ['#e6efff', '#dff4ee', '#fae6f0', '#fff1cb', '#edeafa', '#fde9e1'];
const tone = (i) => '--tint:' + people[i] + ';--wash:' + paper[i];
const [preferredLanguage, initialId] = location.hash.slice(1).split('/');
let zh = preferredLanguage === 'zh' || (!preferredLanguage && navigator.language.startsWith('zh'));
let rows, active;
const T = (en, cn) => (zh ? cn : en);
function reset() {
  rows = plan.rows.map((r) => {
    const row = { ...r, approved: false, held: false, reply: false, replyFromHold: false };
    if (
      row.window &&
      (!Array.isArray(row.window) ||
        row.window.length !== 2 ||
        !row.window.every((t) => typeof t === 'string' && /^([01]\d|2[0-3]):[0-5]\d$/.test(t)) ||
        row.window[0] >= row.window[1] ||
        times(row.window[1]) - times(row.window[0]) > 180 ||
        row.decision !== 'ask' ||
        row.reason !== 'window')
    ) {
      delete row.window;
      row.reason = 'interval';
      row.time = null;
      row.decision = 'ask';
    }
    return row;
  });
  active =
    rows.find((r) => r.id === initialId) ||
    rows.find((r) => r.id === plan.conflicts[0]?.first) ||
    rows[0];
  render();
}
const weekDay = (i) =>
  zh ? '周' + '一二三四五六日'[i] : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][i];
const mday = (i) =>
  dayAt(i).toLocaleDateString(zh ? 'zh-CN' : 'en-US', {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  });
const byDay = (list) =>
  [...list].sort(
    (a, b) =>
      a.day - b.day ||
      times(a.time || a.usual) - times(b.time || b.usual) ||
      (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
  );
function conflicts(list) {
  const out = [];
  for (let i = 0; i < adults.length; i++) {
    const a = byDay(list.filter((r) => r.time && r.adult === i));
    for (let k = 1; k < a.length; k++) {
      const x = a[k - 1],
        y = a[k];
      const need = minutes[x.place][y.place],
        have = (y.day - x.day) * 1440 + times(y.time) - times(x.time);
      if (have < need) out.push({ x, y, have, need, short: need - have });
    }
  }
  return out;
}
const involves = (c, r) => c.x.id === r.id || c.y.id === r.id;
const blockers = (r) => conflicts(rows).filter((c) => involves(c, r));
const label = (r) =>
  r.time || (r.decision === 'off' ? T('No pickup', '无需接送') : T('Check', '待核对'));
const initials = (i) =>
  '<span class="person" style="' + tone(i) + '"><i></i>' + esc(adults[i]) + '</span>';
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
// A draft contains the date and the question only. Even if a label contains a
// child’s name, it need not be copied along with the club’s private messages.
function followUp(r) {
  const day = mday(r.day) + ' (' + weekDay(r.day) + ')';
  const questions = {
    sequence: [
      'the pickup seems earlier than the end of the activity. When should we arrive?',
      '通知里的接人时刻好像比活动结束时间早，请问该几点到？',
    ],
    urgent: [
      'do you need someone there right now? Where should we meet?',
      '现在就需要家长到场吗？请确认碰面地点。',
    ],
    group: [
      'which group should we follow, and when and where should we collect?',
      '请问我们按哪一组的安排，几点、在哪里接？',
    ],
    subject: [
      'does the activity still run? Do we need to pick up the children, and when?',
      '孩子的活动还照常吗？需要家长来接吗？如果需要，请问几点接？',
    ],
    condition: [
      'which arrangement is now in effect? When and where should we meet?',
      '现在按哪种安排执行？请问接人的时间和地点确定了吗？',
    ],
    withdrawn: [
      'what time and meeting point replace the withdrawn instruction?',
      '原通知作废后，最新的接送时间和地点是什么？',
    ],
    multiple: [
      'which of the times is for our pickup, and where should we meet?',
      '请问我们按哪个时刻接人，在哪里集合？',
    ],
    not_pickup: [
      'what time should we collect the children after the activity?',
      '请问活动结束后应该几点接孩子？',
    ],
    place: [
      'which gate or meeting point should we use, and at what time?',
      '请问从哪个门或集合点接，具体几点？',
    ],
    approval: [
      'has the change been approved, and what is the final pickup time?',
      '这次改动获批了吗？最终几点接？',
    ],
    pending: [
      'has the pickup time been settled yet? Where should we meet?',
      '接送时间定下来了吗？在哪里接？',
    ],
    transport: [
      'is the activity still on? If so, when and where should a parent collect?',
      '活动还照常进行吗？如果需要家长来接，请问几点、在哪里接？',
    ],
    occasion: [
      'could you confirm the time and location for this specific session?',
      '请确认这一天的活动几点结束、在哪里接。',
    ],
    limit: [
      'what is the full pickup window? Is there a fixed time?',
      '可以接人的时段是几点到几点？有指定时间吗？',
    ],
    start_only: [
      'when does the activity finish, and where should we collect?',
      '活动几点结束，在哪里接？',
    ],
    window: [
      'is the whole pickup window available, and where should we meet?',
      '整个时段都可以接吗？请问在哪里接？',
    ],
  };
  if (
    r.reason === 'sequence' &&
    Array.isArray(r.sequence) &&
    r.sequence.length === 2 &&
    r.sequence.every((x) => exactTime(x))
  ) {
    const [pickup, end] = r.sequence;
    return T(
      'For ' +
        day +
        ', I see ' +
        pickup +
        ' and an end time of ' +
        end +
        '. What time should we be there?',
      '您好，关于' +
        day +
        '的活动，通知写了 ' +
        pickup +
        '，结束时间是 ' +
        end +
        '。请问该几点到？',
    );
  }
  const q = questions[r.reason] || [
    'could you confirm the pickup time and meeting place?',
    '请问几点、在哪里接？',
  ];
  return T('For ' + day + ', ' + q[0], '您好，关于' + day + '的活动，' + q[1]);
}
function render() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  const approved = rows.filter((x) => x.approved);
  const picks = approved.filter((x) => x.time);
  const unclear = byDay(rows.filter((x) => x.decision === 'ask'));
  const issues = conflicts(rows);
  $('trace').textContent = T('Run evidence', '运行记录');
  $('lang').textContent = T('中文', 'English');
  $('print').textContent = T('Print', '打印');
  $('reset').textContent = T('Reset week', '恢复原计划');
  $('question').textContent = T('Who’s picking up?', '这周谁去接？');
  $('scope').textContent = T(
    'Check the club notes, allow time between stops and confirm each pickup.',
    '对照社团通知，留出路上时间，逐项确认接送安排。',
  );
  paint(
    'meter',
    '<div class="row"><span>' +
      T('Reviewed', '已复核') +
      '</span><b>' +
      approved.length +
      ' / ' +
      rows.length +
      '</b></div><div class="meterline">' +
      rows.map((x, i) => '<i class="' + (i < approved.length ? 'done' : '') + '"></i>').join('') +
      '</div>',
  );
  const firstYear = dayAt(0).getUTCFullYear();
  const lastYear = dayAt(6).getUTCFullYear();
  const dated = (i, year) => T(mday(i) + ', ' + year, year + '年' + mday(i));
  $('range').textContent =
    firstYear === lastYear
      ? T(mday(0) + ' – ' + dated(6, lastYear), dated(0, firstYear) + ' – ' + mday(6))
      : dated(0, firstYear) + ' – ' + dated(6, lastYear);
  paint('key', adults.map((_, i) => initials(i)).join(''));
  paint(
    'week',
    Array.from(
      { length: 7 },
      (_, day) =>
        '<div class="day ' +
        (active.day === day ? 'chosen' : '') +
        '"><div class="date">' +
        weekDay(day) +
        ' <b>' +
        dayAt(day).getUTCDate() +
        '</b></div>' +
        byDay(rows.filter((r) => r.day === day))
          .map((r) => {
            const bad = issues.some((c) => involves(c, r));
            return (
              '<button data-select="' +
              r.id +
              '" aria-pressed="' +
              (r === active) +
              '" class="slot ' +
              (r.time ? '' : r.decision) +
              (r.approved ? ' approved' : '') +
              (r.reply ? ' manual' : '') +
              '" style="' +
              tone(r.adult) +
              '"><span class="old">' +
              (r.reply
                ? T('Your entry', '手动录入')
                : r.time === r.usual
                  ? T('Usual', '照常')
                  : r.decision === 'ask'
                    ? r.usual
                    : '<s>' + r.usual + '</s>') +
              '</span><span class="clock">' +
              label(r) +
              '</span><span class="name">' +
              esc(r.name) +
              '</span>' +
              (r.time
                ? initials(r.adult)
                : '<span class="person">' + T('No export', '不导出') + '</span>') +
              (bad
                ? '<span class="short" title="' + T('Travel conflict', '路程冲突') + '">!</span>'
                : '') +
              '</button>'
            );
          })
          .join('') +
        '</div>',
    ).join(''),
  );
  // The selected stops must also work without any unconfirmed waypoint.
  // Directed buffers need not satisfy the triangle inequality.
  const selectedIssues = conflicts(picks);
  drawRoute(issues, selectedIssues);
  drawDetails();
  const count = picks.length;
  const valid = count > 0 && !picks.some((r) => blockers(r).length) && !selectedIssues.length;
  const explanation = selectedIssues
    .map(({ x, y, short }) =>
      T(
        'Calendar paused. ' +
          x.name +
          ' to ' +
          y.name +
          ' is ' +
          short +
          ' min short with only the confirmed stops. Review the route or change the assignment.',
        '暂缓导出。仅按已确认项计算，从' +
          x.name +
          '到' +
          y.name +
          '还差 ' +
          short +
          ' 分钟。请核对路线或改派接送人。',
      ),
    )
    .join(' ');
  const waiting = rows.length - approved.length;
  const bundle = T(
    count + ' pickup' + (count === 1 ? '' : 's') + ' selected',
    '选中 ' + count + ' 项接送',
  );
  const summary = T(
    waiting + ' to review. Only confirmed pickups go into the calendar.',
    waiting + ' 项待复核。仅导出确认过的接送时间。',
  );
  const callbacks = unclear
    .map((r) => {
      const q = followUp(r);
      return (
        '<li><button data-select="' +
        r.id +
        '">' +
        esc(r.name) +
        '</button><span>' +
        esc(q) +
        '</span></li>'
      );
    })
    .join('');
  paint(
    'questions',
    callbacks
      ? '<details><summary>' +
          T(
            'Follow up with ' + unclear.length + ' club' + (unclear.length === 1 ? '' : 's'),
            '待联系的社团 · ' + unclear.length,
          ) +
          '</summary><p class="meta">' +
          T(
            'Copy a question to send yourself. No messages leave this page.',
            '复制问题后可自行询问。页面不会发送任何消息。',
          ) +
          '</p><ul>' +
          callbacks +
          '</ul></details>'
      : '',
  );
  paint(
    'handoff',
    '<div><h3>' +
      bundle +
      '</h3><p class="meta">' +
      summary +
      (explanation ? '</p><p class="blocked-note" role="alert">' + esc(explanation) : '') +
      '</p></div><div class="buttons"><button id="next" class="secondary" ' +
      (!waiting ? 'disabled' : '') +
      '>' +
      T('Next to review', '下一条') +
      '</button><button id="export" class="primary" ' +
      (!valid ? 'disabled' : '') +
      '>' +
      T('Save calendar (.ics)', '导出日历 (.ics)') +
      '</button></div>',
  );
  $('privacy').textContent = T(
    'Local times. Use a new calendar for this snapshot. Edits last until you close or reload this page.',
    '采用本地时间。请将快照导入新日历，刷新或关闭页面后本次选择将丢失。',
  );
  paint(
    'printout',
    '<h2>' +
      esc($('range').textContent) +
      '</h2><p>' +
      summary +
      esc(explanation) +
      '</p><table><thead><tr><th>' +
      T('Day', '日期') +
      '</th><th>' +
      T('Club', '社团') +
      '</th><th>' +
      T('Place', '地点') +
      '</th><th>' +
      T('Pickup', '时间') +
      '</th><th>' +
      T('Who', '接送人') +
      '</th></tr></thead><tbody>' +
      byDay(valid ? picks : [])
        .map(
          (r) =>
            '<tr>' +
            [
              mday(r.day),
              r.name,
              places[r.place],
              r.time + (r.reply ? T(' (your entry)', '（手动录入）') : ''),
              adults[r.adult],
            ]
              .map((v) => '<td>' + esc(v) + '</td>')
              .join('') +
            '</tr>',
        )
        .join('') +
      '</tbody></table>' +
      [
        [T('Ask the club', '联系社团'), unclear],
        [T('No pickup needed', '已确认无需接送'), approved.filter((r) => r.decision === 'off')],
        [
          T('Pending or blocked', '待确认或有冲突'),
          byDay(rows.filter((r) => r.decision !== 'ask' && (!r.approved || (!valid && r.time)))),
        ],
      ]
        .filter(([, items]) => items.length)
        .map(
          ([title, items]) =>
            '<p><b>' +
            title +
            '</b> · ' +
            items
              .map((r) =>
                esc(
                  mday(r.day) + ' ' + r.name + (r.reply ? T(' (your entry)', '（手动录入）') : ''),
                ),
              )
              .join(' / ') +
            '</p>',
        )
        .join(''),
  );
}
function drawRoute(issues, selectedIssues) {
  const subsetOnly = !issues.length && selectedIssues.length > 0;
  if (subsetOnly) issues = selectedIssues;
  const c = issues.find((pair) => involves(pair, active)) || issues[0];
  if (!c) {
    const unresolved = rows.filter((r) => r.decision === 'ask');
    const scheduled = rows.filter((r) => r.time).length;
    const clear = scheduled
      ? T(
          'No conflicts among ' + scheduled + ' timed pickups',
          '已排时间的 ' + scheduled + ' 项接送没有路程冲突',
        )
      : T('No timed pickups yet', '暂时没有确定的接送时间');
    const notice = unresolved.length
      ? T(
          'Route check incomplete · ' + unresolved.length + ' unresolved',
          '路线尚未核对完 · 还有 ' + unresolved.length + ' 项待确认',
        )
      : clear;
    const detail = unresolved.length
      ? clear +
        T('. ', '。') +
        T(
          'Check the remaining notices before relying on the route.',
          '请先核对其余通知，再安排完整路线。',
        )
      : T('Based on the travel time you allowed between stops.', '依据设定的地点间预留时间计算。');
    paint(
      'route',
      '<div class="routeHead"><h3 class="' +
        (unresolved.length ? 'attention' : 'fine') +
        '">' +
        notice +
        '</h3>' +
        (unresolved.length
          ? '<button class="jump" data-select="' +
            unresolved[0].id +
            '">' +
            T('Review next question', '查看待确认项') +
            ' →</button>'
          : '') +
        '</div><p class="routeText">' +
        detail +
        '</p>',
    );
    return;
  }
  const { x, y, have, need, short } = c;
  let move = null;
  for (const r of subsetOnly ? [] : [y, x]) {
    const candidate = adults.findIndex(
      (_, i) =>
        i !== r.adult &&
        !conflicts(rows.map((a) => (a === r ? { ...a, adult: i } : a))).some((d) => involves(d, r)),
    );
    if (candidate !== -1) {
      move = { r, candidate };
      break;
    }
  }
  const stop = (r) =>
    '<div class="stop"><strong>' +
    (x.day === y.day ? '' : weekDay(r.day) + ' ') +
    r.time +
    '</strong>' +
    esc(places[r.place]) +
    '</div>';
  const who = esc(adults[x.adult]);
  paint(
    'route',
    '<div class="routeHead"><h3>' +
      (subsetOnly
        ? T('Confirmed stops', '仅已确认项')
        : weekDay(x.day) + (x.day !== y.day ? ' – ' + weekDay(y.day) : '')) +
      ' · <span class="deficit">' +
      T(who + ' is ' + short + ' min short', who + ' 还差 ' + short + ' 分钟') +
      '</span></h3><span class="meta">' +
      T(
        issues.length + ' travel conflict' + (issues.length === 1 ? '' : 's'),
        issues.length + ' 处路程冲突',
      ) +
      '</span></div><p class="routeText">' +
      T(
        'The two stops are ' +
          have +
          ' minutes apart. You set aside ' +
          need +
          ' minutes for this trip, including pickup time.',
        '两次接送相隔 ' + have + ' 分钟，这段路和接人需要预留 ' + need + ' 分钟。',
      ) +
      '</p><div class="track">' +
      stop(x) +
      '<div class="ruler"><div style="width:' +
      (100 * have) / need +
      '%"></div><span>' +
      have +
      T(' min', ' 分钟') +
      '</span><span>−' +
      short +
      T(' min', ' 分钟') +
      '</span></div>' +
      stop(y) +
      '</div>' +
      (move
        ? '<button id="reassign" data-adult="' +
          move.candidate +
          '" data-id="' +
          move.r.id +
          '" class="action">' +
          T(
            'Assign ' + esc(move.r.name) + ' to ' + esc(adults[move.candidate]),
            '由 ' + esc(adults[move.candidate]) + ' 接 ' + esc(move.r.name),
          ) +
          '</button>'
        : '<button class="action" data-select="' +
          y.id +
          '">' +
          T('Review the second pickup', '核对第二次接送') +
          '</button>'),
  );
}
function note(r, i) {
  const [from, body] = r.notes[i];
  const picked = r.source === i;
  let msg = esc(body);
  if (picked && r.decision === 'ask' && !r.held && typeof r.attention === 'string' && r.attention) {
    const offset = body.indexOf(r.attention);
    if (offset >= 0)
      msg =
        esc(body.slice(0, offset)) +
        '<mark class="attention">' +
        esc(r.attention) +
        '</mark>' +
        esc(body.slice(offset + r.attention.length));
  }
  if (picked && r.time && !r.reply)
    msg = msg.replace(/(?<!\d)(\d{1,2})[:：](\d{2})(?!\d)/g, (s, h, m) =>
      h.padStart(2, '0') + ':' + m === r.time ? '<mark>' + s + '</mark>' : s,
    );
  return (
    '<div class="note ' +
    (picked ? 'selected' : '') +
    '"><div class="sourceTitle"><span>' +
    T('Note ', '消息 ') +
    (i + 1) +
    '</span><span>' +
    (picked
      ? T('Latest from club', '社团最新通知')
      : from === 'club'
        ? T('Older club note', '社团旧通知')
        : T('Group chat', '群友发言')) +
    '</span></div><p>' +
    msg +
    '</p></div>'
  );
}
function chooseTime(r) {
  if (!r.window) return '';
  const [first, last] = r.window;
  const span = times(last) - times(first);
  if (span <= 0 || span > 180)
    return (
      '<p class="reason">' +
      T('Check this interval directly with the club.', '请直接向社团核实这段时间。') +
      '</p>'
    );
  const options = [];
  for (let i = times(first); i <= times(last); i++) {
    const time =
      String(Math.floor(i / 60)).padStart(2, '0') + ':' + String(i % 60).padStart(2, '0');
    const proposed = rows.map((x) => (x === r ? { ...x, time } : x));
    const blocked = conflicts(proposed).some((c) => involves(c, r));
    options.push(
      '<option value="' +
        time +
        '" ' +
        (r.time === time ? 'selected' : '') +
        '>' +
        time +
        (blocked ? T(' · conflict', ' · 有冲突') : '') +
        '</option>',
    );
  }
  return (
    '<div class="row window"><label for="pickTime">' +
    T('Your time', '你选的时间') +
    '<small>' +
    first +
    ' – ' +
    last +
    '</small></label><select id="pickTime"><option value="">' +
    T('Decide later', '稍后核对') +
    '</option>' +
    options.join('') +
    '</select></div>'
  );
}

// A phone call or a reply can resolve an outstanding question. It never
// modifies the archived inference, approval, meeting place or travel matrix.
function replyControls(r) {
  if (r.reply)
    return (
      '<button id="removeReply">' +
      T('Discard entry and ask again', '撤销录入，重新核对') +
      '</button>'
    );
  if (r.decision !== 'ask' || r.window) return '';
  return (
    '<details class="reply" id="reply"><summary>' +
    T('Record a reply from the club', '记录社团的回复') +
    '</summary><p>' +
    T(
      'Use a direct reply for this child. If the day or place changed, update the week and travel times first.',
      '仅记录社团对这个孩子的明确答复。日期或地点变了，请先更新周计划和路程。',
    ) +
    '</p><label for="replyKind">' +
    T('What did the club confirm?', '社团确认的安排') +
    '</label><select id="replyKind"><option value="time">' +
    T('Pickup at this location', '仍在这里接') +
    '</option><option value="off">' +
    T('No family pickup needed', '家长无需接送') +
    '</option></select><div id="clockEntry"><label for="replyAt">' +
    T('Local time (24 h)', '接送时间（24 小时制）') +
    '</label><input id="replyAt" autocomplete="off" autocapitalize="none" type="text" placeholder="HH:mm" required pattern="([01][0-9]|2[0-3]):[0-5][0-9]" aria-describedby="clockHint"><small id="clockHint">' +
    T('Use two digits each for hours and minutes.', '小时和分钟各填两位数字。') +
    '</small></div><label class="attest"><input id="replyChecked" type="checkbox" autocomplete="off"><span id="replyText">' +
    attestation(r, false) +
    '</span></label><button id="recordReply" disabled>' +
    T('Save for review', '录入后待复核') +
    '</button></details>'
  );
}
function attestation(r, off) {
  return esc(
    T('The club confirmed ', '社团已确认 ') +
      r.name +
      ' · ' +
      r.date +
      (off
        ? T(' needs no family pickup.', ' 无需家长接送。')
        : T(' at ', ' 在 ') + places[r.place] + T(' at this time.', ' 按这个时间接。')),
  );
}
const exactTime = (v) => typeof v === 'string' && /^([01]\d|2[0-3]):[0-5]\d$/.test(v);
function replyReady() {
  if (active.decision !== 'ask' || active.window || active.reply || !$('replyChecked')?.checked)
    return false;
  return (
    $('replyKind').value === 'off' ||
    ($('replyKind').value === 'time' && exactTime($('replyAt').value))
  );
}
function drawDetails() {
  const r = active;
  const rest = r.notes.map((n, i) => (i === r.source ? '' : note(r, i))).join('');
  const action = r.held
    ? T('Keep on follow-up list', '保留在联系清单')
    : r.approved
      ? T('Undo review', '撤销复核')
      : r.time
        ? T('Confirm pickup', '确认接送')
        : r.decision === 'off'
          ? T('Confirm no pickup', '确认无需接送')
          : T('Leave out and follow up', '先不导出，稍后核对');
  const blocked = r.time && blockers(r).length;
  const copy = guide[r.reason];
  const orig = plan.rows.find((x) => x.id === r.id);
  const hold = r.held
    ? T('Restore proposal', '恢复原建议')
    : T('Set aside and ask the club', '搁置并联系社团');
  const extra = r.reply || orig.decision === 'ask' ? '' : '<button id="hold">' + hold + '</button>';
  paint(
    'detail',
    '<div><div class="label">' +
      weekDay(r.day) +
      ' · ' +
      mday(r.day) +
      '</div><h2 id="detailName" tabindex="-1">' +
      esc(r.name) +
      '</h2><div class="place">' +
      (r.reason === 'place' ? T('Previous place · ', '原地点 · ') : '') +
      esc(places[r.place]) +
      '</div><div class="times"><div><small>' +
      T('Usual', '平时') +
      '</small><s style="text-decoration:' +
      (r.time === r.usual || r.decision === 'ask' ? 'none' : 'line-through') +
      '">' +
      r.usual +
      '</s></div><span class="arrow">→</span><div><small>' +
      (r.reply
        ? T('Your entry', '手动录入')
        : r.reason === 'picked'
          ? T('Your choice', '人工选择')
          : T('Club note', '本次')) +
      '</small><strong>' +
      label(r) +
      '</strong></div></div></div><div>' +
      (r.source !== null ? note(r, r.source) : '') +
      (rest
        ? '<details ' +
          (r.source === null ? 'open' : '') +
          '><summary>' +
          T('Other messages', '其他消息') +
          ' (' +
          (r.notes.length - (r.source !== null ? 1 : 0)) +
          ')</summary>' +
          rest +
          '</details>'
        : '') +
      '<p class="reason">' +
      T(...copy) +
      '</p>' +
      (r.decision === 'ask'
        ? '<div class="draft"><label for="draft">' +
          T('Ask the club', '向社团确认') +
          '</label><textarea id="draft" readonly rows="3">' +
          esc(followUp(r)) +
          '</textarea><button id="selectDraft">' +
          T('Select text', '选中问句') +
          '</button> · ' +
          T('Nothing is sent', '不会自动发送') +
          '</div>'
        : '') +
      '</div><div class="controls">' +
      replyControls(r) +
      chooseTime(r) +
      (r.time || r.window
        ? '<div class="row"><label for="adult">' +
          T('Pickup by', '接送人') +
          '</label><select id="adult">' +
          adults
            .map(
              (x, i) =>
                '<option value="' +
                i +
                '" ' +
                (r.adult === i ? 'selected' : '') +
                '>' +
                esc(x) +
                '</option>',
            )
            .join('') +
          '</select></div>'
        : '') +
      '<button class="' +
      (r.approved ? 'secondary' : 'primary') +
      '" id="confirm" ' +
      (blocked && !r.approved ? 'disabled' : '') +
      ' ' +
      (r.held ? 'hidden' : '') +
      '>' +
      action +
      '</button><small>' +
      (r.held
        ? T('On your follow-up list. Excluded from the calendar.', '已加入联系清单，不会写入日历。')
        : blocked
          ? T('Resolve the travel conflict first.', '请先处理路程冲突。')
          : r.approved
            ? T('Reviewed on this device.', '已在本机复核。')
            : T(
                'Nobody will be notified. Confirm arrangements directly.',
                '不会自动通知任何人，请直接确认分工。',
              )) +
      '</small>' +
      extra +
      '</div>',
  );
}
function showProof() {
  const selected = votes.find((v) => v.id === active.id);
  const original = plan.rows.find((x) => x.id === active.id);
  const local = proof.mode === 'local';
  const calls = votes.flatMap((v) => v.passes).filter((r) => !r.reused);
  const result = proof.checks && Object.values(proof.checks).every((v) => v === null);
  const sources = proof.outputs
    .map((e) => '<p>' + esc(e.name) + '<br><code>' + esc(e.sha256) + '</code></p>')
    .join('');
  paint(
    'traceData',
    '<h2>' +
      T('How this week was made', '这一周的生成记录') +
      '</h2><p>' +
      (local ? T('Local inference', '本地推理') : 'TEST — no inference') +
      ' · ' +
      esc(proof.model) +
      ' · ' +
      calls.length +
      T(' calls in ', ' 次调用，共 ') +
      (proof.elapsedMs / 1000).toFixed(1) +
      ' s</p><p>' +
      T(
        'This file replays saved results. It does not run a model or upload your choices.',
        '本文件回放已保存结果，不运行模型，也不上传你的选择。',
      ) +
      '</p><h3>' +
      esc(active.name) +
      '</h3>' +
      (active.source === null
        ? '<p>' + T('No club notice, no model call.', '无社团通知，未调用模型。') + '</p>'
        : note(original, original.source) +
          '<p>' +
          (original.checkedText
            ? '<b>' +
              T('Text kept for the pickup check', '复核时采用的原文') +
              '</b><br>' +
              esc(original.checkedText) +
              '</p><p>' +
              T(
                'Spark read the entire notice. The check set aside a separate instruction.',
                'Spark 读取整条通知。复核时分开处理了另一项安排。',
              ) +
              '</p><p>'
            : '') +
          T('Choices', '选项') +
          ' · ' +
          selected.choices.map(esc).join(' / ') +
          '</p><table><thead><tr><th>' +
          T('Reading', '读取') +
          '</th><th>' +
          T('Spark output', '本机输出') +
          '</th><th>' +
          T('Time', '耗时') +
          '</th></tr></thead><tbody>' +
          selected.passes
            .map(
              (v, i) =>
                '<tr><td>' +
                (i + 1) +
                '</td><td><code>' +
                esc(v.raw ?? v.choice) +
                '</code></td><td>' +
                esc(v.ms ?? '—') +
                ' ms</td></tr>',
            )
            .join('') +
          '</tbody></table>') +
      '<p>' +
      T(...guide[original.reason]) +
      '</p><h3>SparkACEHarness</h3><p><code>' +
      esc(proof.harness) +
      '</code></p><p>' +
      esc(proof.gateway) +
      ' → ' +
      esc(proof.skill) +
      ' → ' +
      T('file and date checks', '文件及日期核对') +
      (result ? ' ✓' : ' !') +
      '</p><details><summary>' +
      T('Original file hashes', '原始文件摘要') +
      '</summary>' +
      sources +
      '</details>',
  );
  $('proof').showModal();
}
function fold(line) {
  let n = 0,
    out = '';
  for (const c of line) {
    const size = new TextEncoder().encode(c).length;
    if (n + size > 75) {
      out += '\r\n ';
      n = 1;
    }
    out += c;
    n += size;
  }
  return out;
}
const safeText = (x) =>
  x
    .replace(/\\/g, '\\\\')
    .replace(/[;,]/g, (s) => '\\' + s)
    .replace(/\r\n|\r|\n/g, '\\n');
function calendar() {
  const ready = byDay(rows.filter((x) => x.approved && x.time));
  if (!ready.length || conflicts(ready).length || ready.some((x) => blockers(x).length)) return;
  const stamp = new Date().toISOString().replace(/[-:]/g, '').split('.')[0] + 'Z';
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//After Class//Family pickups//EN',
    'CALSCALE:GREGORIAN',
  ];
  for (const r of ready) {
    const next = ready.find(
      (p) => p.adult === r.adult && (p.day > r.day || (p.day === r.day && p.time > r.time)),
    );
    const duration = next
      ? Math.min(5, (next.day - r.day) * 1440 + times(next.time) - times(r.time))
      : 5;
    const start = r.date.replace(/-/g, '') + 'T' + r.time.replace(':', '') + '00';
    lines.push(
      'BEGIN:VEVENT',
      'UID:' +
        r.id +
        '-' +
        r.date +
        '-' +
        proof.inputs[0].sha256.slice(0, 14) +
        '@after-class.invalid',
      'DTSTAMP:' + stamp,
      'DTSTART:' + start,
      'DURATION:PT' + duration + 'M',
      'SUMMARY:' + safeText(T('Pickup', '接送') + ' · ' + r.name + ' · ' + adults[r.adult]),
      'LOCATION:' + safeText(places[r.place]),
      ...(r.reply
        ? [
            'DESCRIPTION:' +
              safeText(
                T('Manually entered after a reply from the club.', '根据社团回复手动录入。'),
              ),
          ]
        : []),
      'CLASS:PRIVATE',
      'END:VEVENT',
    );
  }
  lines.push('END:VCALENDAR');
  const txt = lines.map(fold).join('\r\n') + '\r\n';
  const url = URL.createObjectURL(new Blob([txt], { type: 'text/calendar;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = 'pickups-' + weekOf + '.ics';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
  say(T('Calendar download requested', '已请求下载日历文件'));
}
function choose(r, scroll = true) {
  active = r;
  render();
  if (
    scroll &&
    (matchMedia('(max-width:1190px)').matches || $('detail').getBoundingClientRect().bottom < 0)
  )
    $('detail').scrollIntoView({ block: 'nearest' });
  say(r.name + ' ' + label(r));
}
function assign(r, i) {
  r.adult = i;
  r.approved = false;
  for (const c of conflicts(rows)) {
    c.x.approved = false;
    c.y.approved = false;
  }
  choose(r);
}
document.addEventListener('input', (e) => {
  if (e.target.id !== 'replyAt') return;
  lastSave = null;
  $('replyChecked').checked = false;
  $('recordReply').disabled = true;
  const v = e.target.value;
  e.target.setAttribute('aria-invalid', String(!!v && !exactTime(v)));
});
document.addEventListener('change', (e) => {
  if (e.target.id === 'replyKind') {
    const off = e.target.value === 'off';
    $('clockEntry').hidden = off;
    $('replyAt').value = '';
    $('replyAt').required = !off;
    $('replyAt').removeAttribute('aria-invalid');
    $('replyChecked').checked = false;
    paint('replyText', attestation(active, off));
  }
  if (e.target.id === 'replyKind' || e.target.id === 'replyChecked') {
    $('recordReply').disabled = !replyReady();
  }
  if (e.target.id === 'adult') assign(active, Number(e.target.value));
  if (e.target.id === 'pickTime' && active.window) {
    const value = e.target.value;
    const [first, last] = active.window;
    if (value && (!/^([01]\d|2[0-3]):[0-5]\d$/.test(value) || value < first || value > last))
      return;
    Object.assign(active, {
      time: value || null,
      decision: value || 'ask',
      reason: value ? 'picked' : 'window',
    });
    assign(active, active.adult);
    $('pickTime').focus({ preventScroll: true });
  }
});
// Saving replaces the form and can leave a different control under the
// finger. A repeated tap there must not confirm, discard or export a pickup.
// WebKit can report both taps as detail=1. Keep keyboard review independent.
let lastSave;
document.addEventListener('keydown', (e) => {
  if (e.repeat && e.key === 'Enter' && e.target.closest('button')) e.preventDefault();
});
document.addEventListener('click', (e) => {
  if (
    lastSave &&
    e.detail > 0 &&
    performance.now() - lastSave.at < 600 &&
    Math.hypot(e.clientX - lastSave.x, e.clientY - lastSave.y) < 28
  ) {
    e.preventDefault();
    return;
  }
  lastSave = null;
  const b = e.target.closest('button');
  if (!b || b.disabled) return;
  const id = b.id;
  const focus = (q) => document.querySelector(q)?.focus({ preventScroll: true });
  if (b.dataset.select) {
    choose(rows.find((r) => r.id === b.dataset.select));
    focus('.slot[data-select="' + active.id + '"]');
    return;
  }
  switch (id) {
    case 'recordReply': {
      if (!replyReady()) break;
      lastSave = e.detail > 0 ? { x: e.clientX, y: e.clientY, at: performance.now() } : null;
      const time = $('replyKind').value === 'off' ? null : $('replyAt').value;
      Object.assign(active, {
        reply: true,
        replyFromHold: active.held,
        held: false,
        decision: time || 'off',
        time,
        reason: 'reply',
      });
      assign(active, active.adult);
      focus('#detailName');
      say(
        T(
          'Manual entry. Check the new plan before confirming.',
          '已手动录入。请核对新安排，再单独确认。',
        ),
      );
      break;
    }
    case 'removeReply': {
      if (!active.reply) break;
      const original = plan.rows.find((x) => x.id === active.id);
      const held = active.replyFromHold;
      Object.assign(active, {
        reply: false,
        replyFromHold: false,
        held,
        decision: 'ask',
        reason: held ? 'held' : original.reason,
        time: null,
      });
      assign(active, active.adult);
      // A restored held item stays on the follow-up list and never exports.
      if (held) {
        active.approved = true;
        render();
      }
      focus('#reply summary');
      say(T('Back on the follow-up list.', '已恢复至联系清单。'));
      break;
    }
    case 'selectDraft':
      $('draft').focus();
      $('draft').select();
      say(T('Selected. Copy to use the question.', '已选中，可自行复制。'));
      break;
    case 'next': {
      const order = byDay(rows),
        i = order.indexOf(active);
      choose([...order.slice(i + 1), ...order.slice(0, i + 1)].find((x) => !x.approved) || active);
      focus('#next');
      break;
    }
    case 'hold': {
      const r = active,
        o = plan.rows.find((x) => x.id === r.id);
      if (o.decision === 'ask') break;
      const held = !r.held;
      Object.assign(
        r,
        held
          ? { time: null, decision: 'ask', reason: 'held' }
          : { time: o.time, decision: o.decision, reason: o.reason },
        { held, approved: held },
      );
      for (const c of conflicts(rows)) {
        c.x.approved = false;
        c.y.approved = false;
      }
      render();
      focus('#hold');
      say(
        held
          ? T('Moved to follow-up', '已加入联系清单')
          : T('Proposal restored. Review again.', '已恢复，请再次复核。'),
      );
      break;
    }
    case 'confirm':
      if (active.held) break;
      if (active.approved || !blockers(active).length) {
        active.approved = !active.approved;
        render();
        focus('#confirm');
        say(
          active.name +
            ' ' +
            (active.approved ? T('reviewed', '已复核') : T('unchecked', '已撤销')),
        );
      }
      break;
    case 'lang':
      zh = !zh;
      render();
      break;
    case 'reassign':
      assign(
        rows.find((r) => r.id === b.dataset.id),
        Number(b.dataset.adult),
      );
      focus('#adult');
      break;
    case 'trace':
      showProof();
      break;
    case 'close':
      $('proof').close();
      break;
    case 'reset':
      if (confirm(T('Clear all reviews and changes to this week?', '清空本周复核和分工调整？')))
        reset();
      break;
    case 'print':
      window.print();
      break;
    case 'export':
      calendar();
      break;
  }
});
reset();
if (initialId && active.id === initialId && matchMedia('(max-width:1190px)').matches) {
  $('detail').scrollIntoView({ block: 'start' });
}
