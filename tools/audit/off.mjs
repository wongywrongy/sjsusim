#!/usr/bin/env node
// Turns each system, then each part, off at the five heaviest views and measures how much of the picture changes.
//   node tools/audit/off.mjs [--dist DIR] [--out .tmp/audit/off0] [--only statue] [--parts 0]
// Pictures (systems only): <out>/<view>_<system>_off.jpg and ..._diff.jpg (red = changed). Numbers: <out>/off.json.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { argvOf, parseArgs, underLock } from '../assets/lib/chrome.mjs';
import { VIEWS, open } from './lib.mjs';
import { SYSTEMS } from './systems.mjs';
const o = parseArgs(argvOf());
await underLock(fileURLToPath(import.meta.url), 'gpu');
const out = o.out ?? '.tmp/audit/off0';
mkdirSync(out, { recursive: true });
const views = String(o.only ?? Object.keys(VIEWS).join(',')).split(',');
const g = await open(o.dist ?? '.tmp/audit/dist0', views[0]);
const save = (name, url) => writeFileSync(join(out, name), Buffer.from(url.split(',')[1], 'base64'));
const all = {};
try {
  for (const v of views) {
    await g.go(VIEWS[v]);
    const r = await g.page.evaluate(([systems, parts]) => {
      const A = window.__audit;
      const { rows } = A.list();
      A.reference();
      const full = A.picture();
      const res = { full, noise: A.compare(() => false), systems: [], parts: [] };
      const cost = (f) => {
        const s = { main: [0, 0], near: [0, 0], wide: [0, 0] };
        for (const [k, c, t] of rows) { const [pass, path, mat] = k.split('|'); if (!f(path, mat)) continue; const e = s[pass === 'main' ? 'main' : pass < 'shadow2' ? 'near' : 'wide']; e[0] += c; e[1] += t; }
        return s;
      };
      const mat = (ob, m) => (Array.isArray(ob.material) ? m?.name : ob.material?.name) ?? '';
      const three = (f, picture) => ({
        picture: A.compare((p, sh, ob, m) => !sh && f(p, mat(ob, m))),
        shadow: A.compare((p, sh, ob, m) => sh && f(p, mat(ob, m))),
        ...(picture ? { both: A.compare((p, sh, ob, m) => f(p, mat(ob, m)), true) } : {}),
      });
      for (const [name, source] of systems) {
        const re = new RegExp(source);
        const c = cost((p) => re.test(p));
        if (c.main[0] + c.near[0] + c.wide[0]) res.systems.push({ name, cost: c, ...three((p) => re.test(p), true) });
      }
      if (parts) {
        const short = (p, m) => `${p.split('>').slice(0, 2).join('>')}|${m}`;
        for (const key of new Set(rows.map(([k]) => { const [, p, m] = k.split('|'); return short(p, m); }))) {
          const f = (p, m) => short(p, m) === key;
          res.parts.push({ name: key, cost: cost(f), ...three(f, false) });
        }
      }
      return res;
    }, [SYSTEMS.map(([n, re]) => [n, re.source]), o.parts !== '0']);
    save(`${v}_all.jpg`, r.full);
    delete r.full;
    for (const s of r.systems) { const n = `${v}_${s.name.replace(/\W+/g, '-')}`; save(`${n}_off.jpg`, s.both.url); save(`${n}_diff.jpg`, s.both.diff); delete s.both.url; delete s.both.diff; }
    all[v] = r;
    console.log(`\n${v}: noise ${r.noise.changed.toFixed(3)} %`);
    for (const s of r.systems) console.log(s.name.padEnd(20), ['main', 'near', 'wide'].map((q) => `${s.cost[q][0]}/${Math.round(s.cost[q][1] / 1000)}k`.padEnd(10)).join(''), 'changed: picture', s.picture.changed.toFixed(2), 'shadow', s.shadow.changed.toFixed(2), 'both', s.both.changed.toFixed(2), '%');
  }
} finally { await g.close(); }
writeFileSync(join(out, 'off.json'), JSON.stringify(all));
process.exit(0);
