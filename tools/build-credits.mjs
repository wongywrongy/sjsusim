#!/usr/bin/env node
// Builds CREDITS.md from the per-track files in credits/*.md, and checks that everything that ships has a credit.
//
//   npm run credits                          write CREDITS.md, then list what is missing, by track
//   node tools/build-credits.mjs --check     only check, write nothing
//   node tools/build-credits.mjs --all       list every file instead of the first few per track
//   node tools/build-credits.mjs --root DIR  use another folder as the repo (for tests)
//
// Exit codes: 0 everything is credited, 1 something is missing or wrong (CREDITS.md is written anyway), 2 usage.
//
// HOW TO WRITE A CREDIT, in credits/<your-track>.md. File names go in `backticks` and start with public/ :
//
//   | Files                                      | Name          | Author       | License | URL                                    |
//   |--------------------------------------------|---------------|--------------|---------|----------------------------------------|
//   | `public/textures/facade/brick_*.jpg`       | Brick Wall 006| Jan Burghardt| CC0 1.0 | https://polyhaven.com/a/brick_wall_006 |
//
//   - `public/models/ride/bike.glb`: our own model, made in Blender by `blender/ride/build_bike.py`.
//
//   - Third-party work needs a license and a URL, in the same table row (or the same paragraph or list item).
//   - Our own work needs the words "our own", "original model" or "made for this project" instead, or "ours" as its license.
//   - A row with "see `credits/other.md`" in place of a URL is a pointer. The credit itself has to be in that other file.
//   - Every model needs its own line. Naming `x.glb` also covers x_lod0.glb, x_lod1.glb and so on.
//   - `*` stands for anything inside one folder, `folder/` for the files directly in it, `folder/**` for all below it.
//   - Under a heading that names a folder, bare file names are looked up in that folder. Rows that name no file at all
//     count for everything the heading names: "## `public/audio/city.mp3`" and then a table of its recordings.
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// ---------- rules ----------

/** A file in one of these folders of public/ must have a credit. Anything else in public/ only gets a reminder. */
const MUST = ['audio', 'data', 'models', 'textures'];

