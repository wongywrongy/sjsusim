/**
 * Which systems a start runs. Pure TypeScript.
 *
 * The default list is in systems.ts. A lab page can swap entries by id, drop some or add more through
 * `startApp({ replace, add })` (start.ts) without anyone editing that list.
 */
import type { GameSystem } from '../../shared/types';
import { isDefaultSlot } from './slots';

/** A system, or a function that imports one (default export or a named `system` export). */
export type SystemEntry = GameSystem | (() => Promise<GameSystem | { default: GameSystem } | { system: GameSystem }>);

export interface Composition {
  /** Start from this list instead of the default one. */
  systems?: SystemEntry[];
  /** Swap by system id, in the same place in the order: `{ 'light-placeholder': mySystem }`. `null` drops the system. */
  replace?: Record<string, SystemEntry | null>;
  /** Extra systems, run after the others. */
  add?: SystemEntry[];
}

export async function resolveSystem(entry: SystemEntry): Promise<GameSystem> {
  if (typeof entry !== 'function') return entry;
  const mod = await entry();
  const sys = 'init' in mod ? mod : 'default' in mod ? mod.default : mod.system;
  if (!sys || typeof sys.init !== 'function' || typeof sys.id !== 'string') throw new Error('a lazy system entry must resolve to a GameSystem ({ id, init, update? })');
  return sys;
}

/**
 * The list to run, in order. Lazy entries are imported here. An entry that will not import is left out and reported
 * in `errors`; a `replace` id that matches nothing is reported in `warnings` and its system goes to the end.
 * The slots of the default list (slots.ts) are not imported here: the shell does that once this list is known.
 */
export async function composeSystems(base: SystemEntry[], change: Composition = {}): Promise<{ list: GameSystem[]; errors: string[]; warnings: string[] }> {
  const errors: string[] = [];
  const warnings: string[] = [];
  const settle = async (entry: SystemEntry, what: string): Promise<GameSystem | null> => {
    try {
      const sys = await resolveSystem(entry);
      if (!sys || typeof sys.init !== 'function' || typeof sys.id !== 'string') throw new Error('not a GameSystem ({ id, init, update? })');
      return sys;
    } catch (e) {
      errors.push(`${what} could not be loaded: ${e instanceof Error ? e.message : String(e)}`);
      return null;
    }
  };

  const list: GameSystem[] = [];
  const source = change.systems ?? base;
  for (let i = 0; i < source.length; i++) {
    const sys = await settle(source[i]!, `system #${i}`);
    if (sys) list.push(sys);
  }
  for (const [id, entry] of Object.entries(change.replace ?? {})) {
    const at = list.findIndex((s) => s.id === id);
    const next = entry ? await settle(entry, `the replacement for "${id}"`) : null;
    if (at < 0) {
      warnings.push(`replace: no system has the id "${id}" (running: ${list.map((s) => s.id).join(', ') || 'none'})${next ? '; yours was added at the end' : ''}`);
      if (next) list.push(next);
    } else if (next) {
      list[at] = next;
    } else if (entry === null) {
      list.splice(at, 1);
    }
  }
  const extra = change.add ?? [];
  for (let i = 0; i < extra.length; i++) {
    const sys = await settle(extra[i]!, `added system #${i}`);
    if (sys) list.push(sys);
  }
  // A page that brings its own system under the id of a default slot means that one: labs add their 'trees' or
  // 'backdrop', or put their own 'ride' first in a list of their own. The default slot steps aside; theirs stays
  // where they put it.
  const seen = new Map<string, GameSystem>();
  for (const sys of [...list]) {
    const other = seen.get(sys.id);
    if (!other) {
      seen.set(sys.id, sys);
      continue;
    }
    const aside = isDefaultSlot(other) && !isDefaultSlot(sys) ? other : isDefaultSlot(sys) && !isDefaultSlot(other) ? sys : null;
    if (!aside) {
      warnings.push(`two systems share the id "${sys.id}"`);
      continue;
    }
    list.splice(list.indexOf(aside), 1);
    if (aside === other) seen.set(sys.id, sys);
  }
  return { list, errors, warnings };
}
