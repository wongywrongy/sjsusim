/**
 * Can people still walk everywhere on the merged ground? In the game, corner off:
 * every half meter of every walkway (public/data/nav/walk.json): the ground the game answers with against the drawn mesh by a
 * ray, and the step from one half meter to the next. Doors: from 1.5 m outside to the sill.
 */
import { Raycaster, Vector3, type Mesh } from 'three';

export async function run() {
  const { ctx } = (window as unknown as { __game: { ctx: any } }).__game;
  const drawn: Mesh[] = [];
  ctx.scene.traverse((o: Mesh) => /^ground:\d+,\d+$/.test(o.name) && drawn.push(o));
  const ray = new Raycaster();
  const down = new Vector3(0, -1, 0);
  const walk = (await (await fetch('/data/nav/walk.json')).json()) as { edges: { id: string; kind: string; points: [number, number][] }[] };
  const off: number[] = [];
  const far: [number, number, number, number, string][] = [];
  const steps: [number, number, number, string][] = [];
  let n = 0;
  for (const e of walk.edges) {
    let last: number | null = null;
    for (let i = 1; i < e.points.length; i++) {
      const [a, b] = [e.points[i - 1]!, e.points[i]!];
      const l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      for (let t = 0; t < l; t += 0.5) {
        const x = a[0] + ((b[0] - a[0]) * t) / l;
        const z = a[1] + ((b[1] - a[1]) * t) / l;
        const y = ctx.groundAt(x, z) as number;
        const feet = (ctx.query.floorAt({ x, z, y: y + 0.3, radius: 0.3, height: 1.75, stepUp: 0.45 }) ?? y) as number;
        if (last !== null && Math.abs(feet - last) > 0.45) steps.push([Math.round(x * 10) / 10, Math.round(z * 10) / 10, Math.round((feet - last) * 100) / 100, e.id]);
        last = feet;
        if (n++ % 4) continue;
        ray.set(new Vector3(x, y + 3, z), down);
        const h = ray.intersectObjects(drawn, false)[0];
        if (!h) continue;
        off.push(Math.abs(h.point.y - y));
        if (Math.abs(h.point.y - y) > 0.02) far.push([Math.round(x * 100) / 100, Math.round(z * 100) / 100, y, h.point.y, h.object.name]);
      }
    }
  }
  off.sort((p, q) => p - q);
  return { chunks: drawn.length, places: n, rays: off.length, mm: { p99: off[Math.floor(off.length * 0.99)]! * 1000, max: off[off.length - 1]! * 1000 }, over2cm: far, tooHighToStep: steps.length, steps: steps.slice(0, 30) };
}
