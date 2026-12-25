#!/usr/bin/env node
// Build making-of/index.html from journal.md and everything the recorder has collected.
//
//   node tools/making-of/build-page.mjs
//
// The page opens by double-click, without a server: styles, script and data are inside the file, and pictures come from
// making-of/web/, which this script fills with smaller copies. To publish the page, take index.html and web/, nothing
// else: raw/ holds unchecked pictures and the full source history.
//
// journal.md is the only place for text. What it can hold, besides plain Markdown paragraphs and lists:
//   ### 20:07 | Title            an entry of the timeline ("about 20:07" works too)
//   ![Caption](path)             a picture, path from making-of/; lines next to each other share a row
//   ![Caption](path "crop x y w h")   the same, cut to a part of the picture, in its own pixels
//   ![A](a.png) → ![B](b.png)    before and after, with a slider; the text up to the first comma or period is the label
//   **Lesson.** Text             also collected under "What it taught us"
//   *Evidence: ...*              small print
//   <!-- show: name -->          same-spot, lidar, heightmaps, passes, checkpoints, numbers or lessons
//
// It refuses to write a page that names this PC's user, folders or accounts, or uses a picture with "ref" in its name.
import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { homedir, hostname, userInfo } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

const here = dirname(fileURLToPath(import.meta.url)), root = resolve(here, '..', '..'), rec = join(root, 'making-of'), web = join(rec, 'web');
mkdirSync(web, { recursive: true });
const read = (p) => readFileSync(p, 'utf8');
const json = (p, d = null) => (existsSync(p) ? JSON.parse(read(p)) : d);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const inline = (s) => esc(s).replace(/(\d) (mm|cm|m|km|mph|GB|MB)\b/g, '$1\u00a0$2').replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/\*([^*]+)\*/g, '<em>$1</em>');
const slug = (s) => s.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const n = (v, digits = 0) => Number(v).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const plural = (k, word) => `${n(k)} ${word}${k === 1 ? '' : 's'}`;
const views = json(join(here, 'views.json'));

// ---------- pictures ----------

const used = new Set();
/** A smaller copy in web/, made once. crop: [left, top, width, height] in pixels of the original. -> { src, w, h } */
async function pic(rel, max = 1600, crop) {
  if (/(^|[\\/_-])refs?([\\/_.-]|$)/i.test(rel)) throw new Error(`"${rel}" is named as a reference and must stay out of the record`);
  const from = join(rec, rel);
  if (!existsSync(from)) throw new Error(`no such picture: making-of/${rel}`);
  const name = `${rel.replace(/\.\w+$/, '').replace(/^(raw|checkpoints)\//, '').replace(/[^\w-]+/g, '-').toLowerCase()}${crop ? `-${crop.join('-')}` : ''}-${max}.webp`, to = join(web, name);
  if (!existsSync(to) || statSync(to).mtimeMs < statSync(from).mtimeMs) {
    const whole = sharp(from, { limitInputPixels: false });
    await (crop ? whole.extract({ left: crop[0], top: crop[1], width: crop[2], height: crop[3] }) : whole).resize({ width: max, withoutEnlargement: true }).toColourspace('srgb').webp({ quality: 82 }).toFile(to);
  }
  used.add(name);
  const m = await sharp(to).metadata();
  return { src: `web/${name}`, w: m.width, h: m.height };
}
const img = (p, alt, attrs = 'loading="lazy"') => `<img src="${p.src}" width="${p.w}" height="${p.h}" alt="${esc(alt)}" ${attrs}>`;
/** A picture that opens large when clicked. One that was small to begin with isn't blown up. */
async function figure(rel, caption, width, crop) {
  const small = await pic(rel, width, crop), large = await pic(rel, 2200, crop);
  const text = /[.!?] /.test(caption) ? caption.replace(/([^.!?])$/, '$1.') : caption; // more than one sentence: end the last one too
  return `<figure${large.w < 1000 ? ' style="max-width:560px"' : ''}><button type="button" data-large="${large.src}">${img(small, text)}</button><figcaption>${inline(text)}</figcaption></figure>`;
}

