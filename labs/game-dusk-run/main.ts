/**
 * Dusk Run, the page. The rules live in core/ and know nothing about pictures; this file feeds them a command 60 times
 * a second, turns what happened into light, sound and camera, and runs the frame around the ride:
 *
 *   intro    the city is lit, campus is a dark hole in it
 *   ride     core/rules.ts
 *   finale   Tower Hall answers, the light rolls out over campus, the ride draws itself again from above
 *   card     time, lines, lamps. One key and you are back at the start, with the ghost of your best ride.
 *
 * Watch a test rider:  ?live=1&bot=good|lazy|newcomer|wander&seed=1
 * Pictures, in the URL or through window.__view(query) (tools/qa/shots.mjs does both):
 *   ?bot=good&t=60  |  ?bot=good&until=out|relight|lamp:9|join:3|call|finish&after=1.5  |  ?intro=1
 *   plus &cam=x,y,z,yaw,pitch,fov for a fixed camera and &keep=1 to go on from the last picture
 */
import { AdditiveBlending, CylinderGeometry, DoubleSide, Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera, PlaneGeometry, Quaternion, ShaderMaterial, Vector3 } from 'three';
import type { AreaFeature, GameSystem, PathFeature, PointFeature } from '../../shared/types';
import { type AppContext, PLACEHOLDER } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import type { PlayerController } from '../../src/player/controller';
import { registerMode } from '../../src/player/sim';
import { FIXED_DT, type PlayerCommand, wrapAngle } from '../../src/player/state';
import { type Bot, type BotId, createBot, towerDoor } from './core/bots';
import { type Field, buildField } from './core/campus';
import { nearestNode, route, segmentClear, straighten } from './core/graph';
import { type Run, type RunEvent, createRun, stepRun } from './core/rules';
import { SLOT, Wake, createCity, createTrees, dressGround } from './view/city';
import { Hud } from './view/hud';
import { type LampLight, createLampLight } from './view/lamplight';
import { Sparks, Thread, createLamps, createStreetLights } from './view/lamps';
import { U, createSky, dressAll, groundTexture } from './view/look';
import { Chase, Rider } from './view/rider';
import { Sound } from './view/sound';

/** The sun has just gone. */
const START_HOURS = 18.14;
/** The sky is the clock: ten hours of evening an hour. */
const HOURS_PER_SECOND = 0.0026;
const SAVE = 'sjsu-dusk-run-1';
/** The last wave of light rolls out from Tower Hall this fast, m/s. */
const WAVE = 88;
/** Seconds from the sky down to the rider. */
const SWOOP = 2.8;
/** URL keys that ask for a picture or a test rider. */
const KEYS = ['bot', 't', 'until', 'after', 'cam', 'pos', 'intro', 'keep', 'live'];
/** What `until=` understands. */
const MOMENTS: Record<string, (r: Run, n: number) => boolean> = {
  out: (r) => r.light <= 0,
  relight: (r) => r.line > 0 && r.light > 0,
  join: (r, n) => r.joined >= n,
  lamp: (r, n) => r.order.length >= n,
  call: (r) => r.called,
  finish: (r) => r.done >= 0,
};

let field: Field;
let wake: Wake;
let sky: ReturnType<typeof createSky>;

const ease = (t: number) => {
  const c = Math.max(0, Math.min(1, t));
  return c * c * (3 - 2 * c);
};

/** First in line: builds the field everybody else needs, and takes the place of the shell's daylight. */
const dusk: GameSystem = {
  id: 'light-placeholder',
  async init(ctx) {
    const app = ctx as AppContext;
    const [paths, points, areas] = await Promise.all([app.assets.json<PathFeature[]>('data/paths.json'), app.assets.json<PointFeature[]>('data/points.json'), app.assets.json<AreaFeature[]>('data/areas.json')]);
    field = buildField({ paths, points, areas, buildings: app.manifest.buildings, collision: app.world.collision });
    wake = new Wake(field.blocks.length);
    app.renderer.shadowMap.enabled = false;
    app.renderer.toneMappingExposure = 1.08;
    sky = createSky(app.scene);
    sky.set(START_HOURS);
    U.dGround.value = groundTexture(app.groundAt);
    createStreetLights(app.scene, paths, [...field.lamps, field.start], app.groundAt);
  },
};

