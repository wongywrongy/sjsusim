/**
 * Walks up to one tree and watches it: is there a jump where one detail level takes over from the next?
 *   strip    the tree at some distances, always equally large, drawn over the page
 *   steps    how much the picture of the tree changes from one frame to the next, and its mean color and coverage
 *   levels   the two levels at the distance where they change over, from the same spot
 */
import type { Game } from '../../src/app/start';
import { FAR, MID, NEAR, type TreeSystem } from '../../src/nature/trees';

const DEG = Math.PI / 180;
const N = 96;

export interface WalkTarget {
  x: number;
  z: number;
  height: number;
  /** Meters at which the levels change. */
  far: number;
  near: number;
}

export async function walkUp(game: Game, trees: TreeSystem, t: WalkTarget, stops: number[], bearing = 20, step = 0.1, stall = 0): Promise<unknown> {
  const canvas = game.ctx.renderer.domElement;
  const small = new OffscreenCanvas(N, N).getContext('2d', { willReadFrequently: true })!;
  const frame = () => new Promise<void>((done) => requestAnimationFrame(() => done()));
  // Ask for our turn between two frames: then the app asked before us, and its picture is fresh when it is our turn.
  await frame();
  await new Promise((r) => setTimeout(r));
  const stand = (d: number) => {
    const a = bearing * DEG;
    game.controller.flyTo(t.x - Math.sin(a) * d, 1.7, t.z + Math.cos(a) * d);
    game.look(bearing, Math.atan2(t.height * 0.5 - 1.7, d) / DEG);
  };
  /** The part of the picture that holds the tree. */
  const crop = (d: number): [number, number, number, number] => {
    const px = canvas.height / 2 / Math.tan((game.ctx.camera.fov * DEG) / 2);
    const s = Math.min(canvas.height, (t.height * 1.12 * px) / d);
    return [canvas.width / 2 - s / 2, canvas.height / 2 - s / 2, s, s];
  };
  let last: Uint8ClampedArray | null = null;
  const read = (d: number) => {
    small.drawImage(canvas, ...crop(d), 0, 0, N, N);
    const p = small.getImageData(0, 0, N, N).data;
    const sum = [0, 0, 0];
    let n = 0;
    let change = 0;
    for (let i = 0; i < p.length; i += 4) {
      if (last) change += Math.abs(p[i + 1]! - last[i + 1]!);
      if (i / 4 / N > N * 0.72 || p[i + 1]! < p[i + 2]! * 1.12) continue;
      n++;
      for (let c = 0; c < 3; c++) sum[c]! += (p[i + c]! / 255) ** 2.2;
    }
    last = p;
    return { color: sum.map((v) => Math.round(255 * (v / Math.max(1, n)) ** (1 / 2.2))), cover: n / (N * N * 0.72), change: change / (N * N) };
  };
  const pictures: { d: number; image: OffscreenCanvas }[] = [];
  const left = [...stops].sort((a, b) => b - a);
  const from = left[0]! + 2;
  const track: { d: number; g: number; cover: number; change: number; ms: number }[] = [];
  stand(from);
  for (let i = 0; i < 60; i++) await frame();
  let then = performance.now();
  const odd: { d: number; image: OffscreenCanvas }[] = [];
  let before3 = new OffscreenCanvas(260, 260);
  const stalls = [t.far + 3, t.near - 1];
  for (let d = from; d > left[left.length - 1]! - step; d -= step) {
    stand(d);
    // Lab only: a slow frame in the middle of each fade, like one from a loading model or a busy machine.
    if (stall > 0 && stalls.length > 0 && d <= stalls[0]!) {
      stalls.shift();
      const end = performance.now() + stall;
      while (performance.now() < end);
    }
    await frame();
    const now = performance.now();
    const ms = now - then;
    then = now;
    // the picture on the canvas is of the step before
    const r = read(d);
    // Keep the frames around a jump: before, the jump, after.
    const now3 = new OffscreenCanvas(260, 260);
    now3.getContext('2d')!.drawImage(canvas, ...crop(d), 0, 0, 260, 260);
    const usual = track.slice(-12).reduce((n, v) => n + v.change, 0) / Math.max(1, Math.min(12, track.length));
    if (odd.length % 3 === 2) odd.push({ d, image: now3 });
    else if (track.length > 12 && d > 15 && r.change > usual + 1.5 && odd.length < 24) odd.push({ d: d + step, image: before3 }, { d, image: now3 });
    before3 = now3;
    track.push({ d, g: r.color[1]!, cover: r.cover, change: r.change, ms });
    if (pictures.length < left.length && d <= left[pictures.length]!) {
      const image = new OffscreenCanvas(260, 260);
      image.getContext('2d')!.drawImage(canvas, ...crop(d), 0, 0, 260, 260);
      pictures.push({ d, image });
    }
  }
  const levels: Record<string, unknown> = {};
  for (const [name, d, pair] of [['far change', t.far, [MID, FAR]], ['near change', t.near, [NEAR, MID]]] as const) {
    for (const level of pair) {
      trees.force(level);
      stand(d);
      for (let i = 0; i < 90; i++) await frame();
      const r = read(d);
      levels[`${name} ${d} m, ${['near', 'middle', 'far'][[NEAR, MID, FAR].indexOf(level)]}`] = { color: r.color, cover: Math.round(r.cover * 1000) / 1000 };
      const image = new OffscreenCanvas(260, 260);
      image.getContext('2d')!.drawImage(canvas, ...crop(d), 0, 0, 260, 260);
      pictures.push({ d: -d, image });
    }
  }
  trees.force(null);

  const out = document.createElement('canvas');
  const per = 10;
  const rows = Math.ceil(pictures.length / per);
  out.width = per * 160;
  out.height = rows * 182 + 230;
  out.style.cssText = 'position:fixed;left:0;top:0;z-index:99999;background:#14161a';
  const g = out.getContext('2d')!;
  g.fillStyle = '#14161a';
  g.fillRect(0, 0, out.width, out.height);
  g.font = '14px sans-serif';
  pictures.forEach(({ d, image }, i) => {
    const x = (i % per) * 160;
    const y = Math.floor(i / per) * 182;
    g.drawImage(image, x, y + 20, 159, 160);
    g.fillStyle = '#fff';
    const k = i - left.length;
    g.fillText(k < 0 ? `${d.toFixed(0)} m` : `${-d} m, ${['middle', 'far', 'near', 'middle'][k]}`, x + 4, y + 15);
  });
  // brightness, coverage and change per frame, from far to near
  const y0 = rows * 182 + 215;
  const plot = (color: string, value: (v: (typeof track)[number]) => number, name: string, k: number) => {
    g.strokeStyle = g.fillStyle = color;
    g.beginPath();
    track.forEach((v, i) => g.lineTo((i / track.length) * out.width, y0 - value(v) * 180));
    g.stroke();
    g.fillText(name, 8 + k * 330, rows * 182 + 16);
  };
  plot('#7fd36b', (v) => v.g / 255, 'green of the crown, 0 to 255', 0);
  plot('#6bb4ff', (v) => v.cover, 'share covered by leaves, 0 to 1', 1);
  plot('#ffb14d', (v) => v.change / 12, 'change from frame to frame, 0 to 12 of 255', 2);
  g.fillStyle = '#fff';
  for (const d of [t.far, t.near, ...left.filter((v) => v % 20 === 0)]) {
    const i = track.findIndex((v) => v.d <= d);
    if (i >= 0) g.fillText(`${d === t.far || d === t.near ? '^ ' : ''}${d.toFixed(0)} m`, (i / track.length) * out.width, y0 + 14);
  }
  if (odd.length > 0) {
    const sheet = document.createElement('canvas');
    sheet.width = 6 * 262;
    sheet.height = Math.ceil(odd.length / 6) * 280;
    sheet.style.cssText = 'position:fixed;left:0;bottom:0;z-index:100000;background:#401818';
    const o = sheet.getContext('2d')!;
    o.fillStyle = '#fff';
    odd.forEach(({ d, image }, i) => {
      o.drawImage(image, (i % 6) * 262, Math.floor(i / 6) * 280 + 18);
      o.fillText(`jump, ${['before', 'the frame', 'after'][i % 3]}, ${d.toFixed(1)} m`, (i % 6) * 262 + 4, Math.floor(i / 6) * 280 + 13);
    });
    document.body.append(sheet);
  }
  document.querySelector('#trees-walk')?.remove();
  out.id = 'trees-walk';
  document.body.append(out);

  const around = (d: number, w: number) => track.filter((v) => Math.abs(v.d - d) < w);
  const mean = (l: typeof track, k: 'g' | 'cover' | 'change') => l.reduce((n, v) => n + v[k], 0) / Math.max(1, l.length);
  const report = (d: number) => {
    const w = Math.max(2, d * 0.03);
    const before = track.filter((v) => v.d > d + w && v.d < d + 2 * w);
    const after = track.filter((v) => v.d < d - w && v.d > d - 2 * w);
    return {
      green: [mean(before, 'g'), mean(after, 'g')].map(Math.round),
      cover: [mean(before, 'cover'), mean(after, 'cover')].map((v) => Math.round(v * 1000) / 1000),
      changeUsual: Math.round(mean([...before, ...after], 'change') * 100) / 100,
      changeMost: Math.round(Math.max(...around(d, w).map((v) => v.change)) * 100) / 100,
    };
  };
  // Frames that stand out from the ones around them, and how long the frames just before them took.
  const spikes = track
    .map((v, i) => ({ v, i, over: v.change - mean(track.slice(Math.max(0, i - 12), i + 13), 'change') }))
    .filter(({ v, over }) => over > 1 && v.d > 15)
    .map(({ v, i, over }) => ({ d: Math.round(v.d * 10) / 10, over: Math.round(over * 100) / 100, ms: track.slice(Math.max(0, i - 2), i + 1).map((f) => Math.round(f.ms)) }));
  return { spikes, slowest: Math.round(Math.max(...track.map((v) => v.ms))), frames: track.length, 'at the far change': report(t.far), 'at the near change': report(t.near), levels };
}
