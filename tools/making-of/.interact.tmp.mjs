// Real mouse, touch and keyboard on the making-of page. Prints what happened; exits 1 if something is off.
import { chromium } from 'playwright-core';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const out = '.tmp/making-of/look/';
const browser = await chromium.launch({ channel: 'chrome', headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const problems = [], ok = (name, good, info = '') => { console.log(good ? 'ok  ' : 'BAD ', name, info); if (!good) problems.push(name); };
page.on('console', (m) => { if (m.type() === 'error') problems.push(`console: ${m.text()}`); });
page.on('pageerror', (e) => problems.push(`page: ${e}`));
page.on('requestfailed', (r) => { if (!/ERR_ABORTED/.test(r.failure()?.errorText ?? '')) problems.push(`request: ${r.url().slice(-80)} ${r.failure()?.errorText}`); });
const outside = []; page.on('request', (r) => { if (!r.url().startsWith('file:') && !r.url().startsWith('data:')) outside.push(r.url()); });
await page.goto(pathToFileURL(resolve('making-of/index.html')).href);
const xOf = (sel) => page.$eval(sel, (e) => e.style.getPropertyValue('--x'));

// slider with the mouse
const cmp = '#same-spot .cmp';
await page.locator(cmp).scrollIntoViewIfNeeded();
let b = await page.locator(cmp).boundingBox();
await page.mouse.move(b.x + b.width * 0.5, b.y + 200); await page.mouse.down(); await page.mouse.move(b.x + b.width * 0.8, b.y + 220, { steps: 5 }); await page.mouse.up();
ok('slider follows the mouse', Math.abs(parseFloat(await xOf(cmp)) - 80) < 1, await xOf(cmp));
await page.mouse.move(b.x + b.width * 0.2, b.y + 220);
ok('slider stays after letting go', Math.abs(parseFloat(await xOf(cmp)) - 80) < 1, await xOf(cmp));
// slider with the keyboard
await page.locator(`${cmp} input`).focus(); for (let i = 0; i < 5; i++) await page.keyboard.press('ArrowLeft');
ok('slider follows the arrow keys', Math.abs(parseFloat(await xOf(cmp)) - 75) < 1, await xOf(cmp));

// every thumbnail of every viewer changes the big picture, and that picture loads
for (const id of ['same-spot', 'how-the-game-draws-a-picture', 'the-campus-growing']) {
  const thumbs = page.locator(`#${id} .thumb`), count = await thumbs.count(); let good = 0;
  for (let i = 0; i < count; i++) {
    await thumbs.nth(i).click();
    const r = await page.evaluate(async (id) => { const v = document.querySelector(`#${id} .viewer`), p = v.querySelector('.thumb[aria-pressed=true]'), im = [...v.querySelectorAll('.cmp img')]; await Promise.all(im.map((x) => x.decode())); return im[0].getAttribute('src') === p.dataset.r && im[1].getAttribute('src') === p.dataset.l && im.every((x) => x.naturalWidth > 1000) && v.querySelectorAll('.thumb[aria-pressed=true]').length === 1; }, id);
    if (r) good++;
  }
  ok(`${id}: thumbnails`, good === count, `${good}/${count}`);
}
// film
await page.locator('#the-campus-growing .thumb').nth(1).click();
await page.locator('#the-campus-growing .plain').click(); await page.waitForTimeout(2500);
let f = await page.$eval('#the-campus-growing video', (v) => ({ t: v.currentTime, w: v.videoWidth, hidden: v.hidden, cmp: document.querySelector('#the-campus-growing .cmp').hidden }));
ok('film plays', f.t > 1 && f.w === 1920 && !f.hidden && f.cmp, JSON.stringify(f));
await page.locator('#the-campus-growing .viewer').screenshot({ path: out + 'act_film.png' });
await page.locator('#the-campus-growing .plain').click();
ok('back to the comparison', await page.$eval('#the-campus-growing', (s) => s.querySelector('video').hidden && !s.querySelector('.cmp').hidden && s.querySelector('video').paused));

// orbit runs only while visible
await page.locator('#what-the-laser-saw video').scrollIntoViewIfNeeded(); await page.waitForTimeout(1500);
ok('orbit plays when seen', await page.$eval('#what-the-laser-saw video', (v) => !v.paused && v.currentTime > 0.3));
await page.evaluate(() => scrollTo(0, 0)); await page.waitForTimeout(900);
ok('orbit stops when out of sight', await page.$eval('#what-the-laser-saw video', (v) => v.paused));

// lidar choices
for (const [v, c] of [['wide', 'class'], ['wide', 'strength'], ['top', 'class'], ['top', 'strength'], ['wide', 'height']]) {
  await page.locator(`.choices [data-value=${v}]`).click(); await page.locator(`.choices [data-value=${c}]`).click();
  const src = await page.$eval('.shot[data-set] img', async (i) => { await i.decode(); return `${i.getAttribute('src')} ${i.naturalWidth}`; });
  ok(`lidar ${v} ${c}`, src.includes(`${v}_${c}`) && src.endsWith('2560'), src);
}
// tooltips
const plot = page.locator('.plot').first(); await plot.scrollIntoViewIfNeeded(); b = await plot.boundingBox();
await page.mouse.move(b.x + b.width * 0.5, b.y + b.height * 0.5);
ok('chart tooltip', await page.$eval('#tip', (t) => getComputedStyle(t).visibility === 'visible' && /lines/.test(t.textContent)), await page.$eval('#tip', (t) => t.innerText.replace(/\n/g, ' | ')));
await page.screenshot({ path: out + 'act_tip.png' });
await plot.focus(); await page.keyboard.press('ArrowLeft'); await page.keyboard.press('ArrowLeft');
ok('chart by arrow keys', await page.$eval('#tip', (t) => getComputedStyle(t).visibility === 'visible'), await page.$eval('#tip', (t) => t.innerText.replace(/\n/g, ' | ')));
await page.locator('.pairs .row').nth(1).hover();
ok('height tooltip', await page.$eval('#tip', (t) => /laser/.test(t.textContent)), await page.$eval('#tip', (t) => t.innerText.replace(/\n/g, ' | ')));
await page.locator('.bars .b').first().hover();
ok('bar tooltip', await page.$eval('#tip', (t) => /lines/.test(t.textContent)), await page.$eval('#tip', (t) => t.innerText.replace(/\n/g, ' | ')));
// tables
for (const d of await page.locator('details > summary').all()) await d.click();
ok('tables open', await page.$$eval('details', (l) => l.length === 4 && l.every((d) => d.open && d.querySelectorAll('tbody tr').length > 5)));
await page.locator('.charts').screenshot({ path: out + 'act_tables.png' });
// large view
const first = page.locator('[data-large]').first(); await first.scrollIntoViewIfNeeded(); await first.click(); await page.waitForTimeout(500);
ok('picture opens large', await page.$eval('dialog', (d) => d.open && d.querySelector('img').naturalWidth > 1000));
await page.screenshot({ path: out + 'act_large.png' });
await page.keyboard.press('Escape'); ok('Escape closes it', await page.$eval('dialog', (d) => !d.open));
// links inside the page
ok('links lead somewhere', await page.$$eval('a[href^="#"]', (l) => l.every((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))))), String(await page.$$eval('a[href^="#"]', (l) => l.length)));
ok('nothing wider than the window', await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
ok('no requests to the internet', outside.length === 0, outside.join(' '));
// a phone, with a finger
const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
await phone.goto(pathToFileURL(resolve('making-of/index.html')).href);
await phone.locator(cmp).scrollIntoViewIfNeeded(); b = await phone.locator(cmp).boundingBox();
await phone.touchscreen.tap(b.x + b.width * 0.25, b.y + b.height * 0.6);
ok('slider follows a tap', Math.abs(parseFloat(await phone.$eval(cmp, (e) => e.style.getPropertyValue('--x'))) - 25) < 2);
ok('phone: nothing wider than the window', await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
await phone.locator('.pairs').scrollIntoViewIfNeeded(); await phone.waitForTimeout(300);
await phone.screenshot({ path: out + 'act_phone.png' });
await browser.close();
console.log(problems.length ? `PROBLEMS: ${problems.join('; ')}` : 'all fine');
process.exit(problems.length ? 1 : 0);
