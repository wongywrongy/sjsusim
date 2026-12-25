/**
 * Draws the street furniture: every item is an instance in one BatchedMesh with one material, so all of it together is
 * one draw call per pass. The shapes come from public/models/streets/furniture.glb (blender/streets/build_furniture.py).
 * Signal lenses take their state from the instance color: red, yellow, green, or hand and person.
 */
import { BatchedMesh, BufferAttribute, BufferGeometry, Color, Group, Matrix4, MeshStandardMaterial, Quaternion, Vector3, type Mesh, type Object3D } from 'three';
import type { GameContext } from '../../shared/types';
import { fileUrl } from './data';
import type { Item, ItemKind } from './furniture';
import type { Signals } from './signals';
import { type Cell, type SignAtlas, createSignAtlas } from './signs';

/** Meters: near shape up to the first, far shape up to the second, nothing beyond. */
const REACH: Record<ItemKind, [near: number, far: number]> = {
  pole: [45, 650], arm: [70, 650], head: [38, 420], pedpole: [30, 230], walk: [30, 230], stop: [40, 260], signpost: [30, 170], blade: [170, 170], hydrant: [28, 170], bus: [30, 230], flex: [16, 110],
  rail: [40, 260], drum: [25, 170], barricade: [35, 230], closed: [230, 230], panel: [32, 300], board: [26, 230],
};
const STRETCH = new Set<ItemKind>(['arm', 'rail', 'panel', 'board']);
const SLOT: Record<string, number> = { lens_red: 1, lens_yellow: 2, lens_green: 3 };
const PRINT = 4;
const WALK = 5;
const BLADE = 0.23;

/** One shape with everything its vertices need: color, roughness, metalness, and what the shader does with it. */
class Shape {
  p: number[] = [];
  n: number[] = [];
  c: number[] = [];
  s: number[] = [];
  uv: number[] = [];
  index: number[] = [];

  /** A flat polygon facing +z (or -z), printed with a cell of the atlas. `ring`: points in x, y; the cell spans w by h around cx, cy. */
  print(ring: [number, number][], z: number, c: Cell, cx: number, cy: number, w: number, h: number, slot: number, back = false): void {
    const first = this.p.length / 3;
    for (const [x, y] of ring) {
      const u = (x - cx) / w + 0.5;
      this.p.push(x, y, z);
      this.n.push(0, 0, back ? -1 : 1);
      this.c.push(1, 1, 1);
      this.s.push(115, 0, slot, 0);
      this.uv.push(c.u0 + (c.u1 - c.u0) * (back ? 1 - u : u), c.v0 + (c.v1 - c.v0) * ((y - cy) / h + 0.5));
    }
    for (let i = 2; i < ring.length; i++) this.index.push(first, first + (back ? i : i - 1), first + (back ? i - 1 : i));
  }

  add(mesh: Mesh): void {
    const g = mesh.geometry;
    const m = mesh.material as MeshStandardMaterial;
    const [pos, nor] = [g.getAttribute('position'), g.getAttribute('normal')];
    const first = this.p.length / 3;
    const v = new Vector3();
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      this.p.push(v.x, v.y, v.z);
      v.fromBufferAttribute(nor, i).transformDirection(mesh.matrixWorld);
      this.n.push(v.x, v.y, v.z);
      this.c.push(m.color.r, m.color.g, m.color.b);
      this.s.push(Math.round(m.roughness * 255), Math.round(m.metalness * 255), SLOT[m.name] ?? 0, 0);
      this.uv.push(0, 0);
    }
    const index = g.getIndex();
    for (let i = 0; i < (index ? index.count : pos.count); i++) this.index.push(first + (index ? index.getX(i) : i));
  }

  geometry(): BufferGeometry {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(this.p), 3));
    g.setAttribute('normal', new BufferAttribute(new Float32Array(this.n), 3));
    g.setAttribute('uv', new BufferAttribute(new Float32Array(this.uv), 2));
    g.setAttribute('color', new BufferAttribute(new Float32Array(this.c), 3));
    g.setAttribute('aSurf', new BufferAttribute(new Uint8Array(this.s), 4, false));
    g.setIndex(this.index);
    return g;
  }
}

