const sharp = require('sharp');
(async () => {
  const cells = [];
  for (const [i, id] of ['tower-hall-air', 'king-library-air', 'campus-village-air'].entries()) {
    const a = await sharp(`making-of/same-spot/${id}/3_gray-boxes.png`).resize(960, 540).removeAlpha().raw().toBuffer();
    const b = await sharp(`.tmp/making-of/look/${id}_lidar.png`).resize(960, 540).removeAlpha().raw().toBuffer();
    const out = Buffer.alloc(a.length);
    for (let k = 0; k < a.length; k++) out[k] = Math.min(255, a[k] * 0.45 + b[k] * 0.75);
    cells.push({ input: await sharp(b, { raw: { width: 960, height: 540, channels: 3 } }).png().toBuffer(), left: 0, top: i * 548 }, { input: await sharp(out, { raw: { width: 960, height: 540, channels: 3 } }).png().toBuffer(), left: 968, top: i * 548 });
  }
  await sharp({ create: { width: 1928, height: 548 * 3, channels: 3, background: '#000' } }).composite(cells).jpeg({ quality: 88 }).toFile('.tmp/making-of/look/blend.jpg');
})();
