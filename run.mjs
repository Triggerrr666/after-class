import fs from 'node:fs/promises';
import { runWeek, newCache } from './engine.mjs';

const [source, folder, ...updates] = process.argv.slice(2);
if (!source || !folder || updates.length % 2)
  throw Error('Usage: node run.mjs examples/week.json runs/first [updated.json runs/second …]');
const cache = updates.length ? newCache() : null;
const args = [source, folder, ...updates];
for (let i = 0; i < args.length; i += 2) {
  const data = JSON.parse(await fs.readFile(args[i], 'utf8'));
  await runWeek(data, args[i + 1], { cache });
}
