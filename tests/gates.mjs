import { singleFieldCheck } from '../safety.mjs';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { validate, noteOf } from '../inputs.mjs';
const week = JSON.parse(readFileSync(new URL('../examples/week.json', import.meta.url)));
const { deliverableProblem, ungroundedDateProblem, extractDates } = await import(
  pathToFileURL(path.join(process.env.SPARK_HARNESS, 'packages/core/src/policy/delivery-check.js'))
);
test('Source selection stays inside the last club notice', () => {
  assert.deepEqual(noteOf(week.activities[0]).choices, ['16:40', '16:00', 'ask', 'off']);
  assert.equal(noteOf(week.activities[2]).source, 0);
  assert.equal(noteOf(week.activities.at(-1)).source, null);
});
test('Reject malformed week, source, clock, duplicate ID and matrix', () => {
  validate(week);
  for (const mutate of [
    (w) => (w.weekOf = '2027-02-29'),
    (w) => (w.weekOf = '2027-01-06'),
    (w) => w.minutes[2].pop(),
    (w) => (w.activities[0].adult = '1'),
    (w) => (w.activities[0].adult = w.adults.length),
    (w) => (w.adults[1] = w.adults[0] + '  '),
    (w) => (w.adults = ['René', 'Rene\u0301']),
    (w) => (w.places[1] = w.places[0].replace(' ', '   ')),
    (w) => (w.activities[0].notes[0][1] = 'x'.repeat(501)),
    (w) => (w.activities[1].id = w.activities[0].id),
    (w) => (w.activities[0].usual = '24:00'),
    (w) => (w.activities[1].notes[0][0] = 'stranger'),
    (w) => (w.activities[0].name = 'bad\rtitle'),
  ]) {
    const copy = structuredClone(week);
    mutate(copy);
    assert.throws(() => validate(copy));
  }
});
test('Block an empty file, a source-free date and an unfilled template, then accept a corrected ledger', () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'after-class-'));
  try {
    const f = path.join(dir, 'review.csv');
    const evidence = extractDates('2027-01-04');
    writeFileSync(f, '');
    assert.match(deliverableProblem(f), /empty/);
    writeFileSync(f, 'name,date\nBand,2033-06-15');
    assert.match(ungroundedDateProblem(f, evidence, new Date('2026-01-01')), /2033-06-15/);
    writeFileSync(f, 'name,date\n{club_title},2027-01-04');
    assert.ok(singleFieldCheck(readFileSync(f, 'utf8')));
    writeFileSync(f, 'name,date\n{club_title},{event_day}');
    assert.ok(deliverableProblem(f));
    writeFileSync(f, 'name,date\nBand,2027-01-04');
    assert.ok(!deliverableProblem(f) && !ungroundedDateProblem(f, evidence));
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
test('Keep message lines without allowing control characters in labels or direction overrides', () => {
  const copy = structuredClone(week);
  const a = copy.activities[0];
  const message = 'Hi all!\nPickup at 16:30.\r\n老师\t15:00开会。';
  a.notes = [['club', message]];
  assert.equal(noteOf(validate(copy).activities[0]).text, message);
  for (const bad of [
    '\n\t ',
    'x\u202e03:71',
    'a\0b',
    'a\x1eb',
    'x\u2067y',
    'x'.repeat(500) + '\n',
  ]) {
    a.notes[0][1] = bad;
    assert.throws(() => validate(copy));
  }
});
