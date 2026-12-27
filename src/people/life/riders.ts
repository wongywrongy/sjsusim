/**
 * People of the campus at the wheel of the nearest cars: they take places in the crowd's own batch, so they cost no draw.
 * Whoever has the cars says who sits where (src/garage/traffic). Only draws.
 */
import type { Matrix4 } from 'three';
import { blinkAt } from '../blink';
import type { CrowdView } from '../crowd/view';

export interface Rider {
  who: number;
  /** Car space at the driver's seat, turned the way the car is: the top of the seat is 0.45 up, as on a chair. */
  at: Matrix4;
  /** Head, radians to the left. */
  turn: number;
  /** 0 both hands on the wheel, 1 on the phone. */
  phone: number;
}
/** Places for them in the batch. */
export const RIDERS = 2;

export class Riders {
  private readonly sits: (number | null)[] = Array.from({ length: RIDERS }, () => null);
  private time = 0;

  /** `first`: the first of their places. `dressOf`: the clothes of somebody of the campus. */
  constructor(private readonly view: CrowdView, private readonly first: number, private readonly dressOf: (who: number) => number) {}

  /** False while nobody can sit yet. */
  update(list: readonly (Rider | null)[], dt: number): boolean {
    const { view, sits } = this, { batch, data } = view;
    if (!view.moves) return false;
    this.time += dt;
    for (let s = 0; s < RIDERS; s++) {
      const i = this.first + s, at = i * 16, r = list[s];
      if (!r) {
        if (sits[s] !== null) batch.setVisibleAt(i, false);
        sits[s] = null;
        continue;
      }
      if (sits[s] !== r.who) {
        view.dress(i, this.dressOf(r.who));
        const { model, levels } = view.bodies[view.look[i]!]!;
        batch.setGeometryIdAt(i, levels[1]!);
        // nobody drives with a backpack on
        if (model.pack) data[at + 7]! += 4;
        if (sits[s] === null) batch.setVisibleAt(i, true);
        sits[s] = r.who;
      }
      batch.setMatrixAt(i, r.at);
      const drive = view.moves(view.look[i]!, 'drive')!.track, call = view.moves(view.look[i]!, 'drive_call')!.track;
      const t = r.phone > 0.5 ? call : drive, f = ((this.time / t.seconds + r.who * 0.37) % 1) * t.frames, row = Math.min(t.frames - 1, Math.floor(f));
      if (r.phone > 0.02 && r.phone < 0.98) (data[at] = drive.row), (data[at + 1] = call.row), (data[at + 2] = r.phone);
      else (data[at] = t.row + row), (data[at + 1] = t.row + ((row + 1) % t.frames)), (data[at + 2] = f - row);
      data[at + 4] = Math.max(-1.15, Math.min(1.15, r.turn));
      data[at + 6] = 1;
      data[at + 14] = blinkAt(this.time, i);
      data[at + 15] = 0;
    }
    if (list.some((r) => r)) view.touch();
    return true;
  }
}
