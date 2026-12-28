import { singleFieldCheck } from './safety.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { validate, noteOf, prompts, needsSecond } from './inputs.mjs';

const root = path.dirname(fileURLToPath(import.meta.url));
const home = await fs.realpath(process.env.SPARK_HARNESS || '../harness');
const core = (p) => import(pathToFileURL(path.join(home, 'packages/core/src', p + '.js')));
const { createEdgeModelGateway } = await core('model/edge-model-gateway');
const { StructuredSkillExecutor } = await core('skills/structured-executor');
const { deliverableProblem, ungroundedDateProblem, extractDates } = await core('policy/delivery-check');
const revision = execFileSync('git', ['-C', home, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
const harnessRev = 'c0a82c0daec68be692b8feb52cf0c1d5a4240a30';
if (revision !== harnessRev) throw Error('Please use SparkACEHarness revision ' + harnessRev);
const python = process.env.AC_PYTHON;
if (!python || !path.isAbsolute(python))
  throw Error('Set AC_PYTHON to the absolute path of a Python executable with jsonschema');
const port = Number(process.env.AC_PORT || 18293);
if (!Number.isInteger(port) || port < 1024 || port > 65535)
  throw Error('Specify an unprivileged local port');
const server = 'http://127.0.0.1:' + port;
const model = 'Spark-X2.6-1.7B-Q4_K_M';
const fake = process.env.AC_TEST === '1';

const stringify = (x) => JSON.stringify(x, null, 2) + '\n';
const digest = (x) => createHash('sha256').update(x).digest('hex');
const sha = async (file) => digest(await fs.readFile(file));
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const actual = async (_, __, fn) => fn();
export async function runWeek(input, folder, { cache, observe = actual, report = console.log } = {}) {
  const data = validate(structuredClone(input));
  const start = performance.now();
  const parent = path.dirname(path.resolve(folder));
  await fs.mkdir(parent, { recursive: true });
  const wrapper = await fs.realpath(parent);
  const dir = path.join(wrapper, path.basename(path.resolve(folder)));
  await fs.mkdir(dir, { mode: 0o700 });
  const file = (name) => path.join(dir, name);
  const save = (name, obj) =>
    fs.writeFile(file(name), typeof obj === 'string' ? obj : stringify(obj), { flag: 'wx' });
  const votes = [];
  const settings = { temperature: 0, topP: 1, topK: 1, presencePenalty: 0 };
  const runtime = {
    mode: fake ? 'TEST ONLY — no inference' : 'local',
    node: process.version,
    arch: process.arch,
    platform: process.platform,
    harness: revision,
    model,
    settings,
    seed: 42,
    maxTokens: 32,
    thinking: false,
  };
  if (!fake) {
    const info = await fetch(server + '/v1/models', { signal: AbortSignal.timeout(5000) }).then((r) =>
      r.json(),
    );
    if (!info.data?.some((x) => x.id === model))
      throw Error('Start the pinned model with the specified alias');
  }
  await save('input.json', data);
  const gateway = await createEdgeModelGateway({
    profile: { baseUrl: server + '/v1' },
    sampling: settings,
  });
  async function infer(prompt, choices) {
    const begin = performance.now();
    const req = {
      model,
      messages: [
        { role: 'system', content: prompt.system },
        { role: 'user', content: prompt.user },
      ],
      seed: runtime.seed,
      stream: false,
      max_tokens: runtime.maxTokens,
      chat_template_kwargs: { enable_thinking: false },
    };
    const resp = await fetch(gateway.profile.baseUrl + '/chat/completions', {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: 'Bearer ' + gateway.providerKey },
      body: JSON.stringify(req),
      signal: AbortSignal.timeout(90000),
    });
    if (!resp.ok)
      throw Error('Local backend responded ' + resp.status + ': ' + (await resp.text()).slice(0, 250));
    const body = await resp.json();
    const ms = Math.round(performance.now() - begin);
    const raw = body.choices?.[0]?.message?.content || '';
    const finish = body.choices?.[0]?.finish_reason || 'missing';
    let choice = null;
    const answer = raw
      .trim()
      .replace('：', ':')
      .replace(/^(\d):/, '0$1:');
    if (finish === 'stop' && choices.includes(answer)) choice = answer;
    return {
      choice,
      raw,
      finish,
      ms,
      promptTokens: body.usage?.prompt_tokens,
      completionTokens: body.usage?.completion_tokens,
    };
  }
  try {
    for (const a of data.activities) {
      const n = await observe('select_notice', { activity: a.id }, () => noteOf(a));
      const passes = [];
      if (n.source !== null) {
        const questions = prompts(a, n);
        const key = digest(
          JSON.stringify({
            questions,
            choices: n.choices,
            model,
            revision,
            settings,
            seed: runtime.seed,
            maxTokens: runtime.maxTokens,
            fixture: fake,
          }),
        );
        const reuse = cache
          ? await observe('check_cache', { activity: a.id, key: key.slice(0, 10) }, () =>
              cache.get(a.id, key),
            )
          : null;
        if (reuse) passes.push(...reuse.map((x) => ({ ...x, reused: true })));
        else {
          for (const [i, prompt] of questions.entries()) {
            if (i === 1 && !needsSecond(n, passes[0])) break;
            if (fake) passes.push({ choice: 'ask', fixture: true });
            else {
              const options = n.choices;
              const turn = await observe('chat', { activity: a.id, read: i + 1, model, prompt }, () =>
                infer(prompt, options),
              );
              passes.push(turn);
              await pause(40);
            }
          }
          if (cache && passes.every((x) => x.choice)) cache.set(a.id, key, structuredClone(passes));
        }
      }
      const record = { id: a.id, source: n.source, choices: n.choices, passes };
      votes.push(record);
      report(
        a.id,
        JSON.stringify(passes.map((r) => r.choice)),
        passes.some((r) => r.reused) ? 'reused' : '',
      );
      await fs.appendFile(file('progress.ndjson'), JSON.stringify(record) + '\n');
    }
  } finally {
    await gateway.close();
  }
  await save('votes.json', votes);
  const executor = new StructuredSkillExecutor({ directory: path.join(home, 'resources/python') });
  const allowed = { read: ['input.json', 'votes.json'], write: ['review.csv', 'week.json'] };
  const events = [];
  const authorize = async ({ tool, targets }) => {
    if (!targets.every((p) => allowed[tool]?.some((name) => file(name) === p)))
      throw Error('Unexpected ' + tool + ' target');
    events.push({ tool, files: targets.map((p) => path.basename(p)) });
  };
  const response = await observe('review_pickups', { count: votes.length }, async () => {
    const executed = await executor.execute({
      skill: { id: 'after-class', executor: 'operations.json' },
      baseDirectory: path.join(root, 'skill'),
      operation: 'review',
      parameters: { week: 'input.json', votes: 'votes.json', ledger: 'review.csv', plan: 'week.json' },
      directory: dir,
      python,
      authorize,
      signal: AbortSignal.timeout(30000),
      environment: { LANG: 'en_US.UTF-8', PATH: '/usr/bin:/bin' },
    });
    return { executed, plan: JSON.parse(await fs.readFile(file('week.json'), 'utf8')) };
  });
  const receipt = response.executed.receipt;
  const summarize = (rows) => rows.map((e) => ({ name: path.basename(e.path), sha256: e.sha256 }));
  const evidence = extractDates(
    data.activities
      .map((a) =>
        new Date(Date.parse(data.weekOf + 'T00:00Z') + a.day * 86400000).toISOString().slice(0, 10),
      )
      .join('\n'),
  );
  const checks = {
    template: singleFieldCheck(await fs.readFile(file('review.csv'), 'utf8')),
    content: deliverableProblem(file('review.csv')) || null,
    dates: ungroundedDateProblem(file('review.csv'), evidence) || null,
  };
  if (Object.values(checks).some(Boolean)) throw Error(JSON.stringify(checks));
  for (const entry of [...receipt.inputs, ...receipt.outputs]) {
    if ((await sha(entry.path)) !== entry.sha256) throw Error('Artifact changed after review');
  }
  const plan = response.plan;
  if (
    plan.rows.length !== data.activities.length ||
    plan.rows.some((r, i) => r.id !== data.activities[i].id)
  )
    throw Error('Lost or reordered activities');
  const provenance = {
    ...runtime,
    reused: votes.flatMap((x) => x.passes).filter((x) => x.reused).length,
    elapsedMs: Math.round(performance.now() - start),
    gateway: 'createEdgeModelGateway',
    skill: 'StructuredSkillExecutor',
    operation: receipt.operation,
    events,
    inputs: summarize(receipt.inputs),
    outputs: summarize(receipt.outputs),
    executor: summarize(receipt.executor),
    checks,
  };
  await save('proof.json', provenance);
  report('Delivery verified', plan.counts, provenance.elapsedMs + ' ms');
  return { plan, proof: provenance, votes };
}

export function newCache() {
  const store = new Map();
  return {
    get: (id, key) => (store.get(id)?.key === key ? store.get(id).passes : null),
    set: (id, key, passes) => store.set(id, { key, passes }),
  };
}
