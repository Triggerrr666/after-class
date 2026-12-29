// Check that recorded raw completions can reproduce each choice and retry
// under the shipped reader. No server, downloaded model or Harness required.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validate, noteOf, needsSecond } from '../inputs.mjs';

for (const name of [
  'development',
  'repeat',
  'a',
  'b',
  'c',
  'd',
  'e',
  'f',
  'g',
  'h',
  'i',
  'j',
  'k',
  'l',
  'm',
  'n',
  'demo',
  '../recording',
  '../recording/repeat',
]) {
  const read = (file) =>
    JSON.parse(
      readFileSync(new URL('../data/scope/' + name + '/' + file + '.json', import.meta.url)),
    );
  const input = validate(read('input'));
  const votes = read('votes');
  const proof = read('proof');
  const plan = read('week');
  assert.equal(votes.length, input.activities.length);
  assert.equal(plan.rows.length, votes.length);
  let calls = 0;
  for (const [i, a] of input.activities.entries()) {
    const v = votes[i];
    const n = noteOf(a);
    assert.equal(v.id, a.id);
    assert.equal(plan.rows[i].id, a.id);
    assert.deepEqual(plan.rows[i].notes, a.notes);
    assert.equal(n.source, v.source);
    assert.deepEqual(n.choices, v.choices);
    const count = n.source === null ? 0 : needsSecond(n, v.passes[0]) ? 2 : 1;
    assert.equal(v.passes.length, count);
    for (const p of v.passes) {
      assert.ok(!p.fixture && !p.reused && p.ms >= 0);
      assert.ok(Number.isInteger(p.promptTokens) && p.promptTokens > 0);
      assert.ok(
        Number.isInteger(p.completionTokens) && p.completionTokens >= 0 && p.completionTokens <= 32,
      );
      const t = p.raw
        .trim()
        .replace('：', ':')
        .replace(/^(\d):/, '0$1:');
      assert.equal(p.choice, p.finish === 'stop' && n.choices.includes(t) ? t : null);
      calls++;
    }
  }
  assert.equal(proof.mode, 'local');
  assert.equal(proof.reused, 0);
  console.log(name, votes.length, 'activities,', calls, 'raw completions checked');
}
