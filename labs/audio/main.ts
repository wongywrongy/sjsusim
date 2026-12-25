/**
 * The sound lab. Plays the walks, the layers and every single sound with its credit.
 * `?bare` leaves out the page: labs/audio/tools/render.mjs only needs `window.__audio`.
 */
import { sound } from '../../src/audio';
import { GROUPS, GROUP_LABELS } from '../../src/audio';
import { output } from '../../src/audio/output';
import { SOUNDS, type SoundId } from '../../src/audio/sounds.gen';
import { LAYERS, type LayerId, type SoundEvent } from '../../src/audio/types';
import { Live, wake } from './live';
import { CampusMap } from './map';
import { loadManifest, loadPlaces, renderToFile } from './render';
import { LAYER_SCENES, LOOP_SCENES, PLACE_SCENES, SCENARIOS, type Scenario, WALKS } from './scenarios';
import { buildSheet, el } from './sheet';

const LAYER_NAME: Readonly<Record<LayerId, string>> = { city: 'city', avenue: 'traffic', passby: 'vehicles', plane: 'planes', wind: 'wind', birds: 'birds', crickets: 'crickets', people: 'people', places: 'fountains and machines', movers: 'other systems', steps: 'footsteps', ride: 'bike' };
const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const clock = (h: number): string => `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor((h % 1) * 60 + 0.5) % 60).padStart(2, '0')}`;

function slider(label: string, min: number, max: number, step: number, value: number, show: (v: number) => string, change: (v: number) => void): { row: HTMLElement; set(v: number): void } {
  const input = el('input', { type: 'range', min: String(min), max: String(max), step: String(step), value: String(value) });
  const out = el('output', { textContent: show(value) });
  input.oninput = () => {
    out.textContent = show(Number(input.value));
    change(Number(input.value));
  };
  return {
    row: el('label', { class: 'row' }, label, input, out),
    set: (v) => {
      input.value = String(v);
      out.textContent = show(v);
    },
  };
}

/** What a logged sound is and who recorded it. */
function describe(e: SoundEvent): (Node | string)[] {
  const layer = LAYER_NAME[e.layer as LayerId] ?? e.layer;
  const made = e.layer === 'ride' && ['air', 'rub', 'bricks', 'tire'].includes(e.sound);
  const def = made ? undefined : SOUNDS[e.sound as SoundId];
  const take = e.take === undefined ? undefined : def?.takes?.[e.take];
  const credit = def?.credits[take?.credit ?? 0];
  const parts: (Node | string)[] = [`${layer}: ${take?.label ?? e.sound} `];
  if (credit) parts.push(el('span', {}, el('a', { href: credit.url, target: '_blank', rel: 'noreferrer', textContent: credit.title }), `, ${credit.author}`));
  return parts;
}

