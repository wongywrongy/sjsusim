/**
 * What the player chose, kept in this browser (save.ts). Every change applies at once: whoever cares listens.
 *
 *   import { settings } from '../ui/settings';
 *   settings.on('cameraSway', (on) => { bob = on ? 1 : 0; });     called now and on every change
 *   const steps = settings.volume('steps');                        0 to 1, the master volume already in it
 *
 * Only values the player changed are stored, so a better default reaches everyone else.
 */
import type { QualityLevel } from '../../shared/types';
import type { Preset, TextureDetail } from '../app/textures';
import { type Save, save } from './save';

export interface Settings {
  /** null = whatever suits the device. */
  quality: QualityLevel | null;
  /** `max` goes with medium: sharper textures and more detail further out. Only ever the player's choice. */
  preset: Preset | null;
  textures: TextureDetail;
  /** Keep the campus at the present time in San José. */
  followClock: boolean;
  /** Clock hours, 0 to 24. null = the campus' own default. */
  hours: number | null;
  /** Vertical field of view in degrees. */
  fov: number;
  /** 1 is the speed the controls were tuned at. */
  lookSpeed: number;
  invertY: boolean;
  /** Any camera motion the player did not ask for: head bob, landing dips, lean, speed effects. */
  cameraSway: boolean;
  /** See yourself from behind instead of through your own eyes. The view key changes it too. */
  thirdPerson: boolean;
  /** Slider positions, 0 to 1, for `master` and each sound group. One that is not listed stands at 1. */
  volumes: Record<string, number>;
}

/** The groups of the sound track (src/audio/types.ts), in the order the sliders have. */
export const SOUND_GROUPS = ['ambience', 'places', 'steps', 'ride', 'ui'] as const;
export const RANGE = { hours: [0, 24], fov: [50, 90], lookSpeed: [0.25, 3] } as const;

const calm = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
export const defaults = (): Settings => ({ quality: null, preset: null, textures: 'auto', followClock: false, hours: null, fov: 65, lookSpeed: 1, invertY: false, cameraSway: !calm(), thirdPerson: false, volumes: {} });

const within = (v: unknown, [lo, hi]: readonly [number, number]): number | null => (typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : null);

/** Keep what makes sense from a stored or handed-in object. A broken or old entry never breaks the game. */
export function clean(r: Record<string, unknown>): Partial<Settings> {
  const out: Partial<Settings> = {};
  if (r.quality === 'low' || r.quality === 'medium' || r.quality === 'high') out.quality = r.quality;
  if (r.preset === 'max' && r.quality === 'medium') out.preset = 'max';
  if (r.textures === 'standard' || r.textures === 'sharp') out.textures = r.textures;
  for (const k of ['followClock', 'invertY', 'cameraSway', 'thirdPerson'] as const) if (typeof r[k] === 'boolean') out[k] = r[k];
  for (const k of ['hours', 'fov', 'lookSpeed'] as const) {
    const v = within(r[k], RANGE[k]);
    if (v !== null) out[k] = v;
  }
  if (r.volumes && typeof r.volumes === 'object') {
    out.volumes = {};
    for (const [group, v] of Object.entries(r.volumes)) {
      const x = within(v, [0, 1]);
      if (x !== null) out.volumes[group] = x;
    }
  }
  return out;
}

type Key = keyof Settings;

export class SettingsStore {
  private chosen: Partial<Settings>;
  private readonly listeners = new Map<Key, Set<(v: never) => void>>();

  constructor(private readonly store: Pick<Save, 'settings'>) {
    this.chosen = clean(store.settings);
  }

  get<K extends Key>(key: K): Settings[K] {
    return (this.chosen[key] ?? defaults()[key]) as Settings[K];
  }

  set<K extends Key>(key: K, value: Settings[K]): void {
    const next: Record<string, unknown> = { ...this.chosen, [key]: value };
    this.keep(clean(next));
    this.tell(key);
  }

  /** Calls `fn` right away with the present value, then on every change. Returns the way to stop. */
  on<K extends Key>(key: K, fn: (value: Settings[K]) => void): () => void {
    const set = this.listeners.get(key) ?? new Set();
    this.listeners.set(key, set);
    set.add(fn as (v: never) => void);
    fn(this.get(key));
    return () => set.delete(fn as (v: never) => void);
  }

  /** Slider position of a sound group, 0 to 1, with the master volume already multiplied in. */
  volume(group: string): number {
    const v = this.get('volumes');
    return (v.master ?? 1) * (group === 'master' ? 1 : (v[group] ?? 1));
  }

  setVolume(group: string, value: number): void {
    this.set('volumes', { ...this.get('volumes'), [group]: value });
  }

  reset(): void {
    this.keep({});
    for (const key of this.listeners.keys()) this.tell(key);
  }

  private keep(chosen: Partial<Settings>): void {
    this.chosen = chosen;
    this.store.settings = { ...chosen };
  }

  private tell(key: Key): void {
    for (const fn of this.listeners.get(key) ?? []) (fn as (v: unknown) => void)(this.get(key));
  }
}

export const settings = new SettingsStore(save);
