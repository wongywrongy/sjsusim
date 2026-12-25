// The lidar rasters of data/derived in Node: a reader for .npy files and a sampler in world coordinates.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { root } from './gpu.mjs';
import { readJson } from './world.mjs';

export function readNpy(file) {
  const b = readFileSync(file);
  if (b.toString('latin1', 1, 6) !== 'NUMPY') throw new Error(`${file} is not a .npy file`);
  const v2 = b[6] >= 2;
  const len = v2 ? b.readUInt32LE(8) : b.readUInt16LE(8);
  const start = (v2 ? 12 : 10) + len;
  const head = b.toString('latin1', v2 ? 12 : 10, start);
  const shape = /'shape':\s*\(([^)]*)\)/.exec(head)[1].split(',').map((s) => s.trim()).filter(Boolean).map(Number);
  const type = /'descr':\s*'([^']+)'/.exec(head)[1];
  if (/'fortran_order':\s*True/.test(head)) throw new Error(`${file}: Fortran order is not supported`);
  const make = { '<f4': Float32Array, '|u1': Uint8Array, '<f8': Float64Array, '<i2': Int16Array }[type];
  if (!make) throw new Error(`${file}: type ${type} is not supported`);
  return { shape, data: new make(b.buffer.slice(b.byteOffset + start, b.byteOffset + b.byteLength)) };
}

/** Measured surface around a building: world Y of the highest return and what it was (6 = building). Null without rasters. */
export function lidar(dir = join(root, 'data', 'derived')) {
  const files = ['dsm_height', 'dsm_class', 'ground'].map((n) => join(dir, `${n}.npy`));
  if (!files.every(existsSync)) return null;
  const meta = readJson(join(dir, 'dsm_height.json'));
  const y0 = readJson(join(root, 'shared', 'frame.json')).y0.navd88Meters;
  const [above, klass, ground] = files.map((f) => readNpy(f).data);
  const { minX, minZ, cell, width, depth } = meta;
  const at = (x, z) => {
    const i = Math.round((x - minX) / cell);
    const j = Math.round((z - minZ) / cell);
    return i < 0 || j < 0 || i >= width || j >= depth ? -1 : j * width + i;
  };
  return {
    cell,
    /** { y, ground, kind } at a world point, or null outside the survey. */
    sample(x, z) {
      const k = at(x, z);
      return k < 0 ? null : { y: above[k] + ground[k] - y0, ground: ground[k] - y0, kind: klass[k] };
    },
  };
}
