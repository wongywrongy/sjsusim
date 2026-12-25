/**
 * Last step of tiles.py: PNG tiles to KTX2 with all smaller sizes.
 *
 *   node pipeline/city_photo/pack.mjs <work folder> <out folder> '["1/0_0.ktx2", ...]'
 *
 * UASTC, not ETC1S: the pictures are soft tones, and ETC1S has 32 steps per color, which shows as blocks on concrete.
 * On the graphics card both BC7 and ASTC take one byte per pixel. Encoded files are remembered by content, so a second
 * run only touches tiles that changed.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { fileURLToPath } from 'node:url';
import { encodeToKTX2 } from 'ktx2-encoder';
import sharp from 'sharp';

const OPTIONS = { isUASTC: true, uastcLDRQualityLevel: 1, enableRDO: true, rdoQualityLevel: 1.5, needSupercompression: true, generateMipmap: true, isPerceptual: false, isSetKTX2SRGBTransferFunc: false };
const [work, out, list] = isMainThread ? process.argv.slice(2) : workerData;

async function one(name) {
  const src = join(work, name.replace(/\.ktx2$/, '.png'));
  const to = join(out, name);
  const bytes = readFileSync(src);
  const key = createHash('sha256').update(JSON.stringify(OPTIONS)).update(bytes).digest('hex').slice(0, 24);
  const kept = join(work, 'ktx2', `${key}.ktx2`);
  mkdirSync(dirname(to), { recursive: true });
  if (!existsSync(kept)) {
    const { data, info } = await sharp(bytes).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    const { log } = console;
    const { write } = process.stdout;
    console.log = () => {};
    process.stdout.write = () => true;
    let file;
    try {
      file = await encodeToKTX2(new Uint8Array(data), { ...OPTIONS, imageDecoder: async (b) => ({ width: info.width, height: info.height, data: new Uint8Array(b) }) });
    } finally {
      console.log = log;
      process.stdout.write = write;
    }
    writeFileSync(kept, file);
  }
  const file = readFileSync(kept);
  writeFileSync(to, file);
  return file.length;
}

if (!isMainThread) {
  parentPort.on('message', async (name) => {
    if (name === null) process.exit(0);
    try {
      parentPort.postMessage({ name, size: await one(name) });
    } catch (e) {
      parentPort.postMessage({ name, error: String(e?.message ?? e) });
    }
  });
} else {
  const names = JSON.parse(list);
  mkdirSync(join(work, 'ktx2'), { recursive: true });
  const width = Math.min(Number(process.env.SJSU_PACK_WORKERS ?? 3), names.length);
  let next = 0;
  let total = 0;
  let done = 0;
  const failed = [];
  await Promise.all(Array.from({ length: width }, () => new Promise((resolve) => {
    const w = new Worker(fileURLToPath(import.meta.url), { workerData: [work, out, list] });
    const give = () => w.postMessage(next < names.length ? names[next++] : null);
    w.on('message', (m) => {
      if (m.error) failed.push(`${m.name}: ${m.error}`);
      else total += m.size;
      if (++done % 50 === 0) console.log(`  packed ${done} of ${names.length}`);
      give();
    });
    w.on('error', (e) => { failed.push(String(e)); });
    w.on('exit', resolve);
    give();
  })));
  console.log(`  ${names.length} KTX2 files, ${(total / 1e6).toFixed(1)} MB`);
  if (failed.length) { console.error(failed.slice(0, 5).join('\n')); process.exit(1); }
}
