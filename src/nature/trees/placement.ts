/**
 * Which model stands at which mapped tree, and how it is stretched to that tree's real height and crown.
 * Pure TypeScript: no three.js, no DOM. The same records always give the same trees.
 *
 * Positions, heights and crown radii come from public/data/trees.json and nowhere else. What this file adds is a
 * species for the records that only say "broadleaf": see `genericKinds` for the rule and README.md for its source.
 */
import type { TreeRecord, XZ } from '../../../shared/types';
import { hash2i, seedAt, unit } from '../util/hash';
import type { Walks, Walls } from './around';
import { KNOWN_TREES } from './known';

export const KINDS = ['plane', 'elm', 'mulberry', 'oak', 'magnolia', 'crape', 'pistache', 'redwood', 'cedar', 'cypress', 'fan_palm', 'date_palm', 'clump_palm'] as const;
export type Kind = (typeof KINDS)[number];

/** One built model, as listed in public/models/nature/trees/trees.json. Meters. */
export interface VariantSize {
  kind: Kind;
  height: number;
  radius: number;
  /** Height of the lowest leaves. */
  base: number;
  /** How far the leaves reach past the wood that carries them: sideways, upwards. */
  reach: [number, number];
  /** Its lowest leaves: height of the wood they hang on, and how far they reach below it (negative). */
  low?: [number, number];
  /** Above 0: picked less often than its size alone would have it. */
  rare?: number;
}

export interface PlacedTree {
  /** Position in the records. */
  record: number;
  variant: number;
  x: number;
  y: number;
  z: number;
  /** Turn around the trunk, radians. */
  yaw: number;
  /** The size it is drawn at. */
  height: number;
  radius: number;
  base: number;
  fit: Fit;
  /** How far the crown leans away from a wall: x, z in meters at the middle of the crown. */
  lean: [number, number];
  /** Branches below this height are gone, as on conifers beside a walk. Meters, 0 = none. */
  bare: number;
  /** Seeded color: brightness and warmth, -1..1. */
  shade: number;
  warmth: number;
  /** Wind phase, 0..1. */
  phase: number;
}

/**
 * How a model becomes a real tree. The wood is stretched along its center lines; what hangs on it (bark, leaves) moves
 * along and keeps its own proportions, so a tall tree gets longer limbs, not longer leaves.
 */
export interface Fit {
  /** Sideways stretch of the limbs. */
  side: number;
  /** Upwards stretch below and above the lowest leaves. */
  trunk: number;
  crown: number;
  /** Size of leaves (twigs, fronds) and thickness of wood. */
  leaf: number;
  girth: number;
}

/** Species keys of trees.json that name a species, and the model that looks most like it. */
const KNOWN: Record<string, readonly Kind[]> = {
  plane: ['plane'], sweetgum: ['plane'], maple: ['plane'], sycamore: ['plane'],
  elm: ['elm'], ash: ['elm'], birch: ['elm'], ginkgo: ['elm'], eucalyptus: ['elm'], pear: ['mulberry'],
  mulberry: ['mulberry'], oak: ['oak'], olive: ['oak'], camphor: ['oak'], magnolia: ['magnolia'],
  crape_myrtle: ['crape'], pistache: ['pistache'], jacaranda: ['pistache'],
  redwood: ['redwood'], cypress: ['cypress'], conifer: ['cedar'], cedar: ['cedar'], pine: ['cedar'],
  palm_date: ['date_palm'], palm_clump: ['clump_palm'], palm_windmill: ['clump_palm'],
};

const PALMS = new Set<Kind>(['fan_palm', 'date_palm', 'clump_palm']);

