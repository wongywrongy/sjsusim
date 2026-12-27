/**
 * Rooms without any view outdoors (`closed` in a building's data): while the camera is in one, the campus behind the walls is
 * left out of the picture. Only the scene's list of children is swapped, and only while the picture is drawn: `visible` stays as
 * it is, so the sun's shadows, which are kept from frame to frame (src/light/shadows.ts), still hold every tree and house.
 */
import type { Camera, Object3D, Scene } from 'three';

/** What stands outdoors, by the names the tracks give their groups. A name that isn't here stays in the picture. */
const OUTDOORS = /^(placeholder:|models$|nature:|trees$|plants$|streets:|backdrop$|light:lamps$|ride:marks$|photo:)/;
/** The streamed buildings (src/stream) are only complete on the graphics card once they have been drawn: while something loads they stay in. */
const STREAMED = /^(placeholder:buildings|models)$/;

/** `closed` is asked at the start of every picture, with the camera's place. Returns the way back. */
export function hideOutdoors(scene: Scene, closed: (x: number, y: number, z: number) => boolean, loading: () => boolean): () => void {
  let all: Object3D[] | null = null;
  let short: Object3D[] = [];
  const back = () => {
    if (all) scene.children = all;
    all = null;
  };
  const before = scene.onBeforeRender;
  const after = scene.onAfterRender;
  const start: Scene['onBeforeRender'] = (...args) => {
    back(); // a picture that broke off, or one inside another
    before.apply(scene, args);
    const m = (args[2] as unknown as Camera).matrixWorld.elements;
    if (!closed(m[12]!, m[13]!, m[14]!)) return;
    const wait = loading();
    all = scene.children;
    short = all.filter((o) => !OUTDOORS.test(o.name) || (wait && STREAMED.test(o.name)));
    scene.children = short;
  };
  const end: Scene['onAfterRender'] = (...args) => {
    back();
    after.apply(scene, args);
  };
  scene.onBeforeRender = start;
  scene.onAfterRender = end;
  return () => {
    back();
    if (scene.onBeforeRender === start) scene.onBeforeRender = before;
    if (scene.onAfterRender === end) scene.onAfterRender = after;
  };
}
