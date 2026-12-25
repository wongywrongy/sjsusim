/**
 * Every material key the facade kit can emit, with its family and colour. Pure data, no three.js:
 * the generator picks keys from here and `materials.ts` turns families into shaders.
 *
 * A family is one draw call. Keys of the same family differ only by tint (and, for `paint`,
 * roughness), which the three.js adapter bakes into vertex colours, so forty stucco and siding
 * colours still cost one draw each.
 */

export type Family =
  | 'brick'
  | 'concrete'
  | 'stucco'
  | 'siding'
  | 'shingle'
  | 'tile'
  | 'gravel'
  | 'metal' // ribbed sheet: wall panels, standing-seam roofs, roll-up doors
  | 'paint' // smooth painted or anodized surfaces: trim, frames, doors, rooftop units
  | 'glass'
  | 'void'; // the dark inside of an open parking deck

export interface MaterialDef {
  family: Family;
  /** sRGB hex. For textured families this is the colour the surface should average to. */
  color: number;
  roughness?: number;
  /** For glass this slot is the reflectivity of the pane: 0 clear, 1 mirror-coated. */
  metalness?: number;
  /** Glass only: 0 office/classroom, 1 storefront (deep, bright), 2 dwelling (curtains, warm light). */
  interior?: number;
}

const M = (family: Family, color: number, roughness?: number, metalness?: number): MaterialDef => {
  const d: MaterialDef = { family, color };
  if (roughness !== undefined) d.roughness = roughness;
  if (metalness !== undefined) d.metalness = metalness;
  return d;
};

export const MATERIALS: Readonly<Record<string, MaterialDef>> = {
  // ---- walls (pipeline/rules.py WALL_KEYS, plus the variants the kit picks itself) ----
  brick_red: M('brick', 0x8a4b3c),
  brick_brown: M('brick', 0x77523f),
  brick_buff: M('brick', 0xb39672),
  concrete: M('concrete', 0xa8a49a),
  concrete_light: M('concrete', 0xbcb8ad),
  concrete_dark: M('concrete', 0x86837c),
  concrete_warm: M('concrete', 0xb3a892),
  stone: M('concrete', 0xb0aa9d),
  sandstone: M('concrete', 0xc4ab85),
  stucco_white: M('stucco', 0xe2ded3),
  stucco_cream: M('stucco', 0xd9cba8),
  stucco_tan: M('stucco', 0xc0a47f),
  stucco_sand: M('stucco', 0xccbc9b),
  stucco_peach: M('stucco', 0xd6b497),
  stucco_pink: M('stucco', 0xd3b0a2),
  stucco_sage: M('stucco', 0xb3bb9f),
  stucco_gray: M('stucco', 0xb5b4ad),
  stucco_yellow: M('stucco', 0xdccb93),
  stucco_blue: M('stucco', 0xa9b7c0),
  wood_siding: M('siding', 0xdcd9cf),
  siding_white: M('siding', 0xe0ddd4),
  siding_cream: M('siding', 0xd9cfaf),
  siding_yellow: M('siding', 0xd8c588),
  siding_sage: M('siding', 0xa5b196),
  siding_green: M('siding', 0x6e7f67),
  siding_blue: M('siding', 0x8c9fb1),
  siding_teal: M('siding', 0x6e908f),
  siding_gray: M('siding', 0xa3a5a2),
  siding_brown: M('siding', 0x876b54),
  siding_red: M('siding', 0x964d42),
  metal_panel: M('metal', 0x9aa0a3, 0.5, 0.6),
  metal_panel_tan: M('metal', 0xb1a691, 0.55, 0.4),
  metal_panel_green: M('metal', 0x7a8c81, 0.55, 0.4),
  metal_panel_white: M('metal', 0xd2d3d0, 0.5, 0.4),
  // ---- roofs (ROOF_KEYS) ----
  roof_gravel: M('gravel', 0xa09a8f),
  roof_membrane: M('gravel', 0xcdcdc8),
  roof_concrete: M('concrete', 0x99978f),
  roof_tile_red: M('tile', 0xa5553e),
  roof_shingle: M('shingle', 0x5b5854),
  roof_shingle_brown: M('shingle', 0x6c5b4c),
  roof_shingle_gray: M('shingle', 0x77787a),
  roof_shingle_green: M('shingle', 0x56605a),
  roof_metal: M('metal', 0x878d91, 0.45, 0.7),
  roof_glass: { family: 'glass', color: 0x6f8791, metalness: 0.5, interior: 1 },
  // ---- glass ----
  glass: { family: 'glass', color: 0x56666b, metalness: 0.3, interior: 0 },
  glass_dark: { family: 'glass', color: 0x3f5158, metalness: 0.6, interior: 0 },
  glass_store: { family: 'glass', color: 0x60706f, metalness: 0.15, interior: 1 },
  glass_home: { family: 'glass', color: 0x525c5e, metalness: 0.2, interior: 2 },
  // ---- smooth painted and metal details ----
  trim_white: M('paint', 0xe5e2da, 0.6),
  trim_cream: M('paint', 0xd8cfb4, 0.6),
  trim_dark: M('paint', 0x3b3d3f, 0.6),
  trim_brown: M('paint', 0x5a4636, 0.6),
  trim_green: M('paint', 0x3f5547, 0.6),
  frame_alu: M('paint', 0xa1a5a7, 0.38, 0.85),
  frame_bronze: M('paint', 0x3e362e, 0.45, 0.6),
  frame_white: M('paint', 0xe5e2da, 0.55),
  frame_black: M('paint', 0x232527, 0.45, 0.4),
  door_wood: M('paint', 0x69482f, 0.55),
  door_red: M('paint', 0x7a2e27, 0.5),
  door_green: M('paint', 0x2e4d3c, 0.5),
  door_blue: M('paint', 0x2d445d, 0.5),
  door_black: M('paint', 0x242628, 0.5),
  door_white: M('paint', 0xdedbd2, 0.5),
  door_metal: M('paint', 0x7c8184, 0.5, 0.3),
  garage_door: M('metal', 0xd8d6ce, 0.55, 0.1),
  rollup_door: M('metal', 0x8e9396, 0.5, 0.6),
  equip: M('paint', 0xb1b4b5, 0.5, 0.5),
  equip_dark: M('paint', 0x6a6e71, 0.55, 0.5),
  louver: M('metal', 0x8a8e91, 0.5, 0.6),
  railing: M('paint', 0x2a2c2e, 0.5, 0.6),
  railing_white: M('paint', 0xdedbd2, 0.55),
  awning_red: M('paint', 0x89302b, 0.85),
  awning_green: M('paint', 0x2e5843, 0.85),
  awning_navy: M('paint', 0x2a3953, 0.85),
  awning_tan: M('paint', 0xbea476, 0.85),
  awning_black: M('paint', 0x2a2a2c, 0.85),
  sign_band: M('paint', 0xcfc8b6, 0.7),
  solar: M('paint', 0x1a2338, 0.2, 0.3),
  wood_deck: M('paint', 0x8b8377, 0.8),
  // ---- what shows through a doorway whose leaf is drawn by someone else ----
  doorway_dark: M('paint', 0x0d0d0e, 0.95),
  // ---- the inside of an open parking deck ----
  garage_void: M('void', 0x0e0e0f),
};

