// The arithmetic the QA checks rest on. No browser, no GPU and no campus data, so other tracks' work can't break it.
// Whether the checks as a whole catch faults is tested by tools/qa/selftest.mjs.
import { copyFileSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { Matrix4, Vector3 } from 'three';
import { afterAll, describe, expect, it } from 'vitest';
import { addBudget, budgets } from '../tools/qa/lib/budgets.mjs';
import { bestShift, heightRaster, placeTriangles } from '../tools/qa/lib/glb.mjs';
import { startPart } from '../tools/qa/lib/part.mjs';
import { reachable } from '../tools/qa/lib/reach.mjs';
import { bearing, distToLine, inFootprint, loadWorld, norm180, outlineJudge, pathLength } from '../tools/qa/lib/world.mjs';
import { clock, planShots, viewQuery } from '../tools/qa/shots.mjs';

const out = mkdtempSync(join(tmpdir(), 'qa-test-'));
afterAll(() => rmSync(out, { recursive: true, force: true }));

const square = (x, z, s) => [[x, z], [x + s, z], [x + s, z + s], [x, z + s]];

describe('results of a part', () => {
  it('is never a pass when nothing was checked', () => {
    const p = startPart('empty', 'Empty', out);
    p.add('pass', 'a', 'looks fine');
    expect(p.finish({ checked: 0, quiet: true })).toBe(1);
    expect(JSON.parse(readFileSync(join(out, 'empty.json'), 'utf8')).status).toBe('notrun');
  });

  it('fails on one failure and sorts the worst first', () => {
    const p = startPart('mixed', 'Mixed', out);
    p.add('pass', 'ok', 'ok', { rank: 99 });
    p.add('warn', 'w', 'warning', { rank: 60 });
    p.add('fail', 'small', 'small', { rank: 10 });
    p.add('fail', 'big', 'big', { rank: 70, pictures: [join(out, 'views', 'a.png')] });
    expect(p.finish({ checked: 4, quiet: true })).toBe(1);
    const r = JSON.parse(readFileSync(join(out, 'mixed.json'), 'utf8'));
    expect(r).toMatchObject({ status: 'fail', fails: 2, warns: 1, checked: 4 });
    expect(r.items.map((i) => i.key)).toEqual(['big', 'small', 'w', 'ok']);
    expect(r.items[0].pictures).toEqual(['views/a.png']);
  });

  it('passes with warnings', () => {
    const p = startPart('warned', 'Warned', out);
    p.add('warn', 'w', 'warning');
    expect(p.finish({ checked: 1, quiet: true })).toBe(0);
  });

  it('compares numbers with the shared budgets', () => {
    if (!budgets) return;
    const limit = budgets.limits.drawCalls.medium;
    const p = startPart('budget', 'Budget', out);
    addBudget(p, 'drawCalls', limit * 0.5, 'calls');
    addBudget(p, 'drawCalls', limit * 0.95, 'calls');
    addBudget(p, 'drawCalls', limit + 1, 'calls');
    addBudget(p, 'no such limit', 5, 'nothing');
    expect(p.items.map((i) => i.status)).toEqual(['pass', 'warn', 'fail']);
  });
});

describe('the independent judge of where walls are', () => {
  const yard = { id: 'yard', collision: { type: 'footprint' }, footprint: [{ outer: square(0, 0, 40), holes: [square(10, 10, 20)] }] };
  const open = { id: 'open', collision: { type: 'none' }, footprint: [{ outer: square(100, 0, 10) }] };
  const pieces = { id: 'pieces', collision: { type: 'polygons', polygons: [square(200, 0, 5)] }, footprint: [{ outer: square(200, 0, 30) }] };
  const inside = outlineJudge({ buildings: [yard, open, pieces] }, [{ id: 'kiosk', collision: square(-20, -20, 3) }, { id: 'lamp' }]);

  it('knows courtyards, open canopies, collision pieces and props', () => {
    expect(inside(5, 5)).toBe('yard');
    expect(inside(20, 20)).toBeNull(); // the courtyard
    expect(inside(105, 5)).toBeNull(); // a roof to walk under
    expect(inside(202, 2)).toBe('pieces');
    expect(inside(220, 20)).toBeNull(); // in the footprint, but the outline to collide with is smaller
    expect(inside(-18.5, -18.5)).toBe('prop:kiosk');
    expect(inside(-500, 900)).toBeNull();
  });

  it('asks blocks with a bottom and a top about the body', () => {
    const arcade = { building: 'yard', floors: [], walls: [], blocks: [{ ring: square(0, 0, 10), lo: 3, hi: 9 }] };
    const at = outlineJudge({ buildings: [yard] }, [], [arcade]);
    const body = (y) => ({ y, height: 1.8, stepUp: 0.4 });
    expect(at(5, 5, body(0))).toBeNull(); // under it
    expect(at(5, 5, body(2))).toBe('yard');
    expect(at(5, 5, body(9))).toBeNull(); // on its roof
    expect(at(30, 5, body(0))).toBeNull(); // the outline no longer counts
  });

  it('measures on the map: north is -z, east is +x', () => {
    expect(bearing(0, -1)).toBeCloseTo(0);
    expect(bearing(1, 0)).toBeCloseTo(90);
    expect(Math.abs(bearing(0, 1))).toBeCloseTo(180);
    expect(norm180(350)).toBeCloseTo(-10);
    expect(pathLength([[0, 0], [3, 4], [3, 14]])).toBeCloseTo(15);
    expect(distToLine([[0, 0], [10, 0]], 4, 3)).toBeCloseTo(3);
    expect(distToLine([[0, 0], [10, 0]], 13, 4)).toBeCloseTo(5);
  });
});

describe('models on their footprints', () => {
  /** The flat top of a box as two triangles. */
  const roof = (x, z, w, d, y) => new Float32Array([x, y, z, x + w, y, z, x + w, y, z + d, x, y, z, x + w, y, z + d, x, y, z + d]);

  it('turns models the way three.js does', () => {
    const tri = new Float32Array([1, 2, 3, 4, 5, 6, 7, 8, 10]);
    const placed = placeTriangles(tri, { x: 10, y: 1, z: -5, rotationYDeg: 30, scale: 2 });
    const m = new Matrix4().makeTranslation(10, 1, -5).multiply(new Matrix4().makeRotationY(Math.PI / 6)).multiply(new Matrix4().makeScale(2, 2, 2));
    for (let i = 0; i < 9; i += 3) {
      const v = new Vector3(tri[i], tri[i + 1], tri[i + 2]).applyMatrix4(m);
      expect([placed[i], placed[i + 1], placed[i + 2]].map((n) => n.toFixed(4))).toEqual([v.x, v.y, v.z].map((n) => n.toFixed(4)));
    }
  });

  it('sees the highest surface from above', () => {
    const both = new Float32Array([...roof(0, 0, 4, 4, 3), ...roof(2, 0, 2, 4, 7)]);
    const top = heightRaster(both, { x0: 0, z0: 0, w: 8, h: 4, cell: 1 });
    expect(top[1 + 8]).toBeCloseTo(3);
    expect(top[3 + 8]).toBeCloseTo(7);
    expect(Number.isNaN(top[6 + 8])).toBe(true);
  });

  /** Cells of a footprint of 20 x 12 m and a model that stands (dx, dz) meters off it, half a meter per cell. */
  const cells = (dx, dz, size = [20, 12]) => {
    const [w, h] = [80, 64];
    const b = { footprint: [{ outer: [[10, 10], [30, 10], [30, 22], [10, 22]] }] };
    const c = new Uint8Array(w * h);
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const [x, z] = [(i + 0.5) / 2, (j + 0.5) / 2];
      const model = x - dx > 10 && x - dx < 10 + size[0] && z - dz > 10 && z - dz < 10 + size[1];
      c[j * w + i] = (model ? 1 : 0) + (inFootprint(b, x, z) ? 2 : 0);
    }
    return [c, w, h, 0.5];
  };

  it('finds how far a model stands off its footprint', () => {
    expect(bestShift(...cells(0, 0))).toEqual({ x: 0, z: 0 });
    expect(bestShift(...cells(5, 0))).toEqual({ x: -5, z: 0 });
    expect(bestShift(...cells(-3, 4))).toEqual({ x: 3, z: -4 });
  });

  it("does not call a model misplaced that isn't finished", () => {
    expect(bestShift(...cells(0, 0, [8, 12]))).toEqual({ x: 0, z: 0 });
  });
});

