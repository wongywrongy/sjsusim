/**
 * Grass blades on the lawns around the camera: one mesh, one draw call, no shadows cast.
 *
 * WHERE the blades stand is field.ts: a fixed pattern in the world, made tile by tile from the lawn
 * triangles of the drawn ground, so a blade is the same on every visit and stands exactly on the ground.
 * This file DRAWS them:
 *   - one blade is one triangle, drawn as one instance of a three-vertex template. Its four numbers
 *     (root x, y, z and a packed rank, yaw, height, tint) are the only data sent per blade;
 *   - the vertex shader grows it: height by how alive it is at its distance from the camera (the same
 *     curve field.ts packs by), a lean of its own plus the mowing stripe's plus the wind's. Where few
 *     blades are alive each is drawn wider and a little taller, by the share alive: single blades at
 *     the feet, tufts several centimeters wide from 8 m out, so the lawn stays rough to the ring's end
 *     with a few dozen triangles per square meter;
 *   - blades taller than the mower leaves are the tufts along a lawn's edge (field.ts turns them to
 *     point out of the lawn): they lean far over, across the edging cut and onto the paving;
 *   - the fade at the ring's edge is blades shrinking into the ground and thinning out. Nothing is
 *     transparent and nothing is cut by alpha, so there is no sorting and no popping;
 *   - colour is the lawn material's own (same drift, clumps, stripes, dry and clover patches, from a copy
 *     of its noise), times a green of the blade's own, darker at the root and lighter and yellower at the
 *     tip. On worn ground blades are fewer and shorter, in clover lower and broader. The normal points
 *     almost straight up on both faces, so the blades take the sun and the shadows as the lawn does.
 *
 * Every frame costs a uniform. Blades are chosen for the view and copied to the GPU again only when the
 * camera has moved 0.2 m, turned 4.5 degrees or new tiles were made (field.ts packs with that much room to
 * spare), and tiles are made a few thousand cells per frame, by distance moved, never by the clock.
 * Off on low quality: init() adds nothing and update() does nothing.
 */
import { BufferAttribute, DataTexture, DoubleSide, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, Mesh, MeshStandardMaterial, NoColorSpace, RepeatWrapping, RGBAFormat, Sphere, UnsignedByteType, Vector3, type Texture } from 'three';
import { CONTEXT_SKY_GLSL, sharedContext } from '../ground/context';
import type { GameSystem } from '../../../shared/types';
import { currentGround } from '../ground/current';
import type { GroundQuery } from '../ground/query';
import { LAWN_COLOR } from '../ground/surfaces';
import { advanceWind, releaseWind, WIND_GLSL, windUniforms } from '../wind';
import { GrassField, KEEP_BASE_MAX, PACK_MARGIN, PACK_SLACK, PRESETS, STRIDE, TALL_MIN, TALL_MOWN, TALL_STEP, viewPlanes, type GrassPreset, type GrassView } from './field';
import { lawnNoiseData, NOISE_SIZE } from './noise';

export interface GrassSystemOptions {
  /** Blades per square meter at the player's feet; default by quality. The triangle budget holds either way. */
  density?: number;
  /** Blades only inside this circle (the lab, which draws part of the ground). */
  clip?: { x: number; z: number; radius: number } | null;
}

/** What `userData` of the scene object "nature:grass" holds, kept current. */
export interface GrassStats {
  /** Blades and triangles drawn right now (one triangle per blade). */
  blades: number;
  triangles: number;
  /** Tiles those blades come from. */
  tiles: number;
  /** 1 while blades are drawn, 0 while there are none (no lawn near, or the camera is high above). */
  drawCalls: number;
  /** Bytes on the GPU: the blade buffer at its full size and the template. */
  geometryBytes: number;
  textureBytes: number;
  /** Meters from the camera at which the last blade has shrunk to nothing. */
  radius: number;
  /** Blades per square meter at the camera's feet, and the most blades ever drawn. */
  density: number;
  maxBlades: number;
  /** Below 1 when the view held more blades than the budget and every tile was thinned by this factor. */
  keepScale: number;
  /** Blades kept in memory for the tiles around the camera, and the bytes of their buffers, spare ones included (not on the GPU). */
  storedBlades: number;
  storedBytes: number;
}

