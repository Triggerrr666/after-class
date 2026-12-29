// A local, single-user editor for snapshots. No Sentry SDK and no cloud provider.
import http from 'node:http';
import { readFile, mkdir, mkdtemp } from 'node:fs/promises';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { validate } from './inputs.mjs';
import { runWeek, newCache } from './engine.mjs';

if (process.env.AC_TEST) throw Error('Use a local model for the editor.');
const root = fileURLToPath(new URL('.', import.meta.url));
const fixture = await readFile(join(root, 'examples/week.json'));
const port = Number(process.env.AC_UI_PORT || 18295);
if (!Number.isInteger(port) || port < 1024 || port > 65535)
  throw Error('Invalid local editor port');
const host = '127.0.0.1:' + port;
const base = 'http://' + host;
const folder = resolve('runs');
await mkdir(folder, { recursive: true });
const session = await mkdtemp(join(folder, 'desk-'));
const pages = new Map();
const editor = new Map([
  ['/', ['web/live.html', 'text/html']],
  ['/inputs.mjs', ['inputs.mjs', 'text/javascript']],
  ['/live.js', ['web/live.js', 'text/javascript']],
  ['/live.css', ['web/live.css', 'text/css']],
  ['/example.json', ['examples/week.json', 'application/json']],
]);
let cache = newCache(),
  busy = false;
const app = http.createServer(async (req, res) => {
  res.setHeader('Content-Type', 'text/plain; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader(
    'Content-Security-Policy',
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
  );
  const stop = (code, message = '') => {
    res.statusCode = code;
    res.end(message);
  };
  if (req.headers.host !== host || req.headers['sec-fetch-site'] === 'cross-site') return stop(403);
  const path = req.url;
  if (req.method === 'GET' && editor.has(path)) {
    const [name, type] = editor.get(path);
    res.setHeader('Content-Type', type + '; charset=utf-8');
    return res.end(name.startsWith('examples/') ? fixture : await readFile(join(root, name)));
  }
  if (req.method === 'GET' && pages.has(path)) {
    const [name, type] = pages.get(path);
    res.setHeader('Content-Type', type + '; charset=utf-8');
    if (type === 'text/html')
      res.setHeader(
        'Content-Security-Policy',
        "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
      );
    else res.setHeader('Content-Disposition', 'attachment; filename="review.csv"');
    try {
      return res.end(await readFile(name));
    } catch {
      return stop(404);
    }
  }
  if (req.method !== 'POST' || path !== '/run') return stop(404);
  if (req.headers.origin !== base || req.headers['content-type'] !== 'application/json')
    return stop(403);
  if (busy) return stop(409, 'An analysis is already in progress.');
  busy = true;
  let data;
  try {
    let body = '';
    req.setEncoding('utf8');
    for await (const chunk of req) {
      body += chunk;
      if (body.length > 800000) return stop(413, 'Use a smaller week.');
    }
    try {
      const request = JSON.parse(body);
      data = validate(request.week);
      if (request.fresh === true) cache = newCache();
    } catch {
      return stop(400, 'Check the date, activity fields, note lengths and travel matrix.');
    }
    const id = randomUUID();
    const dir = join(session, id);
    res.setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
    const send = (obj) => res.write(JSON.stringify(obj) + '\n');
    send({ kind: 'start', count: data.activities.length });
    const report = (activity, values, hit) => {
      if (activity === 'Delivery verified') return;
      send({ kind: 'read', activity, values: JSON.parse(values), hit: !!hit });
    };
    const { plan, votes, proof } = await runWeek(data, dir, { cache, report });
    await promisify(execFile)(process.execPath, [join(root, 'build.mjs'), dir], { timeout: 15000 });
    const url = '/review/' + id;
    pages.set(url, [join(dir, 'index.html'), 'text/html']);
    pages.set(url + '/ledger', [join(dir, 'review.csv'), 'text/csv']);
    send({ kind: 'done', plan, proof, votes, url });
    res.end();
  } catch (err) {
    console.error('Run failed', err.name);
    const message =
      'No review published. Check the local model server, Harness revision and Python setup.';
    if (res.headersSent) res.end(JSON.stringify({ kind: 'error', message }) + '\n');
    else stop(500, message);
  } finally {
    busy = false;
  }
});
app.listen(port, '127.0.0.1', () =>
  console.log(
    'After Class editor at ' + base + '/. Runs are saved under runs/. Press Ctrl+C to stop.',
  ),
);