describe('lists of screenshots', () => {
  it('writes views as the game reads them', () => {
    expect(viewQuery({ pos: [1, 2], look: [90, 5] }).toString()).toBe('pos=1%2C2&look=90%2C5');
    expect(viewQuery('?pos=1,2&time=13').get('time')).toBe('13');
    expect([clock(13), clock(16.97), clock(0.5)]).toEqual(['1300', '1658', '0030']);
  });

  it('takes every view at every time and refuses to overwrite its own pictures', () => {
    const list = { defaults: { size: '640x360' }, views: [{ id: 'a', view: { pos: [0, 0] } }, { id: 'b', view: { pos: [5, 5] } }] };
    const jobs = planShots(list, { out, times: [{ id: 'day', hours: 13 }, { id: 'night', hours: 22 }] });
    expect(jobs.map((j) => j.name)).toEqual(['a_day', 'a_night', 'b_day', 'b_night']);
    expect(jobs[1].url).toContain('time=22');
    expect(jobs[0].size).toEqual([640, 360]);
    expect(() => planShots([{ file: 'x.png' }, { file: 'X.png' }], { out })).toThrow(/two shots/);
    expect(() => planShots([{ file: 'x.gif' }], { out })).toThrow(/must end in/);
  });

  it('has the twelve fixed viewpoints at three times of day', () => {
    const list = JSON.parse(readFileSync(new URL('../tools/qa/views.json', import.meta.url), 'utf8'));
    expect(list.strict).toBe(true);
    expect(list.times).toHaveLength(3);
    expect(list.views).toHaveLength(12);
    expect(new Set(list.views.map((v) => v.id)).size).toBe(12);
    for (const v of list.views) {
      expect(v.title, v.id).toBeTruthy();
      expect(v.view.pos.length, v.id).toBe(v.aerial ? 3 : 2); // on the ground, so at eye height
    }
  });
});

