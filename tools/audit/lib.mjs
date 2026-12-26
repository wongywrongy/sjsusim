// Shared by the audit tools: opens one build, stands at the five heaviest views and puts `window.__audit` into the page, which can
// draw a frozen frame with any part left out, count it, and compare it with the full picture.
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { listen, openChrome, root } from '../assets/lib/chrome.mjs';
import { serve } from '../qa/lib/serve.mjs';

export const VIEWS = {
  carlos: 'pos=73,185.5&look=57,4',
  paseo: 'pos=198,36&look=329,3',
  statue: 'pos=62.5,-49.5&look=165,5',
  sf4: 'pos=-264.5,-68.5&look=103,9',
  library: insideLibrary(),
};
function insideLibrary() {
  const { frame } = JSON.parse(readFileSync(join(root, 'public/data/interiors/king_library.json'), 'utf8'));
  const [u, v, floor, yaw, pitch] = [-3, -3.8, -0.4, 24, 14]; // as in tools/assets/measure-sum.mjs
  const [c, s] = [Math.cos((frame.yawDeg * Math.PI) / 180), Math.sin((frame.yawDeg * Math.PI) / 180)];
  const pos = [frame.x + u * c - v * s, floor + 1.65, frame.z - (u * s + v * c)].map((n) => n.toFixed(2));
  return `pos=${pos}&look=${((90 - yaw - frame.yawDeg + 720) % 360).toFixed(1)},${pitch}&fly=1`; // without fly the shell puts the player outside: the building's outline is still solid
}
/** measure-sum.mjs counts graphics memory; the same function here, so the numbers agree. */
const countMemory = /function countMemory\(\) \{[\s\S]*?\n\}/.exec(readFileSync(join(root, 'tools/assets/measure-sum.mjs'), 'utf8'))[0];

/** A lab page of a build made with LABS=1, with the same `window.__audit` in it. */
export async function openLab(dist, name, query) {
  // at the top of the build, so that it finds the data the same way as the game does
  const page0 = readFileSync(join(resolve(root, dist), 'labs', name, 'index.html'), 'utf8');
  writeFileSync(join(resolve(root, dist), `lab-${name}.html`), page0.replaceAll('../../', './'));
  process.env.SJSU_NO_SERVER = '1';
  const server = await serve(resolve(root, dist));
  const browser = await openChrome('4090');
  const page = await (await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 })).newPage();
  const said = listen(page);
  await page.goto(`${server.url}/lab-${name}.html?${query}`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 240_000, polling: 250 });
  await page.waitForFunction(() => window.__game?.ctx && window.__view, null, { timeout: 60_000, polling: 250 });
  await page.evaluate(inPage);
  return { page, said, close: async () => { await browser.close(); await server.close(); } };
}

export async function open(dist, first, extra = '') {
  process.env.SJSU_NO_SERVER = '1';
  const server = await serve(resolve(root, dist));
  const browser = await openChrome('4090');
  const page = await (await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 })).newPage();
  const said = listen(page);
  await page.addInitScript(`(${countMemory})()`);
  await page.goto(`${server.url}/?quality=medium&ui=0&corner=0&scale=1&time=15.5&${VIEWS[first] ?? first}${extra}`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 240_000, polling: 250 });
  await page.evaluate(inPage);
  const go = async (query) => {
    const one = () => page.evaluate((q) => Promise.race([window.__view(q).then(() => true), new Promise((r) => setTimeout(() => r(false), 30_000))]), `${query}&time=15.5`);
    await one();
    const rest = await one(); // inside, the floor is there only once the building is
    await page.waitForTimeout(1500);
    return rest;
  };
  return { page, said, go, close: async () => { await browser.close(); await server.close(); } };
}

