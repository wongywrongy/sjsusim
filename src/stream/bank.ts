/** The facade kit's materials, with their shader programs compiled before anything needs them. */
import { BufferAttribute, BufferGeometry, Group, type Material, Mesh, type MeshStandardMaterial, type Texture, type Vector3, type WebGLRenderer } from 'three';
import type { Family } from '../facade/core/palette';
import type { Compiler } from './compile';
import { type Detail, NO_DETAIL } from './detail';
import type { Fader } from './fade';

/** What tiles need from the facade kit; `FacadeMaterials` in facade/materials.ts fits. */
export interface FamilyMaterials {
  get(family: Family): Material;
  load?(): Promise<void>;
  setNight?(night: number): void;
  setSkyFromTime?(sunDir: Vector3, night: number): void;
  dispose?(): void;
}

export class Bank {
  private readonly solid = new Map<Family, Promise<void>>();
  private readonly geometry = new BufferGeometry();
  private readonly source: FamilyMaterials;
  private readonly fader: Fader;
  private readonly renderer: WebGLRenderer;
  private readonly compiler: Compiler;
  /** Families whose fade programs are compiled: without them a change of level is a cut, not a stall. */
  readonly canFade = new Set<Family>();

  private readonly detail: Detail;

  constructor(source: FamilyMaterials, fader: Fader, renderer: WebGLRenderer, compiler: Compiler, detail = NO_DETAIL) {
    this.detail = detail;
    this.source = source;
    this.fader = fader;
    this.renderer = renderer;
    this.compiler = compiler;
    for (const [name, size] of [['position', 3], ['normal', 4], ['uv', 2], ['fkColor', 4], ['fkAux', 4]] as const) this.geometry.setAttribute(name, new BufferAttribute(new Float32Array(size * 3), size));
  }

  get = (family: Family): Material => this.source.get(family);

  /** Resolves when these families can be drawn without waiting for a compiler. Their textures are loaded by then. */
  prepare(families: Iterable<Family>): Promise<void> {
    const fresh: Family[] = [];
    const waits: Promise<void>[] = [];
    for (const f of new Set(families)) {
      const p = this.solid.get(f);
      if (p) waits.push(p);
      else fresh.push(f);
    }
    if (fresh.length > 0) {
      const made = fresh.map((f) => this.source.get(f));
      for (const m of made) if (m.name.startsWith('facade:')) this.detail.material(m);
      const job = this.compile(made);
      for (const f of fresh) this.solid.set(f, job);
      waits.push(job);
    }
    return Promise.all(waits).then(() => undefined);
  }

  /** The programs for crossfades. Not needed for the first picture, so this runs once the player can walk. */
  async prepareFades(families: Iterable<Family>): Promise<void> {
    for (const f of new Set(families)) {
      if (this.canFade.has(f)) continue;
      await this.prepare([f]);
      const base = this.source.get(f);
      await this.compile(this.fader.lanes.flatMap((l) => [l.material(base, 'in'), l.material(base, 'out')]));
      this.canFade.add(f);
    }
  }

  /** The facade textures, uploaded now rather than when the first brick wall comes into view. */
  uploadTextures(families: Iterable<Family>): void {
    for (const f of families) {
      const m = this.source.get(f) as MeshStandardMaterial;
      const extra = m.userData.fkUniforms as Record<string, { value: unknown }> | undefined;
      for (const t of [m.map, extra?.fkNrMap?.value as Texture | undefined]) if (t?.isTexture) this.renderer.initTexture(t);
    }
  }

  private async compile(materials: Material[]): Promise<void> {
    const group = new Group();
    for (const m of materials) group.add(new Mesh(this.geometry, m));
    try {
      await this.compiler.ahead(group);
    } catch (e) {
      console.warn('[stream] could not compile ahead of time:', e);
    }
  }

  dispose(): void {
    this.geometry.dispose();
  }
}
