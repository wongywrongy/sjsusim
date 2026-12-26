/**
 * The south steps of the Student Union as the model draws them: level treads, instead of the one slope that structures.json has for
 * every outside stair (it cuts through the noses and lies up to 11 cm over the treads). Only while the corner is on.
 * Pure data in, pure data out; start.ts asks for it when it reads structures.json.
 */
import { CORNER } from '../../../shared/corner';
import type { StructuresFile, XZ } from '../../../shared/types';

export function levelTreads(file: StructuresFile): StructuresFile {
  const inside = (ring: XZ[]): boolean => ring.every(([x, z]) => x > CORNER.minX && x < CORNER.maxX && z > CORNER.minZ && z < CORNER.maxZ);
  return {
    ...file,
    structures: file.structures.map((s) =>
      s.building !== CORNER.building
        ? s
        : {
            ...s,
            floors: s.floors.flatMap((f) => {
              if (!f.slope || !f.riser || !inside(f.ring)) return [f];
              const [x0, z0, y0, x1, z1, y1] = f.slope;
              const run = Math.hypot(x1 - x0, z1 - z0);
              const n = Math.round(Math.abs(y1 - y0) / f.riser);
              const [dx, dz] = [(x1 - x0) / run, (z1 - z0) / run];
              const side = f.ring.map(([x, z]) => -(x - x0) * dz + (z - z0) * dx);
              const [a, b] = [Math.min(...side), Math.max(...side)];
              const at = (along: number, across: number): XZ => [x0 + dx * along - dz * across, z0 + dz * along + dx * across];
              return Array.from({ length: n }, (_, i) => {
                const k = i + 1; // the top tread is the terrace's own floor
                const [from, to] = [(i * run) / n, (k * run) / n];
                return { id: `${f.id} ${k}`, ring: [at(from, a), at(to, a), at(to, b), at(from, b)], y: y0 + ((y1 - y0) * k) / n, riser: f.riser };
              });
            }),
          },
    ),
  };
}
