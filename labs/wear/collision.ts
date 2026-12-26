/**
 * Does everybody stand on what is drawn? Run in the game, corner on:
 *
 *   node tools/shot.mjs "http://127.0.0.1:45170/?pos=203,-78&look=350,4&corner=1&quality=medium" .tmp/nature/wear/x.png \
 *     --eval "import('/labs/wear/collision.ts').then((m) => m.run())"
 *
 * At every free place of the corner, on a grid and close to every edge in the ground, a ray straight down onto what is drawn
 * (ground, wear, the building model) is compared with what the game answers for a walker and with ctx.groundAt.
 */
import { Vector3, type Mesh, type Object3D } from 'three';
import { CORNER } from '../../shared/corner';

const pct = (a: number[], p: number): number => (a.length ? Math.round(a[Math.min(a.length - 1, Math.floor(a.length * p))]! * 10000) / 10 : 0);

/** Every drawn triangle of the corner up to 6 m, in bins of a meter: the building model alone is far too big for a ray at a time. */
export function straightDown(drawn: Mesh[]) {
  const bins = new Map<number, number[]>();
  const tri: number[] = [];
  const names: string[] = [];
  const v = [new Vector3(), new Vector3(), new Vector3()];
  for (const m of drawn) {
    const pos = m.geometry.getAttribute('position');
    const index = m.geometry.index;
    const n = index ? index.count : pos.count;
    for (let i = 0; i < n; i += 3) {
      for (let k = 0; k < 3; k++) v[k]!.fromBufferAttribute(pos, index ? index.getX(i + k) : i + k).applyMatrix4(m.matrixWorld);
      const x0 = Math.min(v[0]!.x, v[1]!.x, v[2]!.x);
      const x1 = Math.max(v[0]!.x, v[1]!.x, v[2]!.x);
      const z0 = Math.min(v[0]!.z, v[1]!.z, v[2]!.z);
      const z1 = Math.max(v[0]!.z, v[1]!.z, v[2]!.z);
      if (x1 < CORNER.minX || x0 > CORNER.maxX || z1 < CORNER.minZ || z0 > CORNER.maxZ || Math.min(v[0]!.y, v[1]!.y, v[2]!.y) > 6) continue;
      const t = names.push(m.name || m.parent?.name || '?') - 1;
      for (const p of v) tri.push(p.x, p.y, p.z);
      for (let a = Math.max(CORNER.minX, Math.floor(x0)); a <= Math.min(CORNER.maxX, Math.floor(x1)); a++) {
        for (let b = Math.max(CORNER.minZ, Math.floor(z0)); b <= Math.min(CORNER.maxZ, Math.floor(z1)); b++) {
          const key = a * 4096 + b;
          const l = bins.get(key);
          if (l) l.push(t);
          else bins.set(key, [t]);
        }
      }
    }
  }
  return (x: number, z: number, top: number): { y: number; name: string } | null => {
    let best = -Infinity;
    let at = -1;
    for (const t of bins.get(Math.floor(x) * 4096 + Math.floor(z)) ?? []) {
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = tri.slice(t * 9, t * 9 + 9) as [number, number, number, number, number, number, number, number, number];
      const d = (bx - ax) * (cz - az) - (cx - ax) * (bz - az);
      if (Math.abs(d) < 1e-9) continue;
      const s = ((x - ax) * (cz - az) - (cx - ax) * (z - az)) / d;
      const r = ((bx - ax) * (z - az) - (x - ax) * (bz - az)) / d;
      if (s < 0 || r < 0 || s + r > 1) continue;
      const y = ay + s * (by - ay) + r * (cy - ay);
      if (y <= top && y > best) [best, at] = [y, t];
    }
    return at < 0 ? null : { y: best, name: names[at]! };
  };
}

