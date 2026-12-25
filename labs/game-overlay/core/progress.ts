/** What the browser remembers between visits, and the code that turns a view into a link. Pure except for storage. */
import { DEG, type Pose, clamp, wrapPi } from './pose';

export interface Progress {
  /** Plates of the story that have been opened, by id. */
  found: string[];
  /** Days (YYYY-MM-DD) whose plate has been opened. */
  days: string[];
  /** The player's own views, as codes. */
  own: string[];
}

const KEY = 'sjsu-overlay-1';
export const fresh = (): Progress => ({ found: [], days: [], own: [] });

export function load(storage: Pick<Storage, 'getItem'> | null): Progress {
  try {
    const raw = storage?.getItem(KEY);
    if (!raw) return fresh();
    const p = JSON.parse(raw) as Partial<Progress>;
    const list = (v: unknown) => (Array.isArray(v) ? v.filter((s): s is string => typeof s === 'string').slice(-400) : []);
    return { found: list(p.found), days: list(p.days), own: list(p.own) };
  } catch {
    return fresh();
  }
}

export function save(storage: Pick<Storage, 'setItem'> | null, p: Progress): void {
  try {
    storage?.setItem(KEY, JSON.stringify(p));
  } catch {
    /* private window: the game still works, it just forgets */
  }
}

// ---------- a view and its day as fourteen letters ----------

export interface View {
  pose: Pose;
  /** The day somebody stood there. */
  day: string;
}

// No I, L, O, U: nobody has to guess which is which when reading it out loud.
const LETTERS = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const SIZE = 14;
const BOX = { x0: -440, z0: -600, step: 0.1 };
const DAY_ZERO = '2026-01-01';

/** x and z to 10 cm, yaw to 0.2 degrees, pitch to 0.5 degrees, the day, and a check so a typo is not a place. */
export function packView({ pose: p, day }: View): string {
  const part = (value: number, bits: number) => BigInt(clamp(Math.round(value), 0, 2 ** bits - 1));
  const turn = (((Math.round(p.yaw / DEG / 0.2) % 1800) + 1800) % 1800) | 0;
  let v = part((p.x - BOX.x0) / BOX.step, 14);
  v = (v << 14n) | part((p.z - BOX.z0) / BOX.step, 14);
  v = (v << 11n) | BigInt(turn);
  v = (v << 8n) | part((p.pitch / DEG + 32) / 0.5, 8);
  v = (v << 15n) | part(dayNumber(day) - dayNumber(DAY_ZERO), 15);
  v = (v << 8n) | v % 251n; // 62 + 8 bits
  let s = '';
  for (let i = 0; i < SIZE; i++) {
    s = LETTERS[Number(v & 31n)]! + s;
    v >>= 5n;
  }
  return s;
}

export function unpackView(code: string): View | null {
  const s = code.toUpperCase().replace(/[^0-9A-Z]/g, '');
  if (s.length !== SIZE) return null;
  let v = 0n;
  for (const c of s) {
    const i = LETTERS.indexOf(c);
    if (i < 0) return null;
    v = (v << 5n) | BigInt(i);
  }
  const check = v & 255n;
  v >>= 8n;
  if (v % 251n !== check) return null;
  const take = (bits: bigint): number => {
    const n = Number(v & ((1n << bits) - 1n));
    v >>= bits;
    return n;
  };
  const day = dayFrom(dayNumber(DAY_ZERO) + take(15n));
  const pitch = (take(8n) * 0.5 - 32) * DEG;
  const yaw = wrapPi(take(11n) * 0.2 * DEG);
  const z = take(14n) * BOX.step + BOX.z0;
  const x = take(14n) * BOX.step + BOX.x0;
  return { pose: { x, z, yaw, pitch }, day };
}

// ---------- days ----------

/** The player's own calendar day: a new plate at their midnight. */
export function dayOf(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function dayNumber(day: string): number {
  const [y, m, d] = day.split('-').map(Number);
  return Math.floor(Date.UTC(y!, m! - 1, d!) / 86_400_000);
}

export const dayFrom = (n: number): string => new Date(n * 86_400_000).toISOString().slice(0, 10);

/** "December 24, 2026" */
export function spoken(day: string): string {
  return new Date(dayNumber(day) * 86_400_000).toLocaleDateString('en-US', { timeZone: 'UTC', year: 'numeric', month: 'long', day: 'numeric' });
}
