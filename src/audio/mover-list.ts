/** Moving things that other systems own, as plain data. No audio in here: movers.ts plays them, after the first click. */

export type MoverKind = 'car' | 'truck' | 'cart' | 'bike' | 'footsteps';

export interface MoverState {
  x: number;
  y: number;
  z: number;
  /** Meters per second. */
  speed: number;
  /** What it runs on: any surface name of the ground or the ride track. Default asphalt for vehicles, else concrete. */
  surface?: string;
}

export interface Mover extends Required<MoverState> {
  id: string;
  kind: MoverKind;
}

/** The list: plain data, no audio. It exists before the first click, so nobody has to ask whether sound is on. */
export class MoverList {
  readonly items = new Map<string, Mover>();

  add(id: string, kind: MoverKind, at: MoverState): void {
    const surface = at.surface ?? (kind === 'car' || kind === 'truck' ? 'asphalt' : 'concrete');
    this.items.set(id, { id, kind, x: at.x, y: at.y, z: at.z, speed: at.speed, surface });
  }
  /** Copies the numbers. An id that was never added is ignored. */
  move(id: string, at: MoverState): void {
    const m = this.items.get(id);
    if (!m) return;
    m.x = at.x;
    m.y = at.y;
    m.z = at.z;
    m.speed = at.speed;
    if (at.surface !== undefined) m.surface = at.surface;
  }
  remove(id: string): void {
    this.items.delete(id);
  }
  clear(): void {
    this.items.clear();
  }
}