/** Nominal blade height in meters: with the per-blade factor of 0.75 to 1.3 a mown lawn of 4 to 7 cm. */
const HEIGHT = 0.055;
/** Blade width at the root as a share of the cell edge (so fewer blades are wider), and its limits in meters. */
const WIDTH_PER_CELL = 0.3;
const WIDTH_MIN = 0.004;
const WIDTH_MAX = 0.012;
/**
 * Where a share s of the blades is alive, each is drawn 1 / sqrt(s) times wider, so the lawn stays covered:
 * at most this many times (a tuft 4 cm wide at medium), and this much taller where next to none are alive.
 */
const WIDEN_MAX = 5.5;
const TUFT_TALL = 0.35;
/**
 * A blade of rank r begins to grow where the share alive passes r and stands at full height where it passes
 * (1 + GROW) r, wherever that is: far tufts stand as tall as the blades at the feet. (Growth by a fixed step of
 * the share, as before, left everything beyond 6 m a third of its height or less.)
 */
const GROW = 0.5;
/** Tip offset per unit of height: a lean of the blade's own, toward the mower's travel, and per unit of wind push. */
const LEAN_OWN = 0.35;
const LEAN_MOWN = 0.22;
const LEAN_WIND = 1.0;
/** An edge tuft leans this much more for each unit of height above the mower's cut: about 55 degrees at the tallest. */
const LEAN_EDGE = 3.0;
/** How far the shading normal follows the lean (0 = straight up). */
const NORMAL_TILT = 0.3;
/**
 * Brightness at the root and at the tip, relative to the lawn's colour. A blade is a triangle, so two thirds of
 * what shows of it is nearer the root: these two average to the lawn's own brightness over the blade.
 */
const TONE_ROOT = 0.74;
const TONE_TIP = 1.5;
/** The blade's own tone shows in full up to the first distance (m) and is gone at the second. */
const TONE_NEAR = 8;
const TONE_FAR = 13;
/** How much of the blade's own tone the sky's light keeps (the sun's keeps all of it). */
const TONE_SHADE = 0.2;
/** One side of a blade is this much darker and the other this much lighter at the root: the fold along its middle. */
const FOLD = 0.12;
/** A camera that moved further than this in one frame was teleported: fill the ring at once. */
const JUMP = 2.5;

const VERT_PARS = /* glsl */ `
attribute vec4 aBlade;       // root x, y, z; rank, yaw, height and tint packed (field.ts packBlade)
uniform vec3 uGrassCam;      // camera, world
uniform vec4 uGrassRing;     // near lawn: mid, 1 / ( mid - near ), falloff; keepScale
uniform vec4 uGrassFar;      // far lawn: radius, 1 / ( radius - farStart ), share alive; how much taller a lone tuft is
uniform vec4 uGrassShape;    // height (m), root width (m), most widening, growth span
uniform vec4 uGrassLean;     // own, mown, wind, normal tilt
uniform vec3 uGrassTone;     // brightness at the root, at the tip; the fold
uniform vec2 uGrassRot;      // cos, sin of the street grid bearing: the lawn material's uGRot
uniform vec3 uGrassColor;
uniform sampler2D uGrassNoise;
varying vec3 vGrassColor;
varying vec3 vGrassTone;     // the blade's own brightness, root to tip: for the sun's light (see the fragment shader)
varying float vGrassSky;     // share of the sky's light that reaches the lawn here: ground/context.ts
varying vec3 vGrassNormal;   // our own: three.js declares vNormal only when it does not shade flat
#ifdef GRASS_CTX
uniform sampler2D uGrassCtx; // the ground's context map and where it lies: ground/material.ts uGCtx*
uniform vec4 uGrassCtxBox;
uniform vec4 uGrassCtxScale;
#endif
`;

