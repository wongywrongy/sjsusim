// QUIET HOURS: somebody is using this PC. The file .tmp/quiet.json says until when: { "until": "2026-12-26T08:00:00" } (local time).
// Until then nothing here touches the graphics card, heavy jobs run one at a time at the lowest priority, and Blender jobs go
// to the second machine only. Asked by lock-run.mjs, blender.mjs and everything that opens a browser. It ends by itself.
//   node tools/quiet.mjs                 says whether it is quiet now (exit code 1 if so)
import { readFileSync } from 'node:fs';
import { constants, setPriority } from 'node:os';
import { fileURLToPath } from 'node:url';

const file = fileURLToPath(new URL('../.tmp/quiet.json', import.meta.url));

/** The end of the quiet hours, or null if there are none now. A file that cannot be read counts as quiet. */
export function quietUntil(now = Date.now()) {
  let text;
  try { text = readFileSync(file, 'utf8'); } catch { return null; }
  let end = NaN;
  try { end = Date.parse(JSON.parse(text).until); } catch { /* unreadable: stay quiet */ }
  if (Number.isNaN(end)) return 'somebody removes .tmp/quiet.json';
  return now < end ? new Date(end).toLocaleString('en-US', { dateStyle: 'medium', timeStyle: 'short' }) : null;
}

/** Ends this process with code 75 during quiet hours. Call it before anything that uses the graphics card. */
export function needGpu(what = 'this job') {
  const until = quietUntil();
  if (!until) return;
  console.error(`[quiet] The owner is using this PC, so the graphics card is off limits until ${until}. Not run: ${what}. Do something else and come back then.`);
  process.exit(75);
}

/** Lowest priority for this process and everything it starts. */
export function stepAside() {
  try { setPriority(0, constants.priority.PRIORITY_LOW); } catch { /* not allowed: then as it is */ }
}

if (process.argv[1] && fileURLToPath(import.meta.url).toLowerCase() === process.argv[1].toLowerCase()) {
  const until = quietUntil();
  console.log(until ? `quiet until ${until}: no graphics card, one heavy job at a time` : 'not quiet');
  process.exit(until ? 1 : 0);
}
