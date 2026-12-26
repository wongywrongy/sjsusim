#!/usr/bin/env node
// Triangles, draw calls, memory and shadow cost of everything at the five heaviest views.
//   node tools/audit/table.mjs [--dist .tmp/audit/dist0] [--out .tmp/audit/table0.json] [--only statue,sf4]
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { argvOf, parseArgs, underLock } from '../assets/lib/chrome.mjs';
import { VIEWS, open } from './lib.mjs';
const o = parseArgs(argvOf());
await underLock(fileURLToPath(import.meta.url), 'gpu');
const views = String(o.only ?? Object.keys(VIEWS).join(',')).split(',');
const g = await open(o.dist ?? '.tmp/audit/dist0', views[0]);
const out = {};
try {
  for (const v of views) {
    const rest = await g.go(VIEWS[v]);
    out[v] = await g.page.evaluate(() => ({ ...window.__audit.list(), memory: window.__audit.memory(), stats: { calls: window.__stats.calls, triangles: window.__stats.triangles } }));
    console.log(v, rest ? '' : '(still loading)', 'worst', out[v].worst, 'usual', out[v].usual, 'MB', out[v].memory.textureMB.toFixed(0), out[v].memory.geometryMB.toFixed(0));
  }
  if (g.said.errors.length) console.log('errors', [...new Set(g.said.errors)].slice(0, 5));
} finally { await g.close(); }
writeFileSync(o.out ?? '.tmp/audit/table0.json', JSON.stringify(out));
process.exit(0);
