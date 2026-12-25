// The search for floating parts (lib/probe.js, written for the page) in Node, without a browser or the GPU: for models that
// nobody has placed yet, so their authors hear about loose parts early.
import { registerHooks } from 'node:module';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { root } from './gpu.mjs';

const core = pathToFileURL(join(root, 'node_modules/three/build/three.core.js')).href;
let probe = null;

/** Load the probe once, around an empty scene whose content and ground each scan sets. */
async function load() {
  if (probe) return probe;
  const T = await import(core);
  const scene = new T.Scene();
  const ground = { at: () => 0 };
  const hooks = registerHooks({ resolve: (what, context, next) => (what === './three.core.js' ? { url: core, shortCircuit: true } : next(what, context)) });
  globalThis.window ??= globalThis;
  window.__game = { ctx: { scene, camera: new T.PerspectiveCamera(), renderer: { properties: new WeakMap() }, groundAt: (x, z) => ground.at(x, z) } };
  await import(pathToFileURL(join(root, 'tools/qa/lib/probe.js')).href);
  hooks.deregister();
  probe = { T, scene, ground, floating: window.__qa.floating };
  return probe;
}

/**
 * What hangs in the air among these triangles (world coordinates, 9 numbers each)? `pieces` names them: [{ name, start,
 * count }]. Returns what floating() returns: floats with `lift` (above the ground), `above` (above what is under it), `size`.
 */
export async function scanTriangles(tri, pieces, groundAt) {
  const { T, scene, ground, floating } = await load();
  ground.at = groundAt;
  for (const p of pieces) {
    const geometry = new T.BufferGeometry().setAttribute('position', new T.BufferAttribute(tri.subarray(p.start * 9, (p.start + p.count) * 9), 3));
    const mesh = new T.Mesh(geometry, new T.MeshBasicMaterial());
    mesh.name = p.name;
    scene.add(mesh);
  }
  scene.updateMatrixWorld(true);
  try {
    return floating();
  } finally {
    scene.clear();
  }
}
