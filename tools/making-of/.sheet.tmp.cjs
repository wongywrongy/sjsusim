// node sheet.cjs out.jpg cols cellW cellH file...   quick contact sheet, names on top
const sharp = require('sharp'), path = require('path');
const [out, cols, w, h, ...files] = process.argv.slice(2);
(async () => {
  const C = +cols, W = +w, H = +h, T = 22, rows = Math.ceil(files.length / C);
  const parts = [];
  for (const [i, f] of files.entries()) {
    const x = (i % C) * (W + 8), y = Math.floor(i / C) * (H + T + 8);
    const img = await sharp(f, { limitInputPixels: false }).resize(W, H, { fit: 'contain', background: '#222' }).flatten({ background: '#222' }).toBuffer();
    const name = `${path.basename(path.dirname(f))}/${path.basename(f)}`.replace(/&/g, '&amp;');
    parts.push({ input: Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${T}"><text x="4" y="16" font-size="14" fill="#fff" font-family="Segoe UI">${name}</text></svg>`), left: x, top: y }, { input: img, left: x, top: y + T });
  }
  await sharp({ create: { width: C * (W + 8) - 8, height: rows * (H + T + 8), channels: 3, background: '#000' } }).composite(parts).jpeg({ quality: 88 }).toFile(out);
})();
