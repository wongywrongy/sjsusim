/** Counts what the light itself draws, by switching its parts off for a few frames. For the cost table in the README. */
import type { WebGLRenderer } from 'three';
import type { GameContext, GameSystem } from '../../shared/types';
import type { LightSystem } from '../../src/light';

export interface Cost {
  /** Whole scene, every pass, in a frame that draws all shadow tiles, and in an ordinary one. */
  allTiles: { calls: number; triangles: number };
  usual: { calls: number; triangles: number };
  /** Of `usual`: shadow tiles (other tracks' things drawn again), and the light's own sky, stars, lamps and glows. */
  shadows: { calls: number; triangles: number };
  own: { calls: number; triangles: number };
}

const NAMES = ['light:sky', 'light:stars', 'light:lamps'];

export function createCost(light: LightSystem): { system: GameSystem; measure(): Promise<Cost> } {
  let ctx: GameContext | null = null;
  const read = () => ({ calls: Number(window.__stats.calls), triangles: Number(window.__stats.triangles) });
  const frames = async (n: number) => {
    let least = { calls: Infinity, triangles: Infinity };
    for (let i = 0; i < n; i++) {
      await new Promise((r) => requestAnimationFrame(r));
      if (i > 1 && read().calls < least.calls) least = read();
    }
    return least;
  };
  /** Until nothing has streamed in for a second: the least of a dozen frames stays the same five times running. */
  const settled = async () => {
    let same = 0;
    for (let last = -1, n = 0; same < 5 && n < 60; n++) {
      const now = (await frames(12)).triangles;
      same = now === last ? same + 1 : 0;
      last = now;
    }
    if (same < 5) throw new Error('the scene never settled, so there is nothing to count');
  };
  const minus = (a: Cost['own'], b: Cost['own']) => ({ calls: a.calls - b.calls, triangles: a.triangles - b.triangles });
  return {
    system: { id: 'light-lab-cost', init: (c) => void (ctx = c) },
    async measure() {
      const { scene } = ctx!;
      const renderer = ctx!.renderer as WebGLRenderer;
      await settled();
      let allTiles = { calls: 0, triangles: 0 };
      light.refreshShadows();
      for (let i = 0; i < 4; i++) {
        await new Promise((r) => requestAnimationFrame(r));
        if (read().calls > allTiles.calls) allTiles = read();
      }
      const usual = await frames(12);
      renderer.shadowMap.autoUpdate = false;
      const flat = await frames(8);
      const parts = NAMES.map((n) => scene.getObjectByName(n)).filter((o) => o !== undefined);
      const parents = parts.map((o) => o.parent!);
      for (const o of parts) o.removeFromParent();
      const bare = await frames(8);
      parts.forEach((o, i) => parents[i]!.add(o));
      renderer.shadowMap.autoUpdate = true;
      light.refreshShadows();
      await frames(4);
      return { allTiles, usual, shadows: minus(usual, flat), own: minus(flat, bare) };
    },
  };
}
