#!/usr/bin/env node
// Copies of the app shell's start.ts and the player's input.ts with the menus of src/ui wired in, so /labs/ui/ runs the
// real game with them before the shell itself is changed. CHANGES below is the change list for the shell's owner, in code:
// every "find" must be in the file exactly once, or this stops and says which one is not.
//
//   node labs/ui/tools/patch-app.mjs            write labs/ui/app/
//   node labs/ui/tools/patch-app.mjs --list     print the changes instead
//
// Once src/app and src/player have these changes, delete labs/ui/app/ and let labs/ui/main.ts import src/app/start.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '../../..');

export const CHANGES = {
  'src/app/start.ts': [
    { why: 'Use the new class.', find: `import { UI } from './ui';`, put: `import { UI } from '../ui/ui';` },
    {
      why: 'The quality the player chose last time counts. The URL still wins.',
      find: `params.quality ?? (matchMedia('(pointer: coarse)').matches ? 'low' : 'medium')`,
      put: `ui.startQuality(params.quality)`,
    },
    { why: 'A copy, because the player can change it while the game runs.', find: `const settings = QUALITY[level];`, put: `const settings = { ...QUALITY[level] };` },
    {
      why: 'Pass the id of the system that is starting, so the opening screen can say what is happening.',
      find: `progress: (i, of) => ui.progress(0.8 + (0.2 * i) / of, 'Building the campus\\u2026'),`,
      put: `progress: (i, of) => ui.progress(0.8 + (0.2 * i) / of, 'Building the campus\\u2026', composed.list[i]!.id),`,
    },
    {
      why: 'Hand the running game to the menus, and stop the controls while a menu is open.',
      find: `  ui.progress(1, '');\n  ui.loaded();\n`,
      put: `  ui.progress(1, '');
  ui.connect({
    ctx,
    input,
    setQuality: (q) => {
      Object.assign(settings, QUALITY[q]);
      ctx.quality = q;
      camera.far = Math.max(camera.far, settings.viewDistance); // the backdrop chose how to draw the hills when it started
      resize();
    },
    // For whoever knows about days: today that is the light (src/light/index.ts, setDate).
    setDate: (d) => {
      for (const sys of running.flatMap((s) => (isSlot(s) ? s.running : [s]))) (sys as { setDate?(day: typeof d): void }).setDate?.(d);
    },
  });
  ui.onPause = () => {
    input.enabled = false;
    input.exitLock();
  };
  ui.loaded();
`,
    },
  ],
  'src/app/slots.ts': [
    {
      why: 'Let the shell reach the system that runs in a slot, to tell the light which day it is.',
      find: `  real: boolean;\n`,
      put: `  real: boolean;\n  /** What runs here now: the real system, or its stand-ins. */\n  readonly running: readonly GameSystem[];\n`,
    },
    { why: 'The same.', find: `    real: false,\n`, put: `    real: false,\n    get running() {\n      return running;\n    },\n` },
  ],
  'src/player/input.ts': [
    { why: 'Two values the settings write.', find: `  yaw = 0;\n  pitch = 0;\n`, put: `  yaw = 0;\n  pitch = 0;\n  /** From the player's settings: 1 is the speed the numbers above were tuned at. */\n  lookSpeed = 1;\n  invertY = false;\n` },
    {
      why: 'Use them for every device.',
      find: `this.setView(this.yaw + dYaw, this.pitch - dPitch);`,
      put: `this.setView(this.yaw + dYaw * this.lookSpeed, this.pitch - dPitch * this.lookSpeed * (this.invertY ? -1 : 1));`,
    },
  ],
};

/** A file's text with its changes in it. */
export function patched(file) {
  let text = readFileSync(join(root, file), 'utf8').replace(/\r\n/g, '\n');
  for (const { find, put, why } of CHANGES[file] ?? []) {
    const n = text.split(find).length - 1;
    if (n !== 1) throw new Error(`${file}: expected once, found ${n} times (${why})\n  ${find}`);
    text = text.replace(find, () => put);
  }
  return text;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (process.argv.includes('--list')) {
    for (const [file, list] of Object.entries(CHANGES)) for (const c of list) console.log(`${file}\n  ${c.why}\n- ${c.find.trim().replace(/\n/g, '\n- ')}\n+ ${c.put.trim().replace(/\n/g, '\n+ ')}\n`);
    process.exit(0);
  }
  const out = join(root, 'labs/ui/app');
  mkdirSync(out, { recursive: true });
  // The copies import each other; everything else comes from where the originals get it.
  const here = new Set(['../player/controller', '../player/input', './input', './slots', './systems']);
  for (const file of ['src/app/start.ts', 'src/app/slots.ts', 'src/app/systems.ts', 'src/player/input.ts', 'src/player/controller.ts']) {
    const from = dirname(file);
    const text = patched(file).replace(/(from |import\()'(\.[^']*)'/g, (_, before, path) => `${before}'${here.has(path) ? `./${path.split('/').pop()}` : `../../../${join(from, path).replace(/\\/g, '/')}`}'`);
    const name = file.split('/').pop();
    // Only the original may declare the window's properties; the copy fits in by a cast.
    const own = text.replace(/\ndeclare global \{[^]*?\n\}\n/, '\n').replace('window.__game = game;', "window.__game = game as unknown as Window['__game'];");
    writeFileSync(join(out, name), `// GENERATED by labs/ui/tools/patch-app.mjs from ${file}. Do not edit.\n${own}`);
    console.log(`labs/ui/app/${name}`);
  }
}
