// Runs INSIDE the game's page (served as /__qa/probe.js by lib/game.mjs). Measures the live scene, whatever systems drew it:
//   look()        what the picture is made of: sky, distance, how much of it shows the thing it should show
//   pick(x, y)    what is drawn at a pixel
//   floating()    meshes, parts of meshes and instances that touch neither the ground nor anything that does, and how far
//                 they are from what is under them. `simplified` = a level of detail for a distance
//   flicker()     pixels where two surfaces fight for the same depth
//   ground()      the visible ground against ctx.groundAt, tile by tile
//   materials()   textures without a picture
// It uses its own copy of three's core (maths, targets, raycaster) with the game's renderer. A thing that is meant to
// hover (a balloon, a bird) says so with `object.userData.floats = true`.
// Streamed tiles (src/stream/mesh.ts) drop their vertex arrays once the GPU has them, refuse raycasts and stay `visible`
// for their shadow alone. So shapes are read through `shape()`, which fetches them back, and rays through `hitsOf()`.
import * as T from './three.core.js';

const game = window.__game;
const { scene, renderer, camera } = game.ctx;
const groundAt = game.ctx.groundAt;

// ---------- what is what ----------

const materialsOf = (o) => (Array.isArray(o.material) ? o.material : [o.material]).filter(Boolean);
const path = (o) => {
  const names = [];
  for (let p = o; p && p !== scene; p = p.parent) if (p.name) names.unshift(p.name);
  return names.join(' / ') || `(unnamed ${o.type})`;
};
const ancestors = function* (o) { for (let p = o; p; p = p.parent) yield p; };
const declared = (o) => { for (const p of ancestors(o)) if (p.userData?.floats === true) return true; return false; };

/** The sky dome and other painted backgrounds: big, and they don't write depth. */
function isSky(o) {
  if (/(^|[^a-z])(sky|skydome|skybox|stars|clouds?)([^a-z]|$)/i.test(o.name)) return true;
  if (!materialsOf(o).length || materialsOf(o).some((m) => m.depthWrite !== false)) return false;
  if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
  return o.geometry.boundingSphere.radius * o.matrixWorld.getMaxScaleOnAxis() > 600;
}

/** A level of detail for a distance. Posts and small parts are left out there on purpose. */
const isSimplified = (o) => { for (const p of ancestors(o)) if (p.ranges || /(^|[^a-z])(lod[1-9]|far)([^a-z]|$)/i.test((p.name ?? '').replace(/_/g, ' '))) return true; return false; };

function visibleMeshes() {
  const out = [];
  scene.traverseVisible((o) => { if (o.isMesh && o.geometry?.attributes?.position && o.seen !== false && !isSky(o)) out.push(o); });
  return out;
}

/** Run `fn` with the sky hidden, no background, no fog and frozen shadow maps; then put everything back. */
function bare(fn) {
  const hidden = [];
  scene.traverse((o) => { if (o.isMesh && o.visible && o.geometry?.attributes?.position && isSky(o)) { o.visible = false; hidden.push(o); } });
  const keep = { background: scene.background, environment: scene.environment, override: scene.overrideMaterial, target: renderer.getRenderTarget(), auto: renderer.shadowMap.autoUpdate, need: renderer.shadowMap.needsUpdate, color: renderer.getClearColor(new T.Color()), alpha: renderer.getClearAlpha(), autoClear: renderer.autoClear };
  scene.background = null;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = false;
  renderer.autoClear = true;
  try {
    return fn();
  } finally {
    for (const o of hidden) o.visible = true;
    scene.background = keep.background;
    scene.environment = keep.environment;
    scene.overrideMaterial = keep.override;
    renderer.setRenderTarget(keep.target);
    renderer.shadowMap.autoUpdate = keep.auto;
    renderer.shadowMap.needsUpdate = keep.need;
    renderer.setClearColor(keep.color, keep.alpha);
    renderer.autoClear = keep.autoClear;
  }
}

// ---------- world position of every pixel ----------

const white = new T.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
white.needsUpdate = true;
const positionMaterial = new T.ShaderMaterial({
  name: 'qa-position', side: T.DoubleSide, fog: false, lights: false, toneMapped: false,
  uniforms: { qaMap: { value: white }, qaCut: { value: 0 }, qaUv: { value: new T.Matrix3() } },
  vertexShader: `
    uniform mat3 qaUv;
    varying vec2 vUvQa;
    #include <common>
    #include <batching_pars_vertex>
    #include <morphtarget_pars_vertex>
    #include <skinning_pars_vertex>
    varying vec3 vP;
    void main() {
      #include <batching_vertex>
      #include <skinbase_vertex>
      #include <begin_vertex>
      #include <morphtarget_vertex>
      #include <skinning_vertex>
      #include <project_vertex>
      vec4 w = vec4(transformed, 1.0);
      #ifdef USE_BATCHING
        w = batchingMatrix * w;
      #endif
      #ifdef USE_INSTANCING
        w = instanceMatrix * w;
      #endif
      vP = (modelMatrix * w).xyz;
      vUvQa = (qaUv * vec3(uv, 1.0)).xy;
    }`,
  fragmentShader: `
    uniform sampler2D qaMap;
    uniform float qaCut;
    varying vec2 vUvQa;
    varying vec3 vP;
    void main() {
      if (qaCut > 0.0 && texture2D(qaMap, vUvQa).a < qaCut) discard;
      gl_FragColor = vec4(vP, 1.0);
    }`,
});
// Leaves and fences are cards with holes: take each object's own texture along.
const cutOf = (m) => (m && m.map && m.map.isTexture && (m.alphaTest > 0 || m.alphaHash || m.transparent) ? Math.max(0.05, m.alphaTest || 0.5) : 0);
positionMaterial.onBeforeRender = (r, sc, c, g, object, group) => {
  const m = Array.isArray(object.material) ? object.material[group?.materialIndex ?? 0] : object.material;
  const u = positionMaterial.uniforms;
  const cut = cutOf(m);
  if (cut === 0 && u.qaCut.value === 0) return;
  u.qaCut.value = cut;
  u.qaMap.value = cut ? m.map : white;
  if (cut) u.qaUv.value.copy(m.map.matrix);
  positionMaterial.uniformsNeedUpdate = true;
};
const targets = new Map();
const floatTarget = (w, h) => {
  const k = `${w}x${h}`;
  if (!targets.has(k)) targets.set(k, new T.WebGLRenderTarget(w, h, { type: T.FloatType, format: T.RGBAFormat, minFilter: T.NearestFilter, magFilter: T.NearestFilter, depthBuffer: true, generateMipmaps: false }));
  return targets.get(k);
};

