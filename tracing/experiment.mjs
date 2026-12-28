// Controlled failure reproduction. Only two synthetic fixtures may enter tracing.
// The deliberately stale cache lives here and is not selectable by the user-facing runner.
import * as Sentry from '@sentry/node';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { createHash, randomUUID } from 'node:crypto';
import { resolve, join } from 'node:path';
import { newCache, runWeek } from '../engine.mjs';

const sample = await readFile(new URL('../examples/week.json', import.meta.url));
const hex = (x) => createHash('sha256').update(x).digest('hex');
if (hex(sample) !== '39e255614f4541959a6ddd07e85c9adf89d5b19ad6ad0f3a7a8f9aff86d72195')
  throw Error('Only the unmodified fictional sample can be traced.');
const folder = resolve(process.argv[2] || 'runs/experiment');
const send = process.argv.includes('--send');
const dsn = process.env.AFTERCLASS_DEMO_DSN;
if (send && (!dsn || process.env.AC_TEST === '1'))
  throw Error('Live traces require a demo DSN and real inference.');
if (send) {
  const target = new URL(dsn);
  if (target.protocol !== 'https:' || target.password || !target.hostname.endsWith('.sentry.io'))
    throw Error('Use the public HTTPS project DSN from Sentry.');
}
await mkdir(folder, { recursive: true });
if (!send) console.log('Local transport. Sentry will not receive any data.');
const run = randomUUID().slice(0, 8);
const spans = [];
const agent = 'After Class';
const deliveries = [];
const safeAttributes =
  /^(gen_ai\.|pickup\.|sentry\.(op|origin|environment|segment\.|trace_lifecycle|sdk\.|sample_rate))/;
