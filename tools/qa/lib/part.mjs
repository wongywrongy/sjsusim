// One part of the QA run. Every part is a script that works alone, checks things, and writes <out>/<id>.json;
// tools/qa/run.mjs only reads those files. The same arguments work for every part:
//   --site DIR  check this finished build: its data, and the game it serves (each part starts its own small server)
//   --pub DIR   the data and models to check, if not a build: public/ (default) or another folder like it
//   --url BASE  where the running game is, for the parts that open it. Default: the shared dev server
//   --out DIR   where results and pictures go. Default .tmp/qa/part; the full run uses .tmp/qa/run
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { DEV_SERVER, root } from './gpu.mjs';

export function partArgs(extra = {}) {
  const o = { site: '', pub: join(root, 'public'), url: DEV_SERVER, out: join(root, '.tmp', 'qa', 'part'), ...extra };
  const args = process.argv.slice(2);
  for (let i = 0; i < args.length; i++) {
    const key = args[i].replace(/^--/, '').replace(/-(\w)/g, (_, c) => c.toUpperCase());
    if (!args[i].startsWith('--') || !(key in o)) {
      console.error(`unknown option ${args[i]}. Known: ${Object.keys(o).map((k) => '--' + k.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase())).join(' ')}`);
      process.exit(2);
    }
    if (typeof o[key] === 'boolean') o[key] = true;
    else o[key] = typeof o[key] === 'number' ? Number(args[++i]) : args[++i];
  }
  if (o.site) o.pub = o.site = resolve(o.site);
  o.pub = resolve(o.pub);
  o.out = resolve(o.out);
  mkdirSync(o.out, { recursive: true });
  return o;
}

const STATUS = { pass: 0, warn: 1, fail: 2 };

export function startPart(id, title, out) {
  const t0 = Date.now();
  const items = [];
  const numbers = {};
  const notTested = []; // said out loud in the report
  const rel = (p) => (p ? relative(out, p).replace(/\\/g, '/') : undefined);
  return {
    id, items, numbers, notTested,
    /**
     * status: pass | warn | fail. `key` is stable between runs (so two runs can be compared), `text` is for people,
     * `rank` sorts findings, worst (largest) first. `pictures` are file paths.
     */
    add(status, key, text, { rank = 0, pictures = [], ...data } = {}) {
      items.push({ status, key, text, rank, pictures: [].concat(pictures).filter(Boolean).map(rel), ...data });
    },
    picture: rel,
    /** `checked` = how many things were really looked at. Nothing checked is "not run", never a pass. */
    finish({ checked, summary = '', pictures = [], quiet = false } = {}) {
      items.sort((a, b) => STATUS[b.status] - STATUS[a.status] || b.rank - a.rank);
      const fails = items.filter((i) => i.status === 'fail').length;
      const warns = items.filter((i) => i.status === 'warn').length;
      const status = !checked ? 'notrun' : fails ? 'fail' : warns ? 'warn' : 'pass';
      const result = { id, title, status, checked, fails, warns, summary, seconds: Math.round((Date.now() - t0) / 100 - (numbers.gpuWaitSeconds ?? 0) * 10) / 10, numbers, notTested, pictures: pictures.filter(Boolean).map(rel), items };
      mkdirSync(out, { recursive: true });
      writeFileSync(join(out, `${id}.json`), JSON.stringify(result, null, 1));
      if (!quiet) {
        console.log(`[${id}] ${status.toUpperCase()}  ${checked} checked, ${fails} failed, ${warns} warnings, ${result.seconds} s. ${summary}`);
        for (const i of items.filter((x) => x.status !== 'pass').slice(0, 25)) console.log(`  ${i.status === 'fail' ? 'FAIL' : 'warn'}  ${i.text}`);
        if (fails + warns > 25) console.log(`  ... ${fails + warns - 25} more in ${join(out, id + '.json')}`);
      }
      return fails ? 1 : checked ? 0 : 1;
    },
  };
}
