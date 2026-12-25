/**
 * The bike: a faster way around campus. See README.md in this folder.
 *
 *   import { createRideSystem } from '../ride';        src/app/systems.ts, before everything that looks at the camera
 *   createRideSystem()
 *
 * Importing it registers the movement modes "ride" and "runout" with the player's simulation. The simulation is pure
 * (physics.ts); this file joins it to the keys, the camera, the model and the ground that is drawn.
 */
import type { GameContext, GameSystem } from '../../shared/types';
import type { AppContext } from '../app/context';
import { type GroundHit, currentGround } from '../nature';
import type { PlayerController } from '../player/controller';
import type { PlayerWorld } from '../player/sim';
import { PLAYER, type PlayerState, clonePlayerState } from '../player/state';
import { RideCamera, fromTheSaddle } from './camera';
import { RideHint } from './hint';
import { RideInput } from './input';
import { GroundMarks, type GroundLook } from './marks';
import { leaveBehind, parkNear, setSurfaces, surfaceAt } from './physics';
import { type BikePose, BikeMotion, ease } from './pose';
import { type BikeModel, BikeRig, disposeBike, loadBike } from './rig';
import { RiderShadow } from './rider';
import { isRiding } from './state';
import { FROM_NATURE, buildSurfaceMap, fromDrawnGround } from './surface';
import type { SurfaceId } from './tuning';
import { switchVehicle } from './vehicle';

export { VIEW } from './camera';
export { getOff, getOn, parkNear, setSurfaces, surfaceAt } from './physics';
export { type OffReason, type RestPose, type RideEvent, type RideEventKind, type RideState, isRiding, rideSpeed } from './state';
export { RIDE, SURFACES, type SurfaceFeel, type SurfaceId } from './tuning';
export { type Vehicle, registerVehicle, switchVehicle, vehicleOf } from './vehicle';

export interface RideOptions {
  /** Whose bike it is. Default: the player of the running game. */
  controller?: PlayerController;
  /** Stand the bike beside the start point, for the player to find. Default true; never when the URL names a place. */
  park?: boolean;
  /** Own hint line and touch button. Turn off when the menus show `hud.prompt` instead. Default true. */
  ui?: boolean;
  /** Camera movement the player did not ask for, 0 none to 1 all. Default: none if the system asks for less motion. */
  sway?: number;
  /** Cast a rider's shadow. Turn off once a body model casts its own. Default true. */
  riderShadow?: boolean;
  onBell?: () => void;
}

export interface RideSystem extends GameSystem {
  /** Get on, or off: what the R key does. It happens in the next step, however often it is asked for before that. */
  toggle(): void;
  bell(): void;
  /** Comfort setting: 0 no camera movement beyond what the player does, 1 all of it. */
  setSway(amount: number): void;
  readonly riding: boolean;
  /** False while somebody else places the camera (chase view, replay): the bike is then drawn as others see it. */
  firstPerson: boolean;
  /** What is on the screen this frame, for labs and tests. */
  readonly pose: BikePose | null;
  /** The drawn bike, for whoever puts a rider's hands and feet on it (`onPart`). Null until the model is there. */
  readonly rig: BikeRig | null;
  /** The stand-in rider's shadow. A body that casts its own turns it off, now or before the model has loaded. */
  setRiderShadow(on: boolean): void;
}

const calm = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
const MAX_PITCH = PLAYER.maxPitch;

