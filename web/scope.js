const $ = (id) => document.getElementById(id);
const sets = JSON.parse($('studyData').textContent);
const all = sets.flatMap((s) => s.rows.map((row) => ({ ...row, batch: s.name, week: s.week })));
const index = new Map(all.map((row) => [row.id, row]));
const group = (name) => sets.find((s) => s.name === name);
const [lang, start, placeInStudy] = location.hash.slice(1).split('/');
let zh = lang === 'zh' || (!lang && navigator.language.startsWith('zh'));
const T = (en, cn) => (zh ? cn : en);
const locale = () => (zh ? 'zh' : 'en');
const phrase = (tag) =>
  tag === 'ask' ? T('Ask the club', '请核实') : tag === 'off' ? T('No pickup', '无需接送') : tag;
const pretty = (name) =>
  name === 'development'
    ? T('Targeted examples', '针对性样例')
    : name === 'both'
      ? 'M + N'
      : name.toUpperCase();
const titles = [...document.querySelectorAll('[data-zh]')].map((el) => [el, el.textContent]);
const seenBefore = (set) => !['both', 'm', 'n'].includes(set);
const add = (parent, tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== null && text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
};
const put = (id, text) => ($(id).textContent = text);
const matches = (r, batch) => (batch === 'both' ? ['m', 'n'].includes(r.batch) : r.batch === batch);
const filters = {
  all: (r) => true,
  better: (r) => r.old !== r.expected && r.current === r.expected,
  worse: (r) => r.old === r.expected && r.current !== r.expected,
  missed: (r) => r.current !== r.expected,
  first: (r) => r.first !== r.expected,
};
let weather = false;
let set = index.get(start)?.batch || 'both';
if (placeInStudy === 'both' && index.has(start) && matches(index.get(start), 'both')) set = 'both';
let filter = 'all',
  target = index.has(start) ? start : 'm33',
  visible = [];
