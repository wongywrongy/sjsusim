/**
 * One building's inside as part of the world: floors to stand on, walls and furniture to bump into, doors that are open
 * or closed, rooms with a purpose, places to sit and queue. Pure: no three.js, no GLB. What you see is runtime/, what
 * there is is here, and both come from the same file, so a building works with nobody looking at it.
 */
import type { XZ } from '../../shared/types';
import { FloorSet, floorFromData, inRing } from './floors';
import { Frame, place } from './frame';
import type { CollisionWorld } from './player/collision';
import type { DoorData, InteriorData, KitData, RoomData, SpotData, SpotKind } from './types';

/** How far outside a door its floor blends into the outdoor ground, and how steep that may get. */
const APPROACH = 1.2;
const APPROACH_SLOPE = 0.45;
const APPROACH_MAX = 4;
/** Beyond this distance from the outline nothing of the building is asked. More than an approach reaches. */
const MARGIN = APPROACH_MAX + 2;

export interface Room extends RoomData {
  world: XZ[];
}

/** A door as others see it: where it is, and whether it lets anybody through right now. */
export interface DoorState {
  id: string;
  x: number;
  y: number;
  z: number;
  /** Bearing you face when you walk through it the way it leads: out of the building, or into the room behind. */
  bearingDeg: number;
  width: number;
  open: boolean;
  outside: boolean;
  room: string;
  from?: string;
}

/** A place for one person, in world terms. */
export interface Spot {
  id: string;
  kind: SpotKind;
  x: number;
  y: number;
  z: number;
  /** Where the person looks: 0 = north, 90 = east. */
  bearingDeg: number;
  room: string;
  seat?: number;
  of?: string;
  n?: number;
}

export class Space {
  readonly frame: Frame;
  readonly floors = new FloorSet();
  readonly rooms: Room[];
  /** Plain data: door id -> open. Survives JSON; restoreDoors() puts it back. */
  readonly doors: Record<string, boolean> = {};
  private readonly box = { u0: Infinity, v0: Infinity, u1: -Infinity, v1: -Infinity };
  private collision: CollisionWorld | null = null;
  private spotList: Spot[] | null = null;

  constructor(
    readonly data: InteriorData,
    readonly kit: KitData | null,
    private readonly groundAt: (x: number, z: number) => number,
  ) {
    this.frame = new Frame(data.frame.x, data.frame.z, data.frame.yawDeg);
    for (const s of data.surfaces) this.floors.add(floorFromData(s, this.frame));
    for (const d of data.doors) if (d.outside && d.kind !== 'shut') this.addApproach(d);
    this.rooms = data.rooms.map((r) => ({ ...r, world: this.frame.ring(r.ring) }));
    for (const d of data.doors) this.doors[d.id] = d.kind !== 'shut';
    for (const [u, v] of data.outline) {
      this.box.u0 = Math.min(this.box.u0, u - MARGIN);
      this.box.v0 = Math.min(this.box.v0, v - MARGIN);
      this.box.u1 = Math.max(this.box.u1, u + MARGIN);
      this.box.v1 = Math.max(this.box.v1, v + MARGIN);
    }
  }

  get id(): string {
    return this.data.id;
  }

  private get group(): string {
    return `interior:${this.data.id}`;
  }

  /** Inside the building or close enough that its doors, steps and outer walls matter. */
  near(x: number, z: number): boolean {
    const [u, v] = this.frame.grid(x, z);
    return u > this.box.u0 && u < this.box.u1 && v > this.box.v0 && v < this.box.v1;
  }

  // ---------- in and out of the world ----------

  /** From now on bodies with a known floor meet the walls in the file instead of the building's solid outline. */
  enterWorld(collision: CollisionWorld): void {
    this.collision = collision;
    const g = collision.group(this.group);
    for (const [u0, v0, u1, v1, lo, hi] of this.data.walls) g.addWall(this.frame.point(u0, v0), this.frame.point(u1, v1), { lo, hi });
    this.data.blocks.forEach((b, i) => g.addRing(`${this.group}:block${i}`, this.frame.ring(b.ring), { lo: b.lo, hi: b.hi }));
    for (const [item, rows] of Object.entries(this.data.props)) {
      const solid = this.kit?.items[item]?.solid;
      if (!solid) continue;
      rows.forEach(([u, v, h, yaw], i) => {
        for (const [x0, y0, x1, y1, lo, hi] of solid) {
          const ring = ([[x0, y0], [x1, y0], [x1, y1], [x0, y1]] as const).map(([x, y]) => this.frame.point(...place(u, v, yaw, x, y)));
          g.addRing(`${this.group}:${item}.${i}`, ring, { lo: h + lo, hi: h + hi });
        }
      });
    }
    for (const d of this.data.doors) if (!this.doors[d.id]) this.closeWall(d);
    collision.setOpen(this.data.id, true, this.insides());
  }

  leaveWorld(): void {
    const c = this.collision;
    if (!c) return;
    c.setOpen(this.data.id, false, this.insides());
    c.removeGroup(this.group);
    for (const d of this.data.doors) c.removeGroup(this.doorGroup(d.id));
    this.collision = null;
  }

  // ---------- doors ----------

  /** Open or close a door for everybody. A door to a space that isn't built stays shut. */
  setDoor(id: string, open: boolean): void {
    const d = this.data.doors.find((o) => o.id === id);
    if (!d || d.kind === 'shut' || this.doors[id] === open) return;
    this.doors[id] = open;
    if (open) this.collision?.removeGroup(this.doorGroup(id));
    else this.closeWall(d);
  }

