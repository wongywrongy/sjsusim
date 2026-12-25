/** `window.__overlay`: jump to any moment, for tests and pictures. Players never need it. */
import type { Overlay, Phase } from './game';
import { PLATES, type PlateSpec } from './core/plates';
import { dailyPlate } from './core/daily';
import { DEG } from './core/pose';

declare global {
  interface Window {
    __overlay: ReturnType<typeof handle>;
  }
}

const frame = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

export function handle(o: Overlay) {
  const find = (id: string): PlateSpec => PLATES.find((p) => p.id === id) ?? dailyPlate(id.replace(/^day-/, ''))!;
  const until = async (ok: () => boolean, ms = 20000) => {
    const t0 = performance.now();
    while (!ok()) {
      if (performance.now() - t0 > ms) throw new Error(`overlay: waited too long in phase ${o.phase}`);
      await frame();
    }
  };
  /** Run the game's own clock forward without waiting for it. */
  const advance = async (seconds: number) => {
    o.frozen = true;
    for (let t = 0; t < seconds - 1e-6; t += 1 / 60) o.beat(1 / 60);
    await frame();
    await frame();
  };
  const api = {
    game: o,
    plates: PLATES.map((p) => p.id),
    state: () => ({ phase: o.phase, t: Math.round(o.t * 100) / 100, plate: o.spec?.id ?? null, warm: Math.round(o.warm * 1000) / 1000, shapeDeg: Math.round((o.shape / DEG) * 1000) / 1000, aimDeg: Math.round((o.reading.aim / DEG) * 1000) / 1000, toleranceDeg: o.drawing ? Math.round((o.drawing.tolerance / DEG) * 100) / 100 : null, strokes: o.drawing?.strokes.length ?? 0, found: [...o.progress.found], days: [...o.progress.days], own: [...o.progress.own], errors: o.errors, cost: { ...o.cost }, past: { ...o.past.cost }, sounds: o.sound.log.slice(-12) }),
    /** Put a plate in the hand, ready to search, standing `dx, dz` meters from its spot and turned `dyaw, dpitch` degrees off. */
    async at(id: string, dx = 0, dz = 0, dyaw = 0, dpitch = 0) {
      await until(() => window.__ready === true && !!window.__game);
      const spec = find(id);
      const d = await o.prepare(spec);
      const x = o as unknown as { queue: PlateSpec[]; album: { say(t: string | null): void } };
      o.clean();
      o.past.rest();
      o.past.grow = -0.4;
      x.album.say(null);
      o.spec = spec;
      o.past.build();
      x.queue = PLATES.slice(PLATES.findIndex((p) => p.id === id) + 1);
      window.__game.controller.teleport(spec.pose.x + dx, spec.pose.z + dz);
      window.__game.controller.setView(spec.pose.yaw + dyaw * DEG, spec.pose.pitch + dpitch * DEG);
      o.begin(spec, d);
      o.frozen = true;
      await frame();
      o.t = 2.6;
      await advance(1.6);
      return api.state();
    },
    /** The plate `t` seconds after it was handed over, standing where the one before it ended. */
    async arrive(id: string, t: number, dyaw = 0) {
      await api.at(id);
      const i = PLATES.findIndex((p) => p.id === id);
      const from = i > 0 ? PLATES[i - 1]!.pose : { x: -22, z: 56, yaw: 20 * DEG, pitch: 2 * DEG };
      window.__game.controller.teleport(from.x, from.z);
      window.__game.controller.setView(from.yaw + dyaw * DEG, from.pitch);
      o.begin(find(id), await o.prepare(find(id)));
      await advance(t);
      return api.state();
    },
    /** The opened past of a plate, `t` seconds in. */
    async past(id: string, t: number, dyaw = 0, dpitch = 0) {
      await api.at(id, 0, 0, 0.4, 0.2);
      for (let i = 0; i < 900 && (o.phase as Phase) !== 'past'; i++) o.beat(1 / 60);
      await advance(t);
      const c = window.__game.controller;
      c.setView(c.state.yaw + dyaw * DEG, c.state.pitch + dpitch * DEG);
      await frame();
      await frame();
      return api.state();
    },
    /** The empty glass after the last plate, held up at a place, `t` seconds into one of its phases. */
    async own(x: number, z: number, yaw: number, pitch: number, stage: Phase, t = 0.5) {
      await until(() => window.__ready === true && !!window.__game);
      const inside = o as unknown as { queue: PlateSpec[]; next(): void; album: { say(t: string | null): void } };
      o.clean();
      o.past.rest();
      o.past.grow = -0.4;
      inside.album.say(null);
      o.progress.found = PLATES.map((p) => p.id);
      inside.queue = [];
      window.__game.controller.teleport(x, z);
      window.__game.controller.setView(yaw * DEG, pitch * DEG);
      o.frozen = false;
      inside.next();
      await until(() => o.phase === stage);
      await advance(t);
      return api.state();
    },
    advance,
    freeze(on: boolean) {
      o.frozen = on;
    },
    until,
  };
  window.__overlay = api;
  return api;
}
