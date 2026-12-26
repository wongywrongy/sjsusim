/**
 * Everything together, before it goes into src/app/systems.ts: http://127.0.0.1:45170/labs/campus/
 * Lead-owned. Same URL parameters as the game, plus ?without=light,nature,trees,backdrop,stream,ride to leave parts out.
 * Landmarks are placed here until data/overrides names them.
 */
import type { GameSystem, HeroProp } from '../../shared/types';
import type { SystemEntry } from '../../src/app/compose';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';

const q = new URLSearchParams(location.search);
const without = new Set((q.get('without') ?? '').split(','));
const on = (id: string) => !without.has(id);

const LANDMARKS: Record<string, string> = {
  tower_hall: 'w25774628', king_library: 'w25774796', king_library_canopy: 'w973338176', student_union: 'w25774831', event_center: 'w25774723', clark_hall: 'w411542659',
  campus_village_a: 'w25774741', campus_village_b: 'w25774742', campus_village_c: 'w25774740', rec_center: 'w1078136775',
};
/** Outlines that a landmark model already contains. */
const INSIDE_MODELS = new Set(['w973338163', 'w1460567278']);
const STATUE: HeroProp = { id: 'statue', name: 'Olympic Black Power Statue', path: 'models/landmarks/statue.glb', lod1Path: 'models/landmarks/statue_lod1.glb', x: 0, z: 0 };

const placeLandmarks: GameSystem = {
  id: 'place-landmarks',
  async init(context) {
    const ctx = context as AppContext;
    ctx.manifest.buildings = ctx.manifest.buildings.filter((b) => !INSIDE_MODELS.has(b.id));
    for (const [name, id] of Object.entries(LANDMARKS)) {
      const entry = ctx.manifest.buildings.find((b) => b.id === id);
      const path = `models/landmarks/${name}.glb`;
      const lod1Path = `models/landmarks/${name}_lod1.glb`;
      if (entry && !entry.model && ctx.assets.has(path)) entry.model = { path, ...(ctx.assets.has(lod1Path) ? { lod1Path } : {}) };
    }
    const points = await ctx.assets.json('data/points.json') as { id: string; x: number; z: number }[];
    const at = points.find((p) => p.id === 'victory_salute');
    if (at && !ctx.world.props.some((p) => p.id === 'victory_salute')) ctx.world.props.push({ ...STATUE, x: at.x, z: at.z });
  },
};

const replace: Record<string, SystemEntry | null> = {};
const add: SystemEntry[] = [];
if (on('light')) replace['light-placeholder'] = async () => ({ default: (await import('../../src/light')).createLight() });
if (on('nature')) replace['terrain-placeholder'] = async () => ({ default: (await import('../../src/nature')).createNatureSystem() });
if (on('stream')) {
  const { createStreamSystem } = await import('../../src/stream');
  const stream = createStreamSystem();
  replace['buildings-placeholder'] = { ...stream, id: stream.id, init: async (ctx) => { await placeLandmarks.init(ctx); await stream.init(ctx); }, step: stream.step?.bind(stream), update: stream.update?.bind(stream), dispose: stream.dispose?.bind(stream) };
  replace.models = null;
}
if (on('trees')) add.push(async () => ({ default: (await import('../../src/nature/trees')).createTreeSystem() }));
if (on('backdrop')) add.push(async () => ({ default: (await import('../../src/backdrop')).createBackdropSystem() }));
if (q.has('ride')) add.push(async () => ({ default: (await import('../../src/ride')).createRideSystem() }));

const game = await startApp({ replace, add, view: 'pos=-43.5,40&look=42,9&time=13' });
Object.assign(window, { __shot: (query: Record<string, string>) => game.goto(new URLSearchParams(query).toString()) });