export function createRideSystem(options: RideOptions = {}): RideSystem {
  const motion = new BikeMotion();
  const view = new RideCamera();
  view.sway = options.sway ?? (calm() ? 0 : 1);

  let app: AppContext | null = null;
  let me: PlayerController | null = null;
  let keys: RideInput | null = null;
  let hint: RideHint | null = null;
  const marks = new GroundMarks();
  let model: BikeModel | null = null;
  let rig: BikeRig | null = null;
  let shadow: RiderShadow | null = null;
  let castRider = options.riderShadow !== false;
  let asked = false;
  let gone = false;

  /** The player after the last two steps, and in the last step on the bike. */
  let before: PlayerState | null = null;
  let after: PlayerState | null = null;
  let ridden: PlayerState | null = null;
  let wanted = false;
  let refused = false;
  let started = false;
  let pose: BikePose | null = null;
  let lamp = 0;

  /** The player's own field of view, and the one set here: anything else in the camera is a new choice of theirs. */
  let ownFov = 0;
  let setFov = 0;

  // ---------- the ground, for the wheels and for the eye ----------

  const hit: GroundHit = { y: 0, surf: 0, weight: 1, nx: 0, ny: 1, nz: 0 };
  let ground: ReturnType<typeof currentGround> = null;
  let fallback: (x: number, z: number) => SurfaceId = () => 'concrete';
  let mapAsked = false;

  const look: GroundLook = (x, z, out) => {
    if (ground?.sample(x, z, hit)) {
      out.y = hit.y;
      out.surface = FROM_NATURE[hit.surf]?.[1] ?? 'concrete';
      return;
    }
    out.y = me!.world.groundAt(x, z);
    out.surface = surfaceAt(me!.world, x, z);
  };

  /** Take the surfaces from the ground that is drawn. Without one, from the map data. */
  function findSurfaces(world: PlayerWorld): void {
    const drawn = currentGround();
    if (drawn) {
      if (drawn !== ground) setSurfaces(world, fromDrawnGround(drawn, fallback));
      ground = drawn;
      return;
    }
    ground = null;
    const assets = app?.assets;
    if (mapAsked || !assets?.has('data/paths.json') || !assets.has('data/areas.json')) return;
    mapAsked = true;
    Promise.all([assets.json<never[]>('data/paths.json'), assets.json<never[]>('data/areas.json')])
      .then(([paths, areas]) => {
        fallback = buildSurfaceMap(paths, areas);
        if (!ground && !gone) setSurfaces(world, fallback);
      })
      .catch((e: unknown) => console.warn('[ride] no surfaces from the map data, everything rides like concrete:', e));
  }

  // ---------- joining the player ----------

  function join(ctx: GameContext): PlayerController | null {
    if (me) return me;
    // Until the context has the player on it, the shell's script handle does.
    const game = (globalThis as { __game?: { controller?: PlayerController } }).__game;
    me = options.controller ?? (ctx as { controller?: PlayerController }).controller ?? game?.controller ?? null;
    if (!me) return null;
    keys = new RideInput(me.input, { toggle: system.toggle, bell: system.bell, riding: () => system.riding });
    if (options.ui !== false) hint = new RideHint(system.toggle);
    return me;
  }

  /** The model is not needed to start walking, so it loads behind the first picture. */
  function loadModel(): void {
    if (asked || !app) return;
    asked = true;
    const load = loadBike(app).then((m) => {
      model = m;
      if (gone) return disposeBike(m);
      rig = new BikeRig(m);
      if (castRider) shadow = new RiderShadow(rig);
      app!.scene.add(rig.group);
    });
    void (app.track?.(load) ?? load).catch((e: unknown) => console.error('[ride] the bike model could not be loaded; riding goes on without it:', e));
  }

  // ---------- drawing ----------

  function placeCamera(dt: number, ctx: GameContext, c: PlayerController): void {
    const { camera } = ctx;
    const turned = view.turn(before!, after!, c.alpha, dt);
    if (turned !== 0) c.input.setView(c.input.yaw + turned, c.input.pitch);
    const pitch = Math.max(-MAX_PITCH, Math.min(MAX_PITCH, c.input.pitch + keys!.lookPitch));
    if (camera.fov !== setFov) ownFov = camera.fov;
    const eye = view.update(dt, after!, pose, camera.position, pitch);
    if (eye) {
      camera.position.set(eye.x, eye.y, eye.z);
      camera.rotation.set(pitch, -(c.input.yaw + keys!.lookYaw), -eye.roll);
    }
    const fov = ownFov + (eye?.fov ?? 0);
    if (Math.abs(fov - camera.fov) > 1e-3) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }
    setFov = camera.fov;
    if (eye) camera.updateMatrixWorld();
  }

  function drawBike(dt: number, ctx: GameContext, riding: boolean): void {
    if (!pose) {
      if (rig) rig.group.visible = false;
      marks.hide();
      return;
    }
    const own = riding && system.firstPerson;
    const shown = own ? { ...pose, ...fromSaddle(pose) } : pose;
    const { position } = ctx.camera;
    const distance = Math.hypot(position.x - pose.x, position.y - pose.rearY, position.z - pose.z);
    lamp += ((riding ? ctx.time.night : 0) - lamp) * ease(dt, 0.4);
    rig?.draw(shown, { distance, own, lamps: lamp, reflections: ctx.scene.environment !== null });
    shadow?.draw(castRider && riding && distance < 60);
    if (rig && distance < 40) marks.draw(shown, lamp, look);
    else marks.hide();
  }

  /** The bike as its own rider sees it, see camera.ts. */
  function fromSaddle(p: BikePose): { x: number; z: number; lean: number } {
    const { side, lean } = fromTheSaddle(p.lean, view.sway);
    return { x: p.x + Math.cos(p.heading) * side, z: p.z + Math.sin(p.heading) * side, lean };
  }

  const system: RideSystem = {
    id: 'ride',
    firstPerson: true,
    get riding() {
      return me ? isRiding(me.state) : false;
    },
    get pose() {
      return pose;
    },
    get rig() {
      return rig;
    },
    setRiderShadow: (on) => {
      castRider = on;
      if (on && rig && !shadow) shadow = new RiderShadow(rig);
    },
    toggle: () => {
      wanted = true;
    },
    bell: () => options.onBell?.(),
    setSway: (amount) => {
      view.sway = Math.max(0, Math.min(1, amount));
    },

    init(ctx) {
      app = ctx as AppContext;
      ctx.scene.add(marks.group);
    },

    step(_dt, ctx) {
      const c = join(ctx);
      if (!c) return;
      const s = c.state;
      if (!started) {
        started = true;
        // A page opened at a place of its own (a picture, a comparison) shows that place, not a bike in front of it.
        if (options.park !== false && !s.ride && s.mode === 'walk' && !app?.params?.pos) parkNear(s, c.world);
      }
      if (ridden) leaveBehind(s, ridden, c.world);
      if (wanted) {
        wanted = false;
        refused = switchVehicle(s, c.world, 'ride') === null && s.mode !== 'fly';
      }
      ridden = isRiding(s) ? clonePlayerState(s) : null;
      before = after;
      after = clonePlayerState(s);
      before ??= after;
    },

    update(dt, ctx) {
      const c = join(ctx);
      if (!c || !after || !before) return;
      const s = c.state;
      if (s.tick !== after.tick || s.x !== after.x || s.z !== after.z || s.mode !== after.mode) {
        // Moved between two steps: a teleport.
        before = after = clonePlayerState(s);
        motion.settle();
        view.settle();
      }
      findSurfaces(c.world);
      if (s.ride) loadModel();
      keys!.update(dt);
      const riding = isRiding(after);
      pose = motion.update(before, after, c.alpha, dt);
      if (system.firstPerson) placeCamera(dt, ctx, c);
      drawBike(dt, ctx, riding);
      if (refused) hint?.say('No room for the bike here');
      refused = false;
      hint?.update(dt, { playing: c.input.enabled, riding, distance: pose ? Math.hypot(pose.x - s.x, pose.z - s.z) : Infinity, touch: c.input.touchSeen });
    },

    dispose() {
      gone = true;
      keys?.dispose();
      hint?.dispose();
      marks.dispose();
      shadow?.dispose();
      rig?.dispose();
      if (model) disposeBike(model);
      keys = hint = null;
      rig = null;
      shadow = null;
    },
  };
  return system;
}

export default createRideSystem;