/** '#rgb', '#rrggbb' or 'rrggbb' -> 0xrrggbb; null for anything else. */
export function parseHexColor(text: unknown): number | null {
  if (typeof text !== 'string') return null;
  const m = /^\s*#?([0-9a-f]{3}|[0-9a-f]{6})\s*$/i.exec(text);
  if (!m) return null;
  let h = m[1] as string;
  if (h.length === 3) h = `${h[0]}${h[0]}${h[1]}${h[1]}${h[2]}${h[2]}`;
  return parseInt(h, 16);
}

/**
 * `<key>#rrggbb`: the material `key` in another colour. This is how a FacadeSpec colour reaches the
 * material library without a new key per building: family, roughness and finish stay those of the
 * base key, so the draw call count does not change.
 */
export function tintKey(base: string, hex: unknown): string {
  const c = parseHexColor(hex);
  if (c === null) return base;
  const i = base.indexOf('#');
  return `${i >= 0 ? base.slice(0, i) : base}#${c.toString(16).padStart(6, '0')}`;
}

/**
 * The material `base` in a colour between those of keys `a` and `b` (t = 0 gives a, 1 gives b).
 * For things that are see-through up close and a blur from far: an open railing in front of a wall.
 */
export function mixKey(base: string, a: string, b: string, t: number): string {
  const ca = materialDef(a).color;
  const cb = materialDef(b).color;
  const k = Math.min(1, Math.max(0, t));
  const ch = (shift: number): number => Math.round(((ca >> shift) & 255) * (1 - k) + ((cb >> shift) & 255) * k);
  return tintKey(base, ((ch(16) << 16) | (ch(8) << 8) | ch(0)).toString(16).padStart(6, '0'));
}

const TINTED = new Map<string, MaterialDef>();

/** Definition for any key. Unknown keys fall back by prefix, then to plain concrete, and never throw. */
export function materialDef(key: string): MaterialDef {
  const d = MATERIALS[key];
  if (d) return d;
  const hash = key.indexOf('#');
  if (hash >= 0) {
    const known = TINTED.get(key);
    if (known) return known;
    const base = materialDef(key.slice(0, hash));
    const c = parseHexColor(key.slice(hash));
    const def = c === null ? base : { ...base, color: c };
    if (TINTED.size < 4096) TINTED.set(key, def);
    return def;
  }
  const fallback: [string, string][] = [
    ['brick', 'brick_red'], ['stucco', 'stucco_cream'], ['siding', 'siding_white'], ['wood', 'siding_white'],
    ['concrete', 'concrete'], ['stone', 'stone'], ['sandstone', 'sandstone'], ['metal', 'metal_panel'],
    ['roof_shingle', 'roof_shingle'], ['roof_tile', 'roof_tile_red'], ['roof', 'roof_gravel'], ['glass', 'glass'],
    ['trim', 'trim_white'], ['frame', 'frame_alu'], ['door', 'door_wood'], ['awning', 'awning_tan'],
  ];
  for (const [prefix, to] of fallback) if (key.startsWith(prefix)) return MATERIALS[to] as MaterialDef;
  return MATERIALS.concrete as MaterialDef;
}

