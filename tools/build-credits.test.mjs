// What `npm run credits` must accept and what it must refuse, on small made-up repos in a temp folder.
// Nothing here reads the real credits/ or public/, so this test does not fail because a track still owes a credit.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterAll, describe, expect, it } from 'vitest';
import { buildCredits } from './build-credits.mjs';

const tool = fileURLToPath(new URL('./build-credits.mjs', import.meta.url));
const temp = mkdtempSync(join(tmpdir(), 'sjsu-credits-'));
afterAll(() => rmSync(temp, { recursive: true, force: true }));

/** A credits file with one table. */
const T = (rows, head = '| Files | Name | Author | License | URL |\n|---|---|---|---|---|') => `# X\n\n${head}\n${rows}\n`;
const osm = '| `public/data/manifest.json` | OpenStreetMap extract | © OpenStreetMap contributors | ODbL 1.0 | https://www.openstreetmap.org/copyright |';
const lidar = '| `public/data/terrain.bin` | USGS lidar CA_SantaClaraCounty_2020_A20 | USGS | Public domain | https://www.usgs.gov/3d-elevation-program |';

/** A small repo where everything is credited. */
const good = {
  'public/data/manifest.json': '{}', 'public/data/terrain.bin': 'x', 'public/audio/a.mp3': 'x', 'public/textures/facade/brick_1.jpg': 'x', 'public/models/ride/bike.glb': 'x', 'public/models/ride/bike_lod1.glb': 'x',
  'data/raw/buildings.json': '{}', 'data/lidar_tiles.txt': 'x',
  'credits/geodata.md': T(`${osm}\n${lidar}`),
  'credits/audio.md': '# S\n\n## `public/audio/a.mp3`: a\n\n| Recording | Author | License |\n|---|---|---|\n| [a.wav](https://freesound.org/s/1/) | me | CC0 1.0 |\n',
  'credits/facade.md': T('| `brick_*.jpg` | Brick | J | CC0 1.0 | https://polyhaven.com/a/brick |').replace('# X', '# F\n\n## T (`public/textures/facade/`)'),
  'credits/ride.md': '# R\n\n- `public/models/ride/bike.glb`: our own model, made in Blender.\n',
};