function material(atlas: SignAtlas, glow: { value: number }): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 1 });
  m.name = 'streets:props';
  m.onBeforeCompile = (shader) => {
    shader.uniforms['uSign'] = { value: atlas.texture };
    shader.uniforms['uGlow'] = glow;
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 aSurf;\nflat varying vec4 vSurf;\nflat varying vec3 vLit;\nvarying vec2 vSign;')
      .replace('#include <color_vertex>', 'vColor = vec4( color, 1.0 );\nvSurf = aSurf;\nvSign = uv;\n#ifdef USE_BATCHING_COLOR\n	vLit = getBatchingColor( getIndirectIndex( gl_DrawID ) ).rgb;\n#else\n	vLit = vec3( 0.0 );\n#endif');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D uSign;\nuniform float uGlow;\nflat varying vec4 vSurf;\nflat varying vec3 vLit;\nvarying vec2 vSign;')
      .replace('#include <color_fragment>', `#include <color_fragment>
	int slot = int( vSurf.z + 0.5 );
	vec3 lamp = vec3( 0.0 );
	if ( slot == ${PRINT} ) diffuseColor.rgb = texture2D( uSign, vSign ).rgb;
	else if ( slot == ${WALK} ) {
		float hand = texture2D( uSign, vSign ).r;
		float person = texture2D( uSign, vSign + vec2( 0.125, 0.0 ) ).r;
		diffuseColor.rgb = vec3( 0.012 );
		lamp = hand * vLit.r * vec3( 1.0, 0.16, 0.02 ) + person * vLit.g * vec3( 0.85, 0.92, 1.0 );
	}
	else if ( slot == 1 ) lamp = vLit.r * vec3( 1.0, 0.035, 0.02 );
	else if ( slot == 2 ) lamp = vLit.g * vec3( 1.0, 0.42, 0.02 );
	else if ( slot == 3 ) lamp = vLit.b * vec3( 0.03, 1.0, 0.42 );`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vSurf.x / 255.0;')
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vSurf.y / 255.0;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n	totalEmissiveRadiance += lamp * uGlow;');
  };
  return m;
}

export interface Props {
  group: Group;
  stats: { items: number; triangles: number; bytes: number };
  update(eye: Vector3, night: number, seconds: number): void;
  dispose(): void;
}