describe('the search for floating things (tools/qa/lib/probe.js), without a browser', () => {
  /** Load the probe as the page does, with a made-up game around it: flat ground at height 0. */
  async function scan(build, world) {
    const from = (p) => fileURLToPath(new URL(p, import.meta.url));
    const dir = mkdtempSync(join(out, 'probe-')); // a fresh folder, because the probe takes its scene from the page once
    copyFileSync(from('../tools/qa/lib/probe.js'), join(dir, 'probe.js'));
    copyFileSync(from('../node_modules/three/build/three.core.js'), join(dir, 'three.core.js'));
    writeFileSync(join(dir, 'package.json'), '{"type":"module"}');
    const T = await import(/* @vite-ignore */ pathToFileURL(join(dir, 'three.core.js')).href);
    const scene = new T.Scene();
    const add = (name, geometry, x, y, z, parent = scene) => {
      const m = new T.Mesh(geometry, new T.MeshBasicMaterial());
      m.name = name;
      m.position.set(x, y, z);
      parent.add(m);
      return m;
    };
    build(T, scene, add);
    scene.updateMatrixWorld(true);
    globalThis.window = globalThis;
    globalThis.__game = { ctx: { scene, camera: new T.PerspectiveCamera(), renderer: { properties: new WeakMap() }, groundAt: () => 0, world } };
    await import(/* @vite-ignore */ pathToFileURL(join(dir, 'probe.js')).href);
    return globalThis.__qa.floating();
  }

  it('finds what hangs in the air and how far above what', async () => {
    const r = await scan((T, scene, add) => {
      add('house', new T.BoxGeometry(12, 6, 10), 0, 3, 0);
      add('storey', new T.BoxGeometry(5, 3, 4), 1, 6 + 0.75 + 1.5, 0); // a parapet's height above the roof
      add('box', new T.BoxGeometry(2, 2, 2), 30, 3, 0);
    });
    expect(r.floats.map((f) => f.name).sort()).toEqual(['box', 'storey']);
    const storey = r.floats.find((f) => f.name === 'storey');
    expect(storey).toMatchObject({ above: 0.75, on: 'house', lift: 6.75 });
    expect(r.floats.find((f) => f.name === 'box').lift).toBe(2);
  });

  it('leaves alone what stands, hangs on a wall, lies on posts or says that it floats', async () => {
    const r = await scan((T, scene, add) => {
      add('house', new T.BoxGeometry(40, 20, 0.3), 0, 10, 0).rotation.y = 0.6; // a long wall at an angle
      add('sign', new T.BoxGeometry(1, 0.5, 0.05), 0, 12, 0.2).rotation.y = 0.6;
      for (const x of [10, 16]) for (const z of [20, 26]) add('post', new T.BoxGeometry(0.1, 3, 0.1), x, 1.5, z);
      add('slab', new T.BoxGeometry(9, 0.2, 9), 13, 3.1, 23);
      add('balloon', new T.SphereGeometry(1), 0, 30, 30).userData.floats = true;
    });
    expect(r.floats).toEqual([]);
    expect(r.skipped.declared).toBe(1);
  });

  it('understands trees made of instances, and finds the crown without a trunk', async () => {
    const r = await scan((T, scene) => {
      const at = (x, k = 1) => new T.Matrix4().makeTranslation(x, 0, 0).scale(new T.Vector3(k, k, k));
      const trunks = new T.InstancedMesh(new T.CylinderGeometry(0.2, 0.2, 3, 6).translate(0, 1.5, 0), new T.MeshBasicMaterial(), 3);
      const crowns = new T.InstancedMesh(new T.IcosahedronGeometry(1.5, 1).translate(0, 4, 0), new T.MeshBasicMaterial(), 3);
      crowns.name = 'crowns';
      [0, 10, 20].forEach((x, i) => { crowns.setMatrixAt(i, at(x)); trunks.setMatrixAt(i, at(x, i < 2 ? 1 : 0)); });
      scene.add(trunks, crowns);
    });
    expect(r.floats.map((f) => `${f.name} ${f.instance}`)).toEqual(['crowns 2']);
  });

  it('leaves out the hills and the skyline beyond the walkable world, quickly', async () => {
    const r = await scan((T, scene, add) => {
      add('hills', new T.CylinderGeometry(30000, 30000, 900, 32, 1, true), 0, 500, 0);
      add('far tower', new T.BoxGeometry(30, 80, 30), 900, 60, 0);
      add('box', new T.BoxGeometry(2, 2, 2), 30, 3, 0);
    }, { bounds: { minX: -400, maxX: 400, minZ: -400, maxZ: 400 } });
    expect(r.floats.map((f) => f.name)).toEqual(['box']);
    expect(r.skipped.scenery).toBe(2);
    expect(r.triangles).toBe(12);
    expect(r.ms).toBeLessThan(2000);
  });

  it('finds sunk instances and walls that end in the air', async () => {
    const r = await scan((T, scene, add) => {
      const benches = new T.InstancedMesh(new T.BoxGeometry(1.6, 0.8, 0.5).translate(0, 0.4, 0), new T.MeshBasicMaterial(), 3);
      [0, -0.6, -2].forEach((y, i) => benches.setMatrixAt(i, new T.Matrix4().makeTranslation(i * 5, y, 0)));
      scene.add(benches);
      add('leaning house', new T.BoxGeometry(12, 4, 12), 40, 2, 0).rotation.z = 0.05; // one side touches the ground, the other doesn't
    });
    expect(r.sunk.map((f) => f.instance)).toEqual([1]);
    expect(r.buried.map((f) => f.instance)).toEqual([2]);
    expect(r.floatCount).toBe(0);
  });
});

