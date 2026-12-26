/** Who wears what: one of the bodies and colours for its clothes, dealt by a person's number. Pure. */
import type { Tints } from './material';

export interface LookPlan {
  id: string;
  share: number;
  walk: string;
  top: string[];
  bottom: string[];
  shoes: string[];
  hair: string[];
  plain: string[];
  under: string[];
  /** Clothes one remembers, like a patterned skirt: two of them side by side look like twins in any colour. */
  loud?: boolean;
}
export interface Wear {
  top?: string;
  plain?: string;
}

/** One number from 0 to 1 per person and question. */
export const pick = (id: number, k: number): number => {
  const h = Math.sin(id * 78.233 + k * 37.719 + 4.1) * 43758.5453;
  return h - Math.floor(h);
};
const hex = (list: string[], t: number) => parseInt(list[Math.min(list.length - 1, Math.floor(t * list.length))]!, 16);

/** `wear`: what a job asks for. */
export function clothesOf(looks: readonly LookPlan[], id: number, wear: Wear | null = null): { look: number; tints: Tints } {
  let t = pick(id, 0) * looks.reduce((s, l) => s + l.share, 0), k = 0;
  while (k < looks.length - 1 && (t -= looks[k]!.share) > 0) k++;
  const l = looks[k]!;
  return { look: k, tints: { top: hex(wear?.top ? [wear.top] : l.top, pick(id, 1)), bottom: hex(l.bottom, pick(id, 2)), shoes: hex(l.shoes, pick(id, 3)), hair: hex(l.hair, pick(id, 4)), plain: hex(wear?.plain ? [wear.plain] : l.plain, pick(id, 5)), under: hex(l.under, pick(id, 6)), skin: 0.84 + 0.2 * pick(id, 7) } };
}

/** Somebody among others for a while: in a line, at a table. */
export interface Among {
  key: string;
  from: number;
  to: number;
  /** Only in sight of each other, not side by side: a twin is bad, a like body is fine. */
  loose?: boolean;
}
export interface Dressed {
  who: number;
  wear: Wear | null;
  among: Among[];
  /** The number their clothes are dealt by: the outcome. */
  dress: number;
}

/**
 * Deals clothes so that nobody has a twin near them: never the same body in the same colours in one line or at one table,
 * and the same body at all only when there are more people than bodies. A person keeps their clothes all day.
 */
export function dealClothes(people: readonly Dressed[], looks: readonly LookPlan[], tries = 96): void {
  // Whoever comes more than once is dealt with once, with all the company of the day.
  const persons = new Map<number, Dressed[]>();
  for (const p of people) {
    const list = persons.get(p.who);
    if (list) list.push(p);
    else persons.set(p.who, [p]);
  }
  const there = new Map<string, { from: number; to: number; look: number; top: number; bottom: number }[]>();
  for (const [who, visits] of persons) {
    const { wear } = visits[0]!;
    const among = visits.flatMap((v) => v.among);
    const met = among.flatMap((a) => (there.get(a.key) ?? []).filter((o) => o.from < a.to && o.to > a.from).map((o) => ({ o, near: a.loose ? 0.1 : 1 })));
    let best = 0, least = Infinity;
    for (let n = 0; n < tries && least > 0; n++) {
      const id = 20000 + who + n * 7919;
      const { look, tints } = clothesOf(looks, id, wear);
      let cost = 0;
      for (const { o, near } of met) {
        if (o.look === look) cost += o.top === tints.top && o.bottom === tints.bottom ? (near < 1 ? 7 : 100) : near < 1 ? 0 : o.top === tints.top || looks[look]!.loud ? 12 : 2;
        else if (o.top === tints.top) cost += 0.25 * near;
      }
      if (cost < least) [least, best] = [cost, id];
    }
    for (const v of visits) v.dress = best;
    const { look, tints } = clothesOf(looks, best, wear);
    for (const a of among) {
      let list = there.get(a.key);
      if (!list) there.set(a.key, (list = []));
      list.push({ from: a.from, to: a.to, look, top: tints.top, bottom: tints.bottom });
    }
  }
}
