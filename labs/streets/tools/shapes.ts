/** Writes the curb line and every painted shape to .tmp/streets/shapes.json, for aerial.py: npx tsx labs/streets/tools/shapes.ts */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { INK, paintStreets } from '../../../src/streets/paint';
import { MEASURED, curbLines, streetSurface } from '../../../src/streets/surface';

const J = (f: string) => JSON.parse(readFileSync(`public/data/${f}`, 'utf8'));
const [roads, walk, paths, areas] = [J('nav/roads.json'), J('nav/walk.json'), J('paths.json'), J('areas.json')];
const surface = streetSurface(roads, paths, MEASURED);
const schools = areas.filter((a: { kind: string }) => a.kind === 'school_grounds').map((a: { polygon: { outer: [number, number][] } }) => a.polygon.outer[0]);
const shapes = paintStreets({ roads, walk, paths, curbs: curbLines(roads, paths, MEASURED), surface, schools, plain: true });
mkdirSync('.tmp/streets', { recursive: true });
const cut = (r: readonly (readonly [number, number])[]) => r.map(([x, z]) => [+x.toFixed(2), +z.toFixed(2)]);
writeFileSync('.tmp/streets/shapes.json', JSON.stringify({ inks: INK, roads: surface.roads.map((p) => [p.outer, ...(p.holes ?? [])].map(cut)), shapes: shapes.map((s) => [s.ink, cut(s.ring as [number, number][])]) }));
console.log(shapes.length, 'shapes');