function inPage() {
  const { renderer, scene, camera } = window.__game.ctx;
  const gl = renderer.getContext();
  const names = new WeakMap();
  const nameOf = (o) => {
    let n = names.get(o);
    if (!n) { const p = []; for (let q = o; q && q !== scene; q = q.parent) p.unshift(q.name || q.type); names.set(o, (n = p.join('>'))); }
    return n;
  };
  let light = null; // looked up once: while shadows are drawn the scene's list of children is another one
  const sun = () => (light ??= scene.getObjectByName('light:sun')).shadow;
  // which of the four squares a view from the sun belongs to; since the still layer there are two cameras per square
  const square = (cam) => { const s = sun(); return s.cameras ? s.cameras.indexOf(cam) : s.cascades.findIndex((c) => c.shown.camera === cam || c.next.camera === cam); };
  let skip = null; // (path, shadow, object, material, cameraWidth) => true: leave it out
  let count = null;
  const was = renderer.renderBufferDirect;
  // Some meshes draw more in their onAfterRender (the far tiles), so a draw is counted up to the start of the next one.
  let open = null;
  const close = () => {
    if (!open) return;
    const r = renderer.info.render;
    const e = count.get(open.key) ?? [0, 0];
    e[0] += r.calls - open.c;
    e[1] += r.triangles - open.t;
    count.set(open.key, e);
    open = null;
  };
  renderer.renderBufferDirect = function (cam, inScene, geometry, material, object, group) {
    const shadow = inScene === null;
    if (count) close();
    if (skip && skip(nameOf(object), shadow, object, material, shadow ? cam.right - cam.left : 0)) {
      const after = shadow ? 'onAfterShadow' : 'onAfterRender';
      const own = Object.hasOwn(object, after), f = object[after];
      object[after] = () => { if (own) object[after] = f; else delete object[after]; };
      return;
    }
    if (count) {
      // the material that the shadow is drawn with has no name: use the object's own
      const own = Array.isArray(object.material) ? object.material[group?.materialIndex ?? 0] : object.material;
      open = { key: `${shadow ? `shadow${square(cam)}` : 'main'}|${nameOf(object)}|${own?.name ?? ''}`, c: renderer.info.render.calls, t: renderer.info.render.triangles };
    }
    was.call(this, cam, inScene, geometry, material, object, group);
  };
  const [w, h] = [gl.drawingBufferWidth, gl.drawingBufferHeight];
  const buf = new Uint8Array(w * h * 4);
  let ref = null;
  /** One frozen frame. `all`: with all four shadow views (the worst frame), else with the two near ones (the usual frame). */
  const draw = (all) => {
    const s = sun();
    if (all) s.invalidate();
    s.prepare(camera);
    renderer.info.reset();
    renderer.render(scene, camera);
    return [renderer.info.render.calls, renderer.info.render.triangles];
  };
  /** Standing still for four seconds: the middle and the largest of the frames. */
  const usual = () => {
    const all = [];
    for (let i = 0; i < 240; i++) all.push(draw(false));
    const most = (k) => Math.max(...all.map((v) => v[k]));
    const mean = (k) => Math.round(all.reduce((n, v) => n + v[k], 0) / all.length);
    return { mean: [mean(0), mean(1)], most: [most(0), most(1)] };
  };
  const settle = () => { draw(true); draw(true); };
  const A = (window.__audit = {
    draw, settle, nameOf,
    set skip(f) { skip = f; },
    /** Who draws what: [pass|path|material, draws, triangles]. */
    list() {
      settle();
      count = new Map();
      const worst = draw(true);
      close();
      const rows = [...count].map(([k, [c, t]]) => [k, c, Math.round(t)]);
      count = null;
      return { worst, usual: usual(), rows };
    },
    read() { gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, buf); return buf; },
    reference() { skip = null; settle(); ref = new Uint8Array(A.read()); },
    /** Draw with `f` left out. Share of pixels that changed by more than 8 of 255, by more than 24, and the mean change. */
    compare(f, picture) {
      skip = f;
      settle();
      const cost = draw(true);
      const still = draw(false);
      A.read();
      const url = picture ? renderer.domElement.toDataURL('image/jpeg', 0.9) : null;
      let a = 0, b = 0, sum = 0;
      const heat = picture ? new ImageData(w, h) : null;
      for (let i = 0; i < buf.length; i += 4) {
        const d = Math.max(Math.abs(buf[i] - ref[i]), Math.abs(buf[i + 1] - ref[i + 1]), Math.abs(buf[i + 2] - ref[i + 2]));
        sum += d;
        if (d > 8) a++;
        if (d > 24) b++;
        if (heat) { const x = (i / 4) % w, y = h - 1 - ((i / 4 - x) / w), j = (y * w + x) * 4; const g = (ref[i] + ref[i + 1] + ref[i + 2]) / 9; heat.data[j] = Math.min(255, g + d * 4); heat.data[j + 1] = heat.data[j + 2] = g; heat.data[j + 3] = 255; }
      }
      let diff = null;
      if (heat) { const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').putImageData(heat, 0, 0); diff = c.toDataURL('image/jpeg', 0.85); }
      skip = null;
      const n = buf.length / 4;
      return { changed: (100 * a) / n, clearly: (100 * b) / n, mean: sum / n, cost, usual: still, url, diff };
    },
    picture() { settle(); return renderer.domElement.toDataURL('image/jpeg', 0.92); },
    /** Megabytes of textures and shapes by top group; textures reached through a uniform are listed by its name. */
    memory() {
      const seen = new Set(), tex = {}, geo = {};
      const take = (t, who) => {
        if (!t?.isTexture || seen.has(t)) return;
        seen.add(t);
        const e = window.__gpu.bytes.get(renderer.properties.get(t).__webglTexture);
        if (e && !seen.has(e)) { seen.add(e); tex[who] = (tex[who] ?? 0) + e.total / 1e6; }
      };
      const mats = [];
      scene.traverse((o) => { for (const m of [o.material, o.customDepthMaterial].flat()) if (m) mats.push([m, o]); });
      const uniforms = (m) => Object.entries(renderer.properties.get(m).uniforms ?? {});
      for (const [m] of mats) for (const [k, u] of uniforms(m)) if (/^lc|shadow/i.test(k)) for (const v of [u?.value].flat()) take(v, 'light');
      for (const [m, o] of mats) {
        const top = nameOf(o).split('>').slice(0, 2).join('>');
        for (const v of Object.values(m)) take(v, top);
        for (const [k, u] of uniforms(m)) for (const v of [u?.value].flat()) take(v, `${top} [${k}]`);
      }
      const had = new Set();
      scene.traverse((o) => {
        const g = o.geometry;
        if (!g) return;
        const top = nameOf(o).split('>').slice(0, 2).join('>');
        for (const a of [g.index, ...Object.values(g.attributes), o.instanceMatrix, o.instanceColor]) {
          const d = a?.isInterleavedBufferAttribute ? a.data : a;
          if (!d?.array || had.has(d)) continue;
          had.add(d);
          geo[top] = (geo[top] ?? 0) + d.array.byteLength / 1e6;
        }
      });
      const tiles = window.__stream?.stats;
      return { ...window.__gpu.now(), tex, geo, stream: JSON.parse(JSON.stringify(tiles ?? {})) };
    },
  });
}
