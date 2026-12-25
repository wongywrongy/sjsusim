#!/usr/bin/env node
// Measures the contrast of every piece of text on every screen, on the pixels that are really behind it.
//
//   node labs/ui/tools/contrast.mjs            prints the lowest value per screen; exit 1 if any text is below 4.5 to 1
//
// Each screen is drawn once with its letters invisible. For every line of text the worst pixel of its box counts, against
// the color the letters have. Behind the signs: the noon and night frames, and plain white and plain black under both
// palettes, which is worse than any scene can be. Names on the map are drawn in a canvas; src/ui/map.test.ts checks their
// colors against every ground they can stand on. Drawn signs (arrows, dots, switches) need 3 to 1 and are measured too.
import sharp from 'sharp';
import { DEV_SERVER, launchChrome, takeGpu } from '../../../tools/qa/lib/gpu.mjs';

const SOLID = ['loading&load=0.43', 'armed&load=0.86', 'settings', 'settings&scroll=1', 'settings&locked=1', 'settings&focus=Quality', 'credits&scroll=0.2', 'map', 'fatal'];
const OPEN = ['ready', 'tip', 'prompt&two=1', 'home', 'map&fail=1'];
const cases = [];
for (const size of [[1440, 900], [390, 844]]) {
  const device = size[0] < 500 ? '&device=touch&safe=1' : '';
  for (const scene of ['noon', 'night']) for (const s of [...SOLID, ...OPEN]) cases.push({ size, query: `screen=${s}&scene=${scene}${device}` });
  for (const scene of ['white', 'black']) for (const signs of ['day', 'night']) for (const s of OPEN) cases.push({ size, query: `screen=${s}&scene=${scene}&signs=${signs}${device}` });
}
cases.push({ size: [1440, 900], query: 'screen=prompt&two=1&scene=white&device=pad' }, { size: [1440, 900], query: 'screen=prompt&two=1&scene=night&device=pad' }, { size: [390, 844], query: 'screen=stick&scene=noon&device=touch&safe=1' });

const lum = (r, g, b) => [r, g, b].reduce((sum, v, i) => { const c = v / 255; return sum + [0.2126, 0.7152, 0.0722][i] * (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4); }, 0);
const ratio = (a, b) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);

const gpu = await takeGpu('ui contrast');
const { browser } = await launchChrome();
const results = [];
try {
  const context = await browser.newContext({ deviceScaleFactor: 1 });
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});
  const page = await context.newPage();
  await page.goto(`${DEV_SERVER}/labs/ui/?lab`);
  await page.waitForFunction(() => window.__ready === true);
  for (const { size, query } of cases) {
    await page.setViewportSize({ width: size[0], height: size[1] });
    await page.evaluate((q) => window.__lab(q), query);
    const texts = await page.evaluate(() => {
      const found = [];
      const rgba = (c) => c.match(/[\d.]+/g).map(Number);
      const start = document.getElementById('start');
      const cut = start.getBoundingClientRect().left + (start.getBoundingClientRect().width * parseFloat(start.style.getPropertyValue('--p') || '0')) / 100;
      const add = (el, r, text, least) => {
        let [x0, y0, x1, y1] = [Math.max(0, r.left), Math.max(0, r.top), Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)];
        // The button has its label twice: dark on the filled part, light on the rest.
        if (start.contains(el) && !el.closest('.full')) x0 = Math.max(x0, cut + 1);
        if (el.closest('.full')) x1 = Math.min(x1, cut - 1);
        // Out of the sign's window, or under something else?
        const box = el.closest('.body, #open > .sign')?.getBoundingClientRect();
        if (box) [y0, y1] = [Math.max(y0, box.top), Math.min(y1, box.bottom)];
        if (x1 - x0 < 2 || y1 - y0 < 4) return;
        const top = document.elementsFromPoint((x0 + x1) / 2, (y0 + y1) / 2).find((e) => getComputedStyle(e).pointerEvents !== 'none');
        if (el.closest('#menu') && !document.getElementById('menu').open) return;
        if (el.closest('.unseen, [hidden]') || getComputedStyle(el).visibility !== 'visible' || (top?.id === 'menu' && !el.closest('#menu'))) return;
        let alpha = 1;
        for (let e = el; e; e = e.parentElement) alpha *= Number(getComputedStyle(e).opacity);
        const [cr, cg, cb, ca = 1] = rgba(getComputedStyle(el).color);
        found.push({ text: text.trim().slice(0, 40), box: [x0, y0, x1, y1], color: [cr, cg, cb, ca * alpha], least });
      };
      for (const root of document.querySelectorAll('#open:not([hidden]), .hud:not([hidden]), #menu[open]')) {
        const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        for (let n = walk.nextNode(); n; n = walk.nextNode()) {
          if (!n.textContent.trim() || n.parentElement.closest('style, option')) continue;
          const range = document.createRange();
          range.selectNodeContents(n);
          for (const r of range.getClientRects()) add(n.parentElement, new DOMRect(r.left, r.top + r.height * 0.2, r.width, r.height * 0.6), n.textContent, 4.5);
        }
        for (const svg of root.querySelectorAll('svg:not(.plan)')) add(svg, svg.getBoundingClientRect(), `sign in ${svg.parentElement.className || svg.parentElement.tagName}`, 3);
      }
      const off = document.createElement('style');
      off.id = 'no-letters';
      off.textContent = '*, *::before { color: transparent !important; text-decoration-color: transparent !important; transition: none !important; } svg:not(.plan) { visibility: hidden !important; }';
      document.head.append(off);
      return found;
    });
    const { data, info } = await sharp(await page.screenshot()).removeAlpha().raw().toBuffer({ resolveWithObject: true });
    await page.evaluate(() => document.getElementById('no-letters').remove());
    let worst = { value: Infinity };
    let worstSign = { value: Infinity };
    for (const t of texts) {
      const [r, g, b, a] = t.color;
      let low = Infinity;
      for (let y = Math.round(t.box[1]); y < Math.floor(t.box[3]); y++)
        for (let x = Math.round(t.box[0]); x < Math.floor(t.box[2]); x++) {
          const i = (y * info.width + x) * 3;
          const [R, G, B] = [data[i], data[i + 1], data[i + 2]];
          low = Math.min(low, ratio(lum(r * a + R * (1 - a), g * a + G * (1 - a), b * a + B * (1 - a)), lum(R, G, B)));
        }
      if (low === Infinity) continue;
      if (t.least === 4.5 && low < worst.value) worst = { value: low, text: t.text };
      if (t.least === 3 && low < worstSign.value) worstSign = { value: low, text: t.text };
    }
    results.push({ size, query, texts: texts.length, worst, worstSign });
  }
} finally {
  await browser.close();
  await gpu.release();
}
let bad = 0;
for (const { size, query, texts, worst, worstSign } of results) {
  const fails = worst.value < 4.5 || worstSign.value < 3 || !texts;
  bad += fails ? 1 : 0;
  if (fails || process.env.VERBOSE) console.log(`${fails ? 'LOW ' : 'ok  '} ${size.join('x').padEnd(9)} ${query.padEnd(60)} text ${worst.value.toFixed(2)} "${worst.text}"   signs ${worstSign.value.toFixed(2)} "${worstSign.text ?? ''}"`);
}
const all = results.map((r) => r.worst).sort((a, b) => a.value - b.value);
console.log(`${results.length} screens, ${results.reduce((n, r) => n + r.texts, 0)} pieces of text and signs. Lowest text ${all[0].value.toFixed(2)} ("${all[0].text}"), ${bad} screens below the mark`);
process.exit(bad ? 1 : 0);