/** Whose file is it, and where does the credit go? First match wins. From the ownership table in CLAUDE.md. */
const OWNERS = [
  [/^models\/landmarks\/tower_hall/, 'Tower Hall', 'landmarks.md'],
  [/^models\/landmarks\/garage_/, 'Landmark parking_garages', 'landmark-parking_garages.md'],
  [/^models\/landmarks\/(statue|king_library|student_union|event_center|campus_village|clark_hall|rec_center|campus_props|city_hall|business_tower|dining_commons)/, (m) => `Landmark ${m[1]}`, (m) => `landmark-${m[1]}.md`],
  [/^models\/landmarks\/([^/]+?)(?:_lod\d+)?(?:\.\w+$|\/)/, (m) => `Landmark ${m[1]}`, (m) => `landmark-${m[1]}.md`], // a new one, see docs/ADD_A_BUILDING.md
  [/^(?:models|data)\/interiors\/(king_library|morris_dailey|event_center|rec_center)/, (m) => `Interior ${m[1]}`, (m) => `interior-${m[1]}.md`],
  [/^(models|data)\/interiors\//, 'Interiors', 'interiors.md'],
  [/^(models|textures|data)\/people\//, 'People', 'people.md'],
  [/^(models|textures)\/streets\//, 'Streets', 'streets.md'],
  [/^(models|textures)\/nature\/plants\/|^data\/plants/, 'Planting', 'nature-plants.md'],
  [/^(models|textures)\/nature\/trees\//, 'Trees', 'nature-trees.md'],
  [/^(models|textures)\/nature\//, 'Nature and ground', 'nature.md'],
  [/^models\/ride\//, 'Ride', 'ride.md'],
  [/^textures\/facade\//, 'Facade kit', 'facade.md'],
  [/^textures\/surfaces\//, 'Surfaces', 'surfaces.md'],
  [/^(textures\/city|data\/city_photo)\//, 'City photos', 'city.md'],
  [/^models\/gpu\//, 'Streaming and performance', 'perf.md'],
  [/^textures\/light\//, 'Light', 'light.md'],
  [/^audio\//, 'Sound', 'audio.md'],
  [/^data\/backdrop\//, 'Backdrop', 'backdrop.md'],
  [/^data\/nav\//, 'Nav', 'nav.md'],
  [/^data\/tiles\//, 'Streaming and performance', 'perf.md'],
  [/^data\/[^/]+$/, 'Geodata', 'geodata.md'],
  [/^ui\//, 'Menus and HUD', 'ui.md'],
];

/**
 * The data sets the world is built from, checked on the publishers' own pages on 2026-12-24. They open CREDITS.md, and a
 * credits file that names one of them has to agree with the license and the address given here.
 */
const SOURCES = {
  osm: {
    name: 'OpenStreetMap', is: /openstreetmap/i, license: 'Open Database License (ODbL) 1.0', licenseIs: /\bODbL\b|open database licen[sc]e/i,
    url: 'https://www.openstreetmap.org/copyright', urlIs: /openstreetmap\.org\/copyright/i, credit: '© OpenStreetMap contributors',
    use: 'Building outlines, names, roads, paths, lawns, street furniture, and the city around the campus. The map files made from it stay under the same license.',
  },
  lidar: {
    name: 'USGS 3DEP lidar, project CA_SantaClaraCounty_2020_A20 (flown in 2020)', is: /lidar/i, license: 'Public domain', licenseIs: /public domain/i,
    url: 'https://www.usgs.gov/3d-elevation-program', urlIs: /(usgs|nationalmap)\.gov/i, credit: 'U.S. Geological Survey, National Geospatial Program',
    use: 'Ground, building heights, roof shapes, trees, the place of the statue.',
  },
  elevation: {
    name: 'USGS 3DEP bare-earth elevation', is: /3DEP|elevation/i, license: 'Public domain', licenseIs: /public domain/i,
    url: 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer', urlIs: /(usgs|nationalmap)\.gov/i, credit: 'U.S. Geological Survey, National Geospatial Program',
    use: 'Ground of the surrounding city and the hills on the horizon.',
  },
  imagery: {
    name: 'USGS Imagery Only, The National Map (mostly USDA NAIP aerial photos)', is: /imagery|NAIP|aerial/i, license: 'Public domain', licenseIs: /public domain/i,
    url: 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer', urlIs: /(usgs|nationalmap)\.gov/i, credit: 'USDA and U.S. Geological Survey, The National Map',
    use: 'Colors of the ground, the hills and the roofs around the campus, and where trees stand there.',
  },
  naip: {
    name: 'USDA NAIP aerial photos of May 2022, from The National Map', is: /NAIP/i, license: 'Public domain', licenseIs: /public domain/i,
    url: 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer', urlIs: /(usgs|nationalmap)\.gov/i, credit: 'USDA and U.S. Geological Survey, The National Map',
    use: 'Looked at to check street lanes and to judge roof colors. No picture of it is in the game.',
  },
  streetTrees: {
    name: 'Street Tree, City of San José Open Data', is: /street[- ]tree/i, license: 'CC BY', licenseIs: /\bCC[- ]BY\b(?![- ](NC|ND|SA))/i,
    url: 'https://data.sanjoseca.gov/dataset/street-tree', urlIs: /data\.sanjoseca\.gov/i, credit: 'City of San José',
    use: 'Places and species of street trees. We changed it: empty sites left out, positions shifted, sizes filled in.',
  },
};

/** Raw downloads in data/raw/ (and the lidar list), the source each comes from, and the credits file that has to say so. */
const RAW = [
  [/^raw\/(buildings|ways|areas|points|building_relations)\.json$/, 'osm', 'geodata.md'],
  [/^lidar_tiles\.txt$/, 'lidar', 'geodata.md'],
  [/^raw\/sanjose_street_trees\./, 'streetTrees', 'geodata.md'],
  [/^raw\/backdrop_osm\./, 'osm', 'backdrop.md'],
  [/^raw\/backdrop_dem_/, 'elevation', 'backdrop.md'],
  [/^raw\/backdrop_imagery_/, 'imagery', 'backdrop.md'],
  [/^raw\/backdrop_street_trees\./, 'streetTrees', 'backdrop.md'],
  [/^raw\/nav_osm\./, 'osm', 'nav.md'],
  [/^raw\/nav_ortho\./, 'naip', 'nav.md'],
];

const OWN = /\bour own\b|\bown work\b|\boriginal (model|work|texture|sound)s?\b|\bmade (here|by us|for this project|in this project)\b/i;
const OURS = /^(ours|our own|project licen[sc]e)\b/i; // in a License column
const FREE = /\bCC0\b|\bpublic domain\b/i;
const LICENSE = /\bCC0\b|\bpublic domain\b|\bODbL\b|open database licen[sc]e|\bCC[- ]BY(-[A-Z]{2})*\b|\bMIT\b|\bApache\b|\bBSD\b|\bBSL\b|\bISC\b|\bOFL\b|open font licen[sc]e|\bSTIX font licen[sc]e\b|\bbitstream vera\b/i;
/** Not for anything that ships. */
const FORBIDDEN = /\bCC[- ]BY[- ](NC|ND|SA[- ]NC|NC[- ]SA)\b|non-?commercial|no derivatives|all rights reserved/i;
const NOTHING = /^(|[-–—?.]+|tbd|todo|unknown|none|n\/a)$/i;
const URL_RE = /https?:\/\/[^\s|)>]+/i;

// ---------- read one credits file ----------

const cells = (line) => line.trim().replace(/\\\|/g, '\0').replace(/^\||\|$/g, '').split('|').map((c) => c.replace(/\0/g, '|').trim());
const ticked = (text) => [...text.matchAll(/`([^`]+)`/g)].map((m) => m[1].trim());

/** -> [{ line, heads, kind: 'row' | 'text', text, cells?, head?, section }]. Code blocks and HTML comments don't count. */
function readBlocks(md) {
  const out = [];
  const heads = []; // [{ level, text }], the headings above this place
  let section = { text: '' };
  let lines = [];
  let start = 0;
  let code = false;
  const flush = () => {
    if (!lines.length) return;
    const base = { heads: [...heads], section };
    if (lines[0].includes('|') && /^[\s:|-]*-{3}[\s:|-]*$/.test(lines[1] ?? '')) {
      const head = cells(lines[0]);
      lines.slice(2).forEach((l, i) => out.push({ ...base, line: start + 2 + i, kind: 'row', text: l, cells: cells(l), head }));
    } else {
      const isList = /^\s*([-*]|\d+\.) /.test(lines[0]);
      let at = start;
      for (const item of isList ? lines.join('\n').split(/\n(?=\s*(?:[-*]|\d+\.) )/) : [lines.join('\n')]) {
        out.push({ ...base, line: at, kind: 'text', text: item.replace(/\s*\n\s*/g, ' ').trim() });
        at += item.split('\n').length;
      }
      section.text += ` ${lines.join(' ')}`;
    }
    lines = [];
  };
  const clean = md.replace(/\r/g, '').replace(/<!--[^]*?-->/g, (c) => c.replace(/[^\n]/g, ''));
  clean.split('\n').forEach((line, i) => {
    const fence = /^\s*```/.test(line);
    const head = code ? null : /^(#{1,6}) +(.*)/.exec(line);
    if (fence || head || !line.trim()) flush();
    if (fence) code = !code;
    else if (head) {
      while (heads.length && heads.at(-1).level >= head[1].length) heads.pop();
      heads.push({ level: head[1].length, text: head[2] });
      section = { text: '' };
    } else if (!code && line.trim()) {
      if (!lines.length) start = i + 1;
      lines.push(line);
    }
  });
  flush();
  return out;
}

/** Every file below a folder, as sorted paths with forward slashes. */
function walk(dir, prefix = '') {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true })
    .filter((e) => !e.name.startsWith('.') && e.name !== 'Thumbs.db')
    .flatMap((e) => (e.isDirectory() ? walk(join(dir, e.name), `${prefix}${e.name}/`) : [`${prefix}${e.name}`]))
    .sort();
}

// ---------- the check ----------

/** Checks the repo in `root` and, unless `onlyCheck`, writes its CREDITS.md. -> exit code: 0 all credited, 1 something is missing or wrong. */
export function buildCredits({ root, onlyCheck = false, showAll = false }, say = console.log, complain = console.error) {
  // ---------- which files does a name in backticks stand for? ----------

  const shipped = walk(join(root, 'public'));

  const patterns = new Map();
  function filesFor(name) {
    if (!patterns.has(name)) {
      const re = new RegExp(`^${(name.endsWith('/') ? `${name}*` : name).replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*\*\/?/g, '\0').replace(/\*/g, '[^/]*').replace(/\0/g, '.*')}$`);
      patterns.set(name, shipped.filter((f) => re.test(f)));
    }
    return patterns.get(name);
  }
  /** "folder/", "folder/**" and "*.glb" say where a file is, not which one it is. */
  const vague = (name) => name.endsWith('/') || name.includes('**') || /^\*/.test(name.split('/').at(-1)) || /^.?\*/.test(name.split('/').at(-1));
  const isPath = (t) => !/[<>\s]/.test(t) && !/^https?:/.test(t);
  const folderOf = (name) => name.slice(0, name.lastIndexOf('/') + 1);

  /** The public/ names in a text; bare names are tried in `folders`. -> [{ name, files }] */
  function namesIn(text, folders) {
    const out = [];
    let last = null;
    for (const t of ticked(text).filter(isPath)) {
      if (t === 'public/') continue; // "everything", which is no credit
      if (t.startsWith('public/')) {
        const name = t.slice(7);
        last = folderOf(name);
        out.push({ name, files: filesFor(name) });
        continue;
      }
      if (t.includes('/')) continue; // another place in the repo
      const hit = [last, ...folders].filter((f) => f !== null).map((f) => ({ name: f + t, files: filesFor(f + t) })).find((n) => n.files.length);
      if (hit) out.push(hit);
    }
    return out;
  }

  // ---------- check every credit ----------

  const problems = []; // { where, text }: a credit that is wrong
  const notes = []; // worth knowing, not a failure
  const covered = new Map(); // file -> 'file' | 'folder'
  const hints = new Map(); // file -> why a sentence that names it does not count
  const rows = new Map(); // credits file -> [{ text, license, url }]

  const stem = (f) => f.replace(/(_lod\d+)?\.(glb|gltf)$/i, '');
  const isModel = (f) => /\.(glb|gltf)$/i.test(f);
  function cover(names) {
    for (const { name, files } of names) {
      for (const f of files) {
        if (vague(name)) {
          if (!covered.has(f)) covered.set(f, 'folder');
          continue;
        }
        covered.set(f, 'file');
        if (isModel(f)) for (const g of shipped) if (isModel(g) && stem(g) === stem(f)) covered.set(g, 'file');
      }
    }
  }

  const fragments = readdirSync(join(root, 'credits')).filter((f) => f.endsWith('.md')).sort();
  for (const file of fragments) {
    const list = [];
    rows.set(file, list);
    for (const b of readBlocks(readFileSync(join(root, 'credits', file), 'utf8'))) {
      const where = `credits/${file}:${b.line}`;
      const headNames = b.heads.map((h) => namesIn(h.text, [])).filter((n) => n.length).at(-1) ?? [];
      const own = namesIn(b.text, headNames.map((n) => folderOf(n.name)));
      for (const n of own) if (!n.files.length) notes.push(`${where} names public/${n.name}, which does not exist`);
      const names = own.length ? own : headNames;
      const files = names.flatMap((n) => n.files);
      const isOwn = OWN.test(b.text);
      const url = URL_RE.exec(b.text)?.[0] ?? (/\bsee (below|above)\b/i.test(b.text) ? URL_RE.exec(b.section.text)?.[0] : undefined);

      if (b.kind === 'text') {
        const license = LICENSE.exec(b.text)?.[0];
        if (license && url) list.push({ text: b.text, license: b.text, url });
        if (isOwn && !(license && !url && !own.length)) cover(own.length ? own : headNames);
        else if (license && url && own.length) {
          if (FORBIDDEN.test(b.text)) problems.push({ where, text: `${names.map((n) => `public/${n.name}`).join(', ')}: this license does not allow use in the game` });
          cover(own);
        } else if (own.length && license) for (const f of files) hints.set(f, `${where} names it with a license but without a URL`);
        continue;
      }

      // A table row. It is a credit if its table is about licenses, or if it stands for files that ship and has a link.
      // A table of links alone (pages looked at, papers read) is not one.
      const licenseAt = b.head.findIndex((h) => /^licen[sc]e/i.test(h));
      const isCredit = licenseAt >= 0 || (files.length > 0 && b.head.some((h) => /^(url|source|link)s?$/i.test(h)));
      if (!isCredit && !(own.length && isOwn)) continue;
      const what = b.cells.find((c) => c && !/^`[^`]*`(, *`[^`]*`)*$/.test(c)) ?? b.cells[0];
      const label = `"${(what ?? '').replace(/\[([^\]]+)\]\([^)]*\)/g, '$1').slice(0, 70)}"`;
      const licenseCell = licenseAt >= 0 ? b.cells[licenseAt] ?? '' : '';
      if (OURS.test(licenseCell) || (isOwn && NOTHING.test(licenseCell))) {
        cover(names);
        continue;
      }
      if (!url && ticked(b.text).some((t) => /^credits\/[^/]+\.md$/.test(t) && t !== `credits/${file}` && fragments.includes(t.slice(8)))) continue; // a pointer: no credit, no fault
      // Without a License column the text above the table may give one license for all rows.
      const license = licenseAt >= 0 ? b.cells[licenseAt] ?? '' : LICENSE.exec(b.text)?.[0] ?? LICENSE.exec(b.section.text)?.[0] ?? '';
      let good = true;
      const bad = (text) => {
        problems.push({ where, text: `${label} ${text}` });
        good = false;
      };
      if (NOTHING.test(license)) bad('has no license');
      else if (FORBIDDEN.test(license) && files.length) bad(`is under "${license}", which does not allow use in the game`);
      else if (!LICENSE.test(license) && !OWN.test(license) && !/all rights reserved/i.test(license)) {
        const unknown = `has a license this script does not know: "${license}"`;
        // Fine for something only our tests or tools read, which the row says by naming nothing but such files.
        const paths = ticked(b.text).filter((t) => isPath(t) && t.includes('/'));
        if (paths.length && !paths.some((t) => /^(public|data)\//.test(t))) notes.push(`${where} ${label} ${unknown}. It names no file that ships`);
        else bad(unknown);
      }
      if (!url && !isOwn) bad('has no URL');
      if (good && files.some((f) => /^(audio|models|textures)\//.test(f)) && !FREE.test(license) && !OWN.test(b.text)) notes.push(`${where} ${label} is "${license}". Textures, models and sounds must be CC0 or public domain unless the lead agreed`);
      list.push({ text: b.text, license, url: b.text });
      if (good) cover(names);
    }
  }

  // ---------- the data sets ----------

  const rawFiles = [...walk(join(root, 'data', 'raw')).map((f) => `raw/${f}`), ...(existsSync(join(root, 'data', 'lidar_tiles.txt')) ? ['lidar_tiles.txt'] : [])];
  const needed = new Map(); // "file source" -> { file, source, raw: [] }
  for (const f of rawFiles) {
    const rule = RAW.find(([re]) => re.test(f));
    if (rule) {
      const key = `${rule[2]} ${rule[1]}`;
      (needed.get(key) ?? needed.set(key, { file: rule[2], source: SOURCES[rule[1]], raw: [] }).get(key)).raw.push(`data/${f}`);
    } else if (![...rows.values()].flat().some((r) => r.text.includes(f.split('/').at(-1)))) {
      problems.push({ where: `data/${f}`, text: 'is a raw download that no credit names (table row or list item with its file name, license and URL)' });
    }
  }
  for (const { file, source, raw } of needed.values()) {
    const same = (rows.get(file) ?? []).filter((r) => source.is.test(r.text));
    if (same.some((r) => source.licenseIs.test(r.license) && source.urlIs.test(r.url))) continue;
    const about = `${source.name}: license "${source.license}", ${source.url} (read from ${raw.slice(0, 2).join(', ')}${raw.length > 2 ? ` and ${raw.length - 2} more` : ''})`;
    problems.push({ where: `credits/${file}`, text: same.length ? `has the wrong license or address for a data set. It should be ${about}` : `does not credit a data set it uses. Add ${about}` });
  }

  // ---------- files without a credit ----------

  const pick = (v, m) => (typeof v === 'function' ? v(m) : v);
  function ownerOf(f) {
    for (const [re, track, file] of OWNERS) {
      const m = re.exec(f);
      if (m) return { track: pick(track, m), file: pick(file, m) };
    }
    return { track: 'Nobody (see the ownership table in CLAUDE.md)', file: '?.md' };
  }
  /** models/gpu/ holds copies of the models with other textures (tools/assets/gpu-models.mjs): the credit of the model counts for its copy. */
  const gpuCopy = (f) => f === 'models/gpu/index.json' || (f.startsWith('models/gpu/') && shipped.includes(`models/${f.slice(11)}`));
  const missing = new Map(); // track -> { file, files, byFolder, hints }
  const optional = [];
  for (const f of shipped) {
    if (gpuCopy(f)) continue;
    const how = covered.get(f);
    if (how === 'file' || (how === 'folder' && !isModel(f))) continue;
    if (!MUST.includes(f.split('/')[0])) {
      optional.push(f);
      continue;
    }
    const { track, file } = ownerOf(f);
    const m = missing.get(track) ?? missing.set(track, { file, files: [], unnamed: 0, hints: new Set() }).get(track);
    m.files.push(f);
    if (how === 'folder') m.unnamed++;
    if (hints.has(f)) m.hints.add(hints.get(f));
  }
  const nMissing = [...missing.values()].reduce((n, m) => n + m.files.length, 0);
  const nChecked = shipped.filter((f) => MUST.includes(f.split('/')[0]) && !gpuCopy(f)).length;

  // ---------- CREDITS.md ----------

  /** One heading level deeper, except in code blocks. */
  function deeper(md) {
    let code = false;
    return md.split('\n').map((l) => {
      if (/^\s*```/.test(l)) code = !code;
      return code ? l : l.replace(/^(#{1,5}) /, '#$1 ');
    }).join('\n');
  }
  if (!onlyCheck) {
    const used = Object.values(SOURCES).filter((s) => [...needed.values()].some((n) => n.source === s));
    const out = [
      '# Credits',
      '',
      'Every data set, model, texture and sound in the game, with its license and source.',
      'Generated by `npm run credits` from `credits/*.md`. Edit those files, not this one.',
      '',
      'This is an unofficial student project. It is not affiliated with or endorsed by San José State University.',
      '',
    ];
    if (missing.size || problems.length) {
      out.push(`**Not complete yet:** ${nMissing} of ${nChecked} shipped files have no credit${missing.size ? ` (${[...missing.keys()].sort().join(', ')})` : ''}, and ${problems.length} credits need a fix. \`npm run credits\` lists them.`, '');
    }
    if (used.length) {
      out.push(
        '## Map and survey data',
        '',
        '| Source | Credit | Used for | License | URL |',
        '|---|---|---|---|---|',
        ...used.map((s) => `| ${s.name} | ${s.credit} | ${s.use} | ${s.license} | ${s.url} |`),
        '',
        'Map services and data available from U.S. Geological Survey, National Geospatial Program.',
        'Nothing was taken from Google Maps, Street View or Google 3D Tiles.',
        '',
      );
    }
    const first = (f) => (f === 'geodata.md' ? 0 : f === 'app.md' ? 2 : 1); // map data first, program code last, as in the game
    for (const f of [...fragments].sort((a, b) => first(a) - first(b))) out.push(deeper(readFileSync(join(root, 'credits', f), 'utf8').replace(/\r/g, '').trim()), '');
    writeFileSync(join(root, 'CREDITS.md'), out.join('\n').replace(/\n{3,}/g, '\n\n'));
    say(`[credits] CREDITS.md written from ${fragments.length} files in credits/`);
  }

  // ---------- report ----------

  if (notes.length) say(`\n[credits] worth a look, not a failure:\n${notes.map((n) => `  - ${n}`).join('\n')}`);
  if (optional.length) say(`\n[credits] outside those folders, and in no credit either (not a failure): ${optional.length} files, such as ${optional.slice(0, 3).join(', ')}`);

  if (!missing.size && !problems.length) {
    say(`\n[credits] ok: all ${nChecked} files in public/{${MUST.join(',')}} have a credit`);
    return 0;
  }
  /** a_1.ktx2, a_2.ktx2, b.glb -> a few names, or all of them. */
  const some = (files) => (showAll || files.length <= 6 ? files : [...files.slice(0, 5), `... and ${files.length - 5} more (--all lists them)`]);
  if (missing.size) {
    complain(`\n[credits] FAILED: ${nMissing} of ${nChecked} shipped files have no credit`);
    for (const [track, m] of [...missing].sort((a, b) => a[0].localeCompare(b[0]))) {
      const exists = fragments.includes(m.file);
      complain(`\n  ${track}: ${m.files.length} files. Add them to credits/${m.file}${exists ? '' : ' (this file does not exist yet)'}`);
      if (m.unnamed) complain(`    ${m.unnamed} of these models are covered only by their folder. Each model needs a line of its own.`);
      for (const h of m.hints) complain(`    ${h}`);
      for (const f of some(m.files)) complain(`    ${f.startsWith('...') ? f : `public/${f}`}`);
    }
  }
  if (problems.length) {
    complain(`\n[credits] FAILED: ${problems.length} credits need a fix`);
    for (const p of problems) complain(`  - ${p.where}: ${p.text}`);
  }
  complain('\nHow to write a credit: see the top of tools/build-credits.mjs');
  return 1;
}

// ---------- command line ----------

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const usage = (why) => {
    console.error(`${why}\nusage: node tools/build-credits.mjs [--check] [--all] [--root DIR]`);
    process.exit(2);
  };
  const options = { root: join(dirname(fileURLToPath(import.meta.url)), '..') };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--check') options.onlyCheck = true;
    else if (args[i] === '--all') options.showAll = true;
    else if (args[i] === '--root' && args[i + 1]) options.root = resolve(args[++i]);
    else usage(`unknown or incomplete option: ${args[i]}`);
  }
  if (!existsSync(join(options.root, 'credits'))) usage(`there is no credits/ folder in ${options.root}`);
  process.exit(buildCredits(options));
}
