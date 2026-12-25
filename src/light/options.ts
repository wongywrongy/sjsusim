/**
 * Quality levels and URL parameters of the light. The cost of each level is in README.md.
 */
import type { QualityLevel } from '../../shared/types';
import { DEFAULT_DATE, type LocalDate, parseDate, today } from './solar';

export interface LightLevel {
  /** Meters per cell of the height map and the far shadows. */
  cell: number;
  /** Meters per cell of the ground colors and the light they throw back. */
  paintCell: number;
  /** Sky volume: meters per cell, layers, directions measured per sector. */
  volumeCell: number;
  layers: number;
  rays: number;
  /** Shadow atlas: pixels per tile (it has 2 x 2), meters each cascade reaches, how many are drawn every frame. */
  tile: number;
  cascades: number[];
  live: number;
  /** Frames between refreshes of the cached cascades. */
  refresh: number;
  taps: 4 | 9;
  /** Lamps that can light one point. */
  lamps: 4 | 6 | 8;
  lampReach: boolean;
  /** Steps of the mirror picture in window glass. */
  mirror: number;
  /** Lamp posts drawn: how far, how many, how round. */
  posts: { reach: number; most: number; sides: number; shadows: boolean };
  /** Width of the sky panorama. */
  sky: number;
  /** Shade in corners and where things touch, from the depth of the last frame: directions looked in per pixel (half size). 0 = off. */
  corners: 0 | 4 | 6;
  /** High dynamic range chain with glow. */
  hdr: boolean;
}

export const LEVELS: Record<QualityLevel, LightLevel> = {
  low: {
    cell: 3, paintCell: 6, volumeCell: 4.5, layers: 8, rays: 5, tile: 512, cascades: [9, 34, 130], live: 1, refresh: 90, taps: 4, lamps: 4, lampReach: true, mirror: 9,
    posts: { reach: 45, most: 18, sides: 3, shadows: false }, sky: 256, corners: 0, hdr: false,
  },
  medium: {
    cell: 1.5, paintCell: 3, volumeCell: 3, layers: 12, rays: 7, tile: 1024, cascades: [8, 26, 80, 250], live: 2, refresh: 120, taps: 4, lamps: 6, lampReach: true, mirror: 16,
    posts: { reach: 95, most: 60, sides: 5, shadows: true }, sky: 384, corners: 4, hdr: false,
  },
  high: {
    cell: 1, paintCell: 2, volumeCell: 2, layers: 12, rays: 9, tile: 2048, cascades: [10, 34, 110, 330], live: 2, refresh: 60, taps: 9, lamps: 8, lampReach: true, mirror: 26,
    posts: { reach: 140, most: 110, sides: 6, shadows: true }, sky: 512, corners: 6, hdr: true,
  },
};

export interface LightOptions {
  /** Calendar day in San José. Default: 22 September 2026. */
  date?: LocalDate;
  /** Thin clouds: 0 clear, 1 as usual, up to 2. */
  clouds?: number;
  /** `false` = only the mapped lamps, no guessed ones. */
  guessLamps?: boolean;
  /** Extra exposure in stops. */
  ev?: number;
  /** Let exposure follow what the camera looks at. On unless `false`. */
  adapt?: boolean;
  /** Change single settings of the quality level. */
  level?: Partial<LightLevel>;
  /** Switch parts off to see what they do. */
  off?: ('ambient' | 'reflections' | 'far' | 'near' | 'haze')[];
}

/** Read `?date= ?clouds= ?lamps= ?ev= ?adapt= ?hdr= ?corners= ?light=` from a query string. What is not given stays undefined. */
export function optionsFromUrl(search: string): LightOptions {
  const q = new URLSearchParams(search);
  const num = (k: string) => {
    const v = q.get(k);
    return v !== null && v.trim() !== '' && Number.isFinite(Number(v)) ? Number(v) : undefined;
  };
  const o: LightOptions = {};
  const date = q.get('date');
  if (date) {
    const d = date === 'today' ? today() : parseDate(date);
    if (d) o.date = d;
    else console.warn(`[light] date=${date} is not "today" or a day like 2026-12-21; using ${DEFAULT_DATE.year}-${DEFAULT_DATE.month}-${DEFAULT_DATE.day}.`);
  }
  const clouds = num('clouds');
  if (clouds !== undefined) o.clouds = Math.max(0, Math.min(2, clouds));
  if (q.get('lamps') === 'mapped') o.guessLamps = false;
  const ev = num('ev');
  if (ev !== undefined) o.ev = Math.max(-4, Math.min(4, ev));
  if (q.has('adapt')) o.adapt = q.get('adapt') !== '0';
  if (q.has('hdr')) o.level = { hdr: q.get('hdr') !== '0' };
  if (q.get('corners') === '0') o.level = { ...o.level, corners: 0 };
  const parts = q.get('light');
  if (parts) o.off = parts.split(',').map((s) => s.trim().replace(/^-/, '')).filter((s): s is NonNullable<LightOptions['off']>[number] => ['ambient', 'reflections', 'far', 'near', 'haze'].includes(s));
  return o;
}