/** Period paint colours for the wood houses around campus. */
export const SIDING_COLORS = [
  'siding_white', 'siding_white', 'siding_cream', 'siding_cream', 'siding_yellow', 'siding_sage', 'siding_green',
  'siding_blue', 'siding_teal', 'siding_gray', 'siding_gray', 'siding_brown', 'siding_red',
] as const;

export const HOUSE_STUCCO_COLORS = [
  'stucco_white', 'stucco_cream', 'stucco_cream', 'stucco_tan', 'stucco_sand', 'stucco_peach', 'stucco_pink',
  'stucco_sage', 'stucco_gray', 'stucco_yellow', 'stucco_blue',
] as const;

/**
 * Walls for the blocks whose manifest wall is only the default of their kind: every apartment block arrives
 * as tan stucco and every shop as cream, which gave whole streets in one ochre. This is a general palette of
 * what stands around downtown San José (warm stucco, sage and grey paint, some brick on shops), not any one
 * building's real colour. A key listed twice is picked twice as often.
 */
export const APARTMENT_WALLS = [
  // warm stucco is most of what stands here
  'stucco_cream', 'stucco_cream', 'stucco_cream', 'stucco_white', 'stucco_white', 'stucco_tan', 'stucco_tan', 'stucco_peach', 'stucco_peach',
  'stucco_sand', 'stucco_tan#b98468', 'stucco_tan#b98468', 'stucco_tan#a06650', 'stucco_gray#a89c8a', 'stucco_gray#a89c8a',
  // the cooler paints of the newer blocks
  'stucco_sage', 'stucco_gray', 'stucco_blue', 'stucco_sage#969c88', 'stucco_blue#8e98a0', 'stucco_gray#787a7c',
] as const;

export const COMMERCIAL_WALLS = [
  'stucco_cream', 'stucco_cream', 'stucco_cream', 'stucco_white', 'stucco_white', 'stucco_tan', 'stucco_tan', 'stucco_peach', 'stucco_sand',
  'brick_red', 'brick_red', 'brick_brown', 'brick_buff', 'stucco_tan#b98468', 'stucco_gray#a89c8a',
  'stucco_gray', 'stucco_sage', 'stucco_blue#8e98a0',
] as const;

export const TOWER_WALLS = [
  'stucco_white', 'stucco_white', 'stucco_cream', 'stucco_cream', 'concrete_light', 'concrete_light', 'stucco_sand', 'stucco_gray#a89c8a', 'stucco_tan#b98468',
  'stucco_gray', 'stucco_blue', 'stucco_blue#8e98a0', 'metal_panel_white',
] as const;

/** How far apart two materials' colours are, 0..441 (straight distance in sRGB). */
export function colorDistance(a: string, b: string): number {
  const ca = materialDef(a).color;
  const cb = materialDef(b).color;
  const d = (shift: number): number => ((ca >> shift) & 255) - ((cb >> shift) & 255);
  return Math.hypot(d(16), d(8), d(0));
}

/**
 * A colour no brighter than `max` (linear luminance, 0..1), hue kept: '#rrggbb', or what was given when that is no colour.
 * For colours measured from photos: a white roof with its dirt photographs around 0.55 to 0.6, and anything above reads as a blank sheet at noon.
 */
export function capBrightness(hex: unknown, max: number): unknown {
  const c = parseHexColor(hex);
  if (c === null) return hex;
  const lin = [(c >> 16) & 255, (c >> 8) & 255, c & 255].map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4)) as [number, number, number];
  const y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  if (y <= max) return `#${c.toString(16).padStart(6, '0')}`;
  const out = lin.map((v) => {
    const k = (v * max) / y;
    return Math.round(255 * Math.min(1, k <= 0.0031308 ? k * 12.92 : 1.055 * k ** (1 / 2.4) - 0.055));
  }) as [number, number, number];
  return `#${((out[0] << 16) | (out[1] << 8) | out[2]).toString(16).padStart(6, '0')}`;
}

/** Below this two walls read as the same colour from across a street. */
export const SAME_COLOR = 26;

/** A key the library can draw: a known base key, with a colour after '#' that parses if there is one. */
export function knownMaterial(key: unknown): key is string {
  if (typeof key !== 'string') return false;
  const i = key.indexOf('#');
  const base = i >= 0 ? key.slice(0, i) : key;
  return Object.prototype.hasOwnProperty.call(MATERIALS, base) && (i < 0 || parseHexColor(key.slice(i)) !== null);
}

export const SHINGLE_COLORS = ['roof_shingle', 'roof_shingle', 'roof_shingle_brown', 'roof_shingle_gray', 'roof_shingle_green'] as const;

export const DOOR_COLORS = ['door_wood', 'door_wood', 'door_red', 'door_green', 'door_blue', 'door_black', 'door_white'] as const;

export const AWNING_COLORS = ['awning_red', 'awning_green', 'awning_navy', 'awning_tan', 'awning_black'] as const;
