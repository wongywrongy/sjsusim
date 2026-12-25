// side by side: node .crop.tmp.cjs out.png files...
const sharp = require('sharp');
(async () => {
  const [out, ...files] = process.argv.slice(2);
  const m = await sharp(files[0]).metadata(), gap = 16;
  await sharp({ create: { width: files.length * (m.width + gap) - gap, height: m.height, channels: 3, background: '#555' } })
    .composite(await Promise.all(files.map(async (f, i) => ({ input: await sharp(f).png().toBuffer(), left: i * (m.width + gap), top: 0 })))).png().toFile(out);
})();