/** Float32Array of x, y, z, hit per pixel, rows from the bottom up. hit = 0 where there is only sky. */
function positions(cam, w, h) {
  const buf = new Float32Array(w * h * 4);
  bare(() => {
    const t = floatTarget(w, h);
    scene.overrideMaterial = positionMaterial;
    renderer.setRenderTarget(t);
    renderer.setClearColor(0x000000, 0);
    renderer.render(scene, cam);
    renderer.readRenderTargetPixels(t, 0, 0, w, h, buf);
  });
  return buf;
}

const b64 = (bytes) => { let s = ''; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192)); return btoa(s); };
const inRing = (ring, x, z) => {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, zi] = ring[i];
    const [xj, zj] = ring[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
};

/**
 * What the current picture is made of. mask: per pixel (rows from the top, base64) 0 = sky, else 1..255 = distance / 4 m.
 * subject: { rings } (outlines grown by a meter) or { x, z, r }: the share of the picture that really shows it, whatever
 * stands in the way. blocked: the share taken up by something closer than 1.5 m, not counting the ground.
 */
function look({ w = 240, h = 135, subject = null } = {}) {
  const p = positions(camera, w, h);
  const mask = new Uint8Array(w * h);
  let sky = 0;
  let seen = 0;
  let blocked = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = ((h - 1 - y) * w + x) * 4;
    if (p[i + 3] === 0) { sky++; continue; }
    const [px, py, pz] = [p[i], p[i + 1], p[i + 2]];
    const d = Math.hypot(px - camera.position.x, py - camera.position.y, pz - camera.position.z);
    mask[y * w + x] = Math.max(1, Math.min(255, Math.round(d / 4)));
    const lift = py - groundAt(px, pz);
    if (d < 1.5 && lift > 0.3) blocked++;
    if (!subject || (lift < 0.3 && !subject.ground)) continue;
    if (subject.rings ? subject.rings.some((r) => inRing(r, px, pz)) : Math.hypot(px - subject.x, pz - subject.z) < subject.r) seen++;
  }
  const n = w * h;
  return { w, h, sky: sky / n, blocked: blocked / n, subject: subject ? seen / n : null, mask: b64(mask) };
}

// ---------- shapes and rays, whatever kind of mesh it is ----------

const isDropped = (a) => !!a && !a.isInterleavedBufferAttribute && !a.isGLBufferAttribute && !((a.array?.length ?? 0) >= a.count * a.itemSize);
const fetched = new WeakMap(); // attribute -> what the GPU has
const emptyScene = new T.Scene();

/** Draw a geometry once with our own material, and while its buffers are bound, ask WebGL for what is in them. */
function fetchBuffers(geometry) {
  const { position } = geometry.attributes;
  const { index } = geometry;
  const need = [position, index].filter((a) => isDropped(a) && !fetched.has(a));
  if (!need.length) return;
  const mesh = new T.Mesh(geometry, positionMaterial);
  mesh.frustumCulled = false;
  mesh.onAfterRender = () => {
    const gl = renderer.getContext();
    const where = gl.getAttribLocation(gl.getParameter(gl.CURRENT_PROGRAM), 'position');
    for (const a of need) {
      const buffer = a === index ? gl.getParameter(gl.ELEMENT_ARRAY_BUFFER_BINDING) : gl.getVertexAttrib(where, gl.VERTEX_ATTRIB_ARRAY_BUFFER_BINDING);
      if (!buffer) continue;
      const out = new a.array.constructor(a.count * a.itemSize);
      gl.bindBuffer(gl.COPY_READ_BUFFER, buffer);
      if (gl.getBufferParameter(gl.COPY_READ_BUFFER, gl.BUFFER_SIZE) >= out.byteLength) { gl.getBufferSubData(gl.COPY_READ_BUFFER, 0, out); fetched.set(a, out); }
      gl.bindBuffer(gl.COPY_READ_BUFFER, null);
    }
  };
  emptyScene.add(mesh);
  const target = renderer.getRenderTarget();
  renderer.setRenderTarget(floatTarget(4, 4));
  renderer.render(emptyScene, camera);
  renderer.setRenderTarget(target);
  emptyScene.clear();
}

const HALF = new Map([[Int8Array, 127], [Uint8Array, 255], [Uint8ClampedArray, 255], [Int16Array, 32767], [Uint16Array, 65535], [Int32Array, 2147483647], [Uint32Array, 4294967295]]);

/**
 * What a mesh draws: { index: list of vertex numbers or null, first, count (of index entries or vertices), from, to
 * (range of vertices used), at(i, matrix elements, out, o) }. Null if nobody can read it.
 */