async function page(): Promise<void> {
  const [places, manifest] = await Promise.all([loadPlaces(), loadManifest()]);
  const live = new Live(places);
  const map = new CampusMap($<HTMLCanvasElement>('map'), manifest, places);
  output.arm();

  const buttons = new Map<string, HTMLButtonElement>();
  const play = async (s: Scenario): Promise<void> => {
    if (live.scenario?.id === s.id) live.stop();
    else {
      await live.start(s);
      hours.set(s.hours);
    }
  };
  for (const s of WALKS) {
    const button = el('button', { type: 'button', textContent: 'Play', onclick: () => void play(s) });
    buttons.set(s.id, button);
    $('walks').append(el('article', { class: 'walk' }, el('h3', { textContent: s.title }), el('p', { textContent: `${s.note} One minute.` }), button));
  }

  const hours = slider('Time of day', 0, 23.75, 0.25, 12, clock, (v) => (live.hours = v));
  const wind = slider('Wind', 0, 1, 0.05, live.wind, (v) => v.toFixed(2), (v) => (live.wind = v));
  const more = el('select', {}, el('option', { value: '', textContent: 'Choose a scene' }), ...[...LAYER_SCENES, ...PLACE_SCENES].map((s) => el('option', { value: s.id, textContent: `${s.title}` })));
  more.onchange = () => {
    const s = SCENARIOS.find((q) => q.id === more.value);
    if (s) void live.start(s).then(() => hours.set(s.hours));
  };
  const cars = el('select', {}, el('option', { value: '0', textContent: 'All made up here' }), el('option', { value: '80', textContent: 'Only farther than 80 m' }), el('option', { value: 'Infinity', textContent: 'None, the hum stays' }));
  cars.onchange = () => {
    live.trafficFrom = Number(cars.value);
    if (live.engine) live.engine.trafficFrom = live.trafficFrom;
  };
  const stop = el('button', { type: 'button', textContent: 'Stop', onclick: () => live.stop() });
  const layers = el('div', { class: 'layers' });
  for (const id of LAYERS) {
    const b = el('button', { type: 'button', textContent: LAYER_NAME[id] });
    b.setAttribute('aria-pressed', 'true');
    b.onclick = () => {
      if (!live.layers.delete(id)) live.layers.add(id);
      b.setAttribute('aria-pressed', String(live.layers.has(id)));
      if (live.engine) live.build();
    };
    layers.append(b);
  }
  const volumes = (['master', ...GROUPS] as const).map(
    (g) =>
      slider(GROUP_LABELS[g], 0, 1, 0.05, 1, (v) => `${Math.round(v * 100)} %`, (v) => {
        sound.setVolumes({ [g]: v });
        live.volumes();
      }).row,
  );
  const now = el('ul', { class: 'now' });
  $('panel').append(
    el('div', {}, hours.row, wind.row, el('label', { class: 'row' }, 'Single vehicles', cars), el('label', { class: 'row' }, 'Other scenes', more)),
    el('div', {}, el('h3', { textContent: 'Layers' }), layers),
    el('div', {}, el('h3', { textContent: 'Volume' }), ...volumes),
    el('div', {}, el('h3', { textContent: 'Playing now' }), now, stop),
  );

  map.canvas.onclick = (e) => {
    const [x, z] = map.pick(e);
    void live.goTo(x, z, 2.4, e.shiftKey);
  };

  let last = performance.now();
  let shown = 0;
  const frame = (t: number): void => {
    requestAnimationFrame(frame);
    const dt = Math.min(0.25, (t - last) / 1000);
    last = t;
    live.tick(dt);
    map.draw(live.pose, live.scenario, live.movers);
    if (t - shown < 200) return;
    shown = t;
    for (const [id, b] of buttons) {
      const on = live.scenario?.id === id;
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? `Stop (${Math.max(0, Math.ceil(live.scenario!.seconds - live.time))} s left)` : 'Play';
    }
    const { engine, pose } = live;
    if (!engine || !pose) {
      if (now.childElementCount) now.replaceChildren();
      return;
    }
    const at = output.ctx!.currentTime;
    const playing = new Map(live.events.filter((q) => q.start <= at && q.end >= at).map((q) => [`${q.layer} ${q.sound} ${q.take ?? ''}`, q]));
    now.replaceChildren(...[...playing.values()].map((q) => el('li', {}, ...describe(q))));
    const p = engine.place;
    const level = live.level();
    $('where').textContent = `${live.scenario?.title ?? ''}. On ${engine.surface}, ${clock(live.hours)}. Traffic ${p.trafficDb.toFixed(0)} dB, leaves ${Math.round(p.trees * 100)} %, open sky ${Math.round(p.open * 100)} %. Output ${level < -100 ? 'silent' : `${level.toFixed(0)} dB`}.`;
  };
  requestAnimationFrame(frame);

  // For the browser check: the same things the buttons do, without a pointer.
  Object.assign(window, { __live: { live, play: (id: string) => wake().then(() => play(SCENARIOS.find((s) => s.id === id)!)) } });
  await buildSheet($('files'), $('cues'), $('total'));
}

Object.assign(window, { __audio: { render: renderToFile, scenarios: ['cues', ...SCENARIOS.map((s) => s.id)], long: LOOP_SCENES.map((s) => s.id) } });
if (!new URLSearchParams(location.search).has('bare')) await page();
(window as { __ready?: boolean }).__ready = true;
