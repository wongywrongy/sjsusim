/**
 * Clothes for people who are worked out one building after the other: who has some keeps them, nobody gets the same ones
 * as somebody beside them. The rules are those of dealClothes (clothes.ts); this one remembers whom it met. Pure.
 */
import { type Among, type Dressed, type LookPlan, clothesOf } from '../clothes';

interface Worn {
  from: number;
  to: number;
  look: number;
  top: number;
  bottom: number;
}

export class Wardrobe {
  private readonly given = new Map<number, number>();
  private readonly there = new Map<string, Worn[]>();

  constructor(private readonly looks: readonly LookPlan[]) {}

  /** Clothes somebody has already. */
  keep(people: readonly Dressed[]): void {
    for (const p of people) this.given.set(p.who, p.dress);
  }

  deal(people: readonly Dressed[], tries = 40): void {
    const persons = new Map<number, Dressed[]>();
    for (const p of people) {
      const list = persons.get(p.who);
      if (list) list.push(p);
      else persons.set(p.who, [p]);
    }
    // Those who cannot change first.
    for (const known of [true, false])
      for (const [who, visits] of persons) if (this.given.has(who) === known) this.one(who, visits, tries);
  }

  private one(who: number, visits: Dressed[], tries: number): void {
    const { looks, there } = this;
    const { wear } = visits[0]!;
    const among = visits.flatMap((v) => v.among);
    let best = this.given.get(who);
    if (best === undefined) {
      const met = among.flatMap((a) => (there.get(a.key) ?? []).filter((o) => o.from < a.to && o.to > a.from).map((o) => ({ o, loose: a.loose === true })));
      let least = Infinity;
      for (let n = 0; n < tries && least > 0.5; n++) {
        const id = 20000 + who + n * 7919;
        const { look, tints } = clothesOf(looks, id, wear);
        let cost = 0;
        for (const { o, loose } of met) {
          if (o.look === look) cost += o.top === tints.top && o.bottom === tints.bottom ? (loose ? 7 : 100) : loose ? 0 : o.top === tints.top || looks[look]!.loud ? 12 : 2;
          else if (!loose && o.top === tints.top) cost += 0.25;
        }
        if (cost < least) [least, best] = [cost, id];
      }
      this.given.set(who, best!);
    }
    for (const v of visits) v.dress = best!;
    const { look, tints } = clothesOf(looks, best!, wear);
    for (const a of among) {
      let list = there.get(a.key);
      if (!list) there.set(a.key, (list = []));
      list.push({ from: a.from, to: a.to, look, top: tints.top, bottom: tints.bottom });
    }
  }

  /** The same clothes on two people who are side by side for a while, by key: for tests. */
  static twins(people: readonly Dressed[], looks: readonly LookPlan[]): number {
    const by = new Map<string, { a: Among; p: Dressed }[]>();
    for (const p of people) for (const a of p.among) if (!a.loose) by.set(a.key, [...(by.get(a.key) ?? []), { a, p }]);
    let n = 0;
    for (const list of by.values())
      list.forEach(({ a, p }, i) => {
        for (const { a: b, p: q } of list.slice(i + 1)) {
          if (p.who === q.who || a.from >= b.to || b.from >= a.to) continue;
          const [x, y] = [clothesOf(looks, p.dress, p.wear), clothesOf(looks, q.dress, q.wear)];
          if (x.look === y.look && x.tints.top === y.tints.top && x.tints.bottom === y.tints.bottom) n++;
        }
      });
    return n;
  }
}
