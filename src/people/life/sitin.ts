/**
 * Sitting in on a class one is not enrolled in: a chair nobody of the class has, answers given with total confidence, and
 * after a while attendance is taken. Pure: runs in step(), plain data.
 */
import type { Lessons } from './lesson';
import type { Actor } from './life';

export interface ClassTalk {
  sit: string;
  answer: string;
  answers: [you: string, them: string][];
  here: string[];
}
export interface FreeDesk {
  building: string;
  /** Room in Lessons.rooms, and desk in it. */
  room: number;
  desk: number;
  x: number;
  z: number;
  /** Which way the class looks: compass degrees. */
  faces: number;
}
/** Seconds until one is on the list, and between two answers. */
export const PRESENT = 25, ANSWER = 8;

/** The nearest free chair within reach while a class goes on, or null. */
export function freeDesk(play: Lessons, t: number, x: number, y: number, z: number, reach = 1.5): FreeDesk | null {
  const id = play.space.roomAt(x, y + 0.9, z)?.id;
  const room = play.rooms.findIndex((r) => r.id === id);
  if (room < 0) return null;
  const lesson = play.now(room, t);
  if (!lesson || t < lesson.start + 40 || t > lesson.end - 90) return null;
  const { frame } = play.space, zone = `${play.entry.building}.${id}`;
  let best: FreeDesk | null = null, far = reach;
  play.rooms[room]!.desks.forEach((d, desk) => {
    const [dx, dz] = frame.point(d.u, d.v), [sx, sz] = frame.point(...d.stand);
    const r = Math.min(Math.hypot(dx - x, dz - z), Math.hypot(sx - x, sz - z));
    if (r >= far) return;
    // Somebody sits there, or will.
    if (play.visits.some((v) => v.zone === zone && v.acts[0]!.t0 < lesson.end && v.acts[v.acts.length - 1]!.t1 > lesson.start && v.acts.some((a) => a.how === 'down' && Math.abs(a.u - d.u) + Math.abs(a.v - d.v) < 0.1))) return;
    far = r;
    best = { building: play.entry.building, room, desk, x: dx, z: dz, faces: frame.bearing(d.yaw) };
  });
  return best;
}

/** Who teaches in a room right now: at the front, not still on the way there or already gone. */
export const teacherIn = (people: readonly Actor[], zone: string): Actor | undefined =>
  people.find((a) => a.here && a.visit.zone === zone && a.visit.role === 'teacher' && a.visit.acts[a.act]?.how === 'stay');

/** What goes on while one sits there. */
export class SitIn {
  t = 0;
  answers = 0;
  present = false;
  private at = -ANSWER;

  constructor(readonly desk: FreeDesk) {}

  /** True once, when attendance is taken. */
  step(dt: number): boolean {
    this.t += dt;
    if (this.present || this.t < PRESENT) return false;
    return (this.present = true);
  }
  get ready(): boolean {
    return this.t - this.at >= ANSWER;
  }
  answer(): void {
    this.at = this.t;
    this.answers++;
  }
}
