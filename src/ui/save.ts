/**
 * What this browser remembers, all of it in one entry with one version number:
 *
 *   { "v": 1, "settings": { "fov": 75 }, "progress": { "first-game": { ... } } }
 *
 *   import { save } from '../ui/save';
 *   const mine = clean(save.progress('first-game'));   whatever was stored: check it like any outside data
 *   save.setProgress('first-game', { found: ['w1', 'w2'] });   plain data only; when something was achieved, not every frame
 *
 * When a stored shape has to change:
 *   1. raise VERSION by one,
 *   2. append to UPGRADES a function that turns a file of the version before into the new shape,
 *   3. keep a file of the old shape in save.test.ts.
 * The steps run in order, so a save of any age opens. A file from a NEWER version (an old tab, a rolled back release) is
 * read as far as it makes sense and never written over.
 */
export const VERSION = 1;
export const KEY = 'sjsu-campus';

type Data = Record<string, unknown>;
export interface SaveFile {
  v: number;
  settings: Data;
  /** One entry per game, quest line or place, under a stable id of its own. */
  progress: Data;
}

/** UPGRADES[0] turns version 1 into version 2, and so on. */
export const UPGRADES: ((old: SaveFile & Data) => Data)[] = [];

const isData = (x: unknown): x is Data => typeof x === 'object' && x !== null && !Array.isArray(x);

/** Any stored text to a file of today's shape. Broken or missing text gives an empty file. */
export function open(text: string | null, version = VERSION, steps = UPGRADES): SaveFile {
  let raw: unknown = null;
  try {
    raw = JSON.parse(text ?? '');
  } catch {
    /* nothing there, or cut off */
  }
  let file: Data = isData(raw) && typeof raw.v === 'number' && raw.v >= 1 ? raw : { v: version };
  for (let v = file.v as number; v < version; v++) file = { ...steps[v - 1]!(file as SaveFile & Data), v: v + 1 };
  return { ...file, v: file.v as number, settings: isData(file.settings) ? file.settings : {}, progress: isData(file.progress) ? file.progress : {} };
}

export class Save {
  /** What is known when the browser refuses to store anything (private window, blocked cookies, full disk). */
  private memory: string | null = null;

  constructor(private readonly storage: Pick<Storage, 'getItem' | 'setItem'> | null) {}

  get settings(): Data {
    return this.file().settings;
  }
  set settings(settings: Data) {
    this.write((file) => ({ ...file, settings }));
  }

  progress(id: string): unknown {
    return this.file().progress[id];
  }
  setProgress(id: string, data: unknown): void {
    this.write((file) => ({ ...file, progress: { ...file.progress, [id]: data } }));
  }

  private file(): SaveFile {
    let text = this.memory;
    try {
      text ??= this.storage?.getItem(KEY) ?? null;
    } catch {
      /* not allowed to look */
    }
    return open(text);
  }

  /** Reads first, so two open tabs lose at most the part both of them changed. */
  private write(change: (file: SaveFile) => SaveFile): void {
    const file = this.file();
    if (file.v > VERSION) return;
    const text = JSON.stringify(change(file));
    try {
      if (!this.storage) throw new Error('no storage');
      this.storage.setItem(KEY, text);
      this.memory = null;
    } catch {
      this.memory = text; // holds until the page closes
    }
  }
}

function browserStorage(): Storage | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage;
  } catch {
    return null; // some browsers throw on access when cookies are blocked
  }
}

export const save = new Save(browserStorage());
