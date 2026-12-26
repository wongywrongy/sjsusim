/**
 * Smart zones: places that tell people what to do there. Not the people are clever, the places are. A zone names its
 * counters, seats or outlets by their id or kind in the building's file, the roles it hands out and a short list of steps
 * for each. New life is a new entry in public/data/people/zones.json, never code. Pure.
 */

/** Weights: what somebody does while they stay, by the names of moves.json. One at a time, changed every few seconds. */
export type Mix = Record<string, number>;

export type Where =
  /** A thing to use, from the building's `services`, by kind. `next`: not one this person has been to. */
  | { service: string; good?: boolean; next?: boolean }
  /** A spot by its id. */
  | { spot: string };

interface Common {
  /** Only with this chance; else the step is left out. */
  chance?: number;
  /** Only for who sat down, or did not find a seat. */
  when?: 'sat' | 'stood';
  /** For whoever puts words in their mouths (talk.ts): a kind of moment, never a text. */
  say?: string;
}
export type Step = Common &
  (
    | { do: 'line'; moves: Mix }
    | { do: 'order'; moves: Mix }
    | { do: 'collect'; moves: Mix }
    /** A seat. `empty`: at a table with nobody else; `kinds`: tables of these kinds; `far`: away from the counters. `laid`: where
     * the building has put a tray, a laptop or a mess already, for who has been there a while; without it such places stay free. */
    | { do: 'sit'; empty?: boolean; kinds?: string[]; far?: boolean; laid?: 'tray' | 'laptop' | 'mess'; /** Theirs until they come back to it: `again`. */ keep?: boolean; again?: boolean }
    /** What they wear goes on the table while they are away from a kept seat, and back on. */
    | { do: 'put'; keeps?: string }
    | { do: 'fetch' }
    | { do: 'stay'; seconds?: [number, number]; minutes?: [number, number]; moves: Mix; turns?: boolean }
    | { do: 'go'; to: Where }
    | { do: 'take'; thing: string }
    | { do: 'drop' }
    /** Behind a counter, all day. */
    | { do: 'post'; moves: Mix }
  );

export interface Role {
  count: number;
  /** Types that like this role: a factor on their chance to get it. Never a look. */
  likes?: Record<string, number>;
  /** Nobody else gets it. */
  only?: string;
  /** Colours to wear instead of one's own, 0xrrggbb as text. */
  wear?: { top?: string; plain?: string };
  steps: Step[];
}
export interface ZoneKind {
  /** Longest line, with whoever orders. Who finds it full goes elsewhere. */
  most?: number;
  roles: Record<string, Role>;
}
export interface Zone {
  id: string;
  /** Where: a key of `places`. */
  place: string;
  /** Roles, own or those of a kind. */
  kind?: string;
  roles?: Record<string, Role>;
  /** What people come for, as in their plan (schedule.json): lunch, coffee, hang, study. Staff come for nothing. */
  for: string[];
  hours: [number, number];
  /** Counters: which stall, how much people like it, seconds an order takes, seconds until the food is there, what one gets. */
  stall?: string;
  pull?: number;
  order?: [number, number];
  cook?: [number, number];
  gives?: Record<string, number>;
  /** Everywhere else: minutes between two starts. Without it: everybody who comes for it and got no other role, up to `share` of them. */
  every?: [number, number];
  share?: number;
}
export interface ZonePlace {
  building: string;
  data: string;
  /** Rooms people may walk through, and the doors they use. */
  rooms: string[];
  doors: string[];
  /** Only shown with ?corner=1. */
  corner?: boolean;
}
export interface ZoneFile {
  version: number;
  places: Record<string, ZonePlace>;
  kinds: Record<string, ZoneKind>;
  zones: Zone[];
}

export const rolesOf = (file: ZoneFile, z: Zone): Record<string, Role> => z.roles ?? file.kinds[z.kind ?? '']?.roles ?? {};

/** What is wrong with a file, in words. `moves`: the names there are. */
export function checkZones(f: ZoneFile, moves: readonly string[]): string[] {
  const bad: string[] = [];
  const seen = new Set<string>();
  const known = new Set(moves);
  const steps = (at: string, list: Step[]) => {
    if (!list?.length) bad.push(`${at}: no steps`);
    for (const s of list ?? []) {
      if (!['line', 'order', 'collect', 'sit', 'stay', 'go', 'take', 'drop', 'post', 'put', 'fetch'].includes(s.do)) bad.push(`${at}: nobody knows how to "${(s as Step).do}"`);
      if ('moves' in s) for (const m of Object.keys(s.moves)) if (!known.has(m)) bad.push(`${at}: no move "${m}"`);
      if (s.do === 'stay' && !s.seconds && !s.minutes) bad.push(`${at}: stay needs seconds or minutes`);
    }
  };
  for (const z of f.zones) {
    if (seen.has(z.id)) bad.push(`${z.id}: used twice`);
    seen.add(z.id);
    if (!f.places[z.place]) bad.push(`${z.id}: no place "${z.place}"`);
    if (z.kind && !f.kinds[z.kind]) bad.push(`${z.id}: no kind "${z.kind}"`);
    const roles = Object.entries(rolesOf(f, z));
    if (!roles.length) bad.push(`${z.id}: no roles`);
    for (const [name, r] of roles) {
      steps(`${z.id}.${name}`, r.steps);
      if (r.steps.some((s) => s.do === 'line') && !r.only && !(z.stall && z.order && z.cook && z.gives)) bad.push(`${z.id}: a line needs stall, order, cook and gives`);
    }
  }
  return bad;
}