/** Crown radius as a share of the height: what the lidar gives is kept inside what the species can have. */
const SHAPE: Record<Kind, { min: number; max: number }> = {
  plane: { min: 0.17, max: 0.62 }, elm: { min: 0.17, max: 0.72 }, mulberry: { min: 0.28, max: 0.85 }, oak: { min: 0.26, max: 0.9 },
  magnolia: { min: 0.2, max: 0.55 }, crape: { min: 0.24, max: 0.62 }, pistache: { min: 0.26, max: 0.75 },
  redwood: { min: 0.11, max: 0.27 }, cedar: { min: 0.2, max: 0.46 }, cypress: { min: 0.055, max: 0.13 },
  fan_palm: { min: 0, max: 9 }, date_palm: { min: 0, max: 9 }, clump_palm: { min: 0, max: 9 },
};
/** Palm crowns do not grow with the tree: meters. */
const PALM_RADIUS: Partial<Record<Kind, [number, number]>> = { fan_palm: [1.6, 3.1], date_palm: [3.4, 5], clump_palm: [1, 2.1] };

/** Conifers keep their lowest branches unless people walk there. */
const CONIFER_CLEAR = 2;

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

function pick(weights: readonly (readonly [Kind, number])[], u: number): Kind {
  let sum = 0;
  for (const [, w] of weights) sum += w;
  let t = u * sum;
  for (const [k, w] of weights) {
    t -= w;
    if (t < 0) return k;
  }
  return weights[weights.length - 1]![0];
}

export interface PlacementOptions {
  /** Inside the campus outline? The mix of species there differs from the streets. */
  onCampus?: (x: number, z: number) => boolean;
  /** Drawn ground, if it differs from the records. */
  groundAt?: (x: number, z: number) => number;
  /** Buildings, which crowns stay out of, and walks, which they stay above. Neither moves a trunk or changes its thickness. */
  walls?: Walls;
  walks?: Walks;
}

/** Records whose species is not named. */
const isGeneric = (r: TreeRecord) => !(r.species && (r.species in KNOWN || r.species === 'palm_fan'));

/**
 * Species for records that only say "broadleaf". Two steps.
 *
 * 1. Fan palms the lidar test missed. The mapped palm rows have gaps of the same height, width and spacing: a generic
 *    tree with two fan palms of its own height (within 18 %) inside 22 m is one of them. And 95 % of the street trees
 *    that are at least 15 m tall with a crown radius of 2.5 m or less are fan palms, unless other crowns touch it (then
 *    it is a piece of a grove).
 * 2. The rest by height and crown width, with the mix measured on 1,418 street trees (HANDOVER.md, part C). Neighbours
 *    of a similar size tend to be the same species, as in real plantings: the choice is seeded per 45 m patch, and one
 *    tree in four goes its own way.
 */