export async function createProps(ctx: GameContext, items: Item[], groundAt: (x: number, z: number) => number, signals: Signals): Promise<Props> {
  const [bytes, { parseGLB }] = await Promise.all([
    fetch(fileUrl(ctx, 'models/streets/furniture.glb')).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`furniture.glb: HTTP ${r.status}`)))),
    import('../app/gltf'),
  ]);
  const scene = await parseGLB(bytes, ctx.renderer, '');
  scene.updateMatrixWorld(true);
  const shapes = new Map<string, Shape>();
  const nameOf = (o: Object3D): string => {
    let n: Object3D = o;
    while (n.parent && n.parent !== scene) n = n.parent;
    return n.name;
  };
  scene.traverse((o) => {
    if (!(o as Mesh).isMesh) return;
    const name = nameOf(o);
    (shapes.get(name) ?? shapes.set(name, new Shape()).get(name)!).add(o as Mesh);
  });

  const atlas = createSignAtlas(items.flatMap((i) => (i.text ? [i.text] : [])));
  const box = (w: number, h: number, cy = 0): [number, number][] => [[-w / 2, cy - h / 2], [w / 2, cy - h / 2], [w / 2, cy + h / 2], [-w / 2, cy + h / 2]];
  for (const far of ['', '_far']) {
    const r = 0.381 / Math.cos(Math.PI / 8);
    shapes.get(`stop${far}`)?.print(Array.from({ length: 8 }, (_, k) => [r * Math.cos(Math.PI / 8 + (k * Math.PI) / 4), 2.55 + r * Math.sin(Math.PI / 8 + (k * Math.PI) / 4)]), 0.038, atlas.stop, 0, 2.55, 0.762, 0.762, PRINT);
    shapes.get(`bus${far}`)?.print(box(0.45, 0.65, 2.525), 0.042, atlas.bus, 0, 2.525, 0.45, 0.65, PRINT);
    shapes.get(`walk${far}`)?.print(box(0.38, 0.38), 0.106, atlas.hand, 0, 0, 0.38, 0.38, WALK);
  }
  shapes.set('closed', new Shape());
  shapes.get('closed')!.print(box(1.22, 0.61), 0, atlas.closed, 0, 0, 1.22, 0.61, PRINT);
  shapes.get('closed')!.print(box(1.22, 0.61), -0.01, atlas.blank, 0, 0, 1.22, 0.61, PRINT, true);
  for (const [text, c] of atlas.names) {
    const s = new Shape();
    const w = c.aspect * BLADE;
    s.print(box(w, BLADE), 0.006, c, 0, 0, w, BLADE, PRINT);
    s.print(box(w, BLADE), -0.006, c, 0, 0, w, BLADE, PRINT, true);
    shapes.set(`blade:${text}`, s);
  }

  const list = items.filter((i) => shapes.has(i.kind) || shapes.has(`blade:${i.text}`));
  const all = [...shapes.values()];
  const glow = { value: 2 };
  const mesh = new BatchedMesh(list.length, all.reduce((n, s) => n + s.p.length / 3, 0), all.reduce((n, s) => n + s.index.length, 0), material(atlas, glow));
  mesh.name = 'streets:props:batch';
  mesh.sortObjects = false;
  mesh.castShadow = mesh.receiveShadow = true;
  const ids = new Map<string, number>();
  for (const [name, s] of shapes) {
    const g = s.geometry();
    ids.set(name, mesh.addGeometry(g));
    g.dispose();
  }
  const up = new Vector3(0, 1, 0);
  const m = new Matrix4();
  const q = new Quaternion();
  const dark = new Color(0, 0, 0);
  const quality = ctx.quality === 'low' ? 0.6 : 1;
  const parts = list.map((i) => {
    const name = i.text ? `blade:${i.text}` : i.kind;
    const near = ids.get(name)!;
    const id = mesh.addInstance(near);
    const size = i.long ?? 1;
    m.compose(new Vector3(i.x, groundAt(i.foot[0], i.foot[1]) + i.up, i.z), q.setFromAxisAngle(up, i.yaw), STRETCH.has(i.kind) ? new Vector3(size, 1, 1) : new Vector3(size, size, size));
    mesh.setMatrixAt(id, m);
    mesh.setColorAt(id, dark);
    const [a, b] = REACH[i.kind];
    return { id, x: i.x, z: i.z, near, far: ids.get(`${name}_far`) ?? near, a: a * quality, b: b * quality, shown: near, signal: i.signal, walk: i.kind === 'walk', state: '' };
  });
  mesh.computeBoundingSphere();
  const lit = parts.filter((p) => p.signal);
  const group = new Group();
  group.name = 'streets:props';
  group.add(mesh);
  const seen = new Vector3(Infinity, 0, 0);
  const color = new Color();
  return {
    group,
    stats: { items: list.length, triangles: all.reduce((n, s) => n + s.index.length / 3, 0), bytes: all.reduce((n, s) => n + (s.p.length / 3) * 48 + s.index.length * 4, 0) },
    update(eye, night, seconds) {
      glow.value = 3.2 - 1.6 * night;
      if (Math.hypot(eye.x - seen.x, eye.y - seen.y, eye.z - seen.z) > 3) {
        seen.copy(eye);
        for (const p of parts) {
          const d = Math.hypot(p.x - eye.x, p.z - eye.z, Math.max(0, eye.y - 8));
          const want = d > p.b ? -1 : d > p.a ? p.far : p.near;
          if (want === p.shown) continue;
          if (want < 0 || p.shown < 0) mesh.setVisibleAt(p.id, want >= 0);
          if (want >= 0) mesh.setGeometryIdAt(p.id, want);
          p.shown = want;
        }
      }
      for (const p of lit) {
        const { junction, phase } = p.signal!;
        let state: string;
        if (p.walk) {
          const w = signals.walkFor(junction, phase);
          state = w === 'walk' ? 'person' : w === 'hurry' && seconds % 1 > 0.5 ? 'off' : 'hand';
        } else state = signals.lightFor(junction, phase) ?? 'off';
        if (state === p.state) continue;
        p.state = state;
        mesh.setColorAt(p.id, color.setRGB(state === 'red' || state === 'hand' ? 1 : 0, state === 'yellow' || state === 'person' ? 1 : 0, state === 'green' ? 1 : 0));
      }
    },
    dispose() {
      group.removeFromParent();
      mesh.dispose();
      (mesh.material as MeshStandardMaterial).dispose();
      atlas.texture.dispose();
    },
  };
}
