/**
 * DOES LEAVING FREE IT? What is on the GPU at the same spot, before and after:
 *   1. walking in and out of a made-up interior (two rooms, two 1024 px pictures, one material shared with others)
 *   2. going six kilometers away, where nothing of the campus is in reach, and coming back
 */
import { BoxGeometry, CanvasTexture, Group, Mesh, MeshStandardMaterial, type Object3D, SphereGeometry } from 'three';
import type { Game } from '../../src/app/start';
import { type StreamHandle, addZone } from '../../src/stream';

export interface MemoryLine {
  where: string;
  regions: number;
  geometries: number;
  textures: number;
  programs: number;
  zoneMB: number;
  /** Everything this track holds: tiles, models, zones. */
  streamMB: number;
}

export interface Leak {
  geometries: number;
  textures: number;
  megabytes: number;
}

export interface MemoryReport {
  lines: MemoryLine[];
  zone: { loads: number; shows: number; frees: number; leaked: Leak };
  away: { left: number; leaked: Leak };
}

const OUTSIDE = 'pos=48,58&look=90,0';
const INSIDE = 'pos=100,37&look=90,0';
const FAR_AWAY = 'pos=6000,60,-4000&look=0,0';

export async function checkMemory(game: Game, stream: StreamHandle, visits = 3): Promise<MemoryReport> {
  const { ctx } = game;
  const lines: MemoryLine[] = [];
  const note = (where: string): MemoryLine => {
    const { memory, programs } = ctx.renderer.info;
    const s = stream.stats;
    const line = { where, regions: s.regions, geometries: memory.geometries, textures: memory.textures, programs: programs?.length ?? 0, zoneMB: s.zoneMB, streamMB: s.geometryMB + s.modelGeometryMB + s.modelTextureMB };
    lines.push(line);
    return line;
  };
  const leak = (before: MemoryLine, after: MemoryLine): Leak => ({ geometries: after.geometries - before.geometries, textures: after.textures - before.textures, megabytes: Math.round((after.streamMB - before.streamMB) * 100) / 100 });
  const go = async (view: string): Promise<void> => {
    await game.goto(view);
    await new Promise((r) => setTimeout(r, 700)); // fades end, numbers are refreshed
    await game.goto(view);
  };

  // The same walk without the zone first, so the tiles it brings along are there already.
  await go(OUTSIDE);
  await go(INSIDE);
  await go(OUTSIDE);
  const before = note('outside, no interior yet');

  let loads = 0;
  let shows = 0;
  let frees = 0;
  const shared = new MeshStandardMaterial({ color: 0x88aacc });
  shared.userData.shared = true;
  const y = ctx.groundAt(100, 37);
  const remove = addZone({
    id: 'lab:room',
    box: [92, y, 30, 108, y + 4, 44],
    distance: (x, _y, z) => Math.hypot(Math.max(92 - x, 0, x - 108), Math.max(30 - z, 0, z - 44)),
    within: 20,
    keep: 30,
    bytes: 20e6,
    load: async (): Promise<Object3D> => {
      loads++;
      const root = new Group();
      for (let i = 0; i < 2; i++) {
        const canvas = Object.assign(document.createElement('canvas'), { width: 1024, height: 1024 });
        const g = canvas.getContext('2d')!;
        for (let k = 0; k < 64; k++) {
          g.fillStyle = `hsl(${k * 20 + i * 90} 40% ${40 + (k % 5) * 8}%)`;
          g.fillRect((k % 8) * 128, Math.floor(k / 8) * 128, 128, 128);
        }
        const wall = new Mesh(new BoxGeometry(6, 3, 0.2, 60, 30, 2), new MeshStandardMaterial({ map: new CanvasTexture(canvas) }));
        wall.position.set(98 + i * 5, y + 1.6, 34 + i * 4);
        root.add(wall);
      }
      const ball = new Mesh(new SphereGeometry(0.8, 128, 64), shared);
      ball.position.set(104, y + 1.2, 37);
      root.add(ball);
      return root;
    },
    onShow: () => void shows++,
    onFree: () => void frees++,
  });
  for (let i = 1; i <= visits; i++) {
    await go(INSIDE);
    note(`inside, visit ${i}`);
    await go(OUTSIDE);
    note(`outside, after visit ${i}`);
  }
  const after = lines.at(-1)!;
  remove();
  shared.dispose();

  await go(FAR_AWAY);
  const away = note('six kilometers away');
  await go(OUTSIDE);
  const back = note('back outside');
  return { lines, zone: { loads, shows, frees, leaked: leak(before, after) }, away: { left: Math.round(away.streamMB * 100) / 100, leaked: leak(before, back) } };
}
