/**
 * The pass viewer: the real game with a bar of layers under it, seen from the recorder's fixed cameras.
 *
 *   http://127.0.0.1:5170/labs/making-of/                            on the shared dev server
 *   http://127.0.0.1:5170/labs/making-of/?cam=tower-hall-air&pass=depth
 *
 * Keys: 1 to 7 pick a layer, left and right change the camera, H hides the bar. In "final" the game runs and you can
 * walk; every other layer is a still, held where you stood. The layers themselves are in passes.ts.
 */
import { startApp } from '../../src/app/start';
import spec from '../../tools/making-of/views.json';
import { PASSES, type Pass, show } from './passes';

interface Cam { id: string; title: string; x: number; z: number; height?: number; yaw: number; pitch: number }

const NOTES: Record<Pass, string> = {
  final: 'The picture as the game draws it',
  light: 'Every surface the same clay: only light, shadow and haze are left',
  color: 'Flat colors and textures, no light',
  normals: 'Which way each surface faces: red east, green up, blue south',
  depth: 'Distance from the camera: near is white, far is black',
  wireframe: 'The triangles everything is made of',
  footprint: 'The map before anything was built on it',
};

const cams: Cam[] = [...spec.sameSpot, ...spec.views];
const query = new URLSearchParams(location.search);
let cam = Math.max(0, cams.findIndex((c) => c.id === query.get('cam')));
let pass: Pass = PASSES.find((p) => p === query.get('pass')) ?? 'final';

const viewOf = (c: Cam, ground: number) => `pos=${c.height === undefined ? `${c.x},${c.z}` : `${c.x},${ground + c.height},${c.z}`}&look=${c.yaw},${c.pitch}&time=${spec.time}`;

const game = await startApp({ view: `${viewOf(cams[cam]!, 0)}&quality=${spec.quality}` });
const bar = document.getElementById('layers')!;
const note = bar.querySelector('p')!;

const picker = document.createElement('select');
picker.setAttribute('aria-label', 'Camera');
for (const [i, c] of cams.entries()) picker.add(new Option(c.height === undefined ? c.title : `${c.title}, from the air`, String(i)));
const buttons = PASSES.map((p) => {
  const b = document.createElement('button');
  b.textContent = p;
  b.onclick = () => { pass = p; void draw(false); };
  return b;
});
bar.querySelector('div')!.append(picker, ...buttons);
bar.hidden = false;
picker.onchange = () => { cam = Number(picker.value); void draw(true); };

/** One change at a time: a layer swaps every material in the scene, so two at once would mix them up. */
let busy: Promise<void> = Promise.resolve();
function draw(move: boolean): Promise<void> {
  busy = busy.then(async () => {
    if (move) {
      const c = cams[cam]!;
      if (pass !== 'final') await show('final'); // the game has to run to move
      await game.goto(viewOf(c, game.ctx.groundAt(c.x, c.z)));
    }
    const report = await show(pass);
    picker.value = String(cam);
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(PASSES[i] === pass)));
    note.textContent = NOTES[pass]
      + (report.range ? `. White is ${Math.round(report.range[0])} m away, black ${Math.round(report.range[1])} m` : '')
      + (report.hidden.length ? `. Left out, they have their own shader: ${report.hidden.join(', ')}` : '');
  }).catch((e: unknown) => console.error('[making-of]', e));
  return busy;
}

addEventListener('keydown', (e) => {
  const n = Number(e.key);
  if (n >= 1 && n <= PASSES.length) { pass = PASSES[n - 1]!; void draw(false); }
  else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { cam = (cam + (e.key === 'ArrowRight' ? 1 : cams.length - 1)) % cams.length; void draw(true); }
  else if (e.key.toLowerCase() === 'h') { bar.hidden = !bar.hidden; }
});

// tools/shot.mjs --view "cam=king-library-air&pass=normals" and tools/qa/shots.mjs with a "url" query
const jump = async (q: URLSearchParams) => {
  const c = cams.findIndex((x) => x.id === q.get('cam'));
  if (c >= 0) cam = c;
  pass = PASSES.find((p) => p === q.get('pass')) ?? 'final';
  await draw(true);
};
window.__view = (text) => jump(new URLSearchParams(text));
Object.assign(window, { __shot: (q: Record<string, string>) => jump(new URLSearchParams(q)) });
await draw(true);
