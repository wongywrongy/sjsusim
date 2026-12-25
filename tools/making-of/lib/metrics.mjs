// The numbers over time: code per track, what the game data holds, download size. One CSV row per call.
import { existsSync, readdirSync, readFileSync, renameSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const CODE = /\.(ts|tsx|js|mjs|cjs|py|html|css|glsl|vert|frag|wgsl|bat|sh|ps1)$/i;
const SKIP_DIRS = new Set(['.git', 'node_modules', '__pycache__']);
// Only at the top level: tools/making-of/ and labs/making-of/ do count.
const SKIP_PATHS = new Set(['.venv', '.tmp', 'dist', 'refs', 'making-of', 'shots', 'data/lidar', 'data/cache', 'data/build']);

// Used if the table in CLAUDE.md can't be read.
const FALLBACK = {
  lead: ['shared/', 'tools/lock-run.mjs', 'tools/blender.mjs', 'data/overrides/'],
  geodata: ['pipeline/', 'data/', 'public/data/'],
  app_shell: ['src/app/', 'src/player/', 'index.html', 'vite.config.ts', 'tools/shot.mjs', 'tools/check-refs-leak.mjs'],
  landmarks: ['blender/lib/', 'blender/landmarks/', 'public/models/landmarks/'],
  facade_kit: ['src/facade/', 'labs/facade/', 'public/textures/facade/'],
  nature_and_ground: ['src/nature/', 'labs/nature/', 'blender/nature/', 'public/models/nature/', 'public/textures/nature/'],
  references: ['docs/modeling/', 'tools/fetch_refs.py'],
  recorder: ['tools/making-of/', 'labs/making-of/'],
};

/** Which folders belong to which track, from the "Folder ownership" table in CLAUDE.md, so new tracks show up by themselves. */
export function readTracks(root) {
  try {
    const text = readFileSync(join(root, 'CLAUDE.md'), 'utf8');
    const table = text.slice(text.indexOf('| Track | Folders |')).split(/\r?\n\r?\n/)[0];
    const tracks = {};
    for (const line of table.split(/\r?\n/).slice(2)) {
      const cells = line.split('|').map((c) => c.trim());
      if (cells.length < 4 || !cells[1]) continue;
      const key = cells[1].toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
      // "(not `raw/` edits)" and similar remarks are not folders this track owns.
      const paths = [...cells[2].replace(/\([^)]*\)/g, '').matchAll(/`([^`]+)`/g)].map((m) => m[1]).filter((p) => /[/.]/.test(p));
      if (paths.length) tracks[key] = paths;
    }
    return Object.keys(tracks).length >= 3 ? tracks : FALLBACK;
  } catch {
    return FALLBACK;
  }
}

const lineCache = new Map();
function codeLines(file, st) {
  const key = `${st.size}:${st.mtimeMs}`;
  const hit = lineCache.get(file);
  if (hit?.key === key) return hit.n;
  let n = 0;
  try { for (const l of readFileSync(file, 'utf8').split('\n')) if (l.trim()) n++; } catch { /* locked right now: counted next time */ }
  lineCache.set(file, { key, n });
  return n;
}

function* files(root, rel = '') {
  let entries;
  try { entries = readdirSync(join(root, rel), { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    const p = rel ? `${rel}/${e.name}` : e.name;
    if (e.isDirectory()) { if (!SKIP_DIRS.has(e.name) && !SKIP_PATHS.has(p)) yield* files(root, p); }
    else if (e.isFile()) yield p;
  }
}

const readJson = (p) => { try { return JSON.parse(readFileSync(p, 'utf8')); } catch { return null; } };
const slug = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '_');

/** `src/app/` = everything below, `tower_hall*` = any ending, `<name>` = any one folder or file name. */
const matcher = (pattern) => new RegExp(`^${pattern.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/<[^>]+>/g, '[^/]+').replace(/\*/g, '.*')}${pattern.endsWith('/') ? '' : '$'}`);

/** -> function from a file path to the track that owns it. The more letters a pattern spells out, the earlier it wins. */
export function owners(tracks) {
  const exact = (p) => p.replace(/<[^>]+>|\*/g, '').length;
  const list = Object.entries(tracks).flatMap(([t, paths]) => paths.map((p) => ({ t, n: exact(p), re: matcher(p) }))).sort((a, b) => b.n - a.n);
  return (p) => list.find((o) => o.re.test(p))?.t ?? 'other';
}

export function collect(root) {
  const tracks = readTracks(root);
  const ownerOf = owners(tracks);

  const row = {};
  for (const t of [...Object.keys(tracks), 'other']) { row[`${t}_files`] = 0; row[`${t}_code_lines`] = 0; }
  let codeTotal = 0, publicBytes = 0, publicFiles = 0;
  for (const p of files(root)) {
    let st;
    try { st = statSync(join(root, p)); } catch { continue; }
    const t = ownerOf(p);
    row[`${t}_files`]++;
    if (p.startsWith('public/')) { publicBytes += st.size; publicFiles++; }
    if (CODE.test(p)) { const n = codeLines(join(root, p), st); row[`${t}_code_lines`] += n; codeTotal += n; }
  }
  row.code_lines_total = codeTotal;
  row.public_files = publicFiles;
  row.public_bytes = publicBytes;

  const manifest = readJson(join(root, 'public/data/manifest.json'));
  if (Array.isArray(manifest?.buildings)) {
    row.buildings_total = manifest.buildings.length;
    row.buildings_with_model = manifest.buildings.filter((b) => b.model?.path).length;
    for (const s of ['lidar', 'osm:height', 'osm:levels', 'building:part', 'default', 'override']) row[`height_from_${slug(s)}`] = 0;
    for (const b of manifest.buildings) row[`height_from_${slug(b.heightSource)}`] = (row[`height_from_${slug(b.heightSource)}`] ?? 0) + 1;
  }
  const trees = readJson(join(root, 'public/data/trees.json'));
  const list = Array.isArray(trees) ? trees : trees?.trees;
  if (Array.isArray(list)) {
    row.trees_total = list.length;
    row.trees_from_lidar = list.filter((t) => t.source === 'lidar').length;
  }
  row.terrain_source = readJson(join(root, 'public/data/terrain.json'))?.source ?? '';
  return row;
}

const cell = (v) => { const s = v === undefined || v === null ? '' : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };

/** Append a row. If it brings new columns (a new track), the older rows are kept and get empty cells there. */
export function appendRow(csvPath, row) {
  let header = [], body = [];
  if (existsSync(csvPath)) {
    const lines = readFileSync(csvPath, 'utf8').split(/\r?\n/).filter(Boolean);
    header = (lines.shift() ?? '').split(',');
    body = lines;
  }
  const fresh = Object.keys(row).filter((k) => !header.includes(k));
  if (fresh.length) {
    body = body.map((l) => l + ','.repeat(fresh.length));
    header = [...header.filter(Boolean), ...fresh];
  }
  const text = [header.join(','), ...body, header.map((h) => cell(row[h])).join(',')].join('\n') + '\n';
  writeFileSync(`${csvPath}.tmp`, text);
  renameSync(`${csvPath}.tmp`, csvPath);
}
