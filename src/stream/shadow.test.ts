import { BoxGeometry, DoubleSide, Frustum, Group, Matrix4, OrthographicCamera, type Material, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, type Object3D, PerspectiveCamera, Scene, type WebGLRenderer } from 'three';
import { afterEach, describe, expect, it } from 'vitest';
import type { Placement } from '../app/placements';
import { Compiler } from './compile';
import { Fader } from './fade';
import { ObjectLayer, inspect } from './objects';
import { SETTINGS } from './settings';
import { castsShadow, glassCasts, isGlassMesh, setGlassCasts, watchGlass } from './shadow';
import type { ZoneFiles } from './zones';

const mesh = (name: string, material: Material | Material[]): Mesh => Object.assign(new Mesh(new BoxGeometry(), material), { name });
const std = (o: ConstructorParameters<typeof MeshStandardMaterial>[0] = {}): MeshStandardMaterial => new MeshStandardMaterial(o);
const placement = (id: string): Placement => ({ id, label: id, path: 'a.glb', lod1Path: null, lod1Distance: 120, x: 0, y: 0, z: 0, rotationY: 0, scale: 1, radius: 10, entry: null, outline: null });

afterEach(() => ['w1', 'w2'].forEach((id) => setGlassCasts(id, true)));

const objects = (render = { frame: 0 }): ObjectLayer => {
  const renderer = { info: { render } } as unknown as WebGLRenderer;
  return new ObjectLayer(new Fader(0.3), renderer, new Compiler(renderer, new Scene(), new PerspectiveCamera()), SETTINGS.medium);
};

describe('the shadow of glass', () => {
  it('knows glass by its material or its name', () => {
    expect(isGlassMesh(mesh('wall', std({ name: 'brick' })))).toBe(false);
    expect(isGlassMesh(mesh('', std()))).toBe(false);
    expect(isGlassMesh(mesh('hedge', std({ name: 'leaves', alphaTest: 0.5 })))).toBe(false); // cut out, not see-through
    expect(isGlassMesh(mesh('pane', std({ name: 'x', transparent: true, opacity: 0.4 })))).toBe(true);
    expect(isGlassMesh(mesh('pane', new MeshPhysicalMaterial({ transmission: 0.9 })))).toBe(true);
    expect(isGlassMesh(mesh('front', std({ name: 'clark_Glass' })))).toBe(true); // opaque, but named so
    expect(isGlassMesh(mesh('SU_Glass', std({ name: 'metal' })))).toBe(true);
    expect(isGlassMesh(mesh('door', [std({ name: 'glass' }), std({ name: 'steel' })]))).toBe(false);
    expect(isGlassMesh(mesh('door', [std({ name: 'glass' }), std({ transparent: true })]))).toBe(true);
  });

  it('is there until the building says otherwise, and only that building', () => {
    const heard: string[] = [];
    const stop = watchGlass((id) => heard.push(id));
    const pane = mesh('pane', std({ name: 'glass' }));
    const wall = mesh('wall', std({ name: 'brick' }));
    expect([castsShadow(pane), castsShadow(pane, 'w1'), castsShadow(wall, 'w1')]).toEqual([true, true, true]);
    setGlassCasts('w1', true); // nothing new
    setGlassCasts('w1', false);
    setGlassCasts('w1', false);
    expect([castsShadow(pane, 'w1'), castsShadow(wall, 'w1'), castsShadow(pane, 'w2'), glassCasts('w2')]).toEqual([false, true, true, true]);
    setGlassCasts('w1', true);
    expect(castsShadow(pane, 'w1')).toBe(true);
    stop();
    setGlassCasts('w2', false);
    expect(heard).toEqual(['w1', 'w1']);
  });

  it('comes and goes on a landmark that is on screen, and holds for one that is loaded later', async () => {
    const glb = (): Object3D => new Group().add(mesh('wall', std({ name: 'brick' })), mesh('panes', std({ name: 'cv_glass', transparent: true })));
    const layer = objects();
    const enter = async (id: string): Promise<{ casts: () => boolean[]; side: () => number | null }> => {
      const item = layer.addModel(placement(id), () => 1000);
      const root = await item.load[0]!({ glb: async () => glb() } as unknown as ZoneFiles);
      item.levels[0] = inspect(root);
      item.state[0] = 'ready';
      layer.show(item, 0, true);
      return { casts: () => root.children.map((o) => o.castShadow), side: () => ((root.children[0] as Mesh).material as Material).shadowSide };
    };
    const first = await enter('w1');
    expect(first.casts()).toEqual([true, true]);
    setGlassCasts('w1', false);
    layer.shade('w1');
    expect(first.casts()).toEqual([true, false]);
    expect(first.side()).toBe(DoubleSide); // no sun through a roof without an underside
    setGlassCasts('w2', false); // before the model is there
    const second = await enter('w2');
    expect(second.casts()).toEqual([true, false]);
    setGlassCasts('w1', true);
    layer.shade('w1');
    expect(first.casts()).toEqual([true, true]);
    expect([first.side(), second.side()]).toEqual([null, DoubleSide]);
    expect(second.casts()).toEqual([true, false]);
  });

  it('leaves zones alone', () => {
    const layer = objects();
    const item = layer.addZone({ id: 'w1', box: [0, 0, 0, 1, 1, 1], within: 40, bytes: 1, load: async () => new Group() });
    const pane = mesh('glass', std());
    pane.castShadow = true;
    item.levels[1] = inspect(new Group().add(pane));
    item.state[1] = 'ready';
    setGlassCasts('w1', false);
    layer.show(item, 1, true);
    expect(pane.castShadow).toBe(true);
  });
});