/** Replaces <beginnormal_vertex>. Leaves gPos (the vertex, world) for <begin_vertex> and sets objectNormal. */
const VERT_BLADE = /* glsl */ `
vec3 gRoot = aBlade.xyz;
float gQ = aBlade.w;
float gRank = mod( gQ, 256.0 );
gQ = floor( gQ / 256.0 );
float gYaw = mod( gQ, 256.0 );
gQ = floor( gQ / 256.0 );
float gTall = ${TALL_MIN.toFixed(2)} + ${TALL_STEP.toFixed(2)} * mod( gQ, 32.0 );
float gTint = floor( gQ / 32.0 ) / 7.0;
float gRand = fract( gYaw * 0.61803 );
float gDice = fract( sin( dot( gRoot.xz, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 );

// How alive: field.ts keepAt() again, the larger of the near lawn's share and the far lawn's (the near one not
// clamped at 1, so that inside "near" the last ranks finish growing). A blade has height where the share is
// above its rank: field.ts packs by exactly that line.
float gDist = distance( gRoot, uGrassCam );
float gU = clamp( ( uGrassRing.x - gDist ) * uGrassRing.y, 0.0, ${KEEP_BASE_MAX.toFixed(2)} );
float gEnd = clamp( ( uGrassFar.x - gDist ) * uGrassFar.y, 0.0, 1.0 );
float gKeep = max( pow( gU, uGrassRing.z ), uGrassFar.z * gEnd ) * uGrassRing.w;
float gRankN = ( gRank + 0.5 ) / 256.0;
float gAlive = clamp( ( gKeep - gRankN ) / ( gRankN * uGrassShape.w + 0.004 ), 0.0, 1.0 );

// The lawn's colour at the root: ground/material.ts, G_MACRO and G_LAWN, line for line.
vec2 gGrid = vec2( gRoot.x * uGrassRot.x - gRoot.z * uGrassRot.y, gRoot.x * uGrassRot.y + gRoot.z * uGrassRot.x );
vec4 gNa = textureLod( uGrassNoise, gGrid * 0.0137, 0.0 );
vec4 gNb = textureLod( uGrassNoise, gGrid * 0.0885 + vec2( 0.37, 0.11 ), 0.0 );
vec4 gNc = textureLod( uGrassNoise, gGrid * 0.0031 + vec2( 0.61, 0.23 ), 0.0 );
vec3 gCol = uGrassColor * mix( 0.87, 1.13, gNa.g * 0.6 + gNb.g * 0.4 );
gCol *= mix( 0.89, 1.11, gNb.a * 0.6 + gNb.r * 0.4 );
float gStripe = clamp( ( abs( fract( gGrid.y / 2.8 + ( gNa.a - 0.5 ) * 0.1 ) - 0.5 ) * 4.0 - 1.0 ) * 2.5, - 1.0, 1.0 ) * smoothstep( 0.3, 0.75, gNc.r );
gCol *= 1.0 + 0.04 * gStripe;
float gDry = smoothstep( 0.52, 0.86, gNa.b * 0.55 + gNc.g * 0.3 + gNb.b * 0.15 );
gCol = mix( gCol, gCol * vec3( 1.42, 1.16, 0.74 ), gDry * 0.6 );
float gClover = smoothstep( 0.6, 0.78, gNa.a * 0.45 + gNb.g * 0.55 ) * ( 1.0 - gDry );
gCol = mix( gCol, gCol * vec3( 0.6, 0.84, 0.7 ), gClover * 0.75 );
// worn ground inside the lawn (the edge band is field.ts's): as much earth as the material shows, that many blades gone,
// and what is left of the grass short and gone to straw
float gSoil = smoothstep( 0.7, 0.9, gNc.b * 0.5 + gNa.r * 0.5 ) * ( 0.25 + 0.45 * gNb.g );
gAlive *= step( gSoil * 1.4, gDice );
gCol = mix( gCol, gCol * vec3( 1.42, 1.16, 0.74 ), gSoil * 0.6 );
// The blade's colour is the lawn's under it. Its own green and its root-to-tip brightness go to the fragment
// shader apart: there they scale the sun's light in full and the sky's only a little, so in shade a blade is as
// bright as the lawn it stands on. Beyond ${TONE_NEAR.toFixed(1)} m they fade away, and the far tufts melt into the lawn.
float gAlong = position.y;
vec3 gTone = ( 0.8 + 0.4 * gTint ) * mix( vec3( 0.92, 1.0, 1.06 ), vec3( 1.09, 1.0, 0.88 ), gRand );
gTone *= mix( uGrassTone.x, uGrassTone.y, gAlong ) * ( 1.0 + uGrassTone.z * 2.0 * position.x ) * mix( vec3( 1.0 ), vec3( 1.1, 1.03, 0.8 ), gAlong );
vGrassTone = mix( gTone, vec3( 1.0 ), smoothstep( ${TONE_NEAR.toFixed(1)}, ${TONE_FAR.toFixed(1)}, gDist ) );
vGrassColor = gCol;
vGrassSky = 1.0;
#ifdef GRASS_CTX
{
	vec4 gCx = textureLod( uGrassCtx, ( gRoot.xz - uGrassCtxBox.xy ) * uGrassCtxBox.zw, 0.0 );
	vGrassSky = ${CONTEXT_SKY_GLSL('( gCx.g * uGrassCtxScale.z - uGrassCtxScale.w )', 'gCx.b')};
	gAlive *= 1.0 - smoothstep( 0.3, 0.7, gCx.a );                  // trodden: the lanes of wear/
}
#endif

// Shape. The blade turns its flat side to the camera (to within a third of a turn, by blade), so none is edge-on.
// Few alive: each wider and a little taller. In the last stretch before the ring's end they sink into the ground.
float gFew = clamp( gKeep, 0.02, 1.0 );
float gOver = max( gTall - ${TALL_MOWN.toFixed(2)}, 0.0 );   // taller than mown: a tuft at the lawn's edge
float gH = uGrassShape.x * gTall * gAlive * ( 1.0 + uGrassFar.w * ( 1.0 - gFew ) ) * smoothstep( 0.0, 0.6, gEnd ) * ( 1.0 - 0.3 * gClover ) * ( 1.0 - 0.5 * gSoil );
float gW = uGrassShape.y * ( 0.4 + 0.6 * gAlive ) * min( inversesqrt( gFew ), uGrassShape.z ) * ( 1.0 + 0.6 * gClover + 0.5 * gOver );
float gAngle = gYaw * ( 6.2831853 / 256.0 );
vec2 gLean = vec2( cos( gAngle ), sin( gAngle ) ) * ( uGrassLean.x * ( 1.0 + ${LEAN_EDGE.toFixed(2)} * gOver ) )
	+ vec2( uGrassRot.x, - uGrassRot.y ) * ( gStripe * uGrassLean.y )   // neighbouring mower passes lean opposite ways
	+ windAt( gRoot.xz ) * uGrassLean.z;
vec3 gUp = normalize( vec3( gLean.x, 1.0, gLean.y ) );
vec2 gTo = uGrassCam.xz - gRoot.xz;
float gToLen = length( gTo );
vec2 gView = gToLen > 1e-4 ? gTo / gToLen : vec2( 1.0, 0.0 );
float gTurn = ( gRand - 0.5 ) * 1.2;
vec2 gSide = vec2( - gView.y, gView.x ) * cos( gTurn ) + gView * sin( gTurn );
vec3 gPos = gRoot + vec3( gSide.x, 0.0, gSide.y ) * ( position.x * gW ) + gUp * ( gAlong * gH );

vec3 objectNormal = normalize( vec3( gLean.x * uGrassLean.w, 1.0, gLean.y * uGrassLean.w ) );
`;

