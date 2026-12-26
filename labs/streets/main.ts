/** The whole game with the streets added: http://127.0.0.1:45170/labs/streets/   Same URL parameters as the game. */
import type { GameSystem, PathFeature } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { systems } from '../../src/app/systems';
import { createStreetsSystem } from '../../src/streets';
import { loadStreetSurface, offStreet } from '../../src/streets/surface';

const q = new URLSearchParams(location.search);

/**
 * What other tracks' data would look like, for this page only.
 *   ?outline=1   the street as one more lot at street level, until the ground takes the outline itself
 *   ?trees=1     trunks that stand in the road moved behind the curb
 */
const proposals: GameSystem = {
  id: 'streets-proposals',
  async init(context) {
    const ctx = context as AppContext;
    const surface = await loadStreetSurface(ctx, await ctx.assets.json<PathFeature[]>('data/paths.json'));
    const real = ctx.assets.url.bind(ctx.assets);
    const swap = new Map<string, string>();
    const give = (path: string, data: unknown): void => void swap.set(path, URL.createObjectURL(new Blob([JSON.stringify(data)], { type: 'application/json' })));
    if (q.get('outline') === '1') give('data/areas.json', [...(await ctx.assets.json<unknown[]>('data/areas.json')), ...surface.roads.map((polygon, i) => ({ id: `street${i}`, kind: 'parking', polygon, tags: {} }))]);
    if (q.get('trees') === '1') {
      const off = offStreet(surface);
      let moved = 0;
      const trees = (await ctx.assets.json<{ x: number; z: number }[]>('data/trees.json')).map((t) => {
        const p = off(t.x, t.z);
        if (p) moved++;
        return p ? { ...t, x: p[0], z: p[1] } : t;
      });
      give('data/trees.json', trees);
      console.log(`[streets] ${moved} trees moved behind the curb`);
    }
    ctx.assets.url = (path) => swap.get(path) ?? real(path);
  },
};

const base = q.has('outline') || q.has('trees') ? [proposals, ...systems] : systems;
const list = systems.some((s) => typeof s !== 'function' && s.id === 'streets') ? base : [...base, createStreetsSystem()];
const game = await startApp({ systems: list, view: 'pos=-262,-78&look=60,-4&time=15' });
Object.assign(window, { __shot: (query: Record<string, string>) => game.goto(new URLSearchParams(query).toString()) });
