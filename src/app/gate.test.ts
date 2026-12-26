import { BoxGeometry, Mesh, MeshBasicMaterial, Object3D, Scene } from 'three';
import { describe, expect, it } from 'vitest';
import { Gate } from './gate';

function setup() {
  const built = new Map<unknown, { programs?: Map<string, unknown> }>();
  const get = (m: unknown) => built.get(m) ?? built.set(m, {}).get(m)!;
  const jobs: (() => void)[] = [];
  const tracked: Promise<void>[] = [];
  const scene = new Scene();
  const gate = new Gate({ properties: { get } } as never, scene, { build: () => new Promise((ok) => jobs.push(ok)), track: (j) => tracked.push(j) });
  const add = (parent: Object3D = scene, material = new MeshBasicMaterial()) => {
    const mesh = new Mesh(new BoxGeometry(), material);
    parent.add(mesh);
    return mesh;
  };
  /** One frame; returns what was drawn. */
  const frame = () => {
    gate.before();
    const drawn: Object3D[] = [];
    scene.traverseVisible((o) => void ((o as Mesh).isMesh && o.layers.mask && drawn.push(o)));
    gate.after();
    return drawn;
  };
  return { get, jobs, tracked, add, frame };
}

describe('Gate', () => {
  it('leaves a mesh out until its program is there, and gives it its layers back', async () => {
    const { jobs, tracked, add, frame } = setup();
    const mesh = add();
    mesh.layers.set(3);
    const mask = mesh.layers.mask;
    expect(frame()).toEqual([]);
    expect(mesh.layers.mask).toBe(mask);
    expect(frame()).toEqual([]);
    expect(jobs.length).toBe(1);
    jobs[0]!();
    await Promise.all(tracked);
    expect(frame()).toEqual([mesh]);
  });
  it('starts one program per frame and draws children of a mesh that waits', async () => {
    const { get, jobs, add, frame } = setup();
    const parent = add();
    const child = add(parent);
    get(child.material).programs = new Map([['x', {}]]);
    add();
    expect(frame()).toEqual([child]);
    expect(jobs.length).toBe(1);
    frame();
    frame();
    expect(jobs.length).toBe(2);
  });
});