interface Best {
  time: number;
  lines: number;
  /** x, z every quarter of a second. */
  path: number[];
}

function createGame(): GameSystem {
  let app: AppContext;
  let controller: PlayerController | null = null;
  let light: LampLight;
  let rider: Rider;
  let chase: Chase;
  let thread: Thread;
  let sparks: Sparks;
  let shaft: Mesh;
  let ghost: Mesh;
  let hud: Hud;
  const sound = new Sound();

  let run: Run;
  let bot: Bot | null = null;
  /** Seconds of show, always running (the run has its own clock). Every effect is a function of this. */
  let clock = 0;
  let phase: 'intro' | 'ride' | 'finale' = 'ride';
  let phaseAt = 0;
  let frozen = false;
  let quiet = false;
  let snap = true;
  let heading = 0;
  let fixedCam: number[] | null = null;
  let lampAt: Float32Array;
  let litAll = 0;
  let flights: number[] = [];
  let blockAt: Float32Array;
  let waveAt = -1;
  let ring = { x: 0, z: 0, at: -99 };
  let cardUp = false;
  let best: Best | null = null;
  let track: number[] = [];
  let hint: [number, number] | null = null;
  let hintAt = 0;
  /** Where the camera swoops in from after the intro. `fov` 0 = no swoop. */
  let rideFrom = { p: new Vector3(), q: new Quaternion(), fov: 0 };
  let endFrom = { p: new Vector3(), q: new Quaternion(), fov: 60 };
  /** How high the camera hops on its way to the lawn: over the roof if the hall is in between. */
  let endArc = 7;
  const overlay = document.getElementById('start')!;
  const paused = () => !overlay.hidden;
  const door = () => towerDoor(field, app.world);

  // ---------- the run ----------

  function reset(): void {
    run = createRun(field, app.world.groundAt);
    bot = null;
    phase = 'ride';
    phaseAt = clock;
    lampAt = new Float32Array(field.lamps.length + field.roofLamps.length).fill(-1);
    blockAt = new Float32Array(field.blocks.length).fill(-1);
    flights = [];
    waveAt = -1;
    ring.at = -99;
    litAll = 0;
    cardUp = false;
    track = [];
    hint = null;
    heading = run.heading;
    snap = true;
    thread.clear();
    sparks.clear();
    sound.release();
    hud.clearCard();
    U.dTower.value.w = 0;
    controller?.setView(field.start.yaw, 0);
    light.state.fill(0);
    light.draw(app.renderer);
  }

  function happened(events: RunEvent[]): void {
    for (const e of events) {
      if (e.type === 'lamp') {
        lampAt[e.lamp] = clock;
        thread.tie(clock);
        chase.pulse(0.25 + 0.3 * e.close);
        if (!quiet) sound.lamp(e.chain);
      } else if (e.type === 'near') {
        chase.pulse(0.3);
        if (!quiet) sound.close(run.chain);
      } else if (e.type === 'wake') {
        blockAt[e.block] = clock;
        const roof = field.roofLamps.map((l, i) => [l, i] as const).filter(([l]) => field.blocks[e.block]!.ids.includes(l.building));
        for (const [, i] of roof) lampAt[field.lamps.length + i] = clock + 0.6 + i * 0.12;
      } else if (e.type === 'join') {
        // Seen from the board: a wave rolls out from this lamp, and a spark leaves it for Tower Hall.
        const l = field.lamps[run.last]!;
        ring = { x: l.x, z: l.z, at: clock };
        const y = app.groundAt(l.x, l.z);
        sparks.fly(e.joined - 1, [l.x, y + 4.2, l.z], [run.x + Math.sin(run.aim) * 62, y + 30, run.z - Math.cos(run.aim) * 62], clock + 0.25);
        flights.push(clock + 0.25 + Sparks.FLIGHT);
        if (!quiet) sound.wakeBlock(e.joined);
      } else if (e.type === 'call') {
        if (!quiet) sound.call();
      } else if (e.type === 'out') {
        thread.die(clock);
        if (!quiet) sound.out_();
      } else if (e.type === 'relight') {
        thread.cut();
        if (!quiet) sound.relight();
      } else if (e.type === 'bump') {
        chase.hit(e.force / 9);
        if (!quiet) sound.bump(e.force);
      } else if (e.type === 'finish') {
        thread.tie(clock);
        phase = 'finale';
        phaseAt = clock;
        if (quiet) chase.update(0, run, new Vector3(run.x, run.y, run.z), 0, true);
        endFrom = { p: chase.position.clone(), q: chase.quaternion.clone(), fov: app.camera.fov };
        endArc = segmentClear(app.world.collision, [endFrom.p.x, endFrom.p.z], [field.tower.x - 34, field.tower.z + 21], 1) ? 7 : 30;
        if (!quiet) sound.finish();
      }
    }
  }

  function step(cmd: PlayerCommand): void {
    clock += FIXED_DT;
    if (paused() || phase === 'intro') return;
    const c = bot ? bot.command(run, FIXED_DT) : cmd;
    const was = run.light > 0;
    const line = run.line;
    const events = stepRun(run, c, app.world, field, FIXED_DT);
    if (was && run.light > 0 && run.started && run.done < 0) thread.move(run.x, run.z, line);
    happened(events);
    if (run.started && run.done < 0 && Math.floor(run.time * 4) * 2 >= track.length) track.push(Math.round(run.x * 10) / 10, Math.round(run.z * 10) / 10);
    if (phase === 'finale') finale(clock - phaseAt);
  }

  /** Seconds after the finish. Only starts things; the pictures follow from the clocks. */
  function finale(t: number): void {
    if (waveAt < 0 && t > 3.4) {
      waveAt = clock;
      const from = field.tower;
      const all = [...field.lamps, ...field.roofLamps];
      all.forEach((l, i) => {
        if (lampAt[i]! < 0) lampAt[i] = clock + Math.hypot(l.x - from.x, l.z - from.z) / WAVE;
      });
    }
    if (!cardUp && t > 13.5) {
      cardUp = true;
      const isBest = !bot && (!best || run.done < best.time);
      hud.finish(run, best?.time ?? null, isBest);
      if (isBest) {
        best = { time: run.done, lines: run.line + 1, path: track };
        try {
          localStorage.setItem(SAVE, JSON.stringify(best));
        } catch {
          /* private window: no ghost next time */
        }
      }
    }
  }

  // ---------- which way: only shown to somebody who seems lost ----------

  function findHint(): void {
    if (clock < hintAt && clock > hintAt - 1) return;
    hintAt = clock + 0.45;
    hint = null;
    if (phase !== 'ride' || !run.started || run.done >= 0) return;
    let to: [number, number] | null = null;
    if (run.called) to = door();
    else if (run.light <= 0 || run.sinceLamp > 3.2) {
      let near = Infinity;
      field.lamps.forEach((l, i) => {
        const dark = run.lit[i] === -1;
        if (dark !== run.light > 0) return;
        if (dark && !field.blocksOf[i]!.some((b) => field.blocks[b]!.quarter && run.wokeAt[b]! < 0)) return;
        const d = Math.hypot(l.x - run.x, l.z - run.z);
        if (d < near) {
          near = d;
          to = [l.x, l.z];
        }
      });
    }
    if (!to) return;
    const g = field.graph;
    const way = route(g, nearestNode(g, run.x, run.z), nearestNode(g, to[0], to[1])) ?? [];
    const line = straighten(app.world.collision, [[run.x, run.z], ...way.map((n): [number, number] => [g.x[n]!, g.z[n]!]), to], 0.5, 40);
    const next = line.find((p) => Math.hypot(p[0] - run.x, p[1] - run.z) > 5) ?? to;
    const d = Math.hypot(next[0] - run.x, next[1] - run.z);
    if (d > 0.5) hint = [(next[0] - run.x) / d, (next[1] - run.z) / d];
  }

  // ---------- light ----------

  function shine(): void {
    let changed = false;
    const s = light.state;
    let burning = 0;
    for (let i = 0; i < s.length; i++) {
      const at = lampAt[i]!;
      const age = at < 0 ? -1 : clock - at;
      let v = age <= 0 ? 0 : ease(age / 0.12) * (1 + 1.1 * Math.exp(-age * 3.6));
      if (waveAt >= 0 && age > 0) {
        const l = i < field.lamps.length ? field.lamps[i]! : field.roofLamps[i - field.lamps.length]!;
        const w = clock - waveAt - Math.hypot(l.x - field.tower.x, l.z - field.tower.z) / WAVE;
        if (w > 0) v += 0.9 * Math.exp(-w * 2.6);
      }
      if (age > 0) burning++;
      if (Math.abs(v - s[i]!) > 0.002) {
        s[i] = v;
        changed = true;
      }
    }
    litAll = burning;
    if (changed) light.draw(app.renderer);

    // Windows. A sleeping building shows how far along it is on its lowest floors.
    field.blocks.forEach((b, i) => {
      const at = blockAt[i]!;
      const part = 0.26 * Math.min(1, run.count[i]! / b.need);
      let w = at < 0 ? part : part + (1 - part) * ease((clock - at) / 2.4);
      let flash = at < 0 ? 0 : Math.exp(-Math.max(0, clock - at) * 1.5) * ease((clock - at) / 0.2) * 0.8;
      const passed = waveAt < 0 ? -1 : clock - waveAt - Math.hypot(b.x - field.tower.x, b.z - field.tower.z) / WAVE;
      if (passed > 0) {
        w = Math.max(w, ease(passed / 1.2));
        flash = Math.max(flash, 0.8 * Math.exp(-passed * 1.6));
      }
      wake.set(SLOT.blocks + i, w, flash);
    });
    const rest = waveAt < 0 ? 0 : ease((clock - waveAt - 0.8) / 2);
    wake.set(SLOT.rest, rest);
    wake.set(SLOT.city, 0.7 + 0.2 * U.dNight.value);

    const roll = clock - ring.at;
    if (waveAt >= 0) U.dRing.value.set(field.tower.x, field.tower.z, (clock - waveAt) * WAVE, 1.5 * Math.exp(-(clock - waveAt) * 0.28));
    else U.dRing.value.set(ring.x, ring.z, 3 + roll * 40, roll < 3.5 ? 1.5 * Math.exp(-roll * 1.1) : 0);

    // Tower Hall gathers the sparks, and answers at the end.
    const arrived = flights.reduce((n, t) => n + ease((clock - t) / 0.9), 0) / field.quarters.length;
    const answer = phase === 'finale' ? ease((clock - phaseAt - 0.25) / 2.6) : 0;
    const ping = flights.reduce((m, t) => Math.max(m, clock > t ? Math.exp(-(clock - t) * 2.2) : 0), 0);
    wake.set(SLOT.tower, Math.max(0.5 * arrived, answer), 0.5 * ping + 0.7 * answer * Math.exp(-Math.max(0, clock - phaseAt - 2.4) * 0.8), 1);
    U.dTower.value.w = Math.max(0.24 * arrived + 0.06 * ping, answer);
    const calls = run.called ? 2.3 + 0.8 * Math.sin(clock * 3.1) : 0;
    ((shaft.material as ShaderMaterial).uniforms.power!.value as number) = phase === 'finale' ? 0.5 + 0.9 * answer * Math.exp(-Math.max(0, clock - phaseAt - 6) * 0.12) : 0.16 * arrived + calls;
  }

  // ---------- camera ----------

  const eye = new Vector3();
  const at = new Vector3();
  const probe = new PerspectiveCamera();
  const lookFrom = (from: Vector3, to: Vector3): Quaternion => {
    probe.position.copy(from);
    probe.lookAt(to);
    return probe.quaternion.clone();
  };
  /** High over downtown, looking along the campus streets: the first picture and the last one. Slowly drifting. */
  const above = (t: number) => {
    at.set(60, 0, 60);
    eye.set(-321 + Math.sin(t * 0.06) * 24, 300, 383 - 12 * (1 - Math.cos(t * 0.06)));
    // Narrow screens step back until the whole ride fits.
    eye.multiplyScalar(Math.max(1, 1.42 / app.camera.aspect)).add(at);
    return { p: eye.clone(), q: lookFrom(eye, at) };
  };

  function film(dt: number): void {
    const cam = app.camera;
    chase.update(dt, run, app.player.position, controller?.input.pitch ?? 0, snap);
    if (fixedCam) {
      const [x, y, z, yaw = 0, pitch = 0, fov = 55] = fixedCam as [number, number, number, number, number, number];
      cam.position.set(x, y, z);
      cam.rotation.order = 'YXZ';
      cam.rotation.set((pitch * Math.PI) / 180, (-yaw * Math.PI) / 180, 0);
      chase.lens(cam, fov);
    } else if (phase === 'intro') {
      // A lit city with a dark campus in the middle. The finale ends in the same place.
      const high = above(clock);
      cam.position.copy(high.p);
      cam.quaternion.copy(high.q);
      chase.lens(cam, 44);
    } else if (phase === 'finale') {
      const t = clock - phaseAt;
      const T = field.tower;
      // Stand back on Tower Lawn, then rise until the whole campus fits.
      const lawn = new Vector3(T.x - 34, app.groundAt(T.x - 34, T.z + 21) + 2.6, T.z + 21);
      const high = above(t);
      const a = ease(t / 2.2);
      const b = ease((t - 3.5) / 5.5);
      cam.position.copy(endFrom.p).lerp(lawn, a);
      cam.position.y += Math.sin(Math.PI * a) * endArc;
      cam.position.lerp(high.p, b);
      cam.position.y += Math.sin(Math.PI * b) * 26;
      cam.quaternion.copy(endFrom.q).slerp(lookFrom(lawn, at.set(T.x, 12.5, T.z)), ease(t / 1.7)).slerp(high.q, ease((t - 3.7) / 4.6));
      chase.lens(cam, endFrom.fov + (52 - endFrom.fov) * a + (44 - 52) * b);
    } else {
      chase.apply(cam);
      const t = (clock - phaseAt) / SWOOP;
      if (rideFrom.fov > 0 && t < 1) {
        // Down from the sky to the rider. The last meters come from behind, so the way ahead is already in view.
        const k = ease(t);
        const drop = ease(t * 1.25);
        cam.position.set(rideFrom.p.x + (chase.position.x - rideFrom.p.x) * k, rideFrom.p.y + (chase.position.y - rideFrom.p.y) * drop, rideFrom.p.z + (chase.position.z - rideFrom.p.z) * k);
        cam.quaternion.copy(rideFrom.q).slerp(chase.quaternion, ease(t * 1.1));
        chase.lens(cam, rideFrom.fov + (cam.fov - rideFrom.fov) * k);
      } else rideFrom.fov = 0;
    }
    cam.updateMatrixWorld();
    snap = false;
  }

  function wire(): void {
    window.addEventListener('keydown', (e) => {
      sound.wake();
      if (e.repeat || e.ctrlKey || e.metaKey || paused()) return;
      if (e.code === 'KeyR' || (cardUp && (e.code === 'Enter' || e.code === 'Space'))) reset();
      if (e.code === 'KeyM') sound.muted = !sound.muted;
    });
    window.addEventListener('pointerdown', () => {
      sound.wake();
      if (cardUp && !paused()) reset();
    });
  }

  return {
    id: 'dusk-run',

    async init(ctx) {
      app = ctx as AppContext;
      const ground = app.scene.getObjectByName(PLACEHOLDER.terrain);
      const mat = (ground?.children[0] as Mesh | undefined)?.material;
      if (mat instanceof MeshStandardMaterial) dressGround(mat);
      dressAll(app.scene);

      light = createLampLight(field.lamps, app.world.collision, app.settings.level === 'low' ? 640 : 1024, field.roofLamps.length);
      const posts = [...field.lamps, ...field.roofLamps];
      createLamps(
        app.scene,
        posts,
        (i) => {
          if (i < field.lamps.length) return app.groundAt(posts[i]!.x, posts[i]!.z);
          const b = app.manifest.buildings.find((x) => x.id === field.roofLamps[i - field.lamps.length]!.building);
          return b ? b.baseY + b.height : 0;
        },
        light.stateTexture,
      );
      thread = new Thread(app.scene, app.groundAt);
      const T = field.tower;
      sparks = new Sparks(app.scene, field.quarters.length, [T.x, app.groundAt(T.x, T.z) + 24, T.z]);
      rider = new Rider(app.scene);
      chase = new Chase(app.world.collision, app.groundAt);
      hud = new Hud(field, app.manifest.buildings);

      // A shaft of light over Tower Hall: grows with every quarter, calls once all are awake.
      shaft = new Mesh(
        new CylinderGeometry(10, 2.2, 190, 32, 1, true).translate(0, 95, 0),
        new ShaderMaterial({
          uniforms: { ...U, power: { value: 0 } },
          transparent: true,
          depthWrite: false,
          side: DoubleSide,
          blending: AdditiveBlending,
          vertexShader: /* glsl */ `varying float vE; varying float vH; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vec3 v = normalize(cameraPosition - w.xyz); vE = abs(dot(normalize(vec3(normal.x, 0.0, normal.z)), normalize(vec3(v.x, 0.001, v.z)))); vH = position.y / 190.0; gl_Position = projectionMatrix * viewMatrix * w; }`,
          fragmentShader: /* glsl */ `uniform float power; varying float vE; varying float vH; void main() { float a = pow(max(0.0, vE), 3.0) * pow(max(0.0, 1.0 - vH), 1.5) * 0.24 * power; gl_FragColor = vec4(vec3(1.0, 0.68, 0.34) * a, 1.0); }`,
        }),
      );
      shaft.position.set(T.x, app.groundAt(T.x, T.z) + 18, T.z);
      shaft.renderOrder = 17;
      app.scene.add(shaft);

      ghost = new Mesh(
        new PlaneGeometry(2, 2),
        new ShaderMaterial({
          transparent: true,
          depthWrite: false,
          blending: AdditiveBlending,
          vertexShader: /* glsl */ `varying vec2 vQ; void main() { vQ = position.xy; vec4 mv = modelViewMatrix * vec4(0.0, 0.0, 0.0, 1.0); mv.xy += position.xy * max(0.7, -mv.z * 0.02); gl_Position = projectionMatrix * mv; }`,
          fragmentShader: /* glsl */ `varying vec2 vQ; void main() { float r = length(vQ); if (r > 1.0) discard; vec3 c = vec3(0.45, 0.85, 1.0) * (pow(1.0 - r, 2.2) * 0.45 + exp(-r * r * 30.0) * 0.8); gl_FragColor = vec4(c, 1.0); }`,
        }),
      );
      ghost.renderOrder = 22;
      ghost.visible = false;
      app.scene.add(ghost);
      try {
        const saved = localStorage.getItem(SAVE);
        if (saved) best = JSON.parse(saved) as Best;
      } catch {
        /* no ghost then */
      }
      reset();
      wire();

      registerMode({
        id: 'dusk',
        step(s, cmd) {
          if (frozen) return;
          step(cmd);
          s.x = run.x;
          s.y = run.y;
          s.z = run.z;
          s.vx = Math.sin(run.heading) * run.speed;
          s.vz = -Math.cos(run.heading) * run.speed;
          s.tick++;
        },
      });
      expose();
    },

    update(dt) {
      if (!controller) {
        controller = window.__game?.controller ?? null;
        if (!controller) return;
        // `?fly=1` keeps the shell's free camera, for looking around the set.
        if (app.params.fly) fixedCam = null;
        controller.state.mode = 'dusk';
        controller.setView(field.start.yaw, 0);
        controller.state.x = run.x;
        controller.state.z = run.z;
        if (paused()) {
          phase = 'intro';
          phaseAt = clock;
        }
        scripted();
      }
      if (phase === 'intro' && !paused()) {
        rideFrom = { ...above(clock), fov: 44 };
        phase = 'ride';
        phaseAt = clock;
        snap = true;
        sound.wake();
      }
      U.dClock.value = clock;
      const hours = START_HOURS + Math.min(run.time, 900) * HOURS_PER_SECOND + (phase === 'finale' ? Math.min(40, clock - phaseAt) * 0.004 : 0);
      app.time.hours = hours;
      sky.set(hours);
      const fear = phase === 'ride' && run.started ? (run.light <= 0 ? 0.85 : ease((0.34 - run.light) / 0.34) * 0.7) : 0;
      U.dFear.value += (fear - U.dFear.value) * (snap ? 1 : 1 - Math.exp(-5 * dt));
      hud.fear(U.dFear.value);
      heading = snap ? run.heading : wrapAngle(heading + wrapAngle(run.heading - heading) * (1 - Math.exp(-34 * dt)));
      if (snap) app.player.position.set(run.x, run.y, run.z);
      findHint();
      shine();
      rider.update(snap ? 0 : dt, run, app.player.position, heading, hint);
      film(dt);
      sky.follow(app.camera.position);

      // The finale draws the ride again, hanging over the roofs, and the lamps step back for it.
      const g = phase === 'finale' ? clock - phaseAt - 6.4 : -9;
      if (g < 0) thread.reveal(null, 0, ease(-g - 0.1));
      else thread.reveal(ease(g / 7) * (thread.length + 60), 1);
      U.dPool.value = 1 - 0.25 * ease(g / 3);
      const show = !bot && best && phase === 'ride' && run.started && run.time < best.time;
      ghost.visible = !!show;
      if (show && best) {
        const f = run.time * 4;
        const i = Math.min(best.path.length / 2 - 2, Math.floor(f)) * 2;
        const k = Math.min(1, f - Math.floor(f));
        const x = best.path[i]! + (best.path[i + 2]! - best.path[i]!) * k;
        const z = best.path[i + 1]! + (best.path[i + 3]! - best.path[i + 1]!) * k;
        ghost.position.set(x, app.groundAt(x, z) + 1.1, z);
      }
      hud.draw(run, clock, heading, phase !== 'ride');
      hud.hint(phase === 'ride' && !run.started && !paused() && clock - phaseAt > SWOOP + 0.8);
      sound.frame(run.speed, run.onLawn, run.light, run.slide, phase === 'ride' && run.started && !paused());
      app.scene.traverse(dressLate);
    },
  };

  /** Landmarks that finish loading later get dusk light as well. Cheap: already dressed materials are skipped. */
  function dressLate(o: Object3D): void {
    if (o.name === 'models' && o.children.length !== o.userData.duskSeen) {
      o.userData.duskSeen = o.children.length;
      dressAll(o);
    }
  }

  // ---------- scripts ----------

  /** Skip ahead without drawing. Stops early once `stop` says so. */
  function forward(seconds: number, stop?: () => boolean): boolean {
    quiet = true;
    const idle: PlayerCommand = { moveX: 0, moveZ: 0, moveY: 0, run: false, jump: false, yaw: field.start.yaw, pitch: 0 };
    let hit = false;
    for (let i = 0; i < seconds * 60 && !hit; i++) {
      step(idle);
      hit = stop?.() ?? false;
    }
    quiet = false;
    if (controller) Object.assign(controller.state, { x: run.x, y: run.y, z: run.z });
    snap = true;
    return hit;
  }

  /** Put the page in the state a query describes, and hold it there (or let it run with live=1). */
  async function show(q: Record<string, string>): Promise<void> {
    frozen = q.live !== '1';
    fixedCam = q.cam ? q.cam.split(',').map(Number) : null;
    if (q.pos) {
      // The shell's own way to write a view.
      const p = q.pos.split(',').map(Number);
      if (p.length === 2) p.splice(1, 0, app.groundAt(p[0]!, p[1]!) + 1.7);
      fixedCam = [...p, ...(q.look ?? '0,0').split(',').map(Number)];
    }
    if (q.keep !== '1') {
      clock = 0;
      reset();
      rideFrom.fov = 0;
      if (q.bot) bot = createBot(q.bot as BotId, field, app.world, Number(q.seed ?? 1));
      if (q.intro === '1') {
        phase = 'intro';
        clock = 3;
      }
      if (q.until) {
        const [what, n] = q.until.split(':');
        if (!forward(900, () => MOMENTS[what!]!(run, Number(n ?? 0)))) console.warn(`[dusk] "${q.until}" never happened`);
      }
    }
    if (q.t) forward(Number(q.t));
    if (q.after) forward(Number(q.after));
    snap = true;
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }

  /** Once the shell is up: answer its view hook, and the query this page was opened with. */
  function scripted(): void {
    const parse = (text: string) => Object.fromEntries(new URLSearchParams(text)) as Record<string, string>;
    window.__view = (text) => show(parse(text));
    const first = parse(location.search);
    if (KEYS.some((k) => k in first)) void app.track(show(first));
  }

  function expose(): void {
    const api = {
      get run() {
        return run;
      },
      get best() {
        return best;
      },
      field,
      reset,
      show,
      budget: () => ({ lampLightKB: Math.round(light.bytes / 1024), lampLightTriangles: light.triangles, burning: litAll }),
    };
    (window as unknown as { __dusk: typeof api }).__dusk = api;
  }
}

void startApp({
  view: `pos=-216.7,183.8&look=59.5,0&time=${START_HOURS}`,
  replace: {
    'light-placeholder': dusk,
    'buildings-placeholder': { id: 'buildings-placeholder', init: (ctx) => createCity(field, wake).init(ctx) },
  },
  add: [{ id: 'trees-dusk', init: (ctx) => createTrees(field).init(ctx) }, createGame()],
});