  restoreDoors(state: Record<string, boolean>): void {
    for (const [id, open] of Object.entries(state)) this.setDoor(id, open);
  }

  doorStates(): DoorState[] {
    return this.data.doors.map((d) => {
      const [x, z] = this.frame.point((d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2);
      const s: DoorState = {
        id: d.id, x, y: d.h, z,
        bearingDeg: this.frame.bearing((Math.atan2(d.out[1], d.out[0]) * 180) / Math.PI),
        width: Math.hypot(d.b[0] - d.a[0], d.b[1] - d.a[1]),
        open: this.doors[d.id]!, outside: d.outside === true, room: d.room,
      };
      if (d.from) s.from = d.from;
      return s;
    });
  }

  // ---------- rooms and spots ----------

  /** The room a point is in, or null outdoors and inside walls. */
  roomAt(x: number, y: number, z: number): Room | null {
    for (const r of this.rooms) if (y >= r.lo && y < r.hi && inRing(r.world, x, z)) return r;
    return null;
  }

  /**
   * Is a body with its feet here in the building? In a room, or on one of its floors where the rooms leave a gap (a
   * doorway). Upper floors can reach past the outline on the ground; whoever walks below them is not inside.
   */
  holds(x: number, y: number, z: number): boolean {
    if (this.roomAt(x, y + 0.9, z)) return true;
    const floor = this.floors.floorAt(x, z, y + 0.4); // the lowest floor when all are higher
    return floor !== null && floor <= y + 0.4 && y - floor < 2.5;
  }

  /** Every place for a person: the ones the furniture brings along and the ones written in the file. */
  spots(kind?: SpotKind): Spot[] {
    this.spotList ??= this.makeSpots();
    return kind ? this.spotList.filter((s) => s.kind === kind) : this.spotList;
  }

  private makeSpots(): Spot[] {
    const out: Spot[] = [];
    const add = (s: SpotData) => {
      const [x, z] = this.frame.point(s.p[0], s.p[1]);
      const spot: Spot = { id: s.id, kind: s.kind, x, y: s.p[2], z, bearingDeg: this.frame.bearing(s.yawDeg), room: s.room };
      if (s.seat !== undefined) spot.seat = s.seat;
      if (s.of !== undefined) spot.of = s.of;
      if (s.n !== undefined) spot.n = s.n;
      out.push(spot);
    };
    for (const [item, rows] of Object.entries(this.data.props)) {
      const spots = this.kit?.items[item]?.spots;
      if (!spots) continue;
      rows.forEach(([u, v, h, yaw], i) =>
        spots.forEach((k, n) => {
          const [su, sv] = place(u, v, yaw, k.p[0], k.p[1]);
          const [x, z] = this.frame.point(su, sv);
          add({ id: `${this.id}:${item}.${i}.${n}`, kind: k.kind, p: [su, sv, h], yawDeg: yaw + k.yawDeg, room: this.roomAt(x, h + 0.5, z)?.id ?? '', ...(k.seat !== undefined ? { seat: k.seat } : {}) });
        }),
      );
    }
    for (const s of this.data.spots) add({ ...s, id: `${this.id}:${s.id}`, ...(s.of ? { of: `${this.id}:${s.of}` } : {}) });
    return out;
  }

  // ---------- internals ----------

  private doorGroup(id: string): string {
    return `${this.group}:door:${id}`;
  }

  /** A point just inside every outside door. */
  private insides(): XZ[] {
    return this.data.doors.filter((d) => d.outside).map((d) => this.frame.point((d.a[0] + d.b[0]) / 2 - d.out[0] * 0.6, (d.a[1] + d.b[1]) / 2 - d.out[1] * 0.6));
  }

  private closeWall(d: DoorData): void {
    this.collision?.group(this.doorGroup(d.id)).addWall(this.frame.point(d.a[0], d.a[1]), this.frame.point(d.b[0], d.b[1]), { lo: d.h - 0.5, hi: d.h + d.height });
  }

  /**
   * The strip in front of an outside door that takes a body from the outdoor ground to the threshold. The ground is
   * asked at load, so the same file works on flat ground, on lidar ground and after the ground changes.
   */
  private addApproach(d: DoorData): void {
    const { a, b, out, h } = d;
    const at = (t: number, dist: number): number => {
      const [x, z] = this.frame.point(a[0] + (b[0] - a[0]) * t + out[0] * dist, a[1] + (b[1] - a[1]) * t + out[1] * dist);
      return this.groundAt(x, z);
    };
    let depth = APPROACH;
    let ground = h;
    for (; depth <= APPROACH_MAX; depth += 0.2) {
      ground = (at(0.1, depth) + at(0.5, depth) + at(0.9, depth)) / 3;
      if (Math.abs(ground - h) <= depth * APPROACH_SLOPE) break;
    }
    const mu = (a[0] + b[0]) / 2;
    const mv = (a[1] + b[1]) / 2;
    // Starts a little inside, so it always overlaps the floor behind the door.
    this.floors.add(
      floorFromData(
        {
          id: `approach:${d.id}`,
          ring: [
            [a[0] - out[0] * 0.3, a[1] - out[1] * 0.3],
            [b[0] - out[0] * 0.3, b[1] - out[1] * 0.3],
            [b[0] + out[0] * depth, b[1] + out[1] * depth],
            [a[0] + out[0] * depth, a[1] + out[1] * depth],
          ],
          slope: [mu + out[0] * 0.1, mv + out[1] * 0.1, h, mu + out[0] * depth, mv + out[1] * depth, ground],
        },
        this.frame,
      ),
    );
  }
}