export function genericKinds(records: readonly TreeRecord[], onCampus: (x: number, z: number) => boolean): (Kind | null)[] {
  const n = records.length;
  const out: (Kind | null)[] = new Array(n).fill(null);
  const cells = new Map<string, number[]>();
  const CELL = 24;
  records.forEach((r, i) => {
    const key = `${Math.floor(r.x / CELL)},${Math.floor(r.z / CELL)}`;
    const list = cells.get(key);
    if (list) list.push(i);
    else cells.set(key, [i]);
  });
  const near = (r: TreeRecord, reach: number, visit: (o: TreeRecord, i: number, d: number) => void) => {
    const cx = Math.floor(r.x / CELL);
    const cz = Math.floor(r.z / CELL);
    for (let a = cx - 1; a <= cx + 1; a++) {
      for (let b = cz - 1; b <= cz + 1; b++) {
        for (const i of cells.get(`${a},${b}`) ?? []) {
          const o = records[i]!;
          const d = Math.hypot(o.x - r.x, o.z - r.z);
          if (o !== r && d <= reach) visit(o, i, d);
        }
      }
    }
  };
  const palm = records.map((r) => r.species === 'palm_fan');
  const generic = records.map(isGeneric);
  for (let round = 0; round < 3; round++) {
    const found: number[] = [];
    records.forEach((r, i) => {
      if (palm[i] || !generic[i] || r.crownRadius > 3.6 || r.height < 7) return;
      let same = 0;
      near(r, 22, (o, j) => {
        if (palm[j] && Math.abs(o.height / r.height - 1) < 0.18) same++;
      });
      if (same >= 2) found.push(i);
    });
    for (const i of found) palm[i] = true;
    if (found.length === 0) break;
  }
  records.forEach((r, i) => {
    if (!generic[i]) return;
    const h = r.height;
    const c = r.crownRadius;
    if (!palm[i] && h >= 15 && c <= 2.5) {
      let touching = 0;
      near(r, 14, (o, _j, d) => {
        if (d < 1.15 * (o.crownRadius + c) && o.height > 0.5 * h) touching++;
      });
      if (touching <= 1) palm[i] = true;
    }
    if (palm[i]) {
      out[i] = 'fan_palm';
      return;
    }
    const campus = onCampus(r.x, r.z);
    const own = unit(seedAt(r.x, r.z, 11)) < 0.25;
    const size = h < 8 ? 0 : h < 15 ? 1 : 2;
    const u = own ? unit(seedAt(r.x, r.z, 12)) : unit(hash2i(Math.floor(r.x / 45 + 0.31 * Math.floor(r.z / 45)), Math.floor(r.z / 45), 13 + size));
    const wide = c / h;
    if (h >= 18 && c <= 5.5 && campus) out[i] = pick([['redwood', 0.7], ['plane', 0.2], ['elm', 0.1]], u);
    else if (h >= 15) out[i] = pick(campus ? [['plane', 0.4], ['elm', 0.3], ['oak', 0.2], ['cedar', 0.1]] : [['plane', 0.66], ['elm', 0.28], ['redwood', 0.06]], u);
    else if (h >= 8 && wide >= 0.5) out[i] = pick(campus ? [['oak', 0.45], ['mulberry', 0.35], ['pistache', 0.2]] : [['plane', 0.35], ['oak', 0.2], ['pistache', 0.25], ['mulberry', 0.2]], u);
    else if (h >= 8) out[i] = pick(campus ? [['elm', 0.3], ['plane', 0.25], ['mulberry', 0.15], ['magnolia', 0.15], ['pistache', 0.15]] : [['plane', 0.55], ['elm', 0.25], ['magnolia', 0.1], ['pistache', 0.1]], u);
    else out[i] = pick(campus ? [['crape', 0.25], ['elm', 0.25], ['mulberry', 0.2], ['pistache', 0.15], ['magnolia', 0.15]] : [['crape', 0.4], ['elm', 0.2], ['plane', 0.15], ['pistache', 0.15], ['magnolia', 0.1]], u);
  });
  return out;
}

/** Fan palms come as three species; the height tells them apart well enough. */
function palmKind(r: TreeRecord): Kind {
  return r.height < 4.2 || (r.height < 6.5 && r.crownRadius < 1.5) ? 'clump_palm' : 'fan_palm';
}

/** Size to draw: the measured one, inside the limits of the species. */
export function plausibleSize(kind: Kind, r: Pick<TreeRecord, 'height' | 'crownRadius'>): { height: number; radius: number } {
  const height = clamp(r.height, 2, 60);
  const palm = PALM_RADIUS[kind];
  const radius = palm ? clamp(r.crownRadius, palm[0], palm[1]) : clamp(r.crownRadius, SHAPE[kind].min * height, SHAPE[kind].max * height);
  return { height, radius };
}

