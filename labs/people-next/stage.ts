/** Puts the person on the ground, plays the motion and holds the camera. */
import { type BufferGeometry, Color, Group, type Mesh, MeshBasicMaterial, MeshStandardMaterial, type Object3D, Vector3 } from 'three';
import type { AppContext } from '../../src/app/context';
import { loadMotions, loadPerson } from '../../src/people/assets';
import { Figure } from '../../src/people/figure';
import { type Motions, newPose, sample } from '../../src/people/motion';
import type { Rig } from '../../src/people/rig';
import { newActor } from './student';

export interface Shown {
  who: 'old' | 'new' | 'both';
  dist: number; at: number; fov: number; side: number; up: number; yaw: number; around: number;
  clip: string; t: number | null; head: [number, number]; lod: number;
  clay: boolean; black: boolean; spin: boolean; wear: string; blink: number;
  /** The camera is the game's own. */
  free: boolean;
}
export interface Actor {
  group: Object3D;
  rig: Rig;
  pose(clip: string, round: number, seconds: number, head: [number, number], blink: number): void;
  detail(lod: number, dist: number): void;
  meshes(): Mesh[];
  numbers(): Record<string, unknown>;
}

const DEG = Math.PI / 180;
/** Colours of the player's body in the game today (src/people/index.ts). */
const OLD = { top: 0x3f5a6b, bottom: 0x3b4f6b, shoes: 0xffffff, hair: 0x4a3323, plain: 0x33363c, under: 0xd8d5cc, skin: 1 };

async function oldActor(ctx: AppContext, motions: Motions): Promise<Actor> {
  const model = await loadPerson(ctx, 'alex');
  const pose = newPose();
  const group = new Group();
  const all = model.lods.map((_, i) => new Figure(model, OLD, { detail: i, anisotropy: 4 }));
  all.forEach((f, i) => ((f.group.visible = i === 0), group.add(f.group)));
  let now = 0;
  return {
    group,
    rig: model.rig,
    pose(clip, round, _s, head, blink) {
      model.rig.solve(sample(pose, motions.clip(clip), round));
      const f = all[now]!;
      f.look(head[0] * DEG, head[1] * DEG);
      f.eyelids = blink;
      f.draw();
    },
    detail(lod, dist) {
      now = lod >= 0 ? lod : dist < 6 ? 0 : dist < 16 ? 1 : dist < 40 ? 2 : 3;
      all.forEach((f, i) => (f.group.visible = i === now));
    },
    meshes: () => all.flatMap((f) => f.group.children as Mesh[]),
    numbers: () => ({ triangles: model.lods.map((g) => g.index!.count / 3) }),
  };
}

export function createStage() {
  let ctx: AppContext;
  let motions: Motions;
  const actors: Partial<Record<'old' | 'new', Actor>> = {};
  let shown: Shown = { who: 'old', dist: 5, at: 1, fov: 28, side: 0, up: 0, yaw: 0, around: 0, clip: 'idle', t: null, head: [0, 0], lod: -1, clay: false, black: false, spin: false, wear: '', blink: 0, free: false };
  let time = 0;
  const spot = new Vector3(-22, 0, 56);
  /** Which way the person faces: to the south-west, so the 13:00 sun falls on one side of the face. */
  const FACE = Math.atan2(-0.55, 0.84);
  const black = new MeshBasicMaterial({ color: 0x000000, toneMapped: false });
  const looks = new Map<Mesh, Mesh['material']>();

  function place(a: Actor, dx: number): void {
    const c = Math.cos(FACE), s = Math.sin(FACE);
    const x = spot.x + dx * c, z = spot.z - dx * s;
    a.group.position.set(x, ctx.groundAt(x, z), z);
    a.group.rotation.y = FACE + (shown.yaw + (shown.spin ? time * 30 : 0)) * DEG;
  }
  return {
    get shown() { return shown; },
    actors,
    async init(c: AppContext) {
      ctx = c;
      const at = { ground: () => ctx.groundAt(spot.x, spot.z) };
      void at;
      await ctx.track((async () => {
        motions = await loadMotions(ctx);
        actors.old = await oldActor(ctx, motions);
        const fresh = await newActor(ctx, motions);
        if (fresh) actors.new = fresh;
        for (const a of Object.values(actors)) {
          // The light draws the shadows of whatever is called "people" every frame.
          a.group.name = 'people:lab';
          ctx.scene.add(a.group);
        }
      })());
    },
    set(s: Shown) {
      shown = s;
      for (const [k, a] of Object.entries(actors)) {
        a.group.visible = s.who === 'both' || s.who === k;
        for (const m of a.meshes()) {
          if (!looks.has(m)) looks.set(m, m.material);
          if (!m.castShadow || m.receiveShadow) m.material = s.black ? black : looks.get(m)!;
        }
      }
    },
    step(dt: number) { time += dt; },
    update(_dt: number) {
      if (!actors.old) return;
      for (const [k, a] of Object.entries(actors)) {
        if (!a.group.visible) continue;
        a.detail(shown.lod, shown.dist);
        const clip = motions.clip(shown.clip);
        const round = shown.t ?? time / clip.seconds;
        a.pose(shown.clip, shown.t === null && !clip.loop ? round % 1 : round, shown.t ?? time, shown.head, shown.blink);
        place(a, shown.who === 'both' ? (k === 'old' ? -0.45 : 0.45) : 0);
      }
      if (shown.free) return;
      const { camera } = ctx;
      const g = ctx.groundAt(spot.x, spot.z);
      const a = FACE + shown.around * DEG;
      const [fx, fz] = [Math.sin(a), Math.cos(a)];
      camera.position.set(spot.x + fx * shown.dist + fz * shown.side, g + shown.at + shown.up, spot.z + fz * shown.dist - fx * shown.side);
      camera.up.set(0, 1, 0);
      camera.lookAt(spot.x + fz * shown.side, g + shown.at, spot.z - fx * shown.side);
      if (camera.fov !== shown.fov) (camera.fov = shown.fov), camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
    },
  };
}
export type Stage = ReturnType<typeof createStage>;
export type { BufferGeometry };
export { Color, MeshStandardMaterial };
