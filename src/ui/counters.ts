/**
 * What has happened to the player here, for the menu and for whoever asks: tickets, bonks and the rest. Plain data, kept
 * in the save under one id. Import it from anywhere.
 *
 *   counters.add('bonked');                 one more
 *   counters.ticket('Standing');            a parking ticket, with its reason
 */
import { save } from './save';

/** In the order the menu shows them. */
export const COUNTED = {
  bonked: 'Woken up on Tower Lawn',
  tickets: 'Parking tickets',
  bonks: 'Bonks handed out',
  given: 'Tickets handed on',
  classes: 'Classes sat in on',
  events: 'Campus events survived',
  steals: 'Thefts seen, none solved',
  near: 'Near misses',
} as const;
export type Counted = keyof typeof COUNTED;

/** The words around them. */
export const RECORD = {
  title: 'Your record',
  tickets: 'Unpaid',
  knocks: 'Knocks on the head',
  knocksHint: 'Off: nobody gets bonked, and nobody bonks you.',
  none: 'No tickets. They are looking for you.',
  pay: 'Pay all tickets',
  down: [
    'The payment site is down.',
    'The payment site is still down. A fee was added for asking.',
    'Payments are open on weekdays from 2:10 to 2:15.',
    'Your session has expired. So has the site.',
    'You are number 4,118 in line. The line is closed.',
    'Paid! Just kidding. Error 500.',
  ],
} as const;

const KEEP = 30;
export interface LifeRecord {
  n: { [K in Counted]?: number };
  /** Nobody knocks anybody on the head: not the player, and not them. */
  gentle?: boolean;
  /** Reasons of the last tickets, newest first. */
  tickets: string[];
}

/** Whatever was stored, checked. */
export function clean(x: unknown): LifeRecord {
  const raw = (typeof x === 'object' && x !== null ? x : {}) as { n?: unknown; tickets?: unknown };
  const n: LifeRecord['n'] = {}, from = (typeof raw.n === 'object' && raw.n !== null ? raw.n : {}) as { [k: string]: unknown };
  for (const k of Object.keys(COUNTED) as Counted[]) {
    const v = from[k];
    if (typeof v === 'number' && Number.isFinite(v) && v > 0) n[k] = Math.floor(v);
  }
  return { n, tickets: Array.isArray(raw.tickets) ? raw.tickets.filter((t): t is string => typeof t === 'string').slice(0, KEEP) : [], ...((raw as { gentle?: unknown }).gentle === true ? { gentle: true } : {}) };
}

export class Counters {
  private record: LifeRecord | null = null;

  constructor(private readonly store: { progress(id: string): unknown; setProgress(id: string, data: unknown): void } = save) {}

  private get now(): LifeRecord {
    return (this.record ??= clean(this.store.progress('life')));
  }
  of(what: Counted): number {
    return this.now.n[what] ?? 0;
  }
  get tickets(): readonly string[] {
    return this.now.tickets;
  }
  get gentle(): boolean {
    return this.now.gentle === true;
  }
  set gentle(on: boolean) {
    if (on) this.now.gentle = true;
    else delete this.now.gentle;
    this.store.setProgress('life', this.now);
  }
  add(what: Counted): number {
    const n = (this.now.n[what] = this.of(what) + 1);
    this.store.setProgress('life', this.now);
    return n;
  }
  ticket(reason: string): number {
    this.now.tickets.unshift(reason);
    this.now.tickets.length = Math.min(KEEP, this.now.tickets.length);
    return this.add('tickets');
  }
  /** Somebody else has it now. */
  handOver(): string | null {
    const gone = this.now.tickets.shift() ?? null;
    if (gone) this.add('given');
    return gone;
  }
}
export const counters = new Counters();
