/**
 * Light that was worked out ahead of time (blender/interiors/student_union/corner/light.py), for a building whose file has a
 * `light` entry: maps for floors, walls and ceilings, and better numbers for the cells of the light field that everything
 * else reads. Lamps and daylight stay apart in both, so the hour still decides.
 */
import { LinearFilter, LinearMipmapLinearFilter, NoColorSpace, type Texture } from 'three';
import type { AppContext } from '../../app/context';
import type { LightField } from '../light/field';
import type { BakedLight } from '../types';
import type { ZoneMaps } from './material';

export interface Baked {
  maps: Map<string, ZoneMaps>;
  probes: ArrayBuffer | null;
  bytes: number;
  dispose(): void;
}

export async function loadBaked(app: AppContext, light: BakedLight): Promise<Baked> {
  const out: Baked = { maps: new Map(), probes: null, bytes: 0, dispose: () => undefined };
  const { parsePicture } = await import('../../app/gltf');
  const read = async (path: string): Promise<Texture> => {
    const t = await parsePicture(await app.assets.buffer(path), app.renderer);
    t.colorSpace = NoColorSpace;
    t.magFilter = LinearFilter;
    t.minFilter = (t.mipmaps?.length ?? 0) > 1 ? LinearMipmapLinearFilter : LinearFilter;
    t.anisotropy = Math.min(4, app.settings.anisotropy);
    t.needsUpdate = true;
    for (const m of (t.mipmaps ?? []) as unknown as { data: Uint8Array }[]) out.bytes += m.data.byteLength;
    return t;
  };
  await Promise.all([
    ...Object.entries(light.zones).map(async ([id, z]) => {
      const [lamps, day] = await Promise.all([read(z.lamps), read(z.day)]);
      out.maps.set(id, { lamps, day, scale: z.scale });
    }),
    app.assets.buffer(light.probes).then((b) => (out.probes = b)),
  ]);
  out.dispose = () => {
    for (const m of out.maps.values()) {
      m.lamps.dispose();
      m.day.dispose();
    }
  };
  return out;
}

/** Puts the baked cells over the computed ones. The file holds, zone by zone, the lamps' cells and then the daylight's. */
export function putProbes(f: LightField, light: BakedLight, probes: ArrayBuffer): string[] {
  const all = new Uint16Array(probes);
  const [W, D] = f.size;
  const bad: string[] = [];
  let from = 0;
  for (const p of light.cells) {
    const v = f.volumes.find((o) => o.zone === p.zone);
    const [nu, nv, nh] = p.n;
    const count = nu * nv * nh * 4;
    if (v && v.n[0] === nu && v.n[1] === nv && v.n[2] === nh) {
      for (const [k, into] of [f.lamps, f.day].entries()) {
        for (let h = 0; h < nh; h++) {
          for (let j = 0; j < nv; j++) {
            const row = from + k * count + (h * nv + j) * nu * 4;
            const to = W * (j + D * (h + v.layer)) * 4;
            // Not a number: outdoors, where nothing was traced. The computed light stays; the outer side of a door reads it.
            for (let i = 0; i < nu * 4; i += 4) if ((all[row + i + 3]! & 0x7fff) <= 0x7c00) into.set(all.subarray(row + i, row + i + 4), to + i);
          }
        }
      }
    } else bad.push(p.zone);
    from += count * 2;
  }
  return bad;
}
