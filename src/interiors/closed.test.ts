import { Group, PerspectiveCamera, Scene } from 'three';
import { expect, it } from 'vitest';
import { hideOutdoors } from './closed';

it('leaves the campus out of the picture in a closed room only, and puts it back', () => {
  const scene = new Scene();
  for (const name of ['models', 'trees', 'interior:a', 'people:campus', 'something new']) scene.add(Object.assign(new Group(), { name }));
  const all = scene.children;
  let loading = false;
  const camera = new PerspectiveCamera();
  const draw = (x: number, broken = false) => {
    camera.position.x = x;
    camera.updateMatrixWorld();
    (scene.onBeforeRender as unknown as (...a: unknown[]) => void)(null, scene, camera, null);
    const seen = scene.children.map((o) => o.name);
    if (!broken) (scene.onAfterRender as unknown as (...a: unknown[]) => void)(null, scene, camera, null);
    return seen;
  };
  const stop = hideOutdoors(scene, (x) => x > 0, () => loading);

  expect(draw(-1)).toHaveLength(5);
  expect(draw(1)).toEqual(['interior:a', 'people:campus', 'something new']);
  expect(scene.children).toBe(all);
  loading = true;
  expect(draw(1)).toEqual(['models', 'interior:a', 'people:campus', 'something new']); // it has to be drawn to finish loading
  loading = false;
  draw(1, true);
  expect(draw(-1)).toHaveLength(5);
  expect(scene.children).toBe(all);
  draw(1, true);
  stop();
  expect(scene.children).toBe(all);
  expect(draw(1)).toHaveLength(5);
});
