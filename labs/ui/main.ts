/**
 * /labs/ui/                 the real game with these menus: a patched copy of the app shell (tools/patch-app.mjs).
 *                           All of the game's own URL parameters work. ?plain=1 runs the shell's quick stand-ins only.
 * /labs/ui/?lab             one screen over a still picture of the game, no 3D. Then, in the console or from a script:
 *
 *   await __lab('screen=map&scene=night')
 *
 *   screen   loading | armed | ready | play | tip | prompt | message | stick | home | map | settings | credits | fatal
 *   scene    noon | night | white | black: what is behind the menus
 *   signs    day | night: the signs' own colors, where they should not go with the scene
 *   device   keys | pad | touch            text   root text size in percent, 200 = twice as large
 *   lang     de: long words                 safe   1: a phone with a notch and a home bar
 *   scroll   0..1: how far down the sign    focus  text of a row to give the focus to
 *   at       x,z,yaw                        spot   name of a building to pick on the map
 *   long     1: a building with an endless name        load   how far the loading has come, 0..1
 *   locked   1: the game sets the time
 *   route    1: a game's markers and route on the map  fail   1: the map data cannot be loaded
 */
import type { Manifest } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import type { Device } from '../../src/ui/device';
import { hud } from '../../src/ui/hud';
import { settings } from '../../src/ui/settings';
import { en, setStrings } from '../../src/ui/strings';
import { type App, UI } from '../../src/ui/ui';
import { de } from './de';

declare global {
  interface Window {
    __lab: (query: string) => Promise<void>;
    __ui: UI;
  }
}

/** What this page reaches into the UI for. */
interface Inside {
  devices: { use(d: Device): void; onChange: (() => void) | null };
}

const frame = () => new Promise(requestAnimationFrame);
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
let manifest: Manifest | null = null;
let loop = 0;

