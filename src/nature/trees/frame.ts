/** What trees and plants look up every frame: the planes of the view, and where the shadow-casting light stands. */
import { type Camera, type DirectionalLight, type Frustum, type Matrix4, Vector3 } from 'three';
import type { AppContext } from '../../app/context';

/** Six planes as (nx, ny, nz, d), inside where n . p + d >= 0. */
export function readPlanes(cam: Camera & { projectionMatrix: Matrix4 }, vp: Matrix4, frustum: Frustum, out: Float32Array): void {
  vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
  frustum.setFromProjectionMatrix(vp, cam.coordinateSystem);
  frustum.planes.forEach((p, i) => out.set([p.normal.x, p.normal.y, p.normal.z, p.constant], i * 4));
}

/** Direction to whatever throws the shadows: the light track's sun or moon if there is one, else the clock's sun. */
export function sunFinder(app: AppContext): (out: Vector3) => void {
  let light: DirectionalLight | null = null;
  let looked = 0;
  const a = new Vector3();
  const b = new Vector3();
  return (out) => {
    if ((!light || !light.parent) && looked-- <= 0) {
      light = null;
      looked = 60;
      app.scene.traverse((o) => {
        if ((o as DirectionalLight).isDirectionalLight && o.castShadow) light ??= o as DirectionalLight;
      });
    }
    if (light) {
      a.setFromMatrixPosition(light.matrixWorld);
      b.setFromMatrixPosition(light.target.matrixWorld);
      a.sub(b);
      if (a.lengthSq() > 1e-6) {
        out.copy(a.normalize());
        return;
      }
    }
    out.copy(app.time.sunDir);
  };
}
