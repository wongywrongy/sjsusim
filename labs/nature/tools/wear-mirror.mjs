/**
 * The mirror pictures of the corner's puddles (labs/wear/mirror.ts), taken in the game:
 *
 *   node labs/nature/tools/wear-mirror.mjs        after pipeline.wear.masks and after a change to the buildings, trees or tables there
 *
 * Writes data/cache/wear/mirror.png (then node pipeline/city_photo/pack.mjs) and public/data/nature/wear/mirror.json.
 */
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

process.chdir(fileURLToPath(new URL('../../../', import.meta.url)));
const { pools } = JSON.parse(readFileSync('data/cache/wear/masks.json', 'utf8'));
const js = `import('/labs/wear/mirror.ts').then(async (m) => [await m.shoot(${JSON.stringify(pools)}, 15.5), await m.shoot(${JSON.stringify(pools)}, 20.5)])`;
const r = spawnSync(process.execPath, ['tools/shot.mjs', 'http://127.0.0.1:45170/?pos=203,-78&look=350,4&corner=1&quality=medium&ui=0', '.tmp/nature/wear/mirror_run.png', '--timeout', '400000', '--eval', js], { encoding: 'utf8', maxBuffer: 2 ** 28 });
const line = `${r.stdout}\n${r.stderr}`.split('\n').find((l) => l.includes('eval -> '));
if (!line) throw new Error(`${r.stdout}${r.stderr}`.slice(-3000));
const shots = JSON.parse(line.slice(line.indexOf('eval -> ') + 8));
const parts = [];
for (const s of shots) {
  const [rgb, a] = await Promise.all(s.png.split('|').map((u) => sharp(Buffer.from(u.split(',')[1], 'base64')).removeAlpha().raw().toBuffer({ resolveWithObject: true })));
  const { width, height } = rgb.info;
  const out = Buffer.alloc(width * height * 4);
  for (let i = 0; i < width * height; i++) {
    rgb.data.copy(out, i * 4, i * 3, i * 3 + 3);
    out[i * 4 + 3] = a.data[i * 3];
  }
  parts.push({ out, width, height });
}
const { width, height } = parts[0];
await sharp(Buffer.concat(parts.map((p) => p.out)), { raw: { width, height: height * 2, channels: 4 } }).png().toFile('data/cache/wear/mirror.png');
const round = (n) => Number(n.toPrecision(5));
writeFileSync('public/data/nature/wear/mirror.json', `${JSON.stringify({ pools, exposure: shots.map((s) => round(s.exposure)), ground: round(shots[0].ground) })}\n`);
console.log(`[mirror] ${width} x ${height * 2}`, readFileSync('public/data/nature/wear/mirror.json', 'utf8').trim());
