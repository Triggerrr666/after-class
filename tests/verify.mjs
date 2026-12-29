// Check the published artifacts using only Node and files in this checkout.
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const file = (path) => readFile(new URL('../' + path, import.meta.url));
const load = async (path) => JSON.parse(await file(path));
const digest = (buf) => createHash('sha256').update(buf).digest('hex');
for (const [set, name] of [
  ['week', 'week'],
  ['pairs', 'challenge'],
  ['boundary-after', 'boundaries'],
]) {
  const dir = 'data/' + set + '/';
  const proof = await load(dir + 'proof.json');
  assert.equal(proof.mode, 'local');
  assert.ok(Object.values(proof.checks).every((v) => v === null));
  for (const r of [...proof.inputs, ...proof.outputs]) {
    assert.equal(digest(await file(dir + r.name)), r.sha256, 'Digest mismatch in ' + dir + r.name);
  }
  for (const r of proof.executor.filter((r) => ['review.py', 'operations.json'].includes(r.name))) {
    // These are historical executions. Check their exact source, even after an upgrade.
    const archived = r.name === 'review.py';
    if (archived)
      assert.equal(r.sha256, 'fe22a2a866b535a4ad048731d526b43b44886e639f080dfe4a1e91898d908c67');
    const path = archived ? 'tests/archive/review-bc61905.py' : 'skill/' + r.name;
    assert.equal(digest(await file(path)), r.sha256, 'Recorded executor mismatch.');
  }
  assert.deepEqual(await load(dir + 'input.json'), await load('examples/' + name + '.json'));
  const plan = await load(dir + 'week.json');
  const votes = await load(dir + 'votes.json');
  const expected =
    name === 'boundaries'
      ? Object.fromEntries(
          Object.entries(await load('tests/boundaries-key.json')).map(([id, key]) => [
            id,
            key.expected,
          ]),
        )
      : (await load('tests/answers.json'))[name];
  assert.deepEqual(
    plan.rows.map((r) => r.id),
    votes.map((r) => r.id),
  );
  assert.deepEqual(
    plan.rows.map((r) => [r.id, r.decision]),
    Object.entries(expected),
  );
  if (set === 'week') {
    assert.deepEqual(plan.counts, { clock: 7, ask: 3, off: 2, conflictPairs: 1 });
    assert.deepEqual(plan.conflicts, [
      { first: 'jazz', next: 'swim', required: 25, available: 10, short: 15 },
    ]);
  }
  if (name === 'boundaries') {
    for (const line of (await file('tests/boundaries.sha256')).toString().trim().split('\n')) {
      const [sha, path] = line.split(/\s+/);
      assert.equal(digest(await file(path)), sha);
    }
    const old = 'data/boundary-before/';
    const previous = await load(old + 'proof.json');
    assert.equal(previous.mode, 'local');
    assert.equal(
      previous.executor.find((r) => r.name === 'review.py').sha256,
      'cff4658d4852f0aa7ba4e454f228567c6b90cfe2ef8f2cb0de5e1e00a3d9f610',
    );
    for (const r of [...previous.inputs, ...previous.outputs]) {
      assert.equal(digest(await file(old + r.name)), r.sha256);
    }
    assert.deepEqual(await load(old + 'input.json'), await load(dir + 'input.json'));
    const readings = (vs) => vs.map((v) => [v.id, v.passes.map((p) => p.raw)]);
    assert.deepEqual(readings(await load(old + 'votes.json')), readings(votes));
    const before = (await load(old + 'week.json')).rows;
    assert.deepEqual(
      before.map((r) => r.id),
      Object.keys(expected),
    );
    const misses = before.filter((r) => r.decision !== expected[r.id]);
    assert.equal(before.length - misses.length, 4);
    assert.deepEqual(
      misses.filter((r) => r.decision !== 'ask').map((r) => r.id),
      ['doors', 'range', 'move', 'meet', 'window', 'gate'],
    );
    assert.equal(misses.filter((r) => r.decision === 'ask').length, 2);
    assert.deepEqual(
      plan.rows.filter((r) => r.window).map((r) => [r.id, r.decision, r.window]),
      [
        ['range', 'ask', ['16:40', '17:00']],
        ['window', 'ask', ['16:00', '16:30']],
      ],
    );
  }
  if (set !== 'pairs') {
    const doc = (
      await file(name === 'week' ? 'docs/index.html' : 'docs/window/index.html')
    ).toString();
    const payload = JSON.parse(
      doc.match(/<script id="payload" type="application\/json">([^<]+)<\/script>/)[1],
    );
    assert.deepEqual(payload, { proof, votes, plan });
  }
  console.log(
    set,
    plan.rows.length,
    'rows verified ·',
    votes.flatMap((x) => x.passes).length,
    'model calls',
  );
}
const { spans, deliveries } = await load('docs/traces/spans.json');
assert.equal(spans.length, 59);
assert.equal(
  deliveries.reduce((n, s) => n + (s.received === 200 ? s.batch : 0), 0),
  59,
);
const operations = ['invoke_agent', 'chat', 'execute_tool'];
assert.deepEqual(
  operations.map((op) => spans.filter((s) => s.attributes['gen_ai.operation.name'] === op).length),
  [9, 11, 39],
);
const policy = (mode) => spans.filter((s) => s.attributes['pickup.policy'] === mode);
for (const [mode, tokens, calls, gaps] of [
  ['id-only', 193, [2, 0, 0], [0, 0, 0]],
  ['refresh-all', 595, [2, 2, 2], [0, 15, 0]],
  ['evidence', 296, [2, 1, 0], [0, 15, 0]],
]) {
  const set = policy(mode);
  const messages = set.filter((s) => s.attributes['gen_ai.operation.name'] === 'chat');
  const roots = set
    .filter((s) => s.attributes['gen_ai.operation.name'] === 'invoke_agent')
    .sort((a, b) => a.start_timestamp - b.start_timestamp);
  assert.deepEqual(
    roots.map((s) => messages.filter((m) => m.parent_span_id === s.span_id).length),
    calls,
  );
  assert.deepEqual(
    roots.map((s) => s.attributes['pickup.short_minutes']),
    gaps,
  );
  assert.deepEqual(
    roots.map((s) => s.attributes['pickup.correct']),
    mode === 'id-only' ? [true, false, false] : [true, true, true],
  );
  assert.equal(
    messages.reduce(
      (n, s) =>
        n + s.attributes['gen_ai.usage.input_tokens'] + s.attributes['gen_ai.usage.output_tokens'],
      0,
    ),
    tokens,
  );
  console.log(mode, '·', tokens, 'tokens · gaps', gaps);
}