function shape(o) {
  const geo = o.geometry;
  const pos = geo.attributes.position;
  if (isDropped(pos) || isDropped(geo.index)) fetchBuffers(geo);
  const array = pos.isInterleavedBufferAttribute ? pos.data.array : isDropped(pos) ? fetched.get(pos) : pos.array;
  let index = !geo.index ? null : isDropped(geo.index) ? fetched.get(geo.index) : geo.index.array;
  if (!array || index === undefined || geo.isInstancedBufferGeometry) return null; // custom instancing: only its shader knows where things are
  const stride = pos.isInterleavedBufferAttribute ? pos.data.stride : pos.itemSize;
  const offset = pos.isInterleavedBufferAttribute ? pos.offset : 0;
  const scale = pos.normalized ? 1 / (HALF.get(array.constructor) ?? 1) : 1;
  let all = index ? geo.index.count : pos.count;
  let first = Math.max(0, geo.drawRange.start);
  let count = Math.max(0, Math.min(all, geo.drawRange.count === Infinity ? all : first + geo.drawRange.count) - first);
  if (index && Array.isArray(o.ranges)) { // the far level of a region: many tiles in one mesh, which draws the ones it needs itself
    const shown = o.ranges.filter((r) => r.seen);
    all = count = shown.reduce((n, r) => n + r.count, 0);
    first = 0;
    const joined = new index.constructor(count);
    let k = 0;
    for (const r of shown) { joined.set(index.subarray(r.start, r.start + r.count), k); k += r.count; }
    index = joined;
  }
  let from = first;
  let to = first + count;
  if (index) { from = Infinity; to = 0; for (let i = first; i < first + count; i++) { const k = index[i]; if (k < from) from = k; if (k >= to) to = k + 1; } }
  return {
    index, first, count, from, to,
    /** World position of vertex i, written to out[k], out[k + 1], out[k + 2]. `e` = matrix elements. */
    at(i, e, out, k) {
      const x = array[offset + i * stride] * scale;
      const y = array[offset + i * stride + 1] * scale;
      const z = array[offset + i * stride + 2] * scale;
      out[k] = e[0] * x + e[4] * y + e[8] * z + e[12];
      out[k + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
      out[k + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
    },
  };
}

const ray = new T.Raycaster();
const worldBox = new T.Box3();
const spot = new T.Vector3();
/** Every surface along a ray, nearest first: { distance, point, object, face, instanceId }. */
function hitsOf(origin, direction, far = Infinity, meshes = visibleMeshes()) {
  ray.set(origin, direction);
  ray.near = 0;
  ray.far = far;
  const own = [];
  const plain = [];
  for (const o of meshes) (!o.isInstancedMesh && !o.isBatchedMesh && !o.isSkinnedMesh && (isDropped(o.geometry.attributes.position) || isDropped(o.geometry.index)) ? own : plain).push(o);
  const hits = ray.intersectObjects(plain, false);
  const t = new Float32Array(9);
  const [a, b, c] = [new T.Vector3(), new T.Vector3(), new T.Vector3()];
  for (const o of own) {
    if (o.geometry.boundingBox && !ray.ray.intersectBox(worldBox.copy(o.geometry.boundingBox).applyMatrix4(o.matrixWorld), spot)) continue;
    const s = shape(o);
    if (!s) continue;
    const e = o.matrixWorld.elements;
    for (let i = s.first; i + 2 < s.first + s.count; i += 3) {
      for (let k = 0; k < 3; k++) s.at(s.index ? s.index[i + k] : i + k, e, t, k * 3);
      if (!ray.ray.intersectTriangle(a.fromArray(t, 0), b.fromArray(t, 3), c.fromArray(t, 6), false, spot)) continue;
      const distance = spot.distanceTo(origin);
      if (distance <= far) hits.push({ distance, point: spot.clone(), object: o, face: null, instanceId: null });
    }
  }
  return hits.sort((p, q) => p.distance - q.distance);
}

/** What is drawn at a point of the picture, given as fractions from the top left. */
function pick(fx, fy, cam = camera) {
  ray.setFromCamera(new T.Vector2(fx * 2 - 1, 1 - fy * 2), cam);
  const hits = hitsOf(ray.ray.origin.clone(), ray.ray.direction.clone()).slice(0, 2);
  return hits.map((h) => ({ name: path(h.object), distance: Math.round(h.distance * 100) / 100, x: round(h.point.x), y: round(h.point.y), z: round(h.point.z), material: materialsOf(h.object)[h.face?.materialIndex ?? 0]?.name || materialsOf(h.object)[0]?.type || '', instance: h.instanceId ?? null }));
}
const round = (v) => Math.round(v * 100) / 100;

// ---------- floating, sunk and buried things ----------

const TOUCH = 0.12; // meters: closer than this counts as touching
const LIFT = 0.15; // a thing whose lowest point is higher than this above the ground doesn't stand on it

function floating({ maxTriangles = 8e6 } = {}) {
  const t0 = performance.now();
  const skipped = { declared: 0, points: 0, unreadable: 0, scenery: 0 };
  // Hills and a skyline outside the walkable world are scenery: nobody can walk up to them and there is no ground to compare with.
  const world = game.ctx.world?.bounds ?? null;
  const isScenery = (b) => {
    if (!world) return false;
    const [x, z] = [(b.min.x + b.max.x) / 2, (b.min.z + b.max.z) / 2];
    return x < world.minX || x > world.maxX || z < world.minZ || z > world.maxZ || b.max.x - b.min.x > (world.maxX - world.minX) * 1.5 || b.max.z - b.min.z > (world.maxZ - world.minZ) * 1.5;
  };
  const things = []; // one per connected part, or per instance
  const box = new T.Box3();
  const v = new T.Vector3();
  const m = new T.Matrix4();
  const m2 = new T.Matrix4();
  const pieces = []; // per plain mesh: { tri: 9 numbers per triangle, in the world, comp: which thing each belongs to }
  let triangles = 0;
  let truncated = false;

  const identity = new T.Matrix4().elements;
  const samples = new WeakMap(); // geometry -> local positions that say where a shape ends: the lowest ones and the extremes
  const samplesOf = (o, s) => {
    if (samples.has(o.geometry)) return samples.get(o.geometry);
    const n = s.to - s.from;
    const p = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) s.at(s.from + i, identity, p, i * 3);
    let used = Array.from({ length: n }, (_, i) => i);
    if (s.index) { const u = new Uint8Array(n); for (let i = s.first; i < s.first + s.count; i++) u[s.index[i] - s.from] = 1; used = used.filter((i) => u[i]); }
    const order = [...used].sort((a, b) => p[a * 3 + 1] - p[b * 3 + 1]);
    const chosen = new Set(order.slice(0, 24));
    for (let i = 0; i < used.length; i += Math.max(1, Math.floor(used.length / 200))) chosen.add(used[i]);
    for (const k of [0, 2]) {
      let [lo, hi] = [order[0], order[0]];
      for (const i of used) { if (p[i * 3 + k] < p[lo * 3 + k]) lo = i; if (p[i * 3 + k] > p[hi * 3 + k]) hi = i; }
      chosen.add(lo).add(hi);
    }
    chosen.add(order[order.length - 1]);
    const out = new Float32Array(chosen.size * 3);
    [...chosen].forEach((i, k) => out.set(p.subarray(i * 3, i * 3 + 3), k * 3));
    samples.set(o.geometry, out);
    return out;
  };
  const addInstance = (o, local, matrix, index) => {
    if (Math.abs(matrix.determinant()) < 1e-9) return; // scaled to nothing: how instances are hidden
    const pts = [];
    box.makeEmpty();
    let lift = Infinity;
    for (let i = 0; i < local.length; i += 3) {
      v.set(local[i], local[i + 1], local[i + 2]).applyMatrix4(matrix);
      if (!Number.isFinite(v.x + v.y + v.z)) { skipped.points++; continue; }
      box.expandByPoint(v);
      pts.push(v.x, v.y, v.z);
      lift = Math.min(lift, v.y - groundAt(v.x, v.z));
    }
    if (!pts.length) return;
    if (isScenery(box)) { skipped.scenery++; return; }
    things.push({ object: o, instance: index, pts, box: box.clone(), lift, grounded: lift <= LIFT, cutout: materialsOf(o).some((x) => cutOf(x) > 0), tris: 0, kind: 'instance' });
  };

  for (const o of visibleMeshes()) {
    if (declared(o)) { skipped.declared++; continue; }
    const geo = o.geometry;
    const s = shape(o);
    if (!s) { skipped.unreadable++; continue; }
    if (o.isInstancedMesh) {
      const local = samplesOf(o, s);
      for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, m); addInstance(o, local, m2.multiplyMatrices(o.matrixWorld, m), i); }
      continue;
    }
    if (o.isBatchedMesh) { // parts share one buffer; describe each geometry by its own range
      const count = o.instanceCount ?? 0;
      const cache = new Map();
      for (let i = 0, seen = 0; seen < count && i < 1e6; i++) {
        let shown;
        try { shown = o.getVisibleAt(i); } catch { continue; }
        seen++;
        if (!shown) continue;
        const id = o.getGeometryIdAt(i);
        if (!cache.has(id)) {
          const r = o.getGeometryRangeAt(id);
          const a = [];
          const p = [0, 0, 0];
          for (let k = 0; k < r.count; k += Math.max(1, Math.floor(r.count / 240))) { s.at(s.index ? s.index[r.start + k] : r.start + k, identity, p, 0); a.push(...p); }
          let low = Infinity;
          for (let k = 0; k < r.count; k++) { s.at(s.index ? s.index[r.start + k] : r.start + k, identity, p, 0); if (p[1] < low) { low = p[1]; a.push(...p); } }
          cache.set(id, a);
        }
        o.getMatrixAt(i, m);
        addInstance(o, cache.get(id), m2.multiplyMatrices(o.matrixWorld, m), i);
      }
      continue;
    }
    if (o.isSkinnedMesh) { addInstance(o, samplesOf(o, s), o.matrixWorld, null); continue; }

    // A plain mesh: split it into connected parts, joining vertices that share a position.
    const nt = Math.floor(s.count / 3);
    if (nt <= 0) continue;
    const firstThing = things.length;
    if (triangles + nt > maxTriangles) { truncated = true; continue; }
    triangles += nt;
    const nv = s.to - s.from;
    const world = new Float32Array(nv * 3);
    for (let i = 0; i < nv; i++) s.at(s.from + i, o.matrixWorld.elements, world, i * 3);
    const parent = new Int32Array(nv);
    for (let i = 0; i < nv; i++) parent[i] = i;
    const find = (a) => { while (parent[a] !== a) a = parent[a] = parent[parent[a]]; return a; };
    // Vertices in the same millimeter are one point. A hash table of numbers: strings would be ten times slower.
    const size = 2 ** Math.ceil(Math.log2(nv * 2 + 2));
    const table = new Int32Array(size).fill(-1);
    const mm = new Int32Array(nv * 3);
    for (let i = 0; i < nv * 3; i++) mm[i] = Math.round(world[i] * 1000);
    for (let i = 0; i < nv; i++) {
      const [x, y, z] = [mm[i * 3], mm[i * 3 + 1], mm[i * 3 + 2]];
      let h = (Math.imul(x, 73856093) ^ Math.imul(y, 19349663) ^ Math.imul(z, 83492791)) >>> 0;
      for (h &= size - 1; table[h] >= 0; h = (h + 1) & (size - 1)) { const j = table[h]; if (mm[j * 3] === x && mm[j * 3 + 1] === y && mm[j * 3 + 2] === z) break; }
      if (table[h] < 0) table[h] = i;
      else parent[find(i)] = find(table[h]);
    }
    const tri = new Float32Array(nt * 9);
    const corner = new Int32Array(nt);
    const used = new Uint8Array(nv);
    for (let t = 0; t < nt; t++) {
      const i = s.first + t * 3;
      const a = (s.index ? s.index[i] : i) - s.from;
      const b = (s.index ? s.index[i + 1] : i + 1) - s.from;
      const c = (s.index ? s.index[i + 2] : i + 2) - s.from;
      parent[find(b)] = find(a);
      parent[find(c)] = find(a);
      corner[t] = a;
      used[a] = used[b] = used[c] = 1;
      for (let k = 0; k < 3; k++) { tri[t * 9 + k] = world[a * 3 + k]; tri[t * 9 + 3 + k] = world[b * 3 + k]; tri[t * 9 + 6 + k] = world[c * 3 + k]; }
    }
    const cutout = materialsOf(o).some((x) => cutOf(x) > 0);
    const thingOf = new Int32Array(nv).fill(-1); // root vertex -> thing
    for (let i = 0; i < nv; i++) {
      if (!used[i]) continue;
      const r = find(i);
      if (thingOf[r] < 0) { thingOf[r] = things.length; things.push({ object: o, instance: null, pts: null, box: new T.Box3(), lift: Infinity, grounded: false, cutout, tris: 0, kind: 'part' }); }
      const th = things[thingOf[r]];
      const [x, y, z] = [world[i * 3], world[i * 3 + 1], world[i * 3 + 2]];
      if (!Number.isFinite(x + y + z)) { skipped.points++; continue; }
      const { min, max } = th.box;
      if (x < min.x) min.x = x;
      if (x > max.x) max.x = x;
      if (y < min.y) min.y = y;
      if (y > max.y) max.y = y;
      if (z < min.z) min.z = z;
      if (z > max.z) max.z = z;
      const l = y - groundAt(x, z);
      if (l < th.lift) { th.lift = l; if (l <= LIFT) th.grounded = true; }
    }
    const comp = new Int32Array(nt);
    for (let t = 0; t < nt; t++) things[(comp[t] = thingOf[find(corner[t])])].tris++;
    const place = new Int32Array(things.length - firstThing); // new number of each part, once the scenery is left out
    let kept = firstThing;
    for (let i = firstThing; i < things.length; i++) { if (!things[i].box.isEmpty() && isScenery(things[i].box)) { place[i - firstThing] = -1; skipped.scenery++; } else { place[i - firstThing] = kept; things[kept++] = things[i]; } }
    if (kept === things.length) { pieces.push({ tri, comp }); continue; }
    things.length = kept;
    let n = 0;
    for (let t = 0; t < nt; t++) { const id = place[comp[t] - firstThing]; if (id < 0) continue; comp[n] = id; tri.copyWithin(n * 9, t * 9, t * 9 + 9); n++; }
    triangles -= nt - n;
    pieces.push({ tri: tri.subarray(0, n * 9), comp: comp.subarray(0, n) });
  }
  for (let i = things.length - 1; i >= 0; i--) if (things[i].box.isEmpty()) things[i].grounded = true; // nothing but broken points: counted in skipped.points

  // All triangles in one row, each with its box.
  const N = pieces.reduce((n, p) => n + p.comp.length, 0);
  const TRI = new Float32Array(N * 9);
  const COMP = new Int32Array(N);
  { let k = 0; for (const p of pieces) { TRI.set(p.tri, k * 9); COMP.set(p.comp, k); k += p.comp.length; } pieces.length = 0; }
  const BOX = new Float32Array(N * 6); // x0 x1 y0 y1 z0 z1
  for (let t = 0; t < N; t++) for (let k = 0; k < 3; k++) {
    const [a, b, c] = [TRI[t * 9 + k], TRI[t * 9 + 3 + k], TRI[t * 9 + 6 + k]];
    BOX[t * 6 + k * 2] = a < b ? (a < c ? a : c) : b < c ? b : c;
    BOX[t * 6 + k * 2 + 1] = a > b ? (a > c ? a : c) : b > c ? b : c;
  }

  // Which of the things in the air touch something? Things that touch form a cluster; one of it on the ground is enough.
  const root = new Int32Array(things.length);
  for (let i = 0; i < root.length; i++) root[i] = i;
  const top = (a) => { while (root[a] !== a) a = root[a] = root[root[a]]; return a; };
  const held = Uint8Array.from(things, (t) => (t.grounded ? 1 : 0));
  const join = (a, b) => { a = top(a); b = top(b); if (a === b) return; root[a] = b; held[b] |= held[a]; };
  const air = [];
  things.forEach((t, i) => { if (!t.grounded) air.push(i); });
  const loose = () => air.filter((i) => !held[top(i)]);

  // Triangles go into cubes of 3 m, found by a hash of their place. Two cubes may share a slot: that only costs time,
  // because every triangle's box is looked at before it counts.
  const CELL = 3;
  const SLOTS = 1 << 20;
  const cell = (v) => Math.floor(v / CELL);
  const slot = (ix, iy, iz) => ((Math.imul(ix, 73856093) ^ Math.imul(iy, 19349663) ^ Math.imul(iz, 83492791)) >>> 0) & (SLOTS - 1);
  const cubes = (b, fn) => { for (let ix = cell(b.min.x - 1); ix <= cell(b.max.x + 1); ix++) for (let iy = cell(b.min.y - 1); iy <= cell(b.max.y + 1); iy++) for (let iz = cell(b.min.z - 1); iz <= cell(b.max.z + 1); iz++) fn(slot(ix, iy, iz)); };
  /** Slots near the things listed in `near`, filled with every triangle that `take` accepts. */
  function makeGrid(near, take) {
    const open = new Uint8Array(SLOTS);
    for (const id of near) cubes(things[id].box, (k) => { open[k] = 1; });
    const start = new Int32Array(SLOTS + 1);
    let list = null;
    const visit = (put) => {
      for (let t = 0; t < N; t++) {
        if (!take(t)) continue;
        const [q, b] = [t * 9, t * 6];
        const [x0, x1, y0, y1, z0, z1] = [cell(BOX[b]), cell(BOX[b + 1]), cell(BOX[b + 2]), cell(BOX[b + 3]), cell(BOX[b + 4]), cell(BOX[b + 5])];
        const many = (x1 - x0 + 1) * (y1 - y0 + 1) * (z1 - z0 + 1) > 8;
        let nx = 0, ny = 0, nz = 0, d = 0, reach = Infinity;
        if (many) { // a long wall that runs at an angle: leave out the cubes its plane doesn't cross
          const [ux, uy, uz, wx, wy, wz] = [TRI[q + 3] - TRI[q], TRI[q + 4] - TRI[q + 1], TRI[q + 5] - TRI[q + 2], TRI[q + 6] - TRI[q], TRI[q + 7] - TRI[q + 1], TRI[q + 8] - TRI[q + 2]];
          nx = uy * wz - uz * wy; ny = uz * wx - ux * wz; nz = ux * wy - uy * wx;
          d = nx * TRI[q] + ny * TRI[q + 1] + nz * TRI[q + 2];
          reach = (Math.abs(nx) + Math.abs(ny) + Math.abs(nz)) * (CELL / 2) * 1.001;
        }
        for (let ix = x0; ix <= x1; ix++) for (let iy = y0; iy <= y1; iy++) for (let iz = z0; iz <= z1; iz++) {
          if (many && Math.abs(nx * (ix + 0.5) * CELL + ny * (iy + 0.5) * CELL + nz * (iz + 0.5) * CELL - d) > reach) continue;
          const k = slot(ix, iy, iz);
          if (open[k]) put(k, t);
        }
      }
    };
    visit((k) => { start[k + 1]++; });
    for (let k = 0; k < SLOTS; k++) start[k + 1] += start[k];
    list = new Int32Array(start[SLOTS]);
    const at = start.slice(0, SLOTS);
    visit((k, t) => { list[at[k]++] = t; });
    return { start, list };
  }

  const tri3 = new T.Triangle();
  const near = new T.Vector3();
  /** Join thing `self` with whatever has a surface within `tol` of this point. Neighbouring cubes only when it is close. */
  const touchAt = (g, x, y, z, self, tol) => {
    for (let ix = cell(x - tol); ix <= cell(x + tol); ix++) for (let iy = cell(y - tol); iy <= cell(y + tol); iy++) for (let iz = cell(z - tol); iz <= cell(z + tol); iz++) {
      const k = slot(ix, iy, iz);
      for (let i = g.start[k]; i < g.start[k + 1]; i++) {
        const t = g.list[i];
        const b = t * 6;
        if (x < BOX[b] - tol || x > BOX[b + 1] + tol || y < BOX[b + 2] - tol || y > BOX[b + 3] + tol || z < BOX[b + 4] - tol || z > BOX[b + 5] + tol) continue;
        const r = top(COMP[t]);
        if (r === top(self)) continue;
        tri3.a.fromArray(TRI, t * 9);
        tri3.b.fromArray(TRI, t * 9 + 3);
        tri3.c.fromArray(TRI, t * 9 + 6);
        tri3.closestPointToPoint(v.set(x, y, z), near);
        if (near.distanceToSquared(v) <= tol * tol) join(self, r);
      }
    }
  };
  // The triangles of each thing, one list after the other.
  const first = new Int32Array(things.length + 1);
  for (let t = 0; t < N; t++) first[COMP[t] + 1]++;
  for (let i = 0; i < things.length; i++) first[i + 1] += first[i];
  const own = new Int32Array(N);
  { const at = first.slice(0, things.length); for (let t = 0; t < N; t++) own[at[COMP[t]]++] = t; }
  // Points along the edges of its triangles, so a long beam is tested over its whole length.
  const surface = (id, fn, most = 400) => {
    const th = things[id];
    if (th.pts) { for (let i = 0; i < th.pts.length; i += 3) if (fn(th.pts[i], th.pts[i + 1], th.pts[i + 2])) return; return; }
    const step = Math.max(1, Math.floor((first[id + 1] - first[id]) / most));
    for (let n = first[id]; n < first[id + 1]; n += step) {
      const k = own[n] * 9;
      for (let e = 0; e < 3; e++) {
        const a = k + e * 3;
        const b = k + ((e + 1) % 3) * 3;
        const [dx, dy, dz] = [TRI[b] - TRI[a], TRI[b + 1] - TRI[a + 1], TRI[b + 2] - TRI[a + 2]];
        const cuts = Math.min(40, Math.max(1, Math.ceil(Math.hypot(dx, dy, dz))));
        for (let s = 0; s < cuts; s++) { const f = s / cuts; if (fn(TRI[a] + dx * f, TRI[a + 1] + dy * f, TRI[a + 2] + dz * f)) return; }
      }
    }
  };
  if (air.length) { // its points against everybody's triangles
    const g = makeGrid(air, () => true);
    for (const id of air) {
      if (held[top(id)]) continue;
      const tol = things[id].cutout ? 1 : TOUCH;
      surface(id, (x, y, z) => { touchAt(g, x, y, z, id, tol); return held[top(id)] === 1; });
    }
  }
  // Instances also hold each other, and small ones hold what is not an instance: a crown on a trunk, a lamp head on a
  // pole. Only their boxes are known, and those have to meet.
  if (things.some((t) => t.kind === 'instance') && loose().length) {
    const open = new Map();
    for (const id of loose()) cubes(things[id].box, (k) => { if (!open.has(k)) open.set(k, []); });
    things.forEach((t, id) => { if (t.kind === 'instance') cubes(t.box, (k) => open.get(k)?.push(id)); });
    for (const id of loose()) {
      const b = things[id].box;
      cubes(b, (k) => {
        for (const other of open.get(k)) {
          if (other === id || top(other) === top(id)) continue;
          const q = things[other].box;
          if (things[id].kind !== 'instance' && (q.max.x - q.min.x > 3 || q.max.z - q.min.z > 3)) continue;
          if (b.min.x <= q.max.x + TOUCH && b.max.x >= q.min.x - TOUCH && b.min.y <= q.max.y + TOUCH && b.max.y >= q.min.y - TOUCH && b.min.z <= q.max.z + TOUCH && b.max.z >= q.min.z - TOUCH) join(id, other);
        }
      });
    }
  }
  // And the other way round: a roof slab on thin posts touches with its middle, not with its corners.
  {
    const left = loose();
    if (left.length) {
      const isLeft = new Uint8Array(things.length);
      for (const id of left) isLeft[id] = 1;
      const g = makeGrid(left, (t) => isLeft[COMP[t]] === 1);
      for (let t = 0; t < N; t++) for (let k = 0; k < 9; k += 3) {
        const [x, y, z] = [TRI[t * 9 + k], TRI[t * 9 + k + 1], TRI[t * 9 + k + 2]];
        const s0 = slot(cell(x), cell(y), cell(z));
        if (g.start[s0] === g.start[s0 + 1] && !isLeft[COMP[t]]) continue;
        touchAt(g, x, y, z, COMP[t], TOUCH);
      }
    }
  }

  const size = new T.Vector3();
  const mid = new T.Vector3();
  const describe = (t) => {
    t.box.getSize(size);
    t.box.getCenter(mid);
    return { name: path(t.object), instance: t.instance, kind: t.kind, simplified: isSimplified(t.object), x: round(mid.x), y: round(t.box.min.y), z: round(mid.z), size: [round(size.x), round(size.y), round(size.z)], lift: round(t.lift), ground: round(groundAt(mid.x, mid.z)), triangles: t.tris };
  };
  // One finding per cluster of touching parts that hangs in the air, described by its lowest part.
  const clusters = new Map();
  for (const id of air) {
    const r = top(id);
    if (held[r]) continue;
    const c = clusters.get(r);
    if (!c) clusters.set(r, { id, count: 1, box: things[id].box.clone() });
    else { c.count++; c.box.union(things[id].box); if (things[id].lift < things[c.id].lift) c.id = id; }
  }
  const floats = [...clusters.values()].map((c) => {
    const d = describe(things[c.id]);
    c.box.getSize(size);
    c.box.getCenter(mid);
    return { ...d, id: c.id, x: round(mid.x), z: round(mid.z), y: round(c.box.min.y), size: [round(size.x), round(size.y), round(size.z)], parts: c.count };
  }).sort((a, b) => b.size[0] * b.size[2] + b.size[1] - a.size[0] * a.size[2] - a.size[1]);
  // How far is it really from what it should stand on? Drop from its lowest points: a little inside its outline, and a
  // little outside, because a roof may have a hole under what stands on it.
  const drops = [];
  for (const f of floats.slice(0, 60)) {
    const low = [];
    for (let i = first[f.id]; i < first[f.id + 1]; i++) for (let k = 0; k < 9; k += 3) { const q = own[i] * 9 + k; if (TRI[q + 1] < f.y + 0.05) low.push([TRI[q], TRI[q + 1], TRI[q + 2]]); }
    for (let i = 0; i < Math.min(8, low.length); i++) {
      const [x, y, z] = low[Math.floor((i * low.length) / Math.min(8, low.length))];
      const d = Math.hypot(f.x - x, f.z - z) || 1;
      for (const step of [0.05, -0.05]) drops.push({ f, self: top(f.id), x: x + ((f.x - x) / d) * step, y: y - 0.005, z: z + ((f.z - z) / d) * step, best: -Infinity, on: -1 });
    }
    Object.assign(f, { above: null, on: null, edge: null });
  }
  if (drops.length) {
    const under = new Map();
    for (const d of drops) { const k = slot(cell(d.x), 0, cell(d.z)); const l = under.get(k); if (l) l.push(d); else under.set(k, [d]); }
    const open = new Uint8Array(SLOTS);
    for (const k of under.keys()) open[k] = 1;
    for (let t = 0; t < N; t++) {
      const b = t * 6;
      for (let ix = cell(BOX[b]); ix <= cell(BOX[b + 1]); ix++) for (let iz = cell(BOX[b + 4]); iz <= cell(BOX[b + 5]); iz++) {
        const k = slot(ix, 0, iz);
        if (!open[k]) continue;
        for (const d of under.get(k)) {
          if (d.x < BOX[b] || d.x > BOX[b + 1] || d.z < BOX[b + 4] || d.z > BOX[b + 5] || BOX[b + 2] > d.y || top(COMP[t]) === d.self) continue;
          const q = t * 9;
          const [ax, az, bx, bz, cx, cz] = [TRI[q], TRI[q + 2], TRI[q + 3], TRI[q + 5], TRI[q + 6], TRI[q + 8]];
          const det = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
          if (Math.abs(det) < 1e-9) continue; // upright: nothing can stand on it
          const u = ((bz - cz) * (d.x - cx) + (cx - bx) * (d.z - cz)) / det;
          const w = ((cz - az) * (d.x - cx) + (ax - cx) * (d.z - cz)) / det;
          if (u < 0 || w < 0 || u + w > 1) continue;
          const y = u * TRI[q + 1] + w * TRI[q + 4] + (1 - u - w) * TRI[q + 7];
          if (y <= d.y && y > d.best) { d.best = y; d.on = COMP[t]; }
        }
      }
    }
    for (const { f, x, y, z, best, on } of drops) if (on >= 0 && (f.above === null || y - best < f.above)) Object.assign(f, { above: round(y + 0.005 - best), on: path(things[on].object), edge: [round(x), round(y), round(z)] });
  }
  for (const f of floats) delete f.id;

  // Sunk or buried: instances one by one, props as a whole (a plinth may well have an anchor under the ground).
  const buried = [];
  const sunk = [];
  const gaps = [];
  const wholes = new Map(); // prop -> all of its shown parts as one thing
  const judge = (t) => {
    t.box.getSize(size);
    t.box.getCenter(mid);
    const g = groundAt(mid.x, mid.z);
    const below = g - t.box.min.y;
    if (t.box.max.y < g - 0.02) buried.push(describe(t));
    else if (below > 0.6 || (below > 0.05 && below > 0.35 * size.y)) sunk.push({ ...describe(t), below: round(below) });
  };
  for (const t of things) {
    if (t.kind === 'instance') { judge(t); continue; }
    let prop = null;
    for (const p of ancestors(t.object)) if (p.name?.startsWith('model:prop:')) { prop = p; break; }
    if (!prop) continue;
    const w = wholes.get(prop);
    if (!w) wholes.set(prop, { object: prop, instance: null, kind: 'prop', box: t.box.clone(), lift: t.lift, tris: t.tris });
    else { w.box.union(t.box); w.lift = Math.min(w.lift, t.lift); w.tris += t.tris; }
  }
  for (const w of wholes.values()) judge(w);
  // A big thing can stand on the ground at one corner and hang in the air at the other. Walk along its lowest rim, half a
  // meter at a time: the ground can drop away between two corners.
  const edge = new Map();
  for (let t = 0; t < N; t++) {
    const id = COMP[t];
    const th = things[id];
    if (!th.grounded || th.box.max.y - th.box.min.y < 2 || (th.box.max.x - th.box.min.x) * (th.box.max.z - th.box.min.z) < 20) continue;
    const rim = th.box.min.y + 0.02;
    if (BOX[t * 6 + 2] > rim) continue;
    for (let e = 0; e < 3; e++) {
      const a = t * 9 + e * 3;
      const b = t * 9 + ((e + 1) % 3) * 3;
      if (TRI[a + 1] > rim || TRI[b + 1] > rim) continue;
      const n = Math.min(400, Math.max(1, Math.ceil(Math.hypot(TRI[b] - TRI[a], TRI[b + 2] - TRI[a + 2]) / 0.5)));
      for (let s = 0; s <= n; s++) {
        const f = s / n;
        const x = TRI[a] + (TRI[b] - TRI[a]) * f;
        const z = TRI[a + 2] + (TRI[b + 2] - TRI[a + 2]) * f;
        const l = TRI[a + 1] + (TRI[b + 1] - TRI[a + 1]) * f - groundAt(x, z);
        const w = edge.get(id);
        if (!w) edge.set(id, { l, x, z });
        else if (l > w.l) Object.assign(w, { l, x, z });
      }
    }
  }
  for (const [id, e] of edge) if (e.l > LIFT) gaps.push({ ...describe(things[id]), gap: round(e.l), x: round(e.x), z: round(e.z), ground: round(groundAt(e.x, e.z)) });
  return { things: things.length, simplified: things.filter((t) => isSimplified(t.object)).length, at: [round(camera.position.x), round(camera.position.z)], triangles, inAir: air.length, skipped, truncated, floats: floats.slice(0, 200), floatCount: floats.length, buried: buried.slice(0, 100), buriedCount: buried.length, sunk: sunk.sort((a, b) => b.below - a.below).slice(0, 100), sunkCount: sunk.length, gaps: gaps.sort((a, b) => b.gap - a.gap).slice(0, 100), gapCount: gaps.length, ms: Math.round(performance.now() - t0) };
}

