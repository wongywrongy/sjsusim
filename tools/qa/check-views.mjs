#!/usr/bin/env node
// Are the 12 fixed viewpoints good places to stand? Checked against the shipped data, no browser:
// free ground with elbow room, a normal surface underfoot, and the subject in frame and not hidden by other buildings.
//   node tools/qa/check-views.mjs [--pub DIR] [--out DIR]
import { join } from 'node:path';
import { readJson, distToLine, inFootprint, inPolygon, loadWorld } from './lib/world.mjs';
import { drawMap } from './lib/map.mjs';
import { blockedBy, offAxis, viewShares, wallList } from './lib/sight.mjs';
import { partArgs, startPart } from './lib/part.mjs';
import { root } from './lib/gpu.mjs';

const o = partArgs();
const part = startPart('views', 'Fixed viewpoints: where the cameras stand', o.out);
const data = await loadWorld(o.pub);
const { world, manifest } = data;
const walls = wallList(data);
const { views } = readJson(join(root, 'tools', 'qa', 'views.json'));
const byId = new Map(manifest.buildings.map((b) => [b.id, b]));

function surfaceAt(x, z) {
  const under = data.areas.filter((a) => !a.line && ['grass', 'garden', 'pedestrian', 'pitch', 'pool', 'fountain', 'parking', 'outdoor_seating'].includes(a.kind) && inPolygon(a.polygon, x, z)).map((a) => a.kind);
  const paths = data.paths.map((p) => ({ p, d: distToLine(p.points, x, z) - p.width / 2 })).filter((h) => h.d < 0.5).map((h) => h.p.kind);
  const walk = paths.find((k) => /footway|pedestrian|path|cycleway|steps/.test(k));
  const road = paths.find((k) => /primary|secondary|tertiary|residential|service/.test(k));
  return { ok: !!walk || under.some((k) => /pedestrian|grass|garden|outdoor_seating/.test(k)), bad: under.find((k) => /pool|fountain/.test(k)) ?? (road && !walk && !under.length ? `road (${road})` : null), name: walk ?? under[0] ?? road ?? 'bare ground' };
}

for (const v of views) {
  const [x, z] = [v.view.pos[0], v.view.pos.at(-1)];
  const [yaw, pitch] = v.view.look;
  if (v.aerial) {
    const c = data.areas.find((a) => a.id === v.subject);
    const height = v.view.pos[1] - world.groundAt(x, z);
    const reach = [Math.tan((65 / 2) * (Math.PI / 180)) * height * (16 / 9), Math.tan((65 / 2) * (Math.PI / 180)) * height];
    const cut = c ? c.polygon.outer.filter((p) => Math.abs(p[0] - x) > reach[0] || Math.abs(p[1] - z) > reach[1]).length : -1;
    part.add(cut === 0 ? 'pass' : 'fail', v.id, `${v.id}: ${cut === 0 ? 'the whole campus outline is in frame' : cut < 0 ? 'campus outline missing from areas.json' : `${cut} corners of the campus outline are out of frame`}`, { height });
    continue;
  }
  const problems = [];
  const clear = world.collision.distanceToWalls(x, z, 30);
  const inside = world.collision.solidAt(x, z) ?? manifest.buildings.find((b) => inFootprint(b, x, z))?.id;
  if (inside) problems.push(`stands inside ${byId.get(inside)?.name ?? inside}`);
  else if (clear < 0.8) problems.push(`only ${clear.toFixed(2)} m from a wall`);
  const surface = surfaceAt(x, z);
  if (surface.bad) problems.push(`stands on a ${surface.bad}`);
  const tree = data.trees.find((t) => Math.hypot(t.x - x, t.z - z) < 0.8);
  if (tree) problems.push(`a tree trunk is ${Math.hypot(tree.x - x, tree.z - z).toFixed(1)} m away`);
  const near = data.trees.filter((t) => Math.hypot(t.x - x, t.z - z) < t.crownRadius).length;

  const eye = world.groundAt(x, z) + 1.65;
  const b = byId.get(v.subject);
  let seen;
  if (b) {
    const s = viewShares(data, walls, v.view, b.id);
    seen = { share: Math.round(s.subjectShare * 1000) / 10, hidden: Math.round(s.hidden * 100) };
    if (seen.share < 3) problems.push(`the subject fills only ${seen.share}% of the picture`);
    if (seen.hidden > 45) problems.push(`other buildings hide ${seen.hidden}% of the subject`);
    seen.others = [...s.shares].filter(([id]) => id !== b.id).sort((p, q) => q[1] - p[1]).slice(0, 4).map(([id, k]) => `${byId.get(id)?.name ?? id} ${(k * 100).toFixed(1)}%`);
  } else {
    const p = data.points.find((q) => q.id === v.subject);
    if (!p) problems.push(`subject ${v.subject} is not in the data`);
    else {
      const d = Math.hypot(p.x - x, p.z - z);
      const off = offAxis(yaw, x, z, p.x, p.z);
      const wall = blockedBy(walls, [x, eye, z], [p.x, p.y + 3, p.z]);
      if (Math.abs(off) > 35) problems.push(`the subject is ${off.toFixed(0)} degrees off the view axis`);
      if (wall) problems.push(`${byId.get(wall.id)?.name ?? wall.id} is in the way`);
      seen = { distance: Math.round(d * 10) / 10, off: Math.round(off) };
    }
  }
  const what = seen ? (seen.share !== undefined ? `subject fills ${seen.share}% of the picture, ${seen.hidden}% of it hidden` : `subject ${seen.distance} m away, ${seen.off} degrees off axis`) : '';
  part.add(problems.length ? 'fail' : surface.ok ? 'pass' : 'warn', v.id, `${v.id}: ${problems.length ? problems.join('; ') + '. ' : ''}${what}; on ${surface.name}, ${clear === Infinity ? 'over 30' : clear.toFixed(1)} m to the nearest wall${near ? `, under ${near} tree crown(s)` : ''}`, { clear, surface: surface.name, ...seen });
}

const pic = await drawMap(data, [-300, -300, 560, 270], join(o.out, 'views_map.png'), (m) => views.filter((v) => !v.aerial).flatMap((v) => {
  const [x, z] = [v.view.pos[0], v.view.pos.at(-1)];
  const bad = part.items.find((i) => i.key === v.id)?.status === 'fail';
  return [m.cone(x, z, v.view.look[0], 97, 45, bad ? '#d11' : '#0a7'), m.dot(x, z, bad ? '#d11' : '#075', v.id, 5)];
}), { width: 2000 });
process.exitCode = part.finish({ checked: views.length, pictures: [pic], summary: 'Trees and props are not in the sight lines: look at the pictures.' });
for (const i of part.items.filter((x) => x.status === 'pass')) console.log('  ok   ' + i.text + (i.others ? `  [${i.others.join(', ')}]` : ''));
