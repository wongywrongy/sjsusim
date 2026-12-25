/**
 * Traffic signals as plain data. No three.js, no camera: props.ts draws what stands here, and a later traffic system
 * reads the same state (`lightFor`) or takes a junction over (`auto = false`, then set `phase` and `light` itself).
 *
 * The timing comes from public/data/nav/roads.json. A junction starts somewhere in its cycle, seeded by its id, and the
 * state follows from the step clock alone: the same tick always shows the same lights.
 */
import type { RoadGraph } from '../../shared/types';
import { seeded } from './line';

export type Light = 'green' | 'yellow' | 'red';
export type Walk = 'walk' | 'hurry' | 'stop';

export interface SignalState {
  /** Junction id in roads.json. */
  id: string;
  phase: number;
  /** What the running phase shows. `red` is the pause in which every side waits. */
  light: Light;
  /** Seconds until the light changes. */
  left: number;
  /** False = someone else sets phase and light; `left` is ignored. */
  auto: boolean;
}

type Phase = NonNullable<RoadGraph['junctions'][number]['phases']>[number];

/** Seconds of the green in which the hand blinks. */
const HURRY = 0.45;

export class Signals {
  /** The state of every signalled junction, by id. Survives JSON. */
  readonly state: Record<string, SignalState> = {};
  private readonly phases = new Map<string, Phase[]>();

  constructor(graph: RoadGraph, seconds = 0) {
    for (const j of graph.junctions) {
      if (j.control !== 'signal' || !j.phases?.length) continue;
      this.phases.set(j.id, j.phases);
      const cycle = j.phases.reduce((n, p) => n + p.green + p.yellow + p.allRed, 0);
      const s: SignalState = { id: j.id, phase: 0, light: 'green', left: j.phases[0]!.green, auto: true };
      this.state[j.id] = s;
      if (cycle > 0) this.advance(s, (seconds + seeded(`signal ${j.id}`) * cycle) % cycle);
    }
  }

  step(dt: number): void {
    for (const id in this.state) {
      const s = this.state[id]!;
      if (s.auto) this.advance(s, dt);
    }
  }

  private advance(s: SignalState, dt: number): void {
    const phases = this.phases.get(s.id)!;
    s.left -= dt;
    // a phase may have no yellow (one in the data): it goes straight to red
    for (let guard = 0; s.left <= 0 && guard < 100; guard++) {
      const p = phases[s.phase]!;
      if (s.light === 'green') {
        s.light = 'yellow';
        s.left += p.yellow;
      } else if (s.light === 'yellow') {
        s.light = 'red';
        s.left += p.allRed;
      } else {
        s.phase = (s.phase + 1) % phases.length;
        s.light = 'green';
        s.left += phases[s.phase]!.green;
      }
    }
  }

  /** What traffic of one phase sees. Null: no signal here. */
  lightFor(junction: string, phase: number): Light | null {
    const s = this.state[junction];
    return s ? (s.phase === phase ? s.light : 'red') : null;
  }

  /** What people on foot see. */
  walkFor(junction: string, phase: number): Walk | null {
    const s = this.state[junction];
    if (!s) return null;
    if (s.phase !== phase || s.light !== 'green') return 'stop';
    const green = this.phases.get(junction)?.[phase]?.green ?? 0;
    return s.left < green * HURRY ? 'hurry' : 'walk';
  }
}

let current: Signals | null = null;
/** The signals of the running game, or null while there are none. */
export const currentSignals = (): Signals | null => current;
export function setCurrentSignals(s: Signals | null): void {
  current = s;
}