// ---------- z-fighting ----------

/**
 * Draw the current view several times without letting the world move: once as it is, then with the near plane and the
 * camera changed by next to nothing. The picture stays the same except where two surfaces share a depth and the
 * winner flips. Returns the share of such pixels and the worst places, named by picking both surfaces.
 */
function flicker({ w = 960, h = 540, minBlob = 25, minDiff = 20 } = {}) {
  const cam = camera.clone();
  cam.aspect = camera.aspect;
  const gl = renderer.getContext();
  const canvas = renderer.domElement;
  const [cw, ch] = [canvas.width, canvas.height];
  const shadow = [renderer.shadowMap.autoUpdate, renderer.shadowMap.needsUpdate];
  const grab = (near, forward) => {
    cam.near = near;
    cam.position.copy(camera.position);
    if (forward) cam.position.add(new T.Vector3(0, 0, -forward).applyQuaternion(camera.quaternion));
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
    renderer.setRenderTarget(null);
    renderer.render(scene, cam);
    const px = new Uint8Array(cw * ch * 4);
    gl.readPixels(0, 0, cw, ch, gl.RGBA, gl.UNSIGNED_BYTE, px); // same task as the draw, so the buffer is still there
    return px;
  };
  const n = camera.near;
  const base = grab(n, 0);
  renderer.shadowMap.autoUpdate = false; // the light has not moved; keep one shadow map for all frames
  const frames = [grab(n * 1.0371, 0), grab(n * 0.9713, 0), grab(n * 1.0113, 0.0004), grab(n, 0)];
  const again = frames.pop(); // same settings twice: anything that differs here is animation or noise, not z-fighting
  [renderer.shadowMap.autoUpdate, renderer.shadowMap.needsUpdate] = shadow;

  const sx = Math.max(1, Math.round(cw / w));
  const [W, H] = [Math.floor(cw / sx), Math.floor(ch / sx)];
  const mark = new Uint8Array(W * H);
  let flips = 0;
  let noise = 0;
  const diff = (a, b, i) => Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
  for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) {
    const i = (y * cw + x) * 4;
    if (diff(base, again, i) >= minDiff) { noise++; continue; }
    if (frames.some((f) => diff(base, f, i) >= minDiff)) {
      flips++;
      const mx = Math.floor(x / sx);
      const my = Math.floor((ch - 1 - y) / sx);
      if (mx < W && my < H) mark[my * W + mx] = 1;
    }
  }
  // Group nearby flips; single pixels along edges are antialiasing, not fighting surfaces.
  const seen = new Uint8Array(W * H);
  const blobs = [];
  const R = 3;
  for (let s = 0; s < W * H; s++) {
    if (!mark[s] || seen[s]) continue;
    const stack = [s];
    seen[s] = 1;
    const b = { n: 0, x0: W, x1: 0, y0: H, y1: 0, cells: [] };
    while (stack.length) {
      const c = stack.pop();
      const x = c % W;
      const y = (c - x) / W;
      b.n++;
      if (b.cells.length < 4000) b.cells.push(c);
      b.x0 = Math.min(b.x0, x); b.x1 = Math.max(b.x1, x); b.y0 = Math.min(b.y0, y); b.y1 = Math.max(b.y1, y);
      for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) {
        const [nx, ny] = [x + dx, y + dy];
        if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
        const k = ny * W + nx;
        if (mark[k] && !seen[k]) { seen[k] = 1; stack.push(k); }
      }
    }
    if (b.n >= minBlob) blobs.push(b);
  }
  blobs.sort((a, b) => b.n - a.n);
  const places = blobs.slice(0, 5).map((b) => {
    const c = b.cells[Math.floor(b.cells.length / 2)];
    const [fx, fy] = [((c % W) + 0.5) / W, (Math.floor(c / W) + 0.5) / H];
    const hits = pick(fx, fy);
    return { pixels: b.n * sx * sx, box: [b.x0 / W, b.y0 / H, (b.x1 + 1) / W, (b.y1 + 1) / H].map((q) => Math.round(q * 1000) / 1000), at: [Math.round(fx * 1000) / 1000, Math.round(fy * 1000) / 1000], first: hits[0] ?? null, second: hits[1] ?? null, apart: hits.length > 1 ? Math.round((hits[1].distance - hits[0].distance) * 1000) / 1000 : null };
  });
  const inBlobs = blobs.reduce((a, b) => a + b.n, 0) * sx * sx;
  return { share: inBlobs / (cw * ch), flips, noise: noise / (cw * ch), blobs: blobs.length, places };
}

