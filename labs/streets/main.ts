/** The whole game with the streets added: http://127.0.0.1:5170/labs/streets/   Same URL parameters as the game. */
import type { GameSystem, PathFeature } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { systems } from '../../src/app/systems';
import { createStreetsSystem } from '../../src/streets';
import { loadStreetSurface } from '../../src/streets/surface';

/** Until the ground takes the outline itself: hand it the street as one more lot at street level. ?outline=0 leaves it out. */
const outline: GameSystem = {
  id: 'streets-outline',
  async init(context) {
    const ctx = context as AppContext;
    const paths = await ctx.assets.json<PathFeature[]>('data/paths.json');
    const areas = await ctx.assets.json<unknown[]>('data/areas.json');
    const s = await loadStreetSurface(ctx, paths);
    s.roads.forEach((polygon, i) => areas.push({ id: `street${i}`, kind: 'parking', polygon, tags: {} }));
    const url = URL.createObjectURL(new Blob([JSON.stringify(areas)], { type: 'application/json' }));
    const real = ctx.assets.url.bind(ctx.assets);
    ctx.assets.url = (path) => (path === 'data/areas.json' ? url : real(path));
  },
};

const q = new URLSearchParams(location.search);
const base = q.get('outline') === '1' ? [outline, ...systems] : systems;
const list = systems.some((s) => typeof s !== 'function' && s.id === 'streets') ? base : [...base, createStreetsSystem()];
const game = await startApp({ systems: list, view: 'pos=-262,-78&look=60,-4&time=15' });
Object.assign(window, { __shot: (query: Record<string, string>) => game.goto(new URLSearchParams(query).toString()) });
