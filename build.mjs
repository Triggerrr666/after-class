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
if (proof.mode !== 'local' && process.env.AC_TEST !== '1')
  throw Error('Test builds require AC_TEST=1');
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
const [tpl, css, guide, client] = await Promise.all(
  ['template.html', 'style.css', 'guide.js', 'client.js'].map(web),
);
// Only the public fixtures get navigation or a fictional reply to practise.
// A private week with the same activity ID must not inherit the sample text.
const at = (folder, filename) =>
  path.resolve(dir) === path.join(base, 'data', folder) &&
  path.resolve(out) === path.join(base, 'docs', filename);
const handoff = at('scope/demo', 'scope/week.html');
const study = handoff
  ? 'index.html'
  : at('week', 'index.html')
    ? 'scope/index.html'
    : at('boundary-after', 'window/index.html') || at('notice/check', 'notices/week.html')
      ? '../scope/index.html'
      : '';
const page = tpl
  .replace('<!-- STUDY -->', () =>
    study
      ? '<a class="study-link" id="studyLink" data-page="' +
        study +
        '" ' +
        (handoff ? 'data-reply-sample="yes"' : '') +
        '></a>'
      : '',
  )
  .replace('/* ASSETS */', () => css)
  .replace('/* CLIENT */', () => guide + '\n' + client)
  .replace('__DATA__', () => json);
await fs.writeFile(out, page);
console.log('Saved offline review', out);