// ---------- the ground you see and the ground you stand on ----------

/** One tile seen from above: visible height minus walking height, 16-bit centimeters (32767 = nothing drawn there). */
function groundTile(x0, z0, size, px, above = 0.45) {
  let hi = -Infinity;
  let lo = Infinity;
  for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) { const g = groundAt(x0 + (size * i) / 8, z0 + (size * j) / 8); hi = Math.max(hi, g); lo = Math.min(lo, g); }
  const cam = new T.OrthographicCamera(-size / 2, size / 2, size / 2, -size / 2, 0, hi - lo + above + 6);
  cam.position.set(x0 + size / 2, hi + above, z0 + size / 2);
  cam.up.set(0, 0, -1);
  cam.lookAt(x0 + size / 2, hi - 10, z0 + size / 2);
  cam.updateMatrixWorld(true);
  cam.updateProjectionMatrix();
  const p = positions(cam, px, px);
  const out = new Int16Array(px * px);
  for (let j = 0; j < px; j++) for (let i = 0; i < px; i++) {
    const k = ((px - 1 - j) * px + i) * 4; // row 0 = north
    out[j * px + i] = p[k + 3] === 0 ? 32767 : Math.max(-30000, Math.min(30000, Math.round((p[k + 1] - groundAt(p[k], p[k + 2])) * 100)));
  }
  return out;
}
function ground({ minX, minZ, maxX, maxZ, tile = 32, px = 64 }) {
  const nx = Math.ceil((maxX - minX) / tile);
  const nz = Math.ceil((maxZ - minZ) / tile);
  const [w, h] = [nx * px, nz * px];
  const all = new Int16Array(w * h);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const t = groundTile(minX + i * tile, minZ + j * tile, tile, px);
    for (let y = 0; y < px; y++) all.set(t.subarray(y * px, (y + 1) * px), (j * px + y) * w + i * px);
  }
  return { w, h, cell: tile / px, minX, minZ, cm: b64(new Uint8Array(all.buffer)) };
}

