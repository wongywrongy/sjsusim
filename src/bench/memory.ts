/**
 * Counts the bytes of textures and geometry that this page gives to the graphics card, by listening to the calls that
 * hand them over. No browser tells the real number. Has to start before the renderer does. The same sums as
 * countMemory() in tools/assets/measure-sum.mjs, which the budgets are checked with.
 */
interface Entry {
  total: number;
  parts: Map<string, number>;
  w: number;
  h: number;
}
export interface Memory {
  /** MB now. A drawing target shaped like the picture is a screen buffer and left out; shadow maps count. */
  now(canvas: { width: number; height: number }): { textureMB: number; geometryMB: number };
}

/** Bytes per pixel by internal format; every other uncompressed one goes by its type. */
const PIXEL: Record<number, number> = { 0x8229: 1, 0x8232: 1, 0x1903: 1, 0x1909: 1, 0x1906: 1, 0x822b: 2, 0x822d: 2, 0x8d48: 2, 0x81a5: 2, 0x8056: 2, 0x8d62: 2, 0x8814: 16, 0x8815: 16, 0x881a: 8, 0x881b: 8, 0x8230: 8, 0x8cad: 8, 0x8d70: 16, 0x8d76: 8 };
/** Bytes per block of 4 x 4 where it is not 16. */
const BLOCK: Record<number, number> = { 0x83f0: 8, 0x83f1: 8, 0x8c4c: 8, 0x8c4d: 8, 0x8dbb: 8, 0x8dbc: 8, 0x9274: 8, 0x9275: 8, 0x9276: 8, 0x9277: 8 };
const RANGES = [[0x83f0, 0x83f3], [0x8c4c, 0x8c4f], [0x8dbb, 0x8dbe], [0x8e8c, 0x8e8f], [0x9270, 0x9279], [0x93b0, 0x93dd]] as const;
const packed = (f: number): boolean => RANGES.some(([a, b]) => f >= a && f <= b);

export function bytesOf(format: number, w: number, h: number, d: number, type = 0): number {
  if (packed(format)) return Math.ceil(w / 4) * Math.ceil(h / 4) * d * (BLOCK[format] ?? 16);
  return w * h * d * (PIXEL[format] ?? (type === 0x1406 ? 16 : type === 0x140b ? 8 : 4));
}

const TEXTURE_BINDING: Record<number, number> = { 0x0de1: 0x8069, 0x806f: 0x806a, 0x8c1a: 0x8c1d, 0x8513: 0x8514 };
const BUFFER_BINDING: Record<number, number> = { 0x8892: 0x8894, 0x8893: 0x8895, 0x8a11: 0x8a28, 0x88eb: 0x88ed, 0x88ec: 0x88ef, 0x8c8e: 0x8c8f, 0x8f36: 0x8f36, 0x8f37: 0x8f37 };
const CUBE = 0x8513;

export function countMemory(): Memory {
  let textures = 0;
  let buffers = 0;
  const known = new WeakMap<object, Entry>();
  const sizes = new WeakMap<object, number>();
  const targets = new Set<Entry>();

  type Gl = WebGL2RenderingContext;
  const wrap = (name: keyof Gl, note: (gl: Gl, a: any[]) => void): void => {
    const proto = WebGL2RenderingContext.prototype as unknown as Record<string, (...a: unknown[]) => unknown>;
    const was = proto[name as string]!;
    proto[name as string] = function (this: Gl, ...a: unknown[]) {
      const r = was.apply(this, a);
      note(this, a);
      return r;
    };
  };
  const bound = (gl: Gl, t: number): object | null => gl.getParameter(TEXTURE_BINDING[t >= 0x8515 && t <= 0x851a ? CUBE : t]!) as object | null;
  const set = (gl: Gl, target: number, key: string, bytes: number, w: number, h: number): void => {
    const tex = bound(gl, target);
    if (!tex) return;
    let e = known.get(tex);
    if (!e) known.set(tex, (e = { total: 0, parts: new Map(), w, h }));
    const more = bytes - (e.parts.get(key) ?? 0);
    e.parts.set(key, bytes);
    e.total += more;
    textures += more;
    if (key.endsWith(' 0') || key === 'all') [e.w, e.h] = [w, h];
  };
  const chain = (n: number, f: number, w: number, h: number, depth: (i: number) => number): number => {
    let bytes = 0;
    for (let i = 0; i < n; i++) bytes += bytesOf(f, Math.max(1, w >> i), Math.max(1, h >> i), depth(i));
    return bytes;
  };

  wrap('texStorage2D', (gl, [t, n, f, w, h]) => set(gl, t, 'all', chain(n, f, w, h, () => (t === CUBE ? 6 : 1)), w, h));
  wrap('texStorage3D', (gl, [t, n, f, w, h, d]) => set(gl, t, 'all', chain(n, f, w, h, (i) => (t === 0x806f ? Math.max(1, d >> i) : d)), w, h));
  wrap('texImage2D', (gl, a) => {
    const src = a[5];
    const [w, h, type] = a.length > 6 ? [a[3], a[4], a[7]] : [src?.videoWidth ?? src?.displayWidth ?? src?.width ?? 0, src?.videoHeight ?? src?.displayHeight ?? src?.height ?? 0, a[4]];
    set(gl, a[0], `${a[0]} ${a[1]}`, bytesOf(a[2], w, h, 1, type), w, h);
  });
  wrap('texImage3D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, bytesOf(a[2], a[3], a[4], a[5], a[8]), a[3], a[4]));
  wrap('compressedTexImage2D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, bytesOf(a[2], a[3], a[4], 1), a[3], a[4]));
  wrap('compressedTexImage3D', (gl, a) => set(gl, a[0], `${a[0]} ${a[1]}`, bytesOf(a[2], a[3], a[4], a[5]), a[3], a[4]));
  wrap('generateMipmap', (gl, [t]) => {
    const tex = bound(gl, t);
    const e = tex && known.get(tex);
    if (!e || e.parts.has('all')) return; // reserved with all its levels already
    let base = 0;
    for (const [key, n] of e.parts) if (key.endsWith(' 0')) base += n;
    set(gl, t, 'mips', base / 3, e.w, e.h);
  });
  const target = (tex: object | null): void => {
    const e = tex && known.get(tex);
    if (e) targets.add(e);
  };
  wrap('framebufferTexture2D', (_, a) => target(a[3]));
  wrap('framebufferTextureLayer', (_, a) => target(a[2]));
  wrap('deleteTexture', (_, [tex]) => {
    const e = tex && known.get(tex);
    if (!e) return;
    textures -= e.total;
    targets.delete(e);
    known.delete(tex);
  });
  wrap('bufferData', (gl, a) => {
    const b = gl.getParameter(BUFFER_BINDING[a[0]]!) as object | null;
    if (!b) return;
    const bytes: number = typeof a[1] === 'number' ? a[1] : a[4] ? a[4] * (a[1].BYTES_PER_ELEMENT ?? 1) : (a[1]?.byteLength ?? 0);
    buffers += bytes - (sizes.get(b) ?? 0);
    sizes.set(b, bytes);
  });
  wrap('deleteBuffer', (_, [b]) => {
    buffers -= (b && sizes.get(b)) || 0;
    if (b) sizes.delete(b);
  });

  return {
    now(canvas) {
      let screen = 0;
      for (const e of targets) if (e.h > 1 && Math.abs(e.w / e.h - canvas.width / canvas.height) < 0.03) screen += e.total;
      return { textureMB: (textures - screen) / 1e6, geometryMB: buffers / 1e6 };
    },
  };
}