/** [name, files to change or add, exit code, words in the output] */
const cases = [
  ['clean tree passes', {}, 0, /ok: all 6 files/],
  ['links without a license, nothing shipped', { 'credits/x.md': T('| A photo page | https://example.org/ |', '| Source | URL |\n|---|---|') }, 0, /ok: all 6/],
  ['odd license on a test file', { 'credits/x.md': T('| `src/a.json` | Numbers | N | no license text | https://example.org/ |') }, 0, /names no file that ships/],
  ['"ours" as the license', { 'public/textures/facade/tile_1.jpg': 'x', 'credits/x.md': T('| `public/textures/facade/tile_1.jpg` | Tiles | build.py | ours, project license | |\n| `roof_*`: tiles | Roof | build.py | ours | |') }, 0, /ok: all 7/],
  ['pointer to another credit', { 'credits/x.md': T('| Terrain (`public/data/terrain.bin`) | Ground | Geodata | Public domain source | see `credits/geodata.md` |') }, 0, /ok: all 6/],
  ['pointer without the credit itself', { 'public/data/new.bin': 'x', 'credits/x.md': T('| Terrain (`public/data/new.bin`) | Ground | Geodata | Public domain source | see `credits/geodata.md` |') }, 1, /Geodata: 1 files/],
  ['pointer to a file that is not there', { 'credits/x.md': T('| Terrain (`public/data/terrain.bin`) | Ground | Geodata | Public domain source | see `credits/nowhere.md` |') }, 1, /has no URL/],
  ['shipped file with a link but no license column', { 'public/audio/b.mp3': 'x', 'credits/x.md': T('| `public/audio/b.mp3` | https://example.org/ |', '| File | URL |\n|---|---|') }, 1, /has no license/],
  ['uncredited sound', { 'public/audio/new.mp3': 'x' }, 1, /Sound: 1 files[^]*public\/audio\/new\.mp3/],
  ['uncredited texture next to credited ones', { 'public/textures/facade/tile_1.jpg': 'x' }, 1, /Facade kit: 1 files[^]*tile_1\.jpg/],
  ['uncredited data in a subfolder', { 'public/data/nav/roads.json': 'x' }, 1, /Nav: 1 files/],
  ['own model without a line', { 'public/models/landmarks/uchida_hall.glb': 'x' }, 1, /Landmark uchida_hall: 1 files[^]*landmark-uchida_hall\.md \(this file does not exist yet\)/],
  ['an interior with an agent of its own', { 'public/models/interiors/rec_center/pool.glb': 'x', 'public/data/interiors/index.json': '{}' }, 1, /Interior rec_center: 1 files[^]*interior-rec_center\.md[^]*Interiors: 1 files[^]*credits\/interiors\.md/],
  ['copy of a credited model for the graphics card', { 'public/models/gpu/ride/bike.glb': 'x', 'public/models/gpu/index.json': '{}' }, 0, /ok: all 6/],
  ['such a copy without its model', { 'public/models/gpu/ride/car.glb': 'x' }, 1, /Streaming and performance: 1 files/],
  ['city photos without a license', { 'public/textures/city/a.ktx2': 'x', 'credits/city.md': '# C\n\n- `public/textures/city/*`: aerial photos. License: see `docs/DATA_ACCESS.md`.\n' }, 1, /City photos: 1 files/],
  ['part of a building with its own agent', { 'public/models/landmarks/garage_north.glb': 'x', 'public/models/landmarks/city_hall_rotunda.glb': 'x' }, 1, /Landmark city_hall: 1 files[^]*Landmark parking_garages: 1 files/],
  ['a new building nobody listed', { 'public/models/landmarks/faculty_offices.glb': 'x', 'public/models/landmarks/faculty_offices_lod1.glb': 'x' }, 1, /Landmark faculty_offices: 2 files[^]*credits\/landmark-faculty_offices\.md/],
  ['own models named only by folder', { 'credits/ride.md': '# R\n\n- `public/models/ride/`: our own models.\n' }, 1, /covered only by their folder/],
  ['no license', { 'credits/facade.md': good['credits/facade.md'].replace('CC0 1.0', ' ') }, 1, /"Brick" has no license/],
  ['no URL', { 'credits/facade.md': good['credits/facade.md'].replace('https://polyhaven.com/a/brick', '') }, 1, /"Brick" has no URL/],
  ['sound without a URL', { 'credits/audio.md': good['credits/audio.md'].replace('[a.wav](https://freesound.org/s/1/)', 'a.wav') }, 1, /"a\.wav" has no URL/],
  ['non-commercial license', { 'credits/facade.md': good['credits/facade.md'].replace('CC0 1.0', 'CC BY-NC 4.0') }, 1, /does not allow use/],
  ['made-up license', { 'credits/facade.md': good['credits/facade.md'].replace('CC0 1.0', 'free to use') }, 1, /does not know: "free to use"/],
  ['OpenStreetMap under the wrong license', { 'credits/geodata.md': T(`${osm.replace('ODbL 1.0', 'CC BY 4.0')}\n${lidar}`) }, 1, /wrong license or address[^]*ODbL/],
  ['lidar not credited', { 'credits/geodata.md': T(`${osm.replace('manifest.json`', 'manifest.json`, `public/data/terrain.bin`')}`) }, 1, /does not credit a data set it uses\. Add USGS 3DEP lidar/],
  ['raw download nobody names', { 'data/raw/parcels.json': '{}' }, 1, /data\/raw\/parcels\.json: is a raw download/],
];

/** The good repo with some files changed or added. -> its folder */
function repo(change = {}) {
  const dir = mkdtempSync(join(temp, 'repo-'));
  for (const [f, text] of Object.entries({ ...good, ...change })) {
    mkdirSync(dirname(join(dir, f)), { recursive: true });
    writeFileSync(join(dir, f), text);
  }
  return dir;
}
function check(change) {
  const root = repo(change);
  const lines = [];
  const code = buildCredits({ root }, (l) => lines.push(l), (l) => lines.push(l));
  return { code, text: lines.join('\n'), page: readFileSync(join(root, 'CREDITS.md'), 'utf8') };
}
const commandLine = (...args) => spawnSync(process.execPath, [tool, ...args], { encoding: 'utf8' });

describe('build-credits', () => {
  it.each(cases)('%s', (_name, change, code, words) => {
    const r = check(change);
    expect(r.text).toMatch(words);
    expect(r.code).toBe(code);
    // The page is written either way, and says so when it is not complete.
    expect(r.page).toContain('# Credits');
    expect(r.page.includes('Not complete yet')).toBe(code !== 0);
  });

  it('puts the data sets on the page with their license and address', () => {
    const { page } = check();
    expect(page).toMatch(/\| OpenStreetMap \| © OpenStreetMap contributors \|.*ODbL.*openstreetmap\.org\/copyright/);
    expect(page).toMatch(/\| USGS 3DEP lidar.*Public domain.*usgs\.gov/);
  });
});

describe('the command', () => {
  it('fails on an uncredited file, and --check writes nothing', () => {
    const root = repo({ 'public/audio/new.mp3': 'x' });
    const r = commandLine('--check', '--root', root);
    expect(r.stderr).toMatch(/public\/audio\/new\.mp3/);
    expect(r.status).toBe(1);
    expect(existsSync(join(root, 'CREDITS.md'))).toBe(false);
  });

  it('stops with code 2 on an option it does not know', () => {
    expect(commandLine('--chekc').status).toBe(2);
  });
});