/** Before and after with a slider. l and r: { src, w, h, label } */
const compare = (l, r, x = 50) => `<div class="cmp" style="--x:${x}%;aspect-ratio:${r.w}/${r.h}">
${img(r, r.label)}<img class="l" src="${l.src}" alt="${esc(l.label)}" loading="lazy"><i></i><span class="tl">${esc(l.label)}</span><span class="tr">${esc(r.label)}</span>
<input type="range" min="0" max="100" step="1" value="${x}" aria-label="Move the divider between the two pictures"></div>`;

const thumb = (t, pressed) => `<button type="button" class="thumb" aria-pressed="${pressed}" data-l="${t.l.src}" data-lt="${esc(t.l.label)}" data-r="${t.r.src}" data-rt="${esc(t.r.label)}" data-note="${esc(t.note ?? '')}"${t.x !== undefined ? ` data-x="${t.x}"` : ''}${t.film ? ` data-film="${t.film}"` : ''}>`;

// ---------- the parts of the page that are more than text ----------

const points = existsSync(join(rec, 'checkpoints')) ? readdirSync(join(rec, 'checkpoints')).sort().map((d) => ({ dir: `checkpoints/${d}`, ...json(join(rec, 'checkpoints', d, 'checkpoint.json'), {}) })).filter((p) => p.moment && p.pictures?.length && !p.missing?.length) : []; // an attempt that got no turn on the GPU leaves an empty one
const nameOf = (p) => `${p.moment.slice(11, 16)}, ${p.label.replace(/-/g, ' ')}`;

const STAGES = [
  ['1_lidar', 'Laser points', 'What the laser saw in 2020. The points stand on flat ground here, like the first gray boxes, so that the two line up.'],
  ['2_footprint', 'Footprint', 'The outlines of the buildings in OpenStreetMap, laid on the ground.'],
  ['3_gray-boxes', 'Gray boxes', 'Every outline pulled up to the height the map gives it. This is where the game started.'],
  ['4_laser-heights', 'Measured heights', 'The same boxes with the heights and the ground the laser measured.'],
  ['5_facade', 'Facade', 'Walls, windows and materials from the building kit.'],
  ['6_landmark', 'Landmark', 'A model made for this one building.'],
  ['7_final', 'Final', 'The finished campus.'],
];