let hasSelected = index.has(start);
// Coalesce rapid keyboard selections so a long run through the cases
// changes the fragment once per frame, not once per DOM event.
let pendingLink;
function linkState() {
  cancelAnimationFrame(pendingLink);
  pendingLink = requestAnimationFrame(writeLink);
}
function writeLink() {
  if (!hasSelected && location.hash === '#' + locale()) return;
  const hash = '#' + locale() + (hasSelected ? '/' + target + (set === 'both' ? '/both' : '') : '');
  if (location.hash !== hash) {
    try {
      history.replaceState(null, '', hash);
    } catch {
      location.hash = hash;
    }
  }
}
function quote(el, text, part) {
  const i = part ? text.indexOf(part) : -1;
  if (i < 0) {
    el.textContent = text;
    return;
  }
  el.append(text.slice(0, i));
  add(el, 'mark', part);
  el.append(text.slice(i + part.length));
}
function showPair() {
  const stem = weather ? (zh ? 't11' : 't12') : zh ? 't09' : 't10';
  $('attendance').setAttribute('aria-pressed', String(!weather));
  $('weather').setAttribute('aria-pressed', String(weather));
  put(
    'title',
    weather
      ? T('Is that time final?', '这个时间定了吗？')
      : T('What got cancelled?', '取消的是哪件事？'),
  );
  document.title = 'After Class · ' + $('title').textContent;
  document.querySelector('.lede').textContent = weather
    ? T(
        'Both notices give 17:35. One club has settled its rain plan. The other still needs to call the families back.',
        '两条通知都有 17:05。一条已经敲定，另一条要看天气。家长能把哪一个写进日历？',
      )
    : T(
        'Two club notices. On its second reading of each, Spark says no pickup. Only one family should stay home.',
        '两条通知，第二次读的时候，Spark 都说不用接。其实只有一条取消了孩子的活动。',
      );
  put('pairId', stem.toUpperCase() + ' A/B');
  $('pair').replaceChildren();
  for (const suffix of ['a', 'b']) {
    const r = index.get(stem + suffix),
      article = add($('pair'), 'article', null, 'piece');
    const quoteEl = add(article, 'blockquote');
    const focus = weather
      ? suffix === 'a'
        ? T('whatever the weather', '已经敲定')
        : T('only in dry weather', '天气允许才会')
      : suffix === 'a'
        ? T('Practice', '排练')
        : T('parent meeting', '家长会');
    quote(quoteEl, r.notes[r.source][1], focus);
    const foot = add(article, 'div', null, 'lineup');
    const line = add(foot, 'span', 'Spark');
    add(line, 'code', r.passes.map((p) => p.raw.trim()).join(' → '));
    add(foot, 'b', phrase(r.current), 'tag ' + (r.current === 'ask' ? 'ask' : ''));
  }
  $('inspect').onclick = () => {
    set = 'development';
    filter = 'all';
    target = stem + 'b';
    hasSelected = true;
    renderSet();
    linkState();
    $('browse').scrollIntoView();
    $('casePicker').focus({ preventScroll: true });
  };
}
function tally(rows, field) {
  const misses = rows.filter((r) => r[field] !== r.expected),
    extra = misses.filter((r) => r[field] === 'ask').length;
  return {
    exact: rows.length - misses.length,
    extra,
    wrong: misses.length - extra,
    answers: rows.filter((r) => r[field] === r.expected && r[field] !== 'ask').length,
    wrongOff: misses.filter((r) => r[field] === 'off').length,
    asked: rows.filter((r) => r[field] === 'ask').length,
  };
}
function option(parent, key, label) {
  const el = add(parent, 'option', label);
  el.value = key;
}
function choices() {
  const picker = $('setPicker');
  picker.replaceChildren();
  let list = add(picker, 'optgroup');
  list.label = T('After the final freeze', '固定版本后首次测试');
  option(list, 'both', T('M + N · 84 new cases', 'M + N · 84 条新题'));
  option(list, 'm', T('M · Family inbox', 'M · 家庭消息'));
  option(list, 'n', T('N · Gym pickup', 'N · 体育馆接送'));
  list = add(picker, 'optgroup');
  list.label = T('Used for development', '已用于开发');
  for (const s of sets.slice(0, -2))
    option(list, s.name, pretty(s.name) + ' · ' + s.rows.length + T(' cases', ' 条'));
  picker.value = set;
}
function renderSet() {
  choices();
  const rows = all.filter((r) => matches(r, set)),
    n = rows.length,
    dev = seenBefore(set);
  const relevant = sets.filter((s) => matches({ batch: s.name }, set));
  const want = rows.filter((r) => r.expected === 'ask').length,
    old = tally(rows, 'old'),
    current = tally(rows, 'current');
  const limit = n - want;
  const first = dev && set !== 'development';
  const calls = relevant.reduce((sum, s) => sum + s.calls, 0);
  put(
    'series',
    pretty(set) +
      '  /  ' +
      (dev ? T('Development replay', '开发回放') : T('Final test', '最终测试')),
  );
  put(
    'method',
    dev
      ? T(
          'We used these cases to improve the checks. Keep the first result separate from the later replay. Both use the same saved Spark readings.',
          '这批题已经用于修改程序。初次结果与后来的回放分列，采用同一批 Spark 原始回答。',
        )
      : T(
          'Two versions of the review rules, one set of local Spark readings. These fictional cases were first scored after the rules were frozen.',
          '先固定审查规则，再打开这批虚构题的答案。两版规则用的是同一批本地 Spark 原始回答。',
        ),
  );
  const ledger = $('ledger');
  ledger.replaceChildren();
  const table = add(ledger, 'table'),
    head = add(add(table, 'thead'), 'tr'),
    body = add(table, 'tbody');
  for (const label of [
    T('Review', '审查版本'),
    T('Exact', '答对'),
    T('Wrong time', '错给时间'),
    T('False “off”', '误判不用接'),
    T('Extra asks', '多问'),
  ]) {
    add(head, 'th', label).scope = 'col';
  }
  function tableRow(label, sha, s, cls) {
    const tr = add(body, 'tr', null, cls);
    const h = add(tr, 'th', label);
    h.scope = 'row';
    add(h, 'small', sha);
    for (const v of [s.exact + '/' + n, s.wrong - s.wrongOff, s.wrongOff, s.extra])
      add(tr, 'td', v);
  }
  tableRow(T('Previous', '原发布版'), '8423e45', old);
  if (first) tableRow(T('First try', '首次测试'), group(set).trial, tally(rows, 'first'), 'trial');
  tableRow(dev ? T('Replay', '当前回放') : T('Revised', '修订版'), '55b6401', current, 'live');
  const gains = rows.filter(filters.better).length,
    losses = rows.filter(filters.worse).length;
  put(
    'summary',
    T(
      'Of ' +
        limit +
        ' notices with a definite answer, the revised checks got ' +
        current.answers +
        ' right. The key asks for clarification on ' +
        want +
        '. Across all ' +
        n +
        ', ' +
        gains +
        ' improved and ' +
        losses +
        ' went backwards.',
      '有 ' +
        limit +
        ' 条通知有确定答案，新版直接答对 ' +
        current.answers +
        ' 条。另有 ' +
        want +
        ' 条本就该核实。共 ' +
        n +
        ' 条中，新版改对了 ' +
        gains +
        ' 条，也把原本对的 ' +
        losses +
        ' 条改错了。',
    ),
  );
  const info = $('scoring');
  info.replaceChildren();
  add(
    info,
    'p',
    T(
      'A match is the exact time, a correct no-pickup decision, or a justified question. An extra ask leaves a definite answer unresolved. Asking about every message would score ' +
        want +
        '/' +
        n +
        '. The previous rules asked ' +
        old.asked +
        ' times and the revised rules asked ' +
        current.asked +
        ' times.',
      '正确包括时刻完全一致、正确判断无需接送，或有理由要求核实。答案已明确却要求核实，计入多问。每条都问只能得 ' +
        want +
        '/' +
        n +
        '。原版共问 ' +
        old.asked +
        ' 次，新版共问 ' +
        current.asked +
        ' 次。',
    ),
  );
  add(
    info,
    'p',
    T(
      'Spark-X2.6-1.7B Q4_K_M made ' +
        calls +
        ' local calls via SparkACEHarness. Each activity uses the last club note in input order, with up to two calls. Only chat available? No model call. Each clock or cancellation requires human review.',
      'Spark-X2.6-1.7B Q4_K_M 通过 SparkACEHarness 在本地调用了 ' +
        calls +
        ' 次。每项按输入顺序只读最后一条社团通知，最多两次。只有群聊时不调用模型。时刻和取消建议都要人复核。',
    ),
  );
  add(
    info,
    'p',
    T(
      'Separate AI authors wrote M and N with answer keys. M includes a week of messages and weekday references. N uses a single gym. The writers did not see the implementation. These scores do not measure performance on real families. Earlier attempts, including setbacks in H and I, are in the test-set menu.',
      '两位独立的 AI 出题者没有看过程序，分别写出 M 和 N 及答案。M 有一周的多条消息和星期信息，N 固定在体育馆。这些分数不能代表真实家庭的使用效果。测试集菜单保留了包括 H、I 退步在内的早期结果。',
    ),
  );
  paintFilter(rows);
}
function paintFilter(rows) {
  const area = $('filters');
  area.replaceChildren();
  const labels = {
    all: T('All', '全部'),
    better: T('Improved', '改对'),
    worse: T('Regressed', '退步'),
    missed: T('Revised misses', '新版未答对'),
    first: T('First misses', '首次未答对'),
  };
  for (const [name, test] of Object.entries(filters)) {
    if (name === 'first' && (!seenBefore(set) || set === 'development')) continue;
    const count = rows.filter(test).length;
    const b = add(area, 'button', labels[name]);
    add(b, 'span', count);
    b.dataset.filter = name;
    b.setAttribute('aria-pressed', String(name === filter));
    b.onclick = () => {
      filter = name;
      for (const el of area.children) el.setAttribute('aria-pressed', String(el === b));
      target = null;
      hasSelected = true;
      examples(rows);
    };
  }
  examples(rows);
}
function examples(rows) {
  visible = rows.filter(filters[filter]);
  put('empty', T('No records match this filter.', '这组筛选条件下没有记录。'));
  $('empty').hidden = Boolean(visible.length);
  document.querySelector('.pager').hidden = !visible.length;
  $('record').replaceChildren();
  const picker = $('casePicker');
  picker.replaceChildren();
  if (!visible.length) {
    hasSelected = false;
    target = '';
    linkState();
    return;
  }
  for (const [pos, r] of visible.entries())
    option(
      picker,
      r.id,
      pos + 1 + ' / ' + visible.length + '   ·   ' + r.id.toUpperCase() + '   ·   ' + r.topic,
    );
  if (!visible.some((r) => r.id === target)) target = visible[0].id;
  report();
}
function report() {
  const r = index.get(target);
  $('casePicker').value = r.id;
  const box = $('record');
  box.replaceChildren();
  const left = add(box, 'section'),
    right = add(box, 'section');
  const title = add(left, 'div', null, 'eyeline');
  add(title, 'b', r.id.toUpperCase());
  add(
    title,
    'span',
    r.source === null ? T('Group chat only', '只有群聊') : T('Latest club note', '社团最新通知'),
  );
  const time = new Date(Date.parse(r.week + 'T00:00Z') + 86400000 * r.day);
  const context = add(left, 'div', null, 'context');
  add(
    context,
    'span',
    time.toISOString().slice(0, 10) +
      ' ' +
      time.toLocaleDateString(zh ? 'zh-CN' : 'en-US', { weekday: 'short', timeZone: 'UTC' }),
  );
  add(context, 'span', r.place);
  add(context, 'span', T('Usual ', '平时 ') + r.usual);
  const msg = add(left, 'blockquote', null, 'note');
  if (r.source !== null) quote(msg, r.notes[r.source][1], r.quote);
  else
    msg.textContent = T('No official message. No time is proposed.', '没有社团通知，不给出时间。');
  if (r.detail) {
    add(left, 'h3', T('Text checked after isolating the instruction', '提取后核对的原文'));
    add(left, 'blockquote', r.detail);
  }
  if (r.notes.length > (r.source === null ? 0 : 1)) {
    const d = add(left, 'details');
    add(d, 'summary', T('Other messages', '其他消息'));
    for (const [i, [src, t]] of r.notes.entries()) {
      if (i === r.source) continue;
      add(
        d,
        'p',
        i +
          1 +
          ' · ' +
          (src === 'club' ? T('Older club note', '社团旧通知') : T('Group chat', '群聊')),
        'sub',
      );
      add(d, 'blockquote', t);
    }
  }
  add(left, 'h3', T('Spark · raw replies', 'Spark 原始回答'));
  if (!r.passes.length) add(left, 'p', T('No call', '未调用'));
  for (const [i, p] of r.passes.entries()) {
    add(left, 'pre', i + 1 + '  ' + JSON.stringify(p.raw));
    if (!p.choice) add(left, 'p', T('No usable choice', '未读出有效选项'), 'sub');
  }
  const bar = add(right, 'div', null, 'eyeline');
  add(bar, 'b', T('Decision check', '对照结果'));
  const result =
    r.current === r.expected
      ? T('Exact', '相符')
      : r.current === 'ask'
        ? T('Extra question', '多问一次')
        : T('Wrong proposal', '建议有误');
  add(bar, 'span', result, 'tag ' + (r.current === r.expected ? '' : 'ask'));
  const rows = add(right, 'dl');
  const line = (label, val, cls) => {
    const row = add(rows, 'div');
    add(row, 'dt', label);
    add(row, 'dd', phrase(val), cls);
  };
  line(T('Expected', '出题答案'), r.expected);
  line(T('Previous', '原发布版'), r.old, r.old === r.expected ? 'good' : 'miss');
  if (seenBefore(set) && set !== 'development')
    line(T('First try', '首次测试'), r.first, r.first === r.expected ? 'good' : 'miss');
  line(T('Revised', '修订版'), r.current, r.current === r.expected ? 'good' : 'miss');
  add(right, 'h3', T('Why the reviewer chose this', '程序为何这样判断'), 'smallhead');
  add(right, 'p', T(...guide[r.reason]));
  if (r.why) {
    add(right, 'h3', T('Test author’s rationale', '出题理由'), 'smallhead');
    add(right, 'p', r.why);
  }
  add(right, 'p', T('Rule', '规则') + ' · ' + r.reason, 'sub');
  if (hasSelected) linkState();
}
function next(by) {
  if (!visible.length) return;
  const i = visible.findIndex((r) => r.id === target);
  target = visible[(i + by + visible.length) % visible.length].id;
  hasSelected = true;
  report();
}
function render() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  for (const [el, text] of titles) el.textContent = zh ? el.dataset.zh : text;
  $('lang').textContent = T('中文', 'English');
  $('home').href = '../index.html#' + locale();
  $('previous').href = '../notices/index.html#' + locale();
  $('try').href = 'week.html#' + locale() + '/stage/reply';
  $('watch').href = 'reply.html#' + locale();
  for (const [id, en, cn] of [
    ['casePicker', 'Notice', '通知'],
    ['prev', 'Previous notice', '上一条'],
    ['next', 'Next notice', '下一条'],
    ['filters', 'Filter notices', '筛选通知'],
  ])
    $(id).setAttribute('aria-label', T(en, cn));
  document.querySelector('.tasters').setAttribute('aria-label', T('Examples', '样例'));
  showPair();
  renderSet();
}
$('lang').onclick = () => {
  zh = !zh;
  render();
  linkState();
};
$('attendance').onclick = () => {
  weather = false;
  showPair();
};
$('weather').onclick = () => {
  weather = true;
  showPair();
};
$('jump').onclick = () => {
  $('results').scrollIntoView();
  $('resultsHeading').focus({ preventScroll: true });
};
$('up').onclick = () => {
  window.scrollTo(0, 0);
  $('home').focus({ preventScroll: true });
};
$('setPicker').onchange = () => {
  set = $('setPicker').value;
  filter = 'all';
  target = null;
  hasSelected = true;
  renderSet();
};
$('casePicker').onchange = () => {
  target = $('casePicker').value;
  hasSelected = true;
  report();
};
$('prev').onclick = () => next(-1);
$('next').onclick = () => next(1);
render();
if (hasSelected) requestAnimationFrame(() => $('browse').scrollIntoView());
