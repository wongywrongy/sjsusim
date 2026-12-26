/**
 * How much the textures may take on the graphics card. Medium starts with 700 MB, and only a computer that shows it has
 * room gets more: after 20 seconds of frames on time the limit goes up in steps of 125 MB, to 1,200, each step judged
 * before the next. If frames run long after that, it goes back to 700 and stays there until the tab is closed. Low and
 * high have one fixed limit. A browser does not tell how much memory there is, so frame time is the only witness.
 *
 *   ctx.textures?.on((t) => { mine = t.limit('nature'); });      now and on every change; MB for one track
 *
 * What a track does with it: load the sharper files that this pays for, nearest first, and free them when the limit
 * comes down. A limit is a ceiling, not a target: a bigger picture that looks the same at eye height is not loaded.
 * Load them through `ctx.track`, so that no frame is judged while they arrive.
 *
 *   ?textures=auto|standard|sharp     over the player's own setting. Automation gets `standard`, so pictures compare
 *
 * What this covers of a lost graphics context: the page cannot prevent it and cannot go on without a reload. But the
 * reload starts at 700 MB and stays there. The same if the last page of this tab died without a word while it held more.
 */
import type { QualityLevel } from '../../shared/types';
import { RULES as SCALE, typical } from './resolution';

/** For the loader of models, which must not pull more than this into the first download. */
export const modelTextures = {
  /** Anisotropic filtering for color textures: 8, or 4 on low. Capped by what the graphics card offers. */
  anisotropy: 8,
};

/** The player's setting. Automatic: as above. Standard: never more than the start. Sharp: everything at once, frame time or not. */
export type TextureDetail = 'auto' | 'standard' | 'sharp';
export type Preset = 'max';
export type TextureTrack = 'landmarks' | 'facade' | 'surfaces' | 'ground' | 'nature' | 'light' | 'ride+player' | 'people+cars' | 'backdrop';
type Shares = Record<TextureTrack, number>;

/** MB. A copy of `limits.textureMB` in tools/assets/budgets.json (textures.test.ts compares them). */
export const LIMITS: Record<QualityLevel | 'start', Shares> = {
  low: { landmarks: 33, facade: 10, surfaces: 0, ground: 16, nature: 22, light: 12, 'ride+player': 8, 'people+cars': 13, backdrop: 6 },
  start: { landmarks: 230, facade: 45, surfaces: 60, ground: 100, nature: 140, light: 50, 'ride+player': 15, 'people+cars': 45, backdrop: 15 },
  medium: { landmarks: 430, facade: 110, surfaces: 120, ground: 140, nature: 260, light: 50, 'ride+player': 15, 'people+cars': 60, backdrop: 15 },
  high: { landmarks: 1000, facade: 200, surfaces: 300, ground: 400, nature: 600, light: 200, 'ride+player': 50, 'people+cars': 200, backdrop: 50 },
};
export const MAX_MB = 2000;
export const sum = (s: Shares): number => Object.values(s).reduce((a, b) => a + b, 0);

export interface TierRules {
  /** Milliseconds on time before the first step up, and before each one after it. */
  first: number;
  next: number;
  /** MB per step. */
  step: number;
  /** So many long windows in a row, or hitches without a good window between them, and it goes back for good. */
  long: number;
  hitches: number;
}
export const TIER: TierRules = { first: 20_000, next: 6000, step: 125, long: 2, hitches: 4 };

export interface TierState {
  /** Steps above the start. */
  stage: number;
  /** Why it went back; then it stays at the start. */
  fell: 'slow' | 'lost' | null;
  frames: number[];
  good: number;
  long: number;
  hitches: number;
}
export const tierState = (fell: TierState['fell'] = null): TierState => ({ stage: 0, fell, frames: [], good: 0, long: 0, hitches: 0 });

export interface TierInput {
  detail: TextureDetail;
  /** The highest stage there is. */
  top: number;
  /** Something is loading: its frame times mean nothing. */
  loading: boolean;
  /** Share of the render size in use (resolution.ts). Below 1 there is no room to give away. */
  scale: number;
}

const HITCH = 250;
const LONG = 1.12;

/** One frame has been drawn, `ms` after the one before. Changes `s` and returns the stage from now on. Pure otherwise. */
export function decideTextures(s: TierState, ms: number, { detail, top, loading, scale }: TierInput, rules = TIER): number {
  if (detail === 'standard' || s.fell === 'lost' || (s.fell && detail === 'auto')) return (s.stage = 0);
  if (detail === 'sharp') {
    // After the first load, so that this never delays it.
    if (!loading) s.stage = top;
    return s.stage;
  }
  s.stage = Math.min(s.stage, top);
  if (loading) {
    s.frames.length = 0;
    s.good = 0;
    return s.stage;
  }
  const back = (): number => {
    s.fell = 'slow';
    return (s.stage = 0);
  };
  if (!(ms > 0)) return s.stage;
  if (ms > HITCH) {
    // One is a hidden tab or a dialog. Several in a row are a card that swaps textures in and out.
    s.frames.length = 0;
    s.good = 0;
    return s.stage > 0 && ++s.hitches >= rules.hitches ? back() : s.stage;
  }
  s.frames.push(ms);
  const span = s.frames.reduce((a, b) => a + b, 0);
  if (span < SCALE.windowMs || s.frames.length < SCALE.windowFrames) return s.stage;
  const late = typical(s.frames) > SCALE.target * LONG;
  s.frames.length = 0;
  if (late) {
    s.good = 0;
    return s.stage > 0 && ++s.long >= rules.long ? back() : s.stage;
  }
  s.long = s.hitches = 0;
  if (scale < 1) {
    s.good = 0;
    return s.stage;
  }
  s.good += span;
  if (s.stage < top && s.good >= (s.stage === 0 ? rules.first : rules.next)) {
    s.stage++;
    s.good = 0;
  }
  return s.stage;
}

