// Rebuild the public walkthrough from the SDK's local span copy. No Sentry read token needed.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import assert from 'node:assert/strict';
import { resolve, join } from 'node:path';
const src = process.argv[2];
if (!src) throw Error('Pass a completed trace report.json file and an empty destination directory.');
const dir = resolve(process.argv[3] || 'runs/trace-view');
const r = JSON.parse(await readFile(src, 'utf8'));
const { records, spans, deliveries } = r;
assert.equal(r.mode, 'sent');
assert.equal(r.flushed, true);
assert.equal(records.length, 9);
assert.equal(deliveries.length, 9);
assert.ok(deliveries.every((d) => d.received === 200));
assert.equal(
  deliveries.reduce((n, d) => n + d.batch, 0),
  spans.length,
);
assert.equal(new Set(spans.map((s) => s.span_id)).size, spans.length);
const publicKeys = /^(gen_ai\.|pickup\.|sentry\.op$)/;
const filtered = spans.map((s) => ({
  name: s.name,
  span_id: s.span_id,
  trace_id: s.trace_id,
  parent_span_id: s.parent_span_id,
  start_timestamp: s.start_timestamp,
  end_timestamp: s.end_timestamp,
  status: s.status,
  attributes: Object.fromEntries(Object.entries(s.attributes).filter(([k]) => publicKeys.test(k))),
}));
const views = [];
for (const m of ['id-only', 'refresh-all', 'evidence']) {
  const turns = [];
  for (const stage of ['schedule', 'correction', 'handoff']) {
    const row = records.find((x) => x.mode === m && x.stage === stage);
    const match = filtered
      .filter((s) => s.trace_id === row.trace)
      .sort((a, b) => a.start_timestamp - b.start_timestamp);
    const root = match.find((s) => s.attributes['sentry.op'] === 'gen_ai.invoke_agent');
    assert.ok(root);
    const attrs = root.attributes;
    assert.equal(attrs['pickup.turn'], stage);
    assert.equal(attrs['pickup.policy'], m);
    assert.equal(attrs['pickup.correct'], row.correct);
    assert.ok(match.every((s) => s.attributes['gen_ai.conversation.id'] === row.conversation));
    assert.ok(match.every((s) => s.status === 'ok'));
    const readMessage = (a, side) => JSON.parse(a['gen_ai.' + side + '.messages'])[0].parts[0].content;
    const answer = JSON.parse(readMessage(attrs, 'output'));
    assert.equal(answer.shortMinutes, row.shortMinutes);
    assert.equal(answer.jazz, row.jazz);
    const children = match.filter((s) => s.parent_span_id === root.span_id);
    assert.equal(children.length, row.tools + row.calls);
    const model = children.filter((s) => s.attributes['sentry.op'] === 'gen_ai.chat');
    const sum = (k) => model.reduce((n, s) => n + s.attributes['gen_ai.usage.' + k + '_tokens'], 0);
    assert.equal(model.length, row.calls);
    assert.equal(sum('input'), row.input);
    assert.equal(sum('output'), row.output);
    const elapsed = (s) => +(1000 * (s.end_timestamp - s.start_timestamp)).toFixed(2);
    const path = children.map((s) => {
      const a = s.attributes,
        chat = a['sentry.op'] === 'gen_ai.chat';
      const tool = a['gen_ai.tool.name'];
      const result = chat ? readMessage(a, 'output') : JSON.parse(a['gen_ai.tool.call.result']);
      const display = chat
        ? result
        : tool === 'select_notice'
          ? result.text
          : tool === 'check_cache'
            ? result.hit
              ? 'Hit · ' + result.reads.join(' / ')
              : 'Miss'
            : result.jazz + ' + ' + result.swim + ' · ' + result.shortMinutes + ' min short';
      return {
        title: chat ? 'Spark' : tool,
        chat,
        activity: a['pickup.activity'] || 'both',
        display,
        time: elapsed(s),
        offset: +((s.start_timestamp - root.start_timestamp) * 1000).toFixed(2),
        tokens: chat ? a['gen_ai.usage.input_tokens'] + a['gen_ai.usage.output_tokens'] : 0,
        id: s.span_id,
      };
    });
    turns.push({
      stage,
      elapsed: elapsed(root),
      ask: readMessage(attrs, 'input'),
      answer,
      calls: model.length,
      input: row.input,
      output: row.output,
      correct: row.correct,
      path,
      trace_id: row.trace,
      conversation: row.conversation,
    });
  }
  const total = (k) => turns.reduce((n, s) => n + s[k], 0);
  const totals = {
    calls: total('calls'),
    input: total('input'),
    output: total('output'),
    seconds: +(total('elapsed') / 1000).toFixed(3),
  };
  console.log(m, totals);
  views.push({ mode: m, turns, totals });
}
assert.equal(
  views.flatMap((v) => v.turns).reduce((n, t) => n + t.path.length + 1, 0),
  spans.length,
);
const safe = JSON.stringify({ run: r.run, sdk: r.sdk, deliveries, spans: filtered }, null, 2) + '\n';
if (
  /\/Users\/|\/Volumes\/|\/home\/|[\w.]@\w|Bearer |sentry\.io|localhost|127\.0\.0\.1|file:\/\//i.test(
    safe,
  )
)
  throw Error('Do not publish machine or account data.');
const template = await readFile(new URL('./view.html', import.meta.url), 'utf8');
const json = JSON.stringify(views)
  .replace(/</g, '\\u003c')
  .replace(/>/g, '\\u003e')
  .replace(/&/g, '\\u0026');
await mkdir(dir, { recursive: true });
await writeFile(join(dir, 'spans.json'), safe);
await writeFile(
  join(dir, 'index.html'),
  template.replace('__VIEWS__', () => json),
);
