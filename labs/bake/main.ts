/**
 * The game with the baked buildings swapped: http://127.0.0.1:45170/labs/bake/?models=before&pos=...&look=...&time=13
 *
 *   ?models=before   the GLBs as they were before the bake, from .tmp/bake/before/ (tools/bake/bake.mjs does not write
 *                    them; copy them there first)
 *   ?models=after    trial results from .tmp/bake/after/ (bake.mjs --to .tmp/bake/after)
 *   (nothing)        what is in public/, like the game
 *   &only=student_union   swap just this building
 *
 * Everything else works as in the game. window.__bake() tells which materials really read a baked picture.
 */
import type { Mesh, MeshStandardMaterial, Object3D } from 'three';
import { startApp } from '../../src/app/start';

const q = new URLSearchParams(location.search);
const models = q.get('models');
if (models === 'before' || models === 'after') {
  const real = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    const name = /models\/(?:gpu\/)?landmarks\/([a-z0-9_]+\.glb)/.exec(url)?.[1];
    if (name && (q.get('only') ?? '').split(',').some((o) => name.startsWith(o))) {
      const other = await real(`/.tmp/bake/${models}/${name}`, init);
      // Vite answers unknown paths with a page: only take real files.
      if (other.ok && !(other.headers.get('content-type') ?? '').includes('html')) return other;
    }
    return real(input, init);
  };
}

const game = await startApp({ view: 'pos=170,-60&look=60,5&time=13' });
Object.assign(window, {
  __shot: (query: Record<string, string>) => game.goto(new URLSearchParams(query).toString()),
  __bake: () => {
    const out: Record<string, string> = {};
    const scene = (game as unknown as { ctx: { scene: Object3D } }).ctx.scene;
    scene.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      const size = m?.aoMap?.image as { width: number; height: number } | undefined;
      if (m?.aoMap) out[`${m.name}`] = `channel ${m.aoMap.channel}, ${size?.width}x${size?.height}, LC_BAKED ${m.defines && 'LC_BAKED' in m.defines}, filter ${m.aoMap.minFilter}`;
    });
    return out;
  },
});