/** Stretch that turns a model into a tree of this height and radius. */
export function fitTo(v: VariantSize, height: number, radius: number): Fit & { base: number } {
  const kh = height / v.height;
  const kr = radius / v.radius;
  const [side, top] = v.reach;
  if (PALMS.has(v.kind)) {
    // the crown keeps its shape, the trunk takes the height
    const leaf = clamp(kr, 0.6, 1.3);
    const trunk = Math.max(0.12, (height - top * leaf) / (v.height - top));
    const girth = clamp(kh ** 0.3, 0.7, 1.25);
    return { side: girth, trunk, crown: trunk, leaf, girth, base: Math.max(0, v.base * trunk) };
  }
  const leaf = clamp(Math.sqrt(kh * kr), 0.86, 1.15); // leaves have one size, whatever the tree
  const share = v.base / v.height;
  // A wide crown reaches further down, a narrow one starts higher, both within reason.
  const deep = height - ((v.height - v.base) / v.radius) * radius;
  let base = clamp(deep, 0.7 * share * height, Math.min(0.5, 1.35 * share + 0.03) * height);
  if (share > 0.2 && height > 5) base = Math.max(base, 1.9); // people walk under street trees
  base = Math.min(base, 0.55 * height);
  const woodTop = v.height - top;
  return {
    side: Math.max(0.3 * kr, (radius - side * leaf) / Math.max(0.1, v.radius - side)),
    trunk: base / v.base,
    crown: Math.max(0.1, (height - top * leaf - base) / (woodTop - v.base)),
    leaf,
    girth: clamp(0.5 * (kh + kr), 0.45, 2),
    base,
  };
}

/** Height of the lowest leaves of a stretched model. */
export function lowestLeaf(v: VariantSize, f: Fit): number {
  const [wood, below] = v.low ?? [v.base, 0];
  return Math.min(wood, v.base) * f.trunk + Math.max(0, wood - v.base) * f.crown + below * f.leaf;
}

/** The same tree with its crown starting higher, so that the lowest leaves hang at least `clear` meters up, within reason. */
export function raised<F extends Fit & { base: number }>(v: VariantSize, height: number, fit: F, clear: number): F {
  if (PALMS.has(v.kind) || lowestLeaf(v, fit) >= clear) return fit;
  const top = v.reach[1];
  const woodTop = v.height - top;
  const at = (base: number): F => ({ ...fit, base, trunk: base / v.base, crown: Math.max(0.1, (height - top * fit.leaf - base) / (woodTop - v.base)) });
  let lo = fit.base;
  let hi = Math.max(lo, 0.68 * height);
  if (lowestLeaf(v, at(hi)) < clear) return at(hi);
  for (let i = 0; i < 20; i++) {
    const m = (lo + hi) / 2;
    if (lowestLeaf(v, at(m)) < clear) lo = m;
    else hi = m;
  }
  return at(hi);
}

/** How far a model has to be stretched for this tree; 0 = not at all. */
function strain(v: VariantSize, height: number, radius: number): number {
  const a = Math.log(height / v.height);
  const b = Math.log(radius / v.radius);
  return Math.abs(a) + Math.abs(b) + 0.8 * Math.abs(a - b);
}

export interface Placement {
  trees: PlacedTree[];
  /** Records drawn as each kind. */
  kinds: Partial<Record<Kind, number>>;
  /** Records whose size was outside what the species can have, and trees stretched by more than half or to under 0.6. */
  adjusted: number;
  stretched: number;
  /** Crowns moved or narrowed for a wall; records inside a building, which are not drawn. */
  leaning: number;
  inside: number;
}