describe('who casts for a landmark', () => {
  const sun = (width: number): Frustum => {
    const c = new OrthographicCamera(-width / 2, width / 2, width / 2, -width / 2, -500, 500);
    c.updateMatrixWorld();
    return new Frustum().setFromProjectionMatrix(new Matrix4().multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse));
  };

  it('is the light version in views of all of campus, the full one near the player, and never both', async () => {
    const render = { frame: 0 };
    const layer = objects(render);
    const item = layer.addModel({ ...placement('w1'), lod1Path: 'b.glb' }, () => 1000);
    const load = async (level: 0 | 1): Promise<Mesh> => {
      const part = mesh('wall', std());
      const root = await item.load[level]!({ glb: async () => new Group().add(part) } as unknown as ZoneFiles);
      const cargo = layer.cargo(item, level, inspect(root));
      while (cargo.nextBytes() > 0) cargo.next();
      (part.onBeforeRender as () => void)();
      (part.onAfterRender as () => void)();
      expect(cargo.done()).toBe(true);
      item.state[level] = 'ready';
      return part;
    };
    /** Which passes draw it: the camera, the shadow around the player, the shadow of all of campus. */
    const passes = (m: Mesh): string => {
      render.frame++;
      const asked = [sun(100), sun(60), sun(540)].map((f) => m.visible && m.intersectsFrustum(f));
      return [asked[0], m.castShadow && asked[1], m.castShadow && asked[2]].map(Number).join('');
    };
    const full = await load(0);
    layer.show(item, 0, true);
    expect(passes(full)).toBe('111'); // no light version yet
    const light = await load(1);
    expect([passes(full), passes(light)]).toEqual(['110', '001']);
    layer.show(item, 1, true);
    expect([passes(full), passes(light)]).toEqual(['000', '111']);
    layer.show(item, 0, true);
    expect([passes(full), passes(light)]).toEqual(['110', '001']);
    layer.drop(item, 1);
    expect(passes(full)).toBe('111');
  });
});

describe('a part that somebody else hides', () => {
  it('does not keep its building waiting, and is back when it is shown', async () => {
    const layer = objects();
    const item = layer.addModel(placement('w1'), () => 1000);
    const [wall, door] = [mesh('wall', std()), mesh('door_main', std())];
    const root = await item.load[0]!({ glb: async () => new Group().add(wall, door) } as unknown as ZoneFiles);
    const cargo = layer.cargo(item, 0, inspect(root));
    while (cargo.nextBytes() > 0) cargo.next();
    const whole = { ...wall.geometry.drawRange };
    door.visible = false; // interiors, before the first draw
    (wall.onBeforeRender as () => void)();
    expect(wall.geometry.drawRange.count).toBe(0); // uploads, draws nothing
    (wall.onAfterRender as () => void)();
    expect(wall.geometry.drawRange).toEqual(whole);
    let frames = 0;
    while (!cargo.done() && frames < 100) frames++;
    expect(frames).toBeLessThan(20);
    door.visible = true; // the player has left the building
    expect(door.intersectsFrustum(new Frustum())).toBe(false); // but this version is not on screen yet
    layer.show(item, 0, true);
    expect([wall.visible, door.visible, door.geometry.drawRange]).toEqual([true, true, whole]);
  });
});
