// One picture at a time to KTX2, off the main thread. Started by gpu-models.mjs.
import { parentPort } from 'node:worker_threads';
import { encodePicture } from '../optimize.mjs';

parentPort.on('message', async ({ bytes, kind, max }) => {
  try {
    parentPort.postMessage({ out: await encodePicture(Buffer.from(bytes), { format: 'ktx2', max, ...(kind === 'baked' ? { kind: 'data', uastc: true, mipmaps: false } : { kind }) }) });
  } catch (e) {
    parentPort.postMessage({ error: String(e?.message ?? e) });
  }
});
