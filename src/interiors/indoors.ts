/**
 * All interiors as one part of the world. Pure: works in Node, with no renderer and no GLB.
 *
 *   const indoors = new Indoors(index, kit, collision, groundAt, readJson);
 *   const space = await indoors.enter('w25774831', 'somebody');   // floors, walls, doors, rooms are in the world now
 *   ... ctx.query answers for any body in there ...
 *   indoors.leave('w25774831', 'somebody');                       // gone when the last one has left
 *
 * Any part of the game may ask for a building, whether or not the player is near it. The visible side (system.ts) is
 * one more somebody.
 */
import type { XZ } from '../../shared/types';
import { addKit, checkInterior, checkKit } from './data';
import type { CollisionWorld } from './player/collision';
import type { FloorSource } from './player/storeys';
import { type Room, Space } from './space';
import type { InteriorIndex, InteriorIndexEntry, KitData } from './types';

export class Indoors implements FloorSource {
  private readonly open = new Map<string, Space>();
  private readonly loading = new Map<string, Promise<Space>>();
  private readonly who = new Map<string, Set<string>>();

  constructor(
    readonly index: InteriorIndex,
    readonly kit: KitData | null,
    private readonly collision: CollisionWorld,
    private readonly groundAt: (x: number, z: number) => number,
    private readonly readJson: (path: string) => Promise<unknown>,
  ) {}

  entry(id: string): InteriorIndexEntry | undefined {
    return this.index.buildings.find((b) => b.id === id);
  }

  /** The building's data, if it is in the world now. */
  get(id: string): Space | undefined {
    return this.open.get(id);
  }

  spaces(): Space[] {
    return [...this.open.values()];
  }

  /** Bring a building's inside into the world on behalf of `who` (any name). Resolves when bodies can walk in it. */
  async enter(id: string, who: string): Promise<Space> {
    const entry = this.entry(id);
    if (!entry) throw new Error(`no interior for ${id}`);
    let set = this.who.get(id);
    if (!set) this.who.set(id, (set = new Set()));
    set.add(who);
    const now = this.open.get(id);
    if (now) return now;
    let load = this.loading.get(id);
    if (!load) {
      load = this.read(entry);
      this.loading.set(id, load);
      const done = () => this.loading.delete(id);
      load.then(done, done);
    }
    const space = await load;
    // Everybody may have left while it was loading.
    if (!this.open.has(id) && (this.who.get(id)?.size ?? 0) > 0) {
      space.enterWorld(this.collision);
      this.open.set(id, space);
    }
    return space;
  }

  private async read(entry: InteriorIndexEntry): Promise<Space> {
    const data = checkInterior(await this.readJson(entry.data));
    const kit = data.kit ? addKit(this.kit, checkKit(await this.readJson(data.kit), data.kit), data.kit) : this.kit;
    return new Space(data, kit, this.groundAt);
  }

  leave(id: string, who: string): void {
    const set = this.who.get(id);
    set?.delete(who);
    if (set && set.size > 0) return;
    this.open.get(id)?.leaveWorld();
    this.open.delete(id);
  }

  // ---------- FloorSource, for every body ----------

  near(x: number, z: number): boolean {
    for (const s of this.open.values()) if (s.near(x, z)) return true;
    return false;
  }

  floorAt(x: number, z: number, top: number): number | null {
    for (const s of this.open.values()) {
      const h = s.near(x, z) ? s.floors.floorAt(x, z, top) : null;
      if (h !== null) return h;
    }
    return null;
  }

  riserAt(x: number, z: number, top: number): number {
    for (const s of this.open.values()) {
      const f = s.near(x, z) ? s.floors.find(x, z, top) : null;
      if (f) return f.riser;
    }
    return 0;
  }

  /** Which building and room is this? Null outdoors, and in buildings that are not in the world now. */
  roomAt(x: number, y: number, z: number): { building: string; room: Room } | null {
    for (const s of this.open.values()) {
      const room = s.near(x, z) ? s.roomAt(x, y, z) : null;
      if (room) return { building: s.id, room };
    }
    return null;
  }

  /** Doors to approach from outdoors: the ones that open, of every building with an interior. */
  static openDoors(entry: InteriorIndexEntry): XZ[] {
    return entry.doors.filter((d) => d.opens).map((d) => [d.x, d.z]);
  }
}