export function placeTrees(records: readonly TreeRecord[], variants: readonly VariantSize[], options: PlacementOptions = {}): Placement {
  const onCampus = options.onCampus ?? (() => false);
  const guess = genericKinds(records, onCampus);
  // A few trees everybody knows: told apart in photographs, matched to the mapped tree that stands there.
  for (const k of KNOWN_TREES) {
    let at = -1;
    let least = 2.5;
    records.forEach((r, i) => {
      const d = Math.hypot(r.x - k.x, r.z - k.z);
      if (d < least && isGeneric(r)) {
        least = d;
        at = i;
      }
    });
    if (at >= 0) guess[at] = k.kind;
  }
  const byKind = new Map<Kind, number[]>();
  variants.forEach((v, i) => byKind.set(v.kind, [...(byKind.get(v.kind) ?? []), i]));
  const out: Placement = { trees: [], kinds: {}, adjusted: 0, stretched: 0, leaning: 0, inside: 0 };
  records.forEach((r, i) => {
    if (!Number.isFinite(r.x) || !Number.isFinite(r.z) || !(r.height > 0.5)) return;
    let kind = r.species === 'palm_fan' || guess[i] === 'fan_palm' ? palmKind(r) : (KNOWN[r.species ?? '']?.[0] ?? guess[i] ?? 'elm');
    if (!byKind.has(kind)) kind = byKind.has('elm') ? 'elm' : variants[0]!.kind;
    const { height, radius } = plausibleSize(kind, { height: r.height, crownRadius: r.crownRadius > 0 ? r.crownRadius : r.height * 0.3 });
    if (Math.abs(radius - r.crownRadius) > 0.05 || Math.abs(height - r.height) > 0.05) out.adjusted++;
    // Best fitting model, with a little seeded freedom so that a row does not repeat one tree.
    let best = byKind.get(kind)![0]!;
    let least = Infinity;
    for (const j of byKind.get(kind)!) {
      const s = strain(variants[j]!, height, radius) + (variants[j]!.rare ?? 0) + 0.45 * unit(seedAt(r.x, r.z, 40 + j));
      if (s < least) {
        least = s;
        best = j;
      }
    }
    const v = variants[best]!;
    const g = options.groundAt?.(r.x, r.z);
    const y = g !== undefined && Number.isFinite(g) ? g : r.y;
    // From here on only the crown changes: which model stands here and how thick its trunk is stays as measured.
    let sized = fitTo(v, height, radius);
    const girth = sized.girth;
    let wide = radius;
    let lean: [number, number] = [0, 0];
    let clear = options.walks?.clearance(r.x, r.z, radius) ?? 0;
    // Conifers have branches to the ground on a lawn; beside a walk somebody has sawn off the lowest ones.
    const conifer = v.kind === 'redwood' || v.kind === 'cedar' || v.kind === 'cypress';
    const bare = conifer && v.kind !== 'cypress' && clear > CONIFER_CLEAR ? Math.min(clear, 0.4 * height) : 0;
    if (conifer) clear = 0;
    if (options.walls) {
      const { walls } = options;
      if (walls.distance(r.x, r.z, y + 2, 4) < -0.2) {
        out.inside++;
        return;
      }
      // Big trees hang over low roofs; next to a higher wall the crown moves aside, then narrows.
      const roof = walls.roofUnder(r.x, r.z, radius * 1.1, y + 0.5 * height) - y + 0.4;
      if (!PALMS.has(v.kind) && !conifer) clear = Math.max(clear, roof);
      const from = PALMS.has(v.kind) ? sized.base : Math.min(0.5 * height, Math.max(lowestLeaf(v, sized), clear, bare));
      const room = walls.room(r.x, r.z, radius, y + from, Math.min(2.5, 0.45 * radius));
      if (room.radius < radius || room.lean[0] !== 0 || room.lean[1] !== 0) {
        out.leaning++;
        lean = room.lean;
        wide = Math.max(room.radius, 0.35);
        sized = { ...fitTo(v, height, wide), girth };
      }
    }
    const { base, ...fit } = clear > 0 ? raised(v, height, sized, clear) : sized;
    if (height / v.height > 1.5 || height / v.height < 0.6 || radius / v.radius > 1.5 || radius / v.radius < 0.6) out.stretched++;
    out.trees.push({
      record: i, variant: best, x: r.x, y, z: r.z,
      yaw: unit(seedAt(r.x, r.z, 1)) * Math.PI * 2,
      height, radius: wide, base, fit, lean, bare,
      shade: unit(seedAt(r.x, r.z, 2)) * 2 - 1,
      warmth: unit(seedAt(r.x, r.z, 3)) * 2 - 1,
      phase: unit(seedAt(r.x, r.z, 4)),
    });
    out.kinds[kind] = (out.kinds[kind] ?? 0) + 1;
  });
  return out;
}

/** Even-odd test against a ring, for the campus outline. */
export function insideRing(ring: readonly XZ[], x: number, z: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, az] = ring[i]!;
    const [bx, bz] = ring[j]!;
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) inside = !inside;
  }
  return inside;
}