export async function run(step = 0.45, all = false) {
  // Every pass draws a detail level of its own (src/stream/levels.ts): measure the full models.
  (window as unknown as { __stream: { levels: boolean } }).__stream.levels = false;
  await new Promise((r) => setTimeout(r, 1500));
  const { ctx } = (window as unknown as { __game: { ctx: any } }).__game;
  const scene = ctx.scene as Object3D;
  const drawn: Mesh[] = [];
  scene.traverseVisible((o) => {
    const m = o as Mesh;
    if (!m.isMesh || !ctx.camera.layers.test(m.layers) || !(m.material as any)?.colorWrite || m.parent?.name === m.name || /_lod1$/.test((m.material as any).name) || (m as any).isInstancedMesh || (m as any).isBatchedMesh || (m.geometry as any).isInstancedBufferGeometry) return;
    let path = '';
    for (let p: Object3D | null = m; p; p = p.parent) path += `/${p.name}`;
    const ground = /^ground:(2,1|2,2)$/.test(m.name);
    const wear = /nature:wear/.test(path);
    if (ground || wear || /w25774831|interior:/.test(path)) drawn.push(m);
  });
  const under = straightDown(drawn);
  const places: [number, number][] = [];
  for (let x = CORNER.minX + 1; x < CORNER.maxX - 1; x += step) for (let z = CORNER.minZ + 1; z < CORNER.maxZ - 1; z += step) places.push([x, z]);
  const grid = places.length;
  // both sides of every vertical face of the ground
  for (const m of drawn) {
    if (!/^ground:/.test(m.name)) continue;
    const pos = m.geometry.getAttribute('position');
    const nrm = m.geometry.getAttribute('normal');
    for (let i = 0; i < pos.count; i += 4) {
      if (Math.abs(nrm.getY(i)) > 0.1) continue;
      const x = pos.getX(i) + m.matrixWorld.elements[12]!;
      const z = pos.getZ(i) + m.matrixWorld.elements[14]!;
      if (x < CORNER.minX + 1 || x > CORNER.maxX - 1 || z < CORNER.minZ + 1 || z > CORNER.maxZ - 1) continue;
      for (const s of [-0.05, 0.05]) places.push([x + nrm.getX(i) * s + 0.01, z + nrm.getZ(i) * s + 0.01]);
    }
  }
  // Where a walker gets to from the plaza, step by step and outdoors: the middle of a planter counts for nobody.
  const R = 0.3;
  const spot = (x: number, z: number, y: number): number | null => {
    if (x < CORNER.minX || x > CORNER.maxX || z < CORNER.minZ || z > CORNER.maxZ) return null;
    const f = (ctx.query.floorAt({ x, z, y: y + 0.01, radius: 0.25, height: 1.75, stepUp: 0.45 }) ?? ctx.groundAt(x, z)) as number;
    return Math.abs(f - y) <= 0.45 && ctx.query.isFree({ x, z, y: f, radius: 0.25, height: 1.75, stepUp: 0.45 }) ? f : null;
  };
  const key = (i: number, j: number): string => `${i},${j}`;
  const reach = new Map<string, number>();
  const todo: [number, number][] = [[Math.round(203 / R), Math.round(-78 / R)]];
  reach.set(key(...todo[0]!), ctx.groundAt(203, -78) as number);
  const house = (ctx.manifest.buildings.find((b: { id: string }) => b.id === CORNER.building).footprint as { outer: [number, number][] }[]).map((q) => q.outer);
  const site = ((await (await fetch('/data/structures.json')).json()) as { structures: { building: string; blocks: { ring: [number, number][] }[] }[] }).structures;
  const blocks = site.find((q) => q.building === CORNER.building)!.blocks.map((q) => q.ring); // planter walls: nobody stands inside them
  const within = (rings: [number, number][][], x: number, z: number): boolean => rings.some((r) => r.reduce((c, [ax, az], i) => { const [bx, bz] = r[(i + 1) % r.length]!; return az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax ? !c : c; }, false));
  const indoors = (x: number, z: number): boolean => within(house, x, z);
  while (todo.length) {
    const [i, j] = todo.pop()!;
    for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
      const k = key(i + a, j + b);
      if (reach.has(k) || indoors((i + a) * R, (j + b) * R)) continue;
      const f = spot((i + a) * R, (j + b) * R, reach.get(key(i, j))!);
      if (f === null) continue;
      reach.set(k, f);
      todo.push([i + a, j + b]);
    }
  }
  const off: number[] = [];
  const world: number[] = [];
  const worst: [number, number, number, string, number][] = [];
  let blocked = 0;
  places.forEach(([x, z]) => {
    if (!reach.has(key(Math.round(x / R), Math.round(z / R))) || indoors(x, z) || within(blocks, x, z)) return;
    const g = ctx.groundAt(x, z) as number;
    const feet = ctx.query.floorAt({ x, z, y: g + 0.3, radius: 0.3, height: 1.75, stepUp: 0.45 }) ?? g;
    if (!ctx.query.isFree({ x, z, y: feet, radius: 0.12, height: 1.75, stepUp: 0.45 })) {
      blocked++;
      return;
    }
    const first = under(x, z, feet + 1.2);
    if (!first) return;
    const d = Math.abs(first.y - feet);
    off.push(d);
    if (/^ground:/.test(first.name)) world.push(Math.abs(first.y - g));
    if (d > 0.02) worst.push([Math.round(x * 100) / 100, Math.round(z * 100) / 100, Math.round((first.y - feet) * 1000) / 1000, first.name, Math.round((feet - g) * 1000) / 1000]);
  });
  off.sort((a, b) => a - b);
  world.sort((a, b) => a - b);
  worst.sort((a, b) => Math.abs(b[2]) - Math.abs(a[2]));
  return { meshes: drawn.length, grid, atEdges: places.length - grid, reached: reach.size, tested: off.length, blocked, mm: { median: pct(off, 0.5), p99: pct(off, 0.99), max: pct(off, 1) }, groundAt_mm: { n: world.length, max: pct(world, 1) }, over2cm: worst.length, byName: worst.reduce((n: Record<string, number>, w) => ((n[w[3]] = (n[w[3]] ?? 0) + 1), n), {}), worst: worst.slice(0, all ? undefined : 40) };
}