/** The lawn material's noise once more (noise.ts says why); only its largest mip is read, in the vertex shader. */
function makeNoise(): DataTexture {
  const t = new DataTexture(lawnNoiseData(), NOISE_SIZE, NOISE_SIZE, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.minFilter = LinearFilter;
  t.magFilter = LinearFilter;
  t.generateMipmaps = false;
  t.colorSpace = NoColorSpace;
  t.needsUpdate = true;
  return t;
}

export function createGrassSystem(options: GrassSystemOptions = {}): GameSystem {
  let mesh: Mesh | null = null;
  let geometry: InstancedBufferGeometry | null = null;
  let material: MeshStandardMaterial | null = null;
  let noise: DataTexture | null = null;
  let blades: InstancedBufferAttribute | null = null;
  let preset: GrassPreset | null = null;
  let stats: GrassStats | null = null;
  let field: GrassField | null = null;
  let bound: GroundQuery | null = null;
  let gridAngle = 0;
  let noiseData: Uint8Array | null = null;
  let gone = false;

  const uniforms = {
    uGrassCam: { value: new Vector3() },
    uGrassRing: { value: [10, 0.125, 2.5, 1] },
    uGrassFar: { value: [16, 0.25, 0, TUFT_TALL] },
    uGrassShape: { value: [HEIGHT, 0.008, WIDEN_MAX, GROW] },
    uGrassLean: { value: [LEAN_OWN, LEAN_MOWN, LEAN_WIND, NORMAL_TILT] },
    uGrassTone: { value: [TONE_ROOT, TONE_TIP, FOLD] },
    uGrassRot: { value: [1, 0] },
    uGrassColor: { value: [...LAWN_COLOR] },
    uGrassNoise: { value: null as DataTexture | null },
    uGrassCtx: { value: null as Texture | null },
    uGrassCtxBox: { value: [0, 0, 1, 1] },
    uGrassCtxScale: { value: [1, 0, 1, 0] },
  };
  let contextVersion = -1;

  // where the camera was: last frame, when tiles were last planned, and when blades were last packed
  const last = new Vector3();
  const planned = new Vector3();
  const packedAt = new Vector3();
  const packedDir = new Vector3();
  let packedFov = 0;
  let packedAspect = 0;
  let fresh = true;
  const planes = new Float64Array(12);
  const view: GrassView = { x: 0, y: 0, z: 0, planes };
  const sphere = new Sphere();
  const turnLimit = Math.cos(PACK_MARGIN * 0.9);

  /** Start over on a ground (or on none). */
  const bind = (ground: GroundQuery | null): void => {
    bound = ground;
    field = null;
    fresh = true;
    if (ground && preset) {
      // The lawn material turns its stripes and its noise to the street grid; the blades turn with it.
      gridAngle = ground.gridAngle;
      uniforms.uGrassRot.value = [Math.cos(gridAngle), Math.sin(gridAngle)];
      field = new GrassField(preset, ground, noiseData ? { data: noiseData, cos: Math.cos(gridAngle), sin: Math.sin(gridAngle) } : null);
      field.clip = options.clip ?? null;
    }
    if (geometry) geometry.instanceCount = 0;
    if (stats) Object.assign(stats, { blades: 0, triangles: 0, tiles: 0, drawCalls: 0, keepScale: 1, storedBlades: 0, storedBytes: 0 });
  };

  const self: GameSystem = {
    id: 'nature-grass',

    async init(ctx) {
      if (ctx.quality === 'low') return;
      const base = PRESETS[ctx.quality];
      preset = options.density !== undefined && options.density > 0 ? { ...base, density: options.density } : base;

      noiseData = lawnNoiseData();
      noise = makeNoise();

      const cell = 1 / Math.sqrt(preset.density);
      const width = Math.min(WIDTH_MAX, Math.max(WIDTH_MIN, WIDTH_PER_CELL * cell));
      uniforms.uGrassRing.value = [preset.mid, 1 / (preset.mid - preset.near), preset.falloff, 1];
      uniforms.uGrassFar.value = [preset.radius, 1 / (preset.radius - preset.farStart), preset.far, TUFT_TALL];
      uniforms.uGrassShape.value = [HEIGHT, width, WIDEN_MAX, GROW];
      uniforms.uGrassRot.value = [Math.cos(gridAngle), Math.sin(gridAngle)];
      uniforms.uGrassNoise.value = noise;

      geometry = new InstancedBufferGeometry();
      // One triangle: x is across the blade (-0.5 .. 0.5), y along it (0 root, 1 tip). The shader does the rest.
      geometry.setAttribute('position', new BufferAttribute(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0, 1, 0]), 3));
      // Never read (the shader sets the normal), but without the attribute three.js shades the material flat.
      geometry.setAttribute('normal', new BufferAttribute(new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0]), 3));
      blades = new InstancedBufferAttribute(new Float32Array(preset.maxBlades * STRIDE), STRIDE);
      blades.setUsage(DynamicDrawUsage);
      geometry.setAttribute('aBlade', blades);
      geometry.instanceCount = 0;
      geometry.boundingSphere = sphere;

      material = new MeshStandardMaterial({ color: 0xffffff, roughness: 0.88, metalness: 0, side: DoubleSide });
      material.name = 'nature:grass';
      material.onBeforeCompile = (shader) => {
        Object.assign(shader.uniforms, uniforms, windUniforms);
        shader.vertexShader = shader.vertexShader
          .replace('#include <common>', `#include <common>\n${WIND_GLSL}\n${VERT_PARS}`)
          .replace('#include <beginnormal_vertex>', VERT_BLADE)
          .replace('#include <begin_vertex>', 'vec3 transformed = gPos;')
          .replace('#include <defaultnormal_vertex>', '#include <defaultnormal_vertex>\nvGrassNormal = normalize( transformedNormal );');
        shader.fragmentShader = shader.fragmentShader
          .replace('#include <common>', '#include <common>\nvarying vec3 vGrassColor;\nvarying vec3 vGrassTone;\nvarying float vGrassSky;\nvarying vec3 vGrassNormal;')
          // the blade's own tone on the sun's light, a little of it on the sky's; the sky's share as the lawn has it
          .replace('#include <aomap_fragment>', `#include <aomap_fragment>\nreflectedLight.directDiffuse *= vGrassTone;\nreflectedLight.indirectDiffuse *= mix( vec3( 1.0 ), vGrassTone, ${TONE_SHADE.toFixed(2)} ) * vGrassSky;\nreflectedLight.indirectSpecular *= vGrassSky;`)
          .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = vGrassColor;')
          // the normal is the lawn's on both faces of a blade: undo the flip a double-sided material gives the back
          .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize( vGrassNormal );\nnonPerturbedNormal = normal;');
      };

      // `visible` is left to whoever wants the grass hidden (the lab's ?grass=0): with no blades to draw the
      // instance count is 0, and three.js then issues no draw call.
      mesh = new Mesh(geometry, material);
      mesh.name = 'nature:grass';
      mesh.castShadow = false;
      mesh.receiveShadow = true;
      mesh.frustumCulled = true; // against `sphere`, kept around the ring
      mesh.matrixAutoUpdate = false;
      stats = {
        blades: 0,
        triangles: 0,
        tiles: 0,
        drawCalls: 0,
        geometryBytes: blades.array.byteLength + 72,
        textureBytes: NOISE_SIZE * NOISE_SIZE * 4,
        radius: preset.radius,
        density: preset.density,
        maxBlades: preset.maxBlades,
        keepScale: 1,
        storedBlades: 0,
        storedBytes: 0,
      };
      mesh.userData = stats;
      ctx.scene.add(mesh);
    },

    update(dt, ctx) {
      if (!mesh || !geometry || !blades || !preset || !stats) return;
      if (material && contextVersion !== sharedContext.version) {
        contextVersion = sharedContext.version;
        uniforms.uGrassCtx.value = sharedContext.texture as Texture | null;
        uniforms.uGrassCtxBox.value = sharedContext.box;
        uniforms.uGrassCtxScale.value = sharedContext.scale;
        const defines: Record<string, unknown> = { ...material.defines };
        if (sharedContext.texture) defines.GRASS_CTX = '';
        else delete defines.GRASS_CTX;
        material.defines = defines;
        material.needsUpdate = true;
      }
      advanceWind(dt, self);
      const ground = currentGround();
      if (ground !== bound) bind(ground);
      if (!field) return;

      const cam = ctx.camera;
      cam.updateMatrixWorld();
      const m = cam.matrixWorld.elements;
      const x = m[12]!;
      const y = m[13]!;
      const z = m[14]!;
      uniforms.uGrassCam.value.set(x, y, z);
      // the camera looks down its own -Z
      let fx = -m[8]!;
      let fy = -m[9]!;
      let fz = -m[10]!;
      const fl = Math.hypot(fx, fy, fz) || 1;
      fx /= fl;
      fy /= fl;
      fz /= fl;

      const jumped = fresh || last.distanceToSquared(uniforms.uGrassCam.value) > JUMP * JUMP;
      last.set(x, y, z);
      let repack = jumped;
      if (jumped || planned.distanceToSquared(last) >= PACK_SLACK * PACK_SLACK) {
        field.manage(x, y, z);
        planned.copy(last);
        repack = true;
      }
      if (field.backlog && field.work(x, z, jumped ? Infinity : preset.cellsPerFrame) > 0) repack = true;
      const fov = cam.getEffectiveFOV();
      if (!repack) repack = packedAt.distanceToSquared(last) >= PACK_SLACK * PACK_SLACK || fx * packedDir.x + fy * packedDir.y + fz * packedDir.z < turnLimit || fov !== packedFov || cam.aspect !== packedAspect;
      // thinned to fit the budget and now with room to spare: pack again until it has filled out
      if (!repack) repack = field.keepScale < 1 && field.packed < preset.maxBlades * 0.9;
      fresh = false;
      if (!repack) return;

      viewPlanes(m, fov, cam.aspect, PACK_MARGIN, planes);
      view.x = x;
      view.y = y;
      view.z = z;
      const count = field.pack(view, blades.array as Float32Array, PACK_SLACK);
      packedAt.copy(last);
      packedDir.set(fx, fy, fz);
      packedFov = fov;
      packedAspect = cam.aspect;
      geometry.instanceCount = count;
      if (count > 0) {
        blades.clearUpdateRanges();
        blades.addUpdateRange(0, count * STRIDE);
        blades.needsUpdate = true;
      }
      uniforms.uGrassRing.value[3] = field.keepScale;
      sphere.center.copy(last);
      sphere.radius = preset.radius + PACK_SLACK + 0.5;

      const stored = field.stored;
      stats.blades = count;
      stats.triangles = count;
      stats.tiles = field.packedTiles;
      stats.drawCalls = count > 0 ? 1 : 0;
      stats.keepScale = field.keepScale;
      stats.storedBlades = stored.blades;
      stats.storedBytes = stored.bytes;
    },

    dispose() {
      gone = true;
      releaseWind(self);
      mesh?.removeFromParent();
      geometry?.dispose();
      material?.dispose();
      noise?.dispose();
      mesh = null;
      geometry = null;
      material = null;
      noise = null;
      blades = null;
      field = null;
      bound = null;
      stats = null;
    },
  };
  return self;
}
