/**
 * Trees under the game's real light.
 *
 *   /labs/trees/                       the campus: mapped trees on the real ground, with buildings
 *     &with=nature,stream              systems of other tracks to run (this is the default; &with= for none)
 *     &trees=0                         without trees, to see what they cost
 *   /labs/trees/?scene=garden          every tree on a plot of its own, and streets at real spacing
 *     &tree=oak_0  &shot=eye|close|bark|crown|back  one tree next to a 1.8 m marker
 *     &street=0..3 &shot=walk|side     a street
 *   &level=near|mid|far                draw everything at one detail level
 *   &wind=0                            still air (repeatable pictures)
 *   ?pos ?look ?time ?quality          as in the game
 *
 * __walk([150, 100, 50, 5]) walks up to a plane tree and looks for jumps between detail levels.
 * __layers() counts leaf cards behind each other. window.__stats.trees holds draws, triangles and memory of the trees alone.
 */
import type { SystemEntry } from '../../src/app/compose';
import { startApp } from '../../src/app/start';
import { createLight } from '../../src/light';
import { wind } from '../../src/nature';
import { createTreeSystem, FAR, MID, NEAR, type TreeVariant } from '../../src/nature/trees';
import { createGarden, gardenTrees, PLOT, ROWS } from './garden';
import { countLayers } from './layers';
import { walkUp } from './walk';

const q = new URLSearchParams(location.search);
const garden = q.get('scene') === 'garden';
let variants: readonly TreeVariant[] = [];
const trees = createTreeSystem({
  ...(garden && {
    place: (v) => {
      variants = v;
      return gardenTrees(v);
    },
  }),
});

const replace: Record<string, SystemEntry | null> = { 'light-placeholder': createLight() };
const add: SystemEntry[] = [];
if (garden) {
  replace['terrain-placeholder'] = replace['buildings-placeholder'] = replace.models = null;
  add.push(trees, createGarden(() => variants.length));
} else {
  const wanted = new Set((q.get('with') ?? 'nature,stream').split(',').filter(Boolean));
  if (wanted.has('nature')) replace['terrain-placeholder'] = (await import('../../src/nature')).createNatureSystem();
  if (wanted.has('backdrop')) add.push((await import('../../src/backdrop')).createBackdropSystem());
  if (wanted.has('stream')) {
    replace['buildings-placeholder'] = (await import('../../src/stream')).createStreamSystem();
    replace.models = null; // it loads the hand-made models as well
  }
  if (q.get('trees') !== '0') add.push(trees);
}

const DEG = Math.PI / 180;
/** Lab words in a query turned into the game's own: where to stand and where to look. */
function translate(query: Record<string, string>): string {
  const { scene: _s, tree, street, shot, level, wind: air, with: _w, trees: _t, ...rest } = query;
  trees.force(level === 'near' ? NEAR : level === 'mid' ? MID : level === 'far' ? FAR : null);
  if (air !== undefined) {
    wind.paused = air === '0';
    if (wind.paused) wind.time = 0;
  }
  const out = new URLSearchParams(rest);
  if (garden) {
    out.set('fly', '1');
    if (rest.pos !== undefined) return out.toString(); // a camera of its own
    if (street !== undefined) {
      const x = ROWS.x + Number(street) * ROWS.step;
      if (shot === 'side') {
        out.set('pos', `${x - 38},1.7,${ROWS.z - 40}`);
        out.set('look', '80,9');
      } else {
        out.set('pos', `${x + 0.8},1.7,${ROWS.z + 4}`);
        out.set('look', '0,8');
      }
    } else {
      const i = Math.max(0, variants.findIndex((v) => v.name.split('/').at(-1) === (tree ?? 'plane_0')));
      const v = variants[i]!;
      const x = PLOT.x + i * PLOT.step;
      const place = (distance: number, height: number, target: number, bearing = 0) => {
        // bearing: where we stand, seen from the tree; 0 = south of it
        const a = bearing * DEG;
        out.set('pos', `${x - Math.sin(a) * distance},${height},${PLOT.z + Math.cos(a) * distance}`);
        out.set('look', `${bearing},${Math.atan2(target - height, distance) / DEG}`);
      };
      if (shot === 'close') place(Math.max(3.5, v.radius * 0.9), 1.7, v.base + 1.6);
      else if (shot === 'bark') place(1.7, 1.6, 1.3);
      else if (shot === 'crown') place(v.radius * 1.7 + 1.5, v.base * 0.5 + v.height * 0.5, v.height * 0.66);
      else if (shot === 'back') place(1.15 * v.height + v.radius, 1.7, v.height * 0.47, 180);
      else place(Math.max(1.05 * v.height + v.radius * 0.5, 4), 1.7, v.height * 0.47);
    }
  }
  return out.toString();
}

const game = await startApp({ replace, add, view: garden ? `pos=${PLOT.x},1.7,${PLOT.z + 20}&look=0,12&time=13&fly=1` : 'pos=-43.5,40&look=42,9&time=13' });
const report = () => Object.assign(window.__stats, { trees: trees.stats() });
if (garden || q.has('level') || q.has('wind')) await game.goto(translate(Object.fromEntries(q)));
Object.assign(window, {
  __trees: trees,
  /** Leaf layers behind each other in the view as it stands, see layers.ts. */
  __layers: () => countLayers(game.ctx.renderer, game.ctx.scene, game.ctx.camera, trees.root),
  /** Walks up to one tree and shows it at these distances, see walk.ts. far, near: where its levels change; by default asked from the level picker. */
  __walk: (stops: number[], tree = 'plane_0', far = 0, near = 0, stall = 0) => {
    const i = Math.max(0, variants.findIndex((v) => v.name.split('/').at(-1) === tree));
    const at = trees.changes(i);
    return walkUp(game, trees, { x: PLOT.x + i * PLOT.step, z: PLOT.z, height: variants[i]!.height, far: far || at.far, near: near || at.near }, stops, 20, 0.1, stall);
  },
  /** For tools/qa/shots.mjs: a new view without a page load. */
  __shot: async (query: Record<string, string>) => {
    await game.goto(translate(query));
    report();
  },
});
report();
setInterval(report, 250);

