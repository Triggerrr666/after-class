const hm = /^([01]\d|2[0-3]):[0-5]\d$/;
const name = (v, n = 48) =>
  typeof v === 'string' &&
  v.trim().length > 0 &&
  v.length <= n &&
  !/[\p{Cc}\u202a-\u202e\u2066-\u2069]/u.test(v);
// The browser collapses whitespace in a caregiver or place label.
const displayKey = (s) => s.normalize('NFC').trim().replace(/\s+/gu, ' ');
const distinct = (a, cap) =>
  Array.isArray(a) &&
  a.length > 0 &&
  a.length <= cap &&
  a.every((s) => name(s) && !/[\u200b\u200e\u200f\u2060\ufeff]/u.test(s)) &&
  new Set(a.map(displayKey)).size === a.length;
// Preserve the line breaks that separate notices, corrections and reminders.
const noteBody = (text) =>
  typeof text === 'string' && text.length <= 500 && name(text.replace(/[\r\n\t]/g, ' '), 500);
const index = (n, len) => Number.isInteger(n) && n >= 0 && n < len;
function check(ok, msg) {
  if (!ok) throw Error(msg);
}
export function validate(input) {
  const { weekOf, adults, places, minutes, activities } = input;
  const monday = new Date(weekOf + 'T00:00:00Z');
  check(
    /^20\d\d-\d\d-\d\d$/.test(weekOf) &&
      monday.getUTCDay() === 1 &&
      monday.toISOString().startsWith(weekOf),
    'Use the Monday date in YYYY-MM-DD form',
  );
  check(
    distinct(adults, 6) && distinct(places, 24),
    'Use distinct caregiver and place labels, including after trimming spaces',
  );
  check(
    Array.isArray(minutes) &&
      minutes.length === places.length &&
      minutes.every(
        (r) =>
          Array.isArray(r) &&
          r.length === places.length &&
          r.every((n) => Number.isInteger(n) && n > 0 && n <= 240),
      ),
    'Give each pair of places a 1–240 minute buffer, including parking',
  );
  check(
    Array.isArray(activities) && activities.length > 0 && activities.length <= 64,
    'Use 1–64 activities',
  );
  const ids = new Set();
  for (const a of activities) {
    check(
      typeof a.id === 'string' && /^[a-z][a-z0-9-]{0,39}$/.test(a.id) && !ids.has(a.id),
      'Use unique lowercase activity IDs',
    );
    ids.add(a.id);
    check(
      name(a.name) &&
        index(a.day, 7) &&
        index(a.place, places.length) &&
        index(a.adult, adults.length) &&
        typeof a.usual === 'string' &&
        hm.test(a.usual),
      'Check date, time, place and adult for ' + a.id,
    );
    check(
      Array.isArray(a.notes) &&
        a.notes.length <= 16 &&
        a.notes.every(
          (n) =>
            Array.isArray(n) &&
            n.length === 2 &&
            ['club', 'group'].includes(n[0]) &&
            noteBody(n[1]),
        ),
      'Invalid messages for ' + a.id,
    );
  }
  return input;
}
export function noteOf(a) {
  const source = a.notes.findLastIndex((n) => n[0] === 'club');
  if (source < 0) return { source: null, choices: [] };
  const text = a.notes[source][1];
  const mentions = [...text.matchAll(/(?<!\d)(\d{1,2})[:：](\d{2})(?!\d)/g)]
    .map((t) => t[1].padStart(2, '0') + ':' + t[2])
    .filter((t) => hm.test(t));
  const choices = [...new Set([...mentions, a.usual, 'ask', 'off'])];
  return { source, choices, text };
}
export function prompts(a, note) {
  const text = JSON.stringify(note.text);
  return [
    {
      system:
        '提取通知里的最终接送时间，只输出 HH:mm，比如 13:05。忽略旧时间和开始时间。取消活动输出 off，未确定输出 ask。',
      user: '平时接送时间 ' + a.usual + '。今天的通知：' + text + '\n家长应几点接？',
    },
    {
      system:
        '提取家长来接的最终时间（24小时制），仅输出时间 HH:mm。取消则输出 off，未定则输出 ask。',
      user: '社团通知：' + text + '\n请提取时间。',
    },
  ];
}
export function needsSecond(note, reading) {
  // A specific, explicit pickup clock can go straight to the local evidence checks.
  // Retry when there is no usable reading, or when the usual time is unsupported.
  if (!reading?.choice || ['ask', 'off'].includes(reading.choice)) return true;
  const clocks = [...note.text.matchAll(/(?<!\d)(\d{1,2})[:：](\d{2})(?!\d)/g)].map(
    (m) => m[1].padStart(2, '0') + ':' + m[2],
  );
  return clocks.length > 0 && !clocks.includes(reading.choice);
}