const show = {
  async 'same-spot'() {
    let rows = '', first = null;
    for (const place of views.sameSpot) {
      const at = async (stage, w) => (existsSync(join(rec, `same-spot/${place.id}/${stage}.png`)) ? { ...(await pic(`same-spot/${place.id}/${stage}.png`, w)) } : null);
      const lidar = { ...(await at('1_lidar', 1800)), label: 'Laser points' };
      const newest = STAGES.filter(([s]) => existsSync(join(rec, `same-spot/${place.id}/${s}.png`))).at(-1)[0];
      let cells = '';
      for (const [stage, label, note] of STAGES) {
        const small = await at(stage, 360);
        if (!small) { cells += '<td><div class="empty">not there yet</div></td>'; continue; }
        const t = { l: lidar, r: stage === '1_lidar' ? { ...(await at('2_footprint', 1800)), label: 'Footprint' } : { ...(await at(stage, 1800)), label }, note: `${place.title}. ${note}`, x: stage === '1_lidar' ? 100 : 50 };
        const pressed = !first && stage === newest;
        if (pressed) first = t;
        cells += `<td>${thumb(t, pressed)}${img(small, `${place.title}: ${label}`)}</button></td>`;
      }
      rows += `<tr><th scope="row">${esc(place.title)}</th>${cells}</tr>`;
    }
    return `<div class="viewer">${compare(first.l, first.r)}<div class="line"><p>${esc(first.note)}</p></div>
<div class="scroll"><table class="strip"><colgroup><col class="name">${'<col>'.repeat(STAGES.length)}</colgroup><thead><tr><td></td>${STAGES.map(([, l]) => `<th scope="col">${l}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div></div>`;
  },

  async lidar() {
    const poster = await pic('lidar/wide_height.png', 1600);
    copyFileSync(join(rec, 'lidar/orbit_poster.png'), join(web, 'orbit_poster.png')); used.add('orbit_poster.png'); used.add('orbit_tower_hall.mp4');
    const WHAT = {
      height: 'Colored by height above the ground, from dark blue at 0 m to cream at 40 m and more.',
      class: 'Colored by what the laser hit: buildings orange, plants green, ground blue-gray.',
      strength: 'Colored by how strongly the light came back. Grass and white roofs throw back a lot, asphalt and leaves little.',
    };
    const set = {};
    for (const v of ['wide', 'top']) for (const [c, text] of Object.entries(WHAT)) set[`${v}_${c}`] = { src: (await pic(`lidar/${v}_${c}.png`, 2560)).src, text };
    const group = (name, options, on) => `<div role="group" aria-label="${name}">${options.map(([v, l]) => `<button type="button" data-group="${name}" data-value="${v}" aria-pressed="${v === on}">${l}</button>`).join('')}</div>`;
    return `<figure class="shot"><video data-auto src="web/orbit_tower_hall.mp4" poster="web/orbit_poster.png" width="1280" height="720" muted loop playsinline controls preload="none" style="width:100%;border-radius:6px"></video>
<figcaption>Once around Tower Hall, 62 m up: colored by height, then by what the laser hit, then by how strongly the light came back.</figcaption></figure>
<figure class="shot" data-set="${esc(JSON.stringify(set))}" data-picked="${esc(JSON.stringify({ view: 'top', color: 'height' }))}">
<div class="choices">${group('view', [['wide', 'From the south-west'], ['top', 'From above']], 'top')}${group('color', [['height', 'Height'], ['class', 'What it hit'], ['strength', 'Strength']], 'height')}</div>
${img({ ...poster, src: set.top_height.src }, WHAT.height)}<figcaption>${WHAT.height}</figcaption></figure>`;
  },

  async heightmaps() {
    const [surface, ground] = [await pic('heightmaps/surface_relief.png', 2200), await pic('heightmaps/ground_relief.png', 2200)];
    const maps = json(join(rec, 'heightmaps/maps.json'));
    const range = (k) => `black is ${maps[k].black} m, white is ${maps[k].white} m${k === 'ground' ? '' : ' and more'}`;
    return `<figure class="shot">${compare({ ...surface, label: 'Everything the laser hit' }, { ...ground, label: 'Bare ground' }, 60)}
<figcaption>Drag to the left to take away every building and tree. North is up; one pixel of the original is half a meter.</figcaption></figure>
<div class="pics n2">${await figure('heightmaps/height_relief.png', 'The difference between the two: how high everything stands above the ground', 1100)}
${await figure('heightmaps/height_depth.png', `The same as a plain depth map: ${range('height')} above the ground`, 1100)}
${await figure('heightmaps/surface_depth.png', `Depth map of the surface: ${range('surface')} above sea level`, 1100)}
${await figure('heightmaps/ground_depth.png', `Depth map of the bare ground: ${range('ground')} above sea level. The dark patches lie below street level, like the sunken terrace of the Boccardo Business Center`, 1100)}</div>`;
  },

  async passes() {
    const LAYERS = [['final', 'Full picture', 'What the player sees.'], ['light', 'Light', 'Only light and shadow, every surface the same white.'], ['color', 'Color', 'Only the colors of the materials, no light at all.'],
      ['normals', 'Directions', 'Which way each surface faces: green is up, the other colors are the points of the compass.'], ['depth', 'Depth', 'How far away everything is: near is white, far is black.'],
      ['wireframe', 'Wireframe', 'The triangles everything is made of.'], ['footprint', 'Footprint', 'The outlines from the map that the buildings grow out of.']];
    const p = points.at(-1);
    let rows = '', first = null;
    for (const id of views.passes) {
      const title = [...views.views, ...views.sameSpot].find((v) => v.id === id).title;
      const big = async (k) => pic(`${p.dir}/passes/${id}/${k}.png`, 1800);
      let cells = '';
      for (const [k, label, note] of LAYERS) {
        const t = { l: { ...(await big('final')), label: 'Full picture' }, r: { ...(await big(k === 'final' ? 'light' : k)), label: k === 'final' ? 'Light' : label }, note, x: k === 'final' ? 100 : 50 };
        const pressed = !first && k === 'depth';
        if (pressed) first = t;
        cells += `<td>${thumb(t, pressed)}${img(await pic(`${p.dir}/passes/${id}/${k}.png`, 360), `${title}: ${label}`)}</button></td>`;
      }
      rows += `<tr><th scope="row">${esc(id === 'tower-hall-air' ? 'From the air' : 'From the lawn')}</th>${cells}</tr>`;
    }
    return `<div class="viewer">${compare(first.l, first.r)}<div class="line"><p>${esc(first.note)}</p></div>
<div class="scroll"><table class="strip"><colgroup><col class="name">${'<col>'.repeat(LAYERS.length)}</colgroup><thead><tr><td></td>${LAYERS.map(([, l]) => `<th scope="col">${l}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div></div>`;
  },

  async checkpoints() {
    const [a, b] = [points[0], points.at(-1)];
    let cells = '', first = null;
    for (const [folder, list] of [['same-spot', views.sameSpot], ['views', views.views]]) for (const v of list) {
      const file = `${folder}/${v.id}.png`;
      if (!existsSync(join(rec, a.dir, file)) || !existsSync(join(rec, b.dir, file))) continue;
      const film = existsSync(join(rec, `timelapse/${v.id}.mp4`)) ? `film-${v.id}.mp4` : '';
      if (film) { copyFileSync(join(rec, `timelapse/${v.id}.mp4`), join(web, film)); used.add(film); }
      const t = { l: { ...(await pic(`${a.dir}/${file}`, 1800)), label: nameOf(a) }, r: { ...(await pic(`${b.dir}/${file}`, 1800)), label: nameOf(b) }, note: folder === 'same-spot' ? `${v.title}, from the air` : v.title, film: `web/${film}` };
      const pressed = v.id === 'king-library-air';
      if (pressed) first = t;
      cells += `${thumb(t, pressed)}${img(await pic(`${b.dir}/${file}`, 360), t.note)}<span>${esc(t.note)}</span></button>`;
    }
    return `<div class="viewer">${compare(first.l, first.r)}<video hidden controls muted playsinline preload="none" src="${first.film}" poster="${first.r.src}"></video>
<div class="line"><p>${esc(first.note)}</p><button type="button" class="plain">Play as a film</button></div><div class="thumbs">${cells}</div></div>
<p style="margin-top:26px">Moments so far: ${points.map((p) => esc(nameOf(p))).join('; ')}.${points.some((p) => p.broken?.length) ? ' At some moments the source code could not be built; then the last version that could stands in.' : ''}</p>`;
  },

  async lessons() {
    return `<ol class="lessons">${lessons.map((l) => `<li>${inline(l.text)}<a href="#${l.id}">${esc(l.title)}</a></li>`).join('')}</ol>`;
  },

  async numbers() {
    const [head, ...lines] = read(join(rec, 'raw/metrics.csv')).trim().split('\n').map((l) => l.trim().split(','));
    const rows = lines.map((l) => Object.fromEntries(head.map((h, i) => [h, l[i]]))).map((r) => ({ ...r, t: new Date(r.time.replace(' ', 'T')).getTime() }));
    const last = rows.at(-1), heights = json(join(rec, 'facts/heights.json'));
    const copies = Number(execFileSync('git', [`--git-dir=${join(rec, 'raw/history.git')}`, 'rev-list', '--count', 'HEAD'], { encoding: 'utf8' }));
    const tiles = [['71 million', 'laser points in the four tiles around campus'], [n(last.height_from_lidar), `buildings measured by the laser, of ${n(last.buildings_total)}`], [n(last.trees_total), 'trees with a position, a height and a kind'],
      [n(last.code_lines_total), 'lines of code, blank ones not counted'], [n(last.images_captured), 'pictures saved by the recorder'], [n(copies), 'copies of the whole source code']];
    const code = rows.map((r) => ({ t: r.t, v: +r.code_lines_total, more: `${plural(+r.files_changed, 'file')} changed since the copy before` }));
    return `<div class="tiles">${tiles.map(([v, l]) => `<div><b>${v}</b><span>${l}</span></div>`).join('')}</div><div class="charts">
${area('Lines of code', 'All agents together, blank lines not counted', 'lines', code, { t: new Date('2026-12-24T20:29:24').getTime(), text: 'more agents start' })}
${area('Pictures saved', 'Every version of every picture, except reference photos. The jump before 20:30 is mostly downloaded surface textures', 'pictures', rows.map((r) => ({ t: r.t, v: +r.images_captured })))}
${heights ? pairs(heights) : ''}
${bars(last)}</div>`;
  },
};

// ---------- charts: plain HTML, so they stay sharp and readable at any width ----------

const clock = (t) => { const d = new Date(t); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const table = (heads, body) => `<details><summary>The same as a table</summary><div class="scroll"><table><thead><tr>${heads.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;

function area(title, sub, unit, list, event) {
  const t0 = list[0].t, t1 = list.at(-1).t, top = Math.max(...list.map((p) => p.v));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * 10 ** Math.floor(Math.log10(top / 4))).find((s) => top / s <= 4.5), max = Math.ceil(top / step) * step;
  const X = (t) => +(((t - t0) / (t1 - t0)) * 100).toFixed(2), Y = (v) => +((v / max) * 100).toFixed(2);
  const minute = 60_000, every = [5, 10, 15, 30, 60, 120, 240, 720, 1440, 2880].map((m) => m * minute).find((m) => (t1 - t0) / m <= 5), days = t1 - t0 > 20 * 60 * minute;
  const shift = new Date(t0).getTimezoneOffset() * minute, ticks = [];
  for (let t = Math.ceil((t0 - shift) / every) * every + shift; t <= t1; t += every) ticks.push(t);
  const compact = (v) => (max >= 10_000 && v ? `${v / 1000}K` : n(v));
  const line = list.map((p, i) => `${i ? 'L' : 'M'}${X(p.t)} ${100 - Y(p.v)}`).join('');
  const data = list.map((p) => ({ x: X(p.t), y: Y(p.v), value: `${n(p.v)} ${unit}`, when: days ? new Date(p.t).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }) : clock(p.t), more: p.more }));
  return `<div class="chart"><h3>${title}</h3><p>${sub}</p>
<div class="plot" tabindex="0" role="img" aria-label="${title}: ${n(list[0].v)} at ${clock(t0)}, ${n(list.at(-1).v)} at ${clock(t1)}" data-points="${esc(JSON.stringify(data))}">
${Array.from({ length: Math.round(max / step) + 1 }, (_, i) => `<div class="g" style="bottom:${Y(i * step)}%"><span>${compact(i * step)}</span></div>`).join('')}
${ticks.map((t) => `<span class="t" style="left:${X(t)}%">${days ? new Date(t).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : clock(t)}</span>`).join('')}
<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path class="fill" d="${line}L100 100L0 100Z"/><path class="stroke" d="${line}"/></svg>
${event && event.t > t0 && event.t < t1 ? `<div class="event" style="left:${X(event.t)}%"><span>${event.text}</span></div>` : ''}
<div class="cross"></div><div class="dot" style="left:100%;bottom:${Y(list.at(-1).v)}%"></div><div class="end" style="left:100%;top:${100 - Y(list.at(-1).v)}%">${n(list.at(-1).v)}</div></div>
${table(['Time', unit[0].toUpperCase() + unit.slice(1)], list.map((p) => [clock(p.t), n(p.v)]))}</div>`;
}

function pairs(h) {
  const max = 100, rows = [...h.rows].sort((a, b) => Math.abs(b.laser - b.map) - Math.abs(a.laser - a.map));
  const grid = [0, 20, 40, 60, 80, 100].map((v) => `<u style="left:${v}%"></u>`).join('');
  return `<div class="chart whole"><h3>How tall is it?</h3><p>Highest point above the ground, in meters: what the map data said at the start, and what the laser measured</p>
<div class="legend"><span><i class="m"></i>Map</span><span><i class="z"></i>Laser</span></div><div class="pairs">
${rows.map((r) => { const [a, b] = [r.map, r.laser].sort((x, y) => x - y), d = r.laser - r.map;
    return `<div class="row" tabindex="0" data-tip="${esc(JSON.stringify([`${n(r.laser, 1)} m by laser`, `${n(r.map, 1)} m on the map`, ...(r.note ? [r.note] : [])]))}"><span>${esc(r.name)}</span><span class="track">${grid}<i style="left:${(a / max) * 100}%;width:${((b - a) / max) * 100}%"></i><b class="m" style="left:${(r.map / max) * 100}%"></b><b class="z" style="left:${(r.laser / max) * 100}%"></b></span><span class="d">${d > 0 ? '+' : '−'}${n(Math.abs(d), 1)}</span></div>`; }).join('')}
<div class="row axis"><span></span><span class="track">${[0, 20, 40, 60, 80, 100].map((v) => `<span style="left:${v}%">${v}</span>`).join('')}</span><span class="d">change, m</span></div></div>
${table(['Building', 'Map, m', 'Laser, m', 'Note'], rows.map((r) => [esc(r.name), n(r.map, 1), n(r.laser, 1), esc(r.note)]))}</div>`;
}

const TRACKS = { lead: 'Shared rules and tools', geodata: 'Map and laser data', app_shell: 'The app', facade_kit: 'Building kit', nature_and_ground: 'Ground and plants', references: 'Reference search', recorder: 'Recorder', tower_hall: 'Tower Hall',
  other_landmarks_one_agent_each: 'Other landmarks', building_specs: 'Building notes', light: 'Light', backdrop: 'Hills and skyline', streaming_and_performance: 'Loading and speed', ride: 'Ride', game_prototypes_one_agent_each: 'Game prototypes', qa: 'Testing',
  trees: 'Trees', sound: 'Sound', menus_and_hud: 'Menus', interiors: 'Interiors', nav_roads_walkways_doors_as_data: 'Roads and doors', other: 'Everything else' };
function bars(last) {
  const rows = Object.keys(last).filter((k) => k.endsWith('_code_lines') && +last[k] > 0).map((k) => k.slice(0, -11)).map((k) => ({ name: TRACKS[k] ?? k.replace(/_/g, ' '), lines: +last[`${k}_code_lines`], files: +last[`${k}_files`] })).sort((a, b) => b.lines - a.lines);
  const max = rows[0].lines;
  return `<div class="chart whole"><h3>Who wrote what</h3><p>Lines of code per part of the project at ${last.time.slice(11, 16)}. Data and models don't count as code</p><div class="bars">
${rows.map((r) => `<div class="row"><span class="n">${esc(r.name)}</span><span class="b" data-tip="${esc(JSON.stringify([`${n(r.lines)} lines`, `${plural(r.files, 'file')} in all, code or not`]))}"><i style="width:${(r.lines / max) * 82}%"></i>${n(r.lines)}</span></div>`).join('')}</div>
${table(['Part', 'Lines of code', 'Files'], rows.map((r) => [esc(r.name), n(r.lines), n(r.files)]))}</div>`;
}

// ---------- the journal ----------

const PICTURE = /!\[([^\]]*)\]\(([^)\s]+)(?: "crop (\d+ \d+ \d+ \d+)")?\)/g;
const chunks = read(join(rec, 'journal.md')).replace(/\r/g, '').trim().split(/\n{2,}/);
const lessons = [], sections = [];
let title = '', intro = [], section = null, entry = null;
const cut = (s) => { const m = /^([^,.]+)[,.]\s*(.*)$/s.exec(s); return m ? [m[1], m[2].replace(/\.$/, '')] : [s, '']; };
const sentence = (s) => s[0].toUpperCase() + s.slice(1) + '.';

for (const c of chunks) {
  let m;
  const out = (html) => (entry ? entry.html : section ? section.html : intro).push(html);
  if ((m = /^# (.+)/.exec(c))) title = m[1];
  else if ((m = /^## (.+)/.exec(c))) { section = { title: m[1], id: slug(m[1]), html: [], entries: [] }; sections.push(section); entry = null; }
  else if ((m = /^### (about )?(\d\d:\d\d) \| (.+)/.exec(c))) { entry = { about: !!m[1], time: m[2], title: m[3], id: slug(`${m[2]}-${m[3]}`), html: [] }; section.entries.push(entry); }
  else if ((m = /^<!-- show: ([\w-]+) -->$/.exec(c))) { if (!show[m[1]]) throw new Error(`journal.md asks for "${m[1]}", which this script can't show`); out({ show: m[1] }); }
  else if ((m = /^\*\*Lesson\.\*\* ([\s\S]+)/.exec(c))) { lessons.push({ text: m[1], id: entry.id, title: entry.title }); out(`<p class="lesson"><b>Lesson</b>${inline(m[1])}</p>`); }
  else if ((m = /^\*(Evidence: [\s\S]+)\*$/.exec(c))) out(`<p class="evidence">${inline(m[1])}</p>`);
  else if (c.split('\n').every((l) => l.startsWith('- '))) out(`<ul>${c.split('\n').map((l) => `<li>${inline(l.slice(2))}</li>`).join('')}</ul>`);
  else if (c.startsWith('![')) {
    const found = [...c.matchAll(PICTURE)].map(([, text, path, crop]) => ({ text, path, crop: crop?.split(' ').map(Number) }));
    if (found.length !== c.split('![').length - 1) throw new Error(`can't read this picture line: ${c}`);
    if (c.includes(' → ')) {
      const [[la, ta], [lb, tb]] = found.map((f) => cut(f.text));
      const [a, b] = [await pic(found[0].path, 1800), await pic(found[1].path, 1800)];
      const text = ta && tb ? `Left: ${ta}. Right: ${tb}.` : ta || tb ? sentence(ta || tb) : '';
      out(`<figure class="pics">${compare({ ...a, label: la }, { ...b, label: lb })}<figcaption>${inline(text)}</figcaption></figure>`);
    } else out(`<div class="pics n${Math.min(3, found.length)}">${(await Promise.all(found.map((f) => figure(f.path, f.text, found.length > 1 ? 1000 : 1600, f.crop)))).join('\n')}</div>`);
  } else out(`<p>${inline(c.replace(/\n/g, ' '))}</p>`);
}

const fill = async (list) => (await Promise.all(list.map((h) => (typeof h === 'string' ? h : show[h.show]())))).join('\n');
const timeline = sections.filter((s) => s.entries.length);
const nav = [];
let body = '', open = false;
for (const s of sections) {
  if (s.entries.length && !open) { body += '<div class="timeline">'; open = true; nav.push([s.id, 'Timeline']); }
  if (!s.entries.length && open) { body += '</div>'; open = false; }
  if (!s.entries.length) nav.push([s.id, { 'What the laser saw': 'Laser', 'Take the buildings away': 'Ground', 'How the game draws a picture': 'Layers', 'The campus, growing': 'Growing', 'In numbers': 'Numbers', 'What it taught us so far': 'Lessons', "What this record can't show": 'Gaps' }[s.title] ?? s.title]);
  body += `<section id="${s.id}"><h2>${esc(s.title)}</h2>${await fill(s.html)}`;
  for (const e of s.entries) body += `<article class="entry" id="${e.id}"><time>${e.about ? '<small>about</small>' : ''}${e.time}</time><div><h3>${esc(e.title)}</h3>${await fill(e.html)}</div></article>`;
  body += '</section>\n';
}
if (open) body += '</div>';

const hero = await pic('lidar/wide_height.png', 2560), built = new Date();
const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(title)}</title>
<style>
${read(join(here, 'page/style.css'))}</style></head><body>
<header class="top"><h1>${esc(title)}</h1>${intro.join('\n')}</header>
<div class="hero">${img(hero, 'The main campus in 71 million laser points, colored by height, the city around it dimmed', 'fetchpriority="high"')}</div>
<nav aria-label="Parts of this page"><div>${nav.map(([id, l]) => `<a href="#${id}">${esc(l)}</a>`).join('')}</div></nav>
<main>${body}</main>
<footer><p>Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. Lidar: USGS 3D Elevation Program, Santa Clara County 2020, public domain. Aerial pictures of the city: USGS (NAIP, Landsat), public domain. Kinds of street trees: City of San José tree inventory, CC BY. Textures: Poly Haven and ambientCG, CC0.</p>
<p>Unofficial student project. Not affiliated with San José State University.</p>
<p>Page built on ${built.toLocaleDateString('en-US', { day: 'numeric', month: 'long', year: 'numeric' })} at ${clock(built.getTime())}. The campus is still growing, and so is this page.</p></footer>
<dialog aria-label="Large picture"><img alt=""><p></p></dialog><div id="tip" role="status"></div>
<script>
${read(join(here, 'page/page.js'))}</script></body></html>
`;

// ---------- nothing private, nothing missing ----------

const account = existsSync(join(root, '.git/config')) ? /[:/]([\w-]+)\/[\w.-]+?(\.git)?\s/.exec(read(join(root, '.git/config')).match(/url\s*=.*\s/)?.[0] ?? '')?.[1] : '';
const visible = html.toLowerCase();
const bad = [userInfo().username, basename(homedir()), hostname(), account].filter((w) => w && w.length > 2 && visible.includes(w.toLowerCase()));
if (/[a-z]:[\\/]users/i.test(html) || /[\w.+-]+@[\w-]+\.\w{2,}/.test(html) || /onedrive/i.test(html)) bad.push('a path or an address');
if (bad.length) { console.error(`not written: the page contains ${bad.length} private detail(s): a user, PC or account name, a path or an address`); process.exit(1); }
for (const [, f] of html.matchAll(/["(](web\/[^"')]+)["')]/g)) if (!existsSync(join(rec, f))) { console.error(`not written: ${f} is missing`); process.exit(1); }

writeFileSync(join(rec, 'index.html'), html);
for (const f of readdirSync(web)) if (!used.has(f)) rmSync(join(web, f));
const size = readdirSync(web).reduce((a, f) => a + statSync(join(web, f)).size, 0);
console.log(`making-of/index.html  ${(html.length / 1024).toFixed(0)} KB, ${sections.length} sections, ${timeline.reduce((a, s) => a + s.entries.length, 0)} entries; web/ ${used.size} files, ${(size / 1e6).toFixed(0)} MB`);