describe('the walk over outside steps and terraces', () => {
  it('gets from the start to all seven doors of Dwight Bentel Hall, and to none of its raised ones without the steps', async () => {
    const data = await loadWorld();
    // x, z and the way the door faces, compass degrees (public/data/nav/doors.json)
    const doors = { main: [74.42, 5.37, 329.1], 'lawn arch': [62, 35.13, 149.1], side: [58.76, 12.41, 329.1], 'brick portal': [48.16, 19.81, 329.1], 'west corner': [29.55, 48.74, 149.1], terrace: [81.74, 29.37, 149.1], 'terrace, east': [92.12, 23.15, 149.1] };
    const reached = (d) => {
      const map = reachable(d, { minX: -40, minZ: -30, maxX: 120, maxZ: 80, step: 0.25 });
      const main = map.flood(d.app.DEFAULT_SPAWN.x, d.app.DEFAULT_SPAWN.z);
      return Object.entries(doors).filter(([, [x, z, deg]]) => {
        const [px, pz] = [x + Math.sin((deg * Math.PI) / 180) * 0.6, z - Math.cos((deg * Math.PI) / 180) * 0.6];
        return map.touches(main, px, pz, 0.3, data.levelsAt(px, pz).at(-1) - 0.1); // on the landing, not beside it
      }).map(([name]) => name);
    };
    expect(reached(data)).toEqual(Object.keys(doors));
    const steps = /steps|ramp/;
    const without = data.app.buildWorld(data.manifest, data.heightfield, data.props, { structures: data.structures.map((s) => ({ ...s, floors: s.floors.filter((f) => !steps.test(f.id)) })) });
    const { floorUnder } = data.storeys;
    const { height, stepUp } = data.state.PLAYER;
    const bodyAt = (x, z, y = without.groundAt(x, z)) => ({ y: floorUnder(without, x, z, y, stepUp), height, stepUp });
    expect(reached({ ...data, world: without, bodyAt })).not.toContain('main');
  });
});