const transport = (opts) => {
  const client = send ? Sentry.makeNodeTransport(opts) : null;
  return {
    async send(envelope) {
      if (!envelope[1].every(([h]) => h.type === 'span'))
        throw Error('Only manual span envelopes are expected');
      const raw = JSON.stringify(envelope[1]);
      if (
        /\/Users\/|\/Volumes\/|\/home\/|@[^" ]*sentry\.io|Bearer |localhost|127\.0\.0\.1|file:\/\//i.test(
          raw,
        )
      )
        throw Error('Unexpected environment value');
      const response = client ? await client.send(envelope) : { statusCode: 200 };
      deliveries.push({
        received: send ? response.statusCode : null,
        batch: envelope[1].reduce((n, [h]) => n + (h.item_count ?? 1), 0),
      });
      return response;
    },
    async flush(ms) {
      return client ? await client.flush(ms) : true;
    },
  };
};
Sentry.init({
  dsn: send ? dsn : 'https://public@example.invalid/1',
  environment: 'demo',
  serverName: 'synthetic',
  tracesSampleRate: 1,
  sendDefaultPii: false,
  sendClientReports: false,
  defaultIntegrations: false,
  transport,
  beforeSend: () => null,
  beforeSendSpan(s) {
    const attributes = Object.fromEntries(
      Object.entries(s.attributes).filter(([k]) => safeAttributes.test(k)),
    );
    const copy = { ...s, attributes };
    spans.push(copy);
    return copy;
  },
});
const first = JSON.parse(sample);
first.activities = first.activities.slice(0, 2);
const update = structuredClone(first);
first.activities[0].notes[2][1] = 'Pickup at 16:00 as usual. Bring your folder.';
const handoff = structuredClone(update);
handoff.activities[1].adult = 1;
const stages = [
  ['schedule', first, 'Plan Monday with one caregiver.'],
  [
    'correction',
    update,
    'Jazz band now ends at 16:40, not 16:00. Can one person still make both stops?',
  ],
  ['handoff', handoff, 'Jo can take swim club. Check the trip again.'],
];
function byIdOnly() {
  const store = new Map();
  return { get: (id) => store.get(id), set: (id, _key, passes) => store.set(id, passes) };
}
const records = [];
const message = (role, content) => JSON.stringify([{ role, parts: [{ type: 'text', content }] }]);
const scene = (plan) => ({
  jazz: plan.rows[0].decision,
  reason: plan.rows[0].reason,
  swim: plan.rows[1].decision,
  sameAdult: plan.rows[0].adult === plan.rows[1].adult,
  conflicts: plan.conflicts.length,
  shortMinutes: plan.conflicts[0]?.short ?? 0,
});
const expected = [
  ['16:00', '16:50', 0],
  ['16:40', '16:50', 15],
  ['16:40', '16:50', 0],
];
try {
  for (const [mode, cache] of [
    ['id-only', byIdOnly()],
    ['refresh-all', null],
    ['evidence', newCache()],
  ]) {
    const conversation = 'after-class-' + mode + '-' + run;
    for (const [index, [stage, input, request]] of stages.entries()) {
      const shared = {
        'gen_ai.agent.name': agent,
        'gen_ai.conversation.id': conversation,
        'pickup.policy': mode,
        'pickup.turn': stage,
        'pickup.run': run,
      };
      await Sentry.withIsolationScope(async () => {
        Sentry.setConversationId(conversation);
        await Sentry.startSpan(
          {
            name: 'invoke_agent ' + agent,
            op: 'gen_ai.invoke_agent',
            forceTransaction: true,
            attributes: {
              ...shared,
              'gen_ai.operation.name': 'invoke_agent',
              'gen_ai.input.messages': message('user', request),
            },
          },
          async (root) => {
            const row = {
              mode,
              stage,
              conversation,
              trace: root.spanContext().traceId,
              calls: 0,
              input: 0,
              output: 0,
              hits: 0,
              tools: 0,
            };
            const observe = async (name, parameters, fn) => {
              const chat = name === 'chat';
              const op = chat ? 'chat' : 'execute_tool';
              const attrs = { ...shared, 'gen_ai.operation.name': op };
              if (parameters.activity) attrs['pickup.activity'] = parameters.activity;
              if (chat)
                Object.assign(attrs, {
                  'gen_ai.provider.name': 'llama.cpp',
                  'gen_ai.request.model': parameters.model,
                  'gen_ai.request.temperature': 0,
                  'gen_ai.request.max_tokens': 32,
                  'gen_ai.input.messages': message('user', parameters.prompt.user),
                  'gen_ai.system_instructions': parameters.prompt.system,
                  'pickup.read': parameters.read,
                });
              else
                Object.assign(attrs, {
                  'gen_ai.tool.name': name,
                  'gen_ai.tool.type': 'function',
                  'gen_ai.tool.call.arguments': JSON.stringify(parameters),
                });
              return Sentry.startSpan(
                {
                  op: 'gen_ai.' + op,
                  name: op + ' ' + (chat ? parameters.model : name),
                  attributes: attrs,
                },
                async (span) => {
                  const result = await fn();
                  if (chat) {
                    row.calls++;
                    row.input += result.promptTokens;
                    row.output += result.completionTokens;
                    span.setAttributes({
                      'gen_ai.response.model': parameters.model,
                      'gen_ai.response.finish_reasons': JSON.stringify([result.finish]),
                      'gen_ai.usage.input_tokens': result.promptTokens,
                      'gen_ai.usage.output_tokens': result.completionTokens,
                      'gen_ai.output.messages': message('assistant', result.raw),
                      'pickup.provider_fee_usd': 0,
                    });
                  } else {
                    row.tools++;
                    let preview = result;
                    if (name === 'check_cache') {
                      const hit = Boolean(result);
                      row.hits += Number(hit);
                      preview = { hit, reads: result?.map((x) => x.choice) ?? [] };
                      span.setAttributes({
                        'pickup.cache_hit': hit,
                        'pickup.evidence_key': parameters.key,
                      });
                    }
                    if (name === 'review_pickups') {
                      preview = scene(result.plan);
                      span.setAttributes({
                        'pickup.short_minutes': preview.shortMinutes,
                        'pickup.jazz': preview.jazz,
                        'pickup.reason': preview.reason,
                      });
                    }
                    span.setAttribute('gen_ai.tool.call.result', JSON.stringify(preview));
                  }
                  return result;
                },
              );
            };
            const { plan, proof } = await runWeek(input, join(folder, mode, stage), {
              cache,
              observe,
              report: () => {},
            });
            const summary = scene(plan);
            const [j, s, missing] = expected[index];
            const correct = summary.jazz === j && summary.swim === s && summary.shortMinutes === missing;
            root.setAttributes({
              'pickup.correct': correct,
              'pickup.short_minutes': summary.shortMinutes,
              'pickup.jazz': summary.jazz,
              'pickup.reason': summary.reason,
              'pickup.model_calls': row.calls,
              'pickup.cache_hits': row.hits,
              'gen_ai.output.messages': message('assistant', JSON.stringify(summary)),
            });
            Object.assign(row, summary, { correct, elapsedMs: proof.elapsedMs });
            records.push(row);
            console.log(
              mode,
              stage,
              summary.jazz,
              'short',
              summary.shortMinutes,
              'correct',
              correct,
              'calls',
              row.calls,
              'tokens',
              row.input + row.output,
              'ms',
              row.elapsedMs,
            );
          },
        );
      });
    }
  }
} finally {
  const flushed = await Sentry.close(30000);
  await writeFile(
    join(folder, 'report.json'),
    JSON.stringify(
      {
        mode: send ? 'sent' : 'local transport',
        sdk: Sentry.SDK_VERSION,
        run,
        flushed,
        deliveries,
        records,
        spans,
      },
      null,
      2,
    ) + '\n',
  );
  const total = records.reduce((n, r) => n + r.calls + r.tools + 1, 0);
  console.log({ flushed, deliveries, spans: spans.length, total });
  if (
    !flushed ||
    total !== spans.length ||
    !deliveries.length ||
    deliveries.reduce((n, r) => n + r.batch, 0) !== total ||
    (send && deliveries.some((d) => d.received < 200 || d.received >= 300))
  )
    throw Error('Check transport counts and response codes.');
}
