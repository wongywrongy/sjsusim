// Shared by the measuring scripts: a lock, Chrome on a chosen graphics adapter, and slowing the network and CPU.
import { spawn } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { needGpu } from '../../quiet.mjs';

export const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');

/** Is this the file that was started? Also when its folder is reached through a link, as /tmp is on a Mac: `isMain(import.meta.url)`. */
export const isMain = (url) => !!process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(url));

/** The integrated AMD chip is off limits (owner's order). Scripts that still ask for 'amd' get the 4090. */
export const GPUS = {
  amd: { lock: 'gpu', match: /RTX 4090/, label: 'RTX 4090: its frame rate says nothing about a laptop' },
  4090: { lock: 'gpu', match: /RTX 4090/, label: 'RTX 4090: its frame rate says nothing about a laptop' },
};

/**
 * Run the calling script under a lock of tools/lock-run.mjs. Returns if this process already is; otherwise starts the
 * script again under the lock, passes its exit code on, and never returns.
 */
export async function underLock(self, name) {
  if (process.env.PERF_LOCK === name) return;
  const child = spawn(process.execPath, [join(root, 'tools', 'lock-run.mjs'), name, '--', process.execPath, self], {
    stdio: 'inherit',
    env: { ...process.env, PERF_LOCK: name, PERF_ARGV: JSON.stringify(process.argv.slice(2)) },
  });
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => child.kill());
  const code = await new Promise((done) => {
    child.on('exit', (c) => done(c ?? 1));
    child.on('error', (e) => {
      console.error(e.message);
      done(127);
    });
  });
  process.exit(code);
}
/** The script's arguments, also after `underLock` has started it again. */
export const argvOf = () => (process.env.PERF_ARGV ? JSON.parse(process.env.PERF_ARGV) : process.argv.slice(2));

/** Chrome on one adapter. Checked on an empty page before anything heavy is loaded; throws if it is another one. */
export async function openChrome(gpu, args = []) {
  const { chromium } = await import('playwright-core');
  needGpu('a browser');
  return checked(gpu, await chromium.launch({ channel: 'chrome', headless: true, args: [...ON_THE_CARD, ...args] }));
}

/** The same with a profile folder, so the browser's cache on disk outlives it. Returns the profile's one context. */
export async function openProfile(gpu, dir, options = {}) {
  const { chromium } = await import('playwright-core');
  needGpu('a browser');
  return checked(gpu, await chromium.launchPersistentContext(dir, { channel: 'chrome', headless: true, args: ON_THE_CARD, ...options }));
}

const ON_THE_CARD = ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu', '--force_high_performance_gpu'];

async function checked(gpu, browser) {
  const page = await browser.newPage();
  const renderer = await rendererOf(page);
  await page.close();
  if (!GPUS[gpu].match.test(renderer)) {
    await browser.close();
    throw new Error(`Chrome draws on "${renderer}", not on the RTX 4090. Nothing was measured.`);
  }
  return browser;
}

/** `--name value`, `--name=value` and `--flag` into an object; everything else into `_`. */
export function parseArgs(argv, flags = []) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const m = /^--([a-z0-9-]+)(?:=(.*))?$/i.exec(argv[i]);
    if (!m) o._.push(argv[i]);
    else if (m[2] !== undefined) o[m[1]] = m[2];
    else if (flags.includes(m[1])) o[m[1]] = true;
    else o[m[1]] = argv[++i] ?? '';
  }
  return o;
}

/** The dev server tells every open page to reload when somebody saves a file. Not in the middle of a measurement. */
export async function noReloads(context) {
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});
}

/** The adapter behind a WebGL context: the game's own if it has started, else a fresh one made the way the game makes it. */
export function rendererOf(page) {
  return page.evaluate(() => {
    const gl = window.__game?.ctx.renderer.getContext() ?? document.createElement('canvas').getContext('webgl2', { powerPreference: 'high-performance' });
    if (!gl) return 'no WebGL2 context';
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    return String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  });
}

/** Chrome's own throttle for everything the page fetches itself. Megabits a second, milliseconds of round trip. */
export async function slowNetwork(cdp, mbps, latency) {
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, latency, downloadThroughput: (mbps * 1e6) / 8, uploadThroughput: (mbps * 1e6) / 8 });
}

/** Slows the page's main thread. Workers and the GPU process keep their speed. */
export const slowCpu = (cdp, rate) => cdp.send('Emulation.setCPUThrottlingRate', { rate });

/** Errors and warnings of a page, collected. */
export function listen(page) {
  const errors = [];
  const warnings = [];
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
    else if (m.type() === 'warning') warnings.push(m.text());
  });
  page.on('pageerror', (e) => errors.push(String(e.stack || e.message || e)));
  page.on('crash', () => errors.push('the page crashed'));
  return { errors, warnings };
}