// ---------- a good look at one thing ----------

/** A view (query string) that shows a box of this size at (x, y, z) from the side with the clearest line of sight. */
function viewOf({ x, y, z, size = [1, 1, 1] }) {
  const reach = Math.max(0.5, Math.hypot(...size) / 2);
  const c = new T.Vector3(x, y + size[1] / 2, z);
  const dist = Math.min(400, Math.max(4, reach * 3.2));
  const meshes = visibleMeshes();
  let best = null;
  for (const pitch of [12, 28, 55]) for (let az = 20; az < 360; az += 40) {
    const [a, p] = [(az * Math.PI) / 180, (pitch * Math.PI) / 180];
    const dir = new T.Vector3(Math.sin(a) * Math.cos(p), Math.sin(p), -Math.cos(a) * Math.cos(p));
    const hit = hitsOf(c.clone().addScaledVector(dir, reach * 1.05), dir, dist, meshes)[0];
    const clear = hit ? hit.distance : dist;
    const eye = c.clone().addScaledVector(dir, reach * 1.05 + clear * 0.95);
    if (eye.y < groundAt(eye.x, eye.z) + 0.4) continue;
    if (!best || clear > best.clear + 0.01) best = { clear, eye, az, pitch };
    if (clear >= dist * 0.98) break;
  }
  if (!best) return null;
  const { eye } = best;
  const d = c.clone().sub(eye);
  const yaw = ((Math.atan2(d.x, -d.z) * 180) / Math.PI + 360) % 360;
  return `pos=${eye.x.toFixed(2)},${eye.y.toFixed(2)},${eye.z.toFixed(2)}&look=${yaw.toFixed(1)},${((Math.asin(d.y / d.length()) * 180) / Math.PI).toFixed(1)}&fly=1`;
}

