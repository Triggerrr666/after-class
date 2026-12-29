// Inspect the five public activities at the model boundary. The normal
// verifier reads saved files only. --live starts a one-run loopback check.
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { noteOf, prompts } from '../inputs.mjs';

const demo = fileURLToPath(new URL('../data/scope/demo/', import.meta.url));
const saved = fileURLToPath(new URL('../data/recording/repeat/', import.meta.url));
const json = async (folder, file) =>
  JSON.parse(await readFile(join(folder, file + '.json'), 'utf8'));
const original = await json(demo, 'input');
const model = 'Spark-X2.6-1.7B-Q4_K_M';
function expected(id, turn) {
  const a = original.activities.find((x) => x.id === id);
  const p = prompts(a, noteOf(a))[turn - 1];
  return {
    model,
    messages: [
      { role: 'system', content: p.system },
      { role: 'user', content: p.user },
    ],
    seed: 42,
    stream: false,
    max_tokens: 32,
    chat_template_kwargs: { enable_thinking: false },
    temperature: 0,
    top_p: 1,
    top_k: 1,
    presence_penalty: 0,
  };
}

async function live(folder) {
  assert.ok(!process.env.AC_TEST);
  const port = Number(process.env.AC_PORT || 18293);
  assert.ok(Number.isInteger(port) && port >= 1024 && port <= 65535);
  const host = 'http://127.0.0.1:' + port;
  const observed = [];
  let next;
  // Only the current example's exact prompt and settings may reach the
  // fixed local backend. No headers, paths or URLs come from the sender.
  const server = createServer(async (req, res) => {
    const send = async (reply) => {
      res.writeHead(reply.status, { 'content-type': 'application/json' });
      res.end(await reply.text());
    };
    try {
      if (req.url === '/v1/models' && req.method === 'GET') {
        return await send(await fetch(host + '/v1/models', { signal: AbortSignal.timeout(5000) }));
      }
      assert.equal(req.method, 'POST');
      assert.equal(req.url, '/v1/chat/completions');
      assert.ok(next);
      const { id, turn } = next;
      next = undefined;
      req.setEncoding('utf8');
      let body = '';
      for await (const part of req) {
        body += part;
        assert.ok(body.length <= 8192);
      }
      const request = JSON.parse(body);
      assert.deepEqual(request, expected(id, turn));
      observed.push({ id, turn, request });
      await send(
        await fetch(host + '/v1/chat/completions', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body,
          signal: AbortSignal.timeout(85000),
        }),
      );
    } catch {
      if (!res.headersSent) res.writeHead(400);
      res.end('Check the local backend and expected demo request');
    }
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try {
    process.env.AC_PORT = String(server.address().port);
    const { runWeek } = await import('../engine.mjs');
    await runWeek(original, folder, {
      async observe(event, meta, action) {
        if (event === 'chat') next = { id: meta.activity, turn: meta.read };
        return action();
      },
    });
    await writeFile(join(folder, 'requests.json'), JSON.stringify(observed, null, 2) + '\n', {
      flag: 'wx',
    });
  } finally {
    server.close();
    server.closeAllConnections();
  }
}

async function verify(folder) {
  assert.deepEqual(await json(folder, 'input'), original);
  const calls = await json(folder, 'requests');
  const readings = await json(folder, 'votes');
  const proof = await json(folder, 'proof');
  assert.equal(proof.mode, 'local');
  assert.equal(proof.model, model);
  assert.equal(proof.reused, 0);
  assert.deepEqual(
    readings.map((v) => v.id),
    original.activities.map((a) => a.id),
  );
  const rebuilt = readings.flatMap((v) =>
    v.passes.map((p, i) => {
      assert.ok(!p.fixture && !p.reused);
      return { id: v.id, turn: i + 1, request: expected(v.id, i + 1) };
    }),
  );
  assert.deepEqual(calls, rebuilt);
  const raw = (vv) => vv.map((v) => v.passes.map((p) => p.raw));
  const reference = raw(await json(demo, 'votes'));
  const actual = raw(readings);
  const changes = readings
    .filter((v, i) => JSON.stringify(actual[i]) !== JSON.stringify(reference[i]))
    .map((v) => v.id);
  console.log(
    calls.length,
    'gateway requests checked, different raw readings by activity',
    changes,
  );
  if (folder === saved) {
    assert.equal(calls.length, 8);
    assert.deepEqual(changes, []);
    assert.deepEqual(await json(folder, 'week'), await json(demo, 'week'));
  }
}

const args = process.argv.slice(2);
if (!args.length) await verify(saved);
else if (args.length === 2 && args[0] === '--live') {
  await live(args[1]);
  await verify(args[1]);
} else throw Error('node tests/gateway.mjs [--live NEW_DIR]');
