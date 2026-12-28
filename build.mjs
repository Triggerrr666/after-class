import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
const dir = process.argv[2],
  out = process.argv[3] || path.join(dir, 'index.html');
const base = path.dirname(fileURLToPath(import.meta.url));
const web = (name) => fs.readFile(path.join(base, 'web', name), 'utf8');
const read = (name) => fs.readFile(path.join(dir, name), 'utf8');
const proof = JSON.parse(await read('proof.json'));
if (proof.mode !== 'local' && process.env.AC_TEST !== '1') throw Error('Test builds require AC_TEST=1');
if (Object.values(proof.checks).some(Boolean)) throw Error('Blocked by delivery checks');
const hashes = new Map([...proof.inputs, ...proof.outputs].map((e) => [e.name, e.sha256]));
const contents = {};
for (const name of ['input.json', 'votes.json', 'review.csv', 'week.json']) {
  const data = await read(name);
  if (createHash('sha256').update(data).digest('hex') !== hashes.get(name))
    throw Error('Mismatch for ' + name);
  contents[name] = data;
}
const plan = JSON.parse(contents['week.json']),
  votes = JSON.parse(contents['votes.json']);
const json = JSON.stringify({ plan, votes, proof })
  .replace(/</g, '\\u003c')
  .replace(/>/g, '\\u003e')
  .replace(/&/g, '\\u0026');
const [tpl, css, client] = await Promise.all(['template.html', 'style.css', 'client.js'].map(web));
const page = tpl
  .replace('/* ASSETS */', () => css)
  .replace('/* CLIENT */', () => client)
  .replace('__DATA__', () => json);
await fs.writeFile(out, page);
console.log('Saved offline review', out);