// ---------- textures ----------

function materials() {
  const bad = [];
  const seen = new Set();
  let textures = 0;
  let bytes = 0;
  let closed = 0; // on the GPU, and the picture in main memory let go of: fine, but its size is no longer known
  scene.traverse((o) => {
    if (!o.material) return;
    for (const m of materialsOf(o)) {
      if (seen.has(m)) continue;
      seen.add(m);
      const slots = Object.entries(m).filter(([, x]) => x?.isTexture);
      for (const [k, u] of Object.entries(m.uniforms ?? {})) if (u?.value?.isTexture) slots.push([k, u.value]);
      for (const [slot, t] of slots) {
        if (t.isRenderTargetTexture || seen.has(t)) continue;
        seen.add(t);
        textures++;
        const img = t.isCompressedTexture ? t.mipmaps?.[0] : (t.image ?? t.source?.data);
        const [w, h] = [img?.width ?? img?.videoWidth ?? 0, img?.height ?? img?.videoHeight ?? 0];
        const gpu = renderer.properties.has(t) ? renderer.properties.get(t) : null;
        if (img && w === 0 && gpu?.__webglTexture && t.version > 0 && gpu.__version === t.version) { closed++; continue; }
        bytes += w * h * (t.isCompressedTexture ? 1 : 4) * (t.generateMipmaps || t.mipmaps?.length > 1 ? 4 / 3 : 1) * (img?.depth ?? 1);
        if (!img || w === 0 || h === 0 || (img.complete === false)) bad.push({ object: path(o), material: m.name || m.type, slot, texture: t.name || t.source?.data?.src || t.uuid, why: !img ? 'no picture' : w === 0 || h === 0 ? 'picture of size 0' : 'picture never finished loading' });
      }
    }
  });
  const streamed = closed ? (window.__stream?.stats.modelTextureMB ?? 0) : 0; // the stream system knows what it uploaded
  return { materials: [...seen].filter((x) => x.isMaterial).length, textures, closed, megabytes: Math.round((bytes / 1e6 + streamed) * 10) / 10, bad };
}

window.__qa = { T, positions, look, pick, shape, floating, flicker, ground, viewOf, materials, path, visibleMeshes };
