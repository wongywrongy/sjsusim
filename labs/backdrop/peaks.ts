/** Debug: a red pole on the skyline where the elevation data puts each known summit, seen from wherever the camera is. */
import { AlwaysDepth, BufferGeometry, Float32BufferAttribute, LineBasicMaterial, LineSegments } from 'three';
import type { GameSystem } from '../../shared/types';
import type { BackdropSystem } from '../../src/backdrop';

export function createPeakMarkers(backdrop: BackdropSystem): GameSystem {
  const D = 1000; // drawn at 1 km along the true direction, so the far plane does not matter
  let lines: LineSegments | null = null;
  return {
    id: 'backdrop-peaks',
    init(ctx) {
      void backdrop.ready.then(() => {
        const n = backdrop.meta()?.report.peaks.length ?? 0;
        lines = new LineSegments(
          new BufferGeometry().setAttribute('position', new Float32BufferAttribute(new Float32Array(n * 6), 3)),
          new LineBasicMaterial({ color: 0xff2010, fog: false, depthTest: false, depthFunc: AlwaysDepth, transparent: true }),
        );
        lines.renderOrder = 2000;
        lines.frustumCulled = false;
        ctx.scene.add(lines);
      });
    },
    update(_dt, ctx) {
      if (!lines) return;
      const eye = ctx.camera.position;
      const at = lines.geometry.attributes.position!;
      for (const [i, p] of (backdrop.meta()?.report.peaks ?? []).entries()) {
        const k = D / Math.hypot(p.x - eye.x, p.z - eye.z);
        const x = eye.x + (p.x - eye.x) * k;
        const y = eye.y + (p.y - eye.y) * k;
        const z = eye.z + (p.z - eye.z) * k;
        at.setXYZ(i * 2, x, y, z);
        at.setXYZ(i * 2 + 1, x, y + 9, z);
      }
      at.needsUpdate = true;
    },
    dispose() {
      lines?.removeFromParent();
    },
  };
}
