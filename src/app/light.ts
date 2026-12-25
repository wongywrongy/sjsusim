/**
 * STAND-IN LIGHTING, all of it in this one module. The Light track replaces this entry in systems.ts.
 *
 * Reads only `ctx.time` ({ hours, night, sunDir }, kept up to date by the app shell) and produces:
 *   - an analytic sky dome (three's Preetham-model Sky with a few fixed clouds)
 *   - the sun as a SunLight with two cascaded, filtered shadow maps that follow the camera
 *   - sky and ground bounce as a hemisphere light, and distance haze as fog
 * At night the same light becomes a dim moon so the campus stays readable. No lamps, no baked light, no
 * reflections, no ambient occlusion: those belong to the Light track.
 */
import { Color, FogExp2, HemisphereLight, type Scene, Vector3 } from 'three';
import { SunLight } from 'three/addons/lights/SunLight.js';
import { Sky } from 'three/addons/objects/Sky.js';
import type { GameContext, GameSystem } from '../../shared/types';
import { type AppContext, PLACEHOLDER } from './context';

const smooth = (a: number, b: number, x: number) => {
  const t = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

const SUN_HIGH = new Color(1.0, 0.955, 0.89);
const SUN_LOW = new Color(1.0, 0.56, 0.3);
const MOON = new Color(0.55, 0.66, 1.0);
const SKY_DAY = new Color(0.58, 0.72, 1.0);
const SKY_DUSK = new Color(0.62, 0.5, 0.56);
const SKY_NIGHT = new Color(0.1, 0.14, 0.28);
const GROUND_DAY = new Color(0.6, 0.55, 0.47);
const GROUND_NIGHT = new Color(0.04, 0.045, 0.06);
const HAZE_DAY = new Color(0.66, 0.76, 0.88);
const HAZE_DUSK = new Color(0.78, 0.56, 0.44);
const HAZE_NIGHT = new Color(0.012, 0.018, 0.035);

export function createPlaceholderLight(): GameSystem {
  let sky: Sky | null = null;
  let sun: SunLight | null = null;
  let hemi: HemisphereLight | null = null;
  let scene: Scene | null = null;
  let applied = Number.NaN;
  let shadowDistance = 0;
  let shadowMapSize = 0;
  const toLight = new Vector3();
  const tmp = new Color();

  function apply(ctx: GameContext): void {
    if (!sky || !sun || !hemi) return;
    const { sunDir, night } = ctx.time;
    const elevation = Math.asin(Math.max(-1, Math.min(1, sunDir.y)));
    const elevDeg = (elevation * 180) / Math.PI;
    const day = 1 - night;
    const dusk = smooth(18, 2, elevDeg) * day; // 1 near the horizon, 0 with the sun high

    // Sky dome. Static clouds (the shader's time stays 0) so screenshots repeat exactly.
    const u = sky.material.uniforms;
    u.sunPosition!.value.copy(sunDir);
    u.rayleigh!.value = 1.1 + 1.6 * dusk;
    u.mieCoefficient!.value = 0.006;
    u.mieDirectionalG!.value = 0.8;
    u.cloudCoverage!.value = 0.28;
    u.cloudDensity!.value = 0.45;
    u.cloudElevation!.value = 0.5;

    // Direct light: the sun by day, a dim moon opposite it at night.
    const sunUp = smooth(-1.5, 6, elevDeg);
    if (sunUp > 0.001) {
      toLight.copy(sunDir);
      tmp.copy(SUN_LOW).lerp(SUN_HIGH, smooth(2, 32, elevDeg));
      sun.color.copy(tmp);
      sun.intensity = 4.2 * sunUp * (0.35 + 0.65 * smooth(0, 40, elevDeg));
    } else {
      toLight.set(-sunDir.x, Math.max(0.45, -sunDir.y), -sunDir.z).normalize();
      sun.color.copy(MOON);
      sun.intensity = 0.22 * night;
    }
    // A SunLight shines from its position toward the origin.
    sun.position.copy(toLight);
    sun.updateMatrixWorld();

    // Sky light from above, ground bounce from below.
    hemi.color.copy(SKY_NIGHT).lerp(tmp.copy(SKY_DUSK).lerp(SKY_DAY, 1 - dusk), day);
    hemi.groundColor.copy(GROUND_NIGHT).lerp(GROUND_DAY, day * (0.4 + 0.6 * sunUp));
    hemi.intensity = 0.32 + 1.5 * day * (0.45 + 0.55 * smooth(-2, 25, elevDeg));

    const fog = scene?.fog;
    if (fog instanceof FogExp2) fog.color.copy(HAZE_NIGHT).lerp(tmp.copy(HAZE_DUSK).lerp(HAZE_DAY, 1 - dusk), day);

    ctx.renderer.toneMappingExposure = 0.62 + 0.5 * night;
    applied = ctx.time.hours;
  }

  return {
    id: 'light-placeholder',

    init(ctx) {
      const { settings } = ctx as AppContext;
      scene = ctx.scene;

      sky = new Sky();
      sky.name = PLACEHOLDER.light;
      // A cube around the camera; its corners must stay inside the far plane.
      sky.scale.setScalar(ctx.camera.far * 1.1);
      sky.frustumCulled = false;
      sky.renderOrder = -1000;
      sky.matrixAutoUpdate = true;
      ctx.scene.add(sky);

      sun = new SunLight(0xffffff, 3);
      sun.name = `${PLACEHOLDER.light}:sun`;
      sun.castShadow = settings.shadows;
      sun.shadow.mapSize.set(settings.shadowMapSize, settings.shadowMapSize);
      sun.shadow.camera.near = 1;
      shadowDistance = settings.shadowDistance;
      shadowMapSize = settings.shadowMapSize;
      sun.shadow.camera.far = shadowDistance;
      // World-space offset along the surface normal, in meters; sized for the far cascade's texels.
      sun.shadow.normalBias = (shadowDistance / shadowMapSize) * 1.6;
      sun.shadow.bias = -0.00015;
      sun.shadow.radius = 2.5;
      ctx.scene.add(sun);

      hemi = new HemisphereLight(0xffffff, 0x444444, 1);
      hemi.name = `${PLACEHOLDER.light}:sky`;
      ctx.scene.add(hemi);

      ctx.scene.fog = new FogExp2(0xffffff, 0.00022);
      apply(ctx);
    },

    update(_dt, ctx) {
      if (ctx.time.hours !== applied) apply(ctx);
      sky?.position.copy(ctx.camera.position);
      if (sun && sun.castShadow) {
        // From high up (the overview camera) the ground is beyond the walking shadow range: reach down to it.
        const above = ctx.camera.position.y - ctx.groundAt(ctx.camera.position.x, ctx.camera.position.z);
        const far = Math.max(shadowDistance, above * 1.7);
        if (Math.abs(far - sun.shadow.camera.far) > 1) {
          sun.shadow.camera.far = far;
          sun.shadow.normalBias = (far / shadowMapSize) * 1.6;
        }
      }
    },

    dispose() {
      if (sky) {
        sky.removeFromParent();
        sky.dispose();
      }
      if (sun) {
        sun.removeFromParent();
        sun.dispose();
      }
      hemi?.removeFromParent();
      if (scene?.fog) scene.fog = null;
      sky = sun = hemi = null;
    },
  };
}