async function show(query: string): Promise<void> {
  const q = new URLSearchParams(query);
  const get = (name: string, or: string) => q.get(name) ?? or;
  const screen = get('screen', 'ready');
  const scene = get('scene', 'noon');
  const night = get('signs', scene === 'night' || scene === 'black' ? 'night' : 'day') === 'night';
  const root = document.documentElement;
  cancelAnimationFrame(loop);
  // The screen before this one is taken off the page, so it must not hear of anything any more.
  hud.onChange = null;
  hud.attach(null);
  if (window.__ui) (window.__ui as unknown as Inside).devices.onChange = null;
  for (const el of document.querySelectorAll('body > :not(script), head > style:not([data-vite-dev-id])')) el.remove();
  root.style.fontSize = q.has('text') ? `${q.get('text')}%` : '';
  root.toggleAttribute('data-night', night);
  settings.reset();
  hud.clear();
  hud.map({});
  hud.limit({ map: true, you: true, names: true, time: !q.has('locked') });
  setStrings(q.get('lang') === 'de' ? de : en, get('lang', 'en'));

  manifest ??= (await (await fetch('/data/manifest.json')).json()) as Manifest;
  const [x = -22, z = 56, yaw = 20] = get('at', '').split(',').filter(Boolean).map(Number);
  const a = (yaw * Math.PI) / 180;
  const buildings = q.has('long') ? manifest.buildings.map((b) => (b.id === 'w25774831' ? { ...b, id: 'long', name: 'Interdisciplinary Science Building and Center for Sustainable Learning Environments' } : b)) : manifest.buildings;
  const app = {
    ctx: {
      camera: { fov: 65, updateProjectionMatrix() {}, matrixWorld: { elements: [Math.cos(a), 0, Math.sin(a), 0, 0, 1, 0, 0, -Math.sin(a), 0, Math.cos(a), 0, 0, 0, 0, 1] } },
      time: { hours: night ? 21.5 : 13, night: night ? 1 : 0 },
      setTime(hours: number) { app.ctx.time.hours = hours; },
      player: { position: { x, y: 0, z } },
      manifest: { ...manifest, buildings },
      assets: { has: () => true, json: async (path: string) => { if (q.has('fail')) throw new Error('lab'); return (await fetch(`/${path}`)).json(); } },
      params: { time: null },
      quality: 'medium',
    } as unknown as AppContext,
    input: { lookSpeed: 1, invertY: false },
    setQuality(level) { app.ctx.quality = level; },
  } satisfies App;

  const ui = (window.__ui = new UI({ ui: 'on', debug: false }));
  const tall = innerHeight > innerWidth;
  for (const side of ['--st', '--sr', '--sb', '--sl']) root.style.removeProperty(side);
  if (q.has('safe')) for (const [side, px] of Object.entries(tall ? { '--st': 59, '--sb': 34 } : { '--sl': 59, '--sr': 59, '--sb': 21 })) root.style.setProperty(side, `${px}px`);
  const still = `/labs/ui/frames/${scene}${tall ? '-tall' : ''}.jpg`;
  ui.canvas.style.background = scene === 'white' ? '#fff' : scene === 'black' ? '#000' : `url(${still}) center / cover`;
  if (scene === 'noon' || scene === 'night') await Object.assign(new Image(), { src: still }).decode();
  dispatchEvent(new PointerEvent('pointerdown', { pointerType: get('device', 'keys') === 'touch' ? 'touch' : 'mouse' }));
  if (q.get('device') === 'pad') (ui as unknown as Inside).devices.use('pad');

  const stick = { active: screen === 'stick', originX: 96, originY: innerHeight - 150, x: 96 + 40, y: innerHeight - 150 - (q.has('run') ? 90 : 34) };
  const tick = () => {
    ui.drawStick(stick);
    loop = requestAnimationFrame(tick);
  };
  const at = Number(get('load', '0.43'));
  if (screen === 'loading' || screen === 'armed') {
    if (screen === 'armed') document.getElementById('start')!.click();
    ui.progress(at, '', at < 0.8 ? 'data' : 'buildings');
  } else if (screen === 'fatal') ui.fatal('This browser or device could not start WebGL 2, which the campus needs. Try a current Chrome, Firefox or Safari.');
  else {
    ui.progress(1);
    ui.connect(app);
    ui.loaded();
    tick();
    // As if the browser had given the mouse to the page.
    Object.defineProperty(document, 'pointerLockElement', { configurable: true, get: () => (screen === 'tip' ? null : ui.canvas) });
    if (screen !== 'ready') document.getElementById('start')!.click();
    if (screen === 'tip') await wait(500);
    if (screen === 'prompt') hud.prompt({ id: 'lab:ride', label: 'Ride the bike' });
    if (screen === 'prompt' && q.has('two')) hud.prompt({ id: 'lab:talk', label: q.has('long') ? 'Talk to the person who is waiting at the door of the library' : 'Talk to Ana', input: 'other' });
    if (screen === 'message' || q.has('two')) hud.message(q.has('long') ? 'The library closes in ten minutes. Everyone who is still on one of the upper floors has to be back at the ground floor doors by then.' : 'The library closes in ten minutes.', { stay: true });
    if (q.has('route')) hud.map({ markers: [{ id: 'goal', x: 108, z: -84, label: 'Study group', sign: '1' }, { id: 'bike', x: -96, z: 30, label: 'Your bike' }], route: [{ points: [[x, z], [-10, 20], [40, -20], [108, -84]] }] });
    if (screen === 'home' || screen === 'map' || screen === 'settings' || screen === 'credits') {
      ui.pause(screen);
      if (screen === 'map') for (let i = 0; i < 200 && !document.querySelector('.spot'); i++) await (q.has('fail') && i > 5 ? Promise.resolve() : wait(25));
      else await wait(screen === 'credits' ? 250 : 50);
    }
  }
  const rows = [...document.querySelectorAll<HTMLElement>('#menu .row')];
  if (q.has('focus')) {
    const row = rows.find((r) => r.textContent!.includes(q.get('focus')!));
    (row?.matches('button') ? row : row?.querySelector<HTMLElement>('input:checked, input'))?.focus();
  }
  if (q.has('spot')) rows.find((r) => r.textContent!.includes(q.get('spot')!))?.focus();
  if (q.has('scroll')) for (const el of document.querySelectorAll('.body, #open > .sign')) el.scrollTop = Number(q.get('scroll')) * (el.scrollHeight - el.clientHeight);
  await document.fonts.ready;
  await wait(screen === 'ready' ? 420 : 260); // the plan's way out, or the sign's way in
  await frame();
  await frame();
}

if (new URLSearchParams(location.search).has('lab')) {
  window.__lab = show;
  await show(location.search);
  window.__ready = true;
} else {
  const { startApp } = await import('./app/start');
  const { standIns } = await import('./app/systems');
  startApp(new URLSearchParams(location.search).has('plain') ? { systems: standIns() } : {}).catch(() => {});
}