// The notice audit measures entire frozen decisions, including the misses.
for (const [name, source, correct] of [
  ['original', 'tests/archive/review-bc61905.py', 20],
  ['updated', 'tests/archive/review-b3ecb6a.py', 24],
  ['followup', 'tests/archive/review-b3ecb6a.py', 31],
  ['check', 'tests/archive/review-8423e45.py', 35],
]) {
  const path = 'data/notice/' + name + '/';
  const keyPath = name === 'original' ? 'data/notice/updated/' : path;
  const manifest = await load(keyPath + 'plan.json');
  const key = await load(keyPath + 'key.json');
  const proof = await load(path + 'proof.json');
  assert.equal(proof.mode, 'local');
  assert.equal(proof.reused, 0);
  assert.deepEqual(proof.checks, { template: null, content: null, dates: null });
  assert.equal(digest(await file(path + 'input.json')), manifest.sample_sha256);
  assert.equal(digest(await file(keyPath + 'key.json')), manifest.key_sha256);
  for (const item of [...proof.inputs, ...proof.outputs])
    assert.equal(digest(await file(path + item.name)), item.sha256);
  for (const [label, filename] of [
    ['review.py', source],
    ['operations.json', 'skill/operations.json'],
  ])
    assert.equal(digest(await file(filename)), proof.executor.find((e) => e.name === label).sha256);
  const plan = await load(path + 'week.json');
  assert.deepEqual(
    plan.rows.map((r) => r.id),
    Object.keys(key),
  );
  assert.equal(plan.rows.length, manifest.cases);
  const misses = plan.rows.filter((r) => key[r.id].expected !== r.decision);
  assert.equal(plan.rows.length - misses.length, correct);
  if (name === 'check') {
    assert.deepEqual(
      misses.map((r) => [r.id, r.decision]),
      [['r15a', 'ask']],
    );
    const doc = (await file('docs/notices/week.html')).toString();
    const payload = JSON.parse(
      doc.match(/<script id="payload" type="application\/json">([^<]+)<\/script>/)[1],
    );
    assert.deepEqual(payload, { proof, plan, votes: await load(path + 'votes.json') });
  }
  console.log('Notices', name, correct + '/' + manifest.cases, 'exact');
}