/** What to remember until the tab is closed. */
export interface TierMemory {
  get(): string | null;
  set(value: string | null): void;
}
const KEY = 'sjsu:textures';
export const tabMemory: TierMemory = {
  get: () => {
    try {
      return sessionStorage.getItem(KEY);
    } catch {
      return null;
    }
  },
  set: (v) => {
    try {
      if (v === null) sessionStorage.removeItem(KEY);
      else sessionStorage.setItem(KEY, v);
    } catch {
      /* private mode: then it is not remembered */
    }
  },
};

export class TextureTier {
  private readonly listeners = new Set<(tier: TextureTier) => void>();
  private readonly state: TierState;
  private told = '';

  constructor(readonly level: QualityLevel, private detail: TextureDetail = 'auto', private preset: Preset | null = null, private readonly memory: TierMemory = tabMemory) {
    const was = memory.get();
    // 'up': the last page of this tab held more than the start and never said goodbye.
    this.state = tierState(was === 'slow' ? 'slow' : was ? 'lost' : null);
    if (was === 'up') memory.set('lost');
    this.told = this.key;
  }

  /** MB at the start and at most. */
  private get range(): [number, number] {
    if (this.level !== 'medium') return [sum(LIMITS[this.level]), sum(LIMITS[this.level])];
    return [sum(LIMITS.start), this.preset === 'max' ? MAX_MB : sum(LIMITS.medium)];
  }
  private get top(): number {
    const [from, to] = this.range;
    return Math.ceil((to - from) / TIER.step);
  }

  /** 0 at the start, 1 with everything that medium may have, 2.6 with everything of the preset `max`. */
  get share(): number {
    const [from, to] = this.range;
    return this.level === 'medium' ? (Math.min(to, from + this.state.stage * TIER.step) - from) / (sum(LIMITS.medium) - from) : 0;
  }
  /** MB that this track's textures may take now, mipmaps included. */
  limit(track: TextureTrack): number {
    if (this.level !== 'medium') return LIMITS[this.level][track];
    return LIMITS.start[track] + (LIMITS.medium[track] - LIMITS.start[track]) * this.share;
  }
  get totalMB(): number {
    const [from, to] = this.range;
    return Math.min(to, from + this.state.stage * TIER.step);
  }
  get raised(): boolean {
    return this.state.stage > 0;
  }
  /** Long frames would take textures back first, so the resolution waits (resolution.ts). Not with `sharp`: there only the resolution can help. */
  get givesWay(): boolean {
    return this.raised && this.detail === 'auto';
  }
  /** Why it is back at the start for good, or null. */
  get fell(): TierState['fell'] {
    return this.state.fell;
  }

  /** Calls `fn` now and on every change. Returns the way to stop. */
  on(fn: (tier: TextureTier) => void): () => void {
    this.listeners.add(fn);
    fn(this);
    return () => void this.listeners.delete(fn);
  }

  frame(ms: number, loading: boolean, scale: number): void {
    decideTextures(this.state, ms, { detail: this.detail, top: this.top, loading, scale });
    this.tell();
  }

  /** The player chose. Going down works at once, going up with the next frame that finds nothing loading. */
  choose(detail: TextureDetail, preset: Preset | null): void {
    this.detail = detail;
    this.preset = preset;
    this.state.stage = detail === 'standard' ? 0 : Math.min(this.state.stage, this.top);
    this.tell();
  }

  /** The graphics context is gone. The next page of this tab stays at the start. */
  lost(): void {
    this.state.fell = 'lost';
    this.state.stage = 0;
    this.memory.set('lost');
  }

  /** The page is closed or reloaded in good order. */
  goodbye(): void {
    if (this.memory.get() === 'up') this.memory.set(this.state.fell);
  }

  private get key(): string {
    return `${this.totalMB} ${this.share}`;
  }
  private tell(): void {
    if (this.key === this.told) return;
    this.told = this.key;
    this.memory.set(this.raised ? 'up' : this.state.fell);
    for (const fn of this.listeners) fn(this);
  }
}

/** The URL's `textures`, or null. */
export function detailFrom(search: string): TextureDetail | null {
  const raw = new URLSearchParams(search).get('textures');
  if (raw === 'auto' || raw === 'standard' || raw === 'sharp') return raw;
  if (raw !== null) console.warn(`[app] textures="${raw}" ignored: expected auto, standard or sharp`);
  return null;
}
