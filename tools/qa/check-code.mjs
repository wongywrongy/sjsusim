#!/usr/bin/env node
// Types and unit tests of the whole repo, reported per folder, so everyone sees whose errors are whose.
//   node tools/qa/check-code.mjs [--out DIR]
import { existsSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { run } from './lib/build.mjs';
import { root } from './lib/gpu.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { readJson } from './lib/world.mjs';

const o = partArgs();
const part = startPart('code', 'Types and unit tests', o.out);
const folder = (f) => f.replace(/\\/g, '/').split('/').slice(0, /^(src|labs|tools|blender)\//.test(f) ? 2 : 1).join('/');
const byFolder = (list) => { const m = new Map(); for (const e of list) m.set(e.folder, [...(m.get(e.folder) ?? []), e]); return [...m].sort((a, b) => b[1].length - a[1].length); };

const tsc = await run(process.execPath, [join(root, 'node_modules/typescript/bin/tsc'), '--noEmit', '--pretty', 'false']);
const errors = [...tsc.text.matchAll(/^(.+?)\((\d+),\d+\): error (TS\d+): (.*)$/gm)].map((m) => ({ file: m[1].replace(/\\/g, '/'), line: m[2], text: `${m[3]} ${m[4]}`, folder: folder(m[1].replace(/\\/g, '/')) }));
for (const [f, list] of byFolder(errors)) part.add('fail', `types:${f}`, `${f}: ${list.length} type error${list.length > 1 ? 's' : ''}, first ${list[0].file}:${list[0].line} ${list[0].text.slice(0, 160)}`, { rank: 58 });
if (tsc.code && !errors.length) part.add('fail', 'types', `the type check failed: ${tsc.text.trim().slice(0, 240) || `exit code ${tsc.code}`}`, { rank: 58 });
if (!tsc.code) part.add('pass', 'types', `no type errors (${(tsc.ms / 1000).toFixed(1)} s)`);

const json = join(o.out, 'vitest.json');
rmSync(json, { force: true });
const vt = await run(process.execPath, [join(root, 'node_modules/vitest/vitest.mjs'), 'run', '--reporter=json', `--outputFile=${json}`]);
let tests = 0;
if (!existsSync(json)) part.add('fail', 'tests', `the unit tests did not run: ${vt.text.trim().split('\n').slice(-3).join(' ').slice(0, 240)}`, { rank: 59 });
else {
  const r = readJson(json);
  tests = r.numTotalTests;
  for (const t of r.testResults) {
    const name = t.name.replace(/\\/g, '/').replace(/^.*?\/sjsu-campus\/(?=src|labs|tools|tests|shared)/, '');
    const bad = t.assertionResults.filter((a) => a.status === 'failed');
    if (bad.length) part.add('fail', `test:${name}`, `${name}: ${bad.length} of ${t.assertionResults.length} tests fail, first "${bad[0].fullName}": ${(bad[0].failureMessages?.[0] ?? '').split('\n')[0].slice(0, 160)}`, { rank: 59 });
    else if (t.status === 'failed') part.add('fail', `test:${name}`, `${name} can't run: ${(t.message ?? '').split('\n')[0].slice(0, 200)}`, { rank: 59 });
  }
  if (r.success) part.add('pass', 'tests', `${r.numPassedTests} unit tests in ${r.testResults.length} files pass (${(vt.ms / 1000).toFixed(1)} s)`);
  Object.assign(part.numbers, { tests, testsFailed: r.numFailedTests });
}
part.numbers.typeErrors = errors.length;
process.exitCode = part.finish({ checked: tests || 1, summary: `${errors.length} type errors, ${part.numbers.testsFailed ?? '?'} of ${tests} unit tests fail.` });
