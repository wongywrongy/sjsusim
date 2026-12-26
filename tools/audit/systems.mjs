// Which system does a path in the scene belong to? And the table made from table.mjs's numbers.
//   node tools/audit/systems.mjs .tmp/audit/table0.json [other.json to compare with]
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export const SYSTEMS = [
  ['landmark models', /^models/],
  ['generated buildings', /^placeholder:buildings/],
  ['trees', /^(nature:)?trees/],
  ['plants', /^(nature:)?plants/],
  ['ground', /^nature:(ground|water|wear)/],
  ['grass', /^nature:grass/],
  ['furniture, lamps', /^nature:furniture/],
  ['streets', /^streets:(flat|props)/],
  ['parked cars', /^streets:cars/],
  ['people', /^people:crowd/],
  ['bike, player', /^(ride|people:figure|bike|bicycle)/],
  ['light', /^light/],
  ['backdrop', /^backdrop/],
  ['interiors', /^interior|^indoors/],
  ['game', /^(game|dusk)/],
];
export const systemOf = (path) => SYSTEMS.find(([, re]) => re.test(path))?.[0] ?? `other: ${path.split('>')[0]}`;

export function table(d) {
  const rows = new Map(SYSTEMS.map(([n]) => [n, { main: [0, 0], near: [0, 0], wide: [0, 0], tex: 0, geo: 0 }]));
  const row = (n) => rows.get(n) ?? rows.set(n, { main: [0, 0], near: [0, 0], wide: [0, 0], tex: 0, geo: 0 }).get(n);
  for (const [k, c, t] of d.rows) {
    const [pass, path] = k.split('|');
    const e = row(systemOf(path))[pass === 'main' ? 'main' : pass === 'shadow0' || pass === 'shadow1' ? 'near' : 'wide'];
    e[0] += c;
    e[1] += t;
  }
  for (const [k, mb] of Object.entries(d.memory.tex)) row(/\[(sf|uSurf|suf)/.test(k) ? 'surfaces' : systemOf(k)).tex += mb;
  for (const [k, mb] of Object.entries(d.memory.geo)) row(systemOf(k)).geo += mb;
  return rows;
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const d = JSON.parse(readFileSync(process.argv[2], 'utf8'));
  const k = (n) => (n / 1000).toFixed(0);
  for (const [v, one] of Object.entries(d)) {
    console.log(`\n${v}: worst ${one.worst[0]} draws ${(one.worst[1] / 1e6).toFixed(2)} M, usual ${(one.usual.mean ?? one.usual)[0]} / ${((one.usual.mean ?? one.usual)[1] / 1e6).toFixed(2)} M, textures ${one.memory.textureMB.toFixed(0)} MB, shapes ${one.memory.geometryMB.toFixed(0)} MB`);
    console.log(`${''.padEnd(22)}picture    shadows/frame  wide shadows  tex MB  geo MB`);
    for (const [n, e] of table(one)) if (e.main[0] + e.near[0] + e.wide[0] + e.tex + e.geo > 0.05) console.log(n.padEnd(22) + [e.main, e.near, e.wide].map(([c, t]) => `${c}/${k(t)}k`.padEnd(13)).join('') + e.tex.toFixed(0).padStart(6) + e.geo.toFixed(1).padStart(8));
  }
}
