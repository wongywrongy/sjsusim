// Shared by every QA tool that opens a browser: the GPU lock, Chrome on the RTX 4090, and error collection.
// Same safeguards as tools/shot.mjs. The integrated AMD chip is off limits (owner's order).
import { spawn, spawnSync } from 'node:child_process';
import { readFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { needGpu } from '../../quiet.mjs';

export const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
export const DEV_SERVER = 'http://127.0.0.1:45170';
const WANT_GPU = process.env.SHOT_GPU_MATCH || 'RTX 4090';

/** An error with the exit code the tool should end with. */
export class QaError extends Error {
  constructor(message, code = 1) {
    super(message);
    this.code = code;
  }
}

// ---------- the lock ----------

/** Who holds the lock now. The 4090 has three slots: sjsu-campus-gpu.lock, -gpu-1.lock and -gpu-2.lock. */
function lockOwners() {
  let dirs = [];
  try { dirs = readdirSync(tmpdir()).filter((d) => /^sjsu-campus-gpu(-\d+)?\.lock$/.test(d)); } catch { /* no temp directory, no locks */ }
  return dirs.map((d) => {
    try {
      const o = JSON.parse(readFileSync(join(tmpdir(), d, 'owner.json'), 'utf8'));
      process.kill(o.pid, 0);
      return o.pid;
    } catch { return null; }
  }).filter(Boolean);
}
export const holdsLock = (pid = process.pid) => lockOwners().includes(pid);

/** Does this process already run under the lock? lock-run.mjs says so to everything it starts. */
export const underLock = () => process.env.SJSU_GPU_LOCKED === '1' || holdsLock(process.ppid);

/**
 * Get in line for the 4090 and run `node <script> <label>` once a slot is ours, then exit with its exit code. While it waits
 * this is one small process: it does not start tools/lock-run.mjs, it becomes it. So keep the caller free of big imports.
 */
export async function runLocked(script, label, env = {}) {
  const lockRun = join(root, 'tools', 'lock-run.mjs');
  const args = [lockRun, 'gpu', '--', process.execPath, script, label.replace(/["\r\n]/g, ' ')];
  Object.assign(process.env, env);
  process.argv = [process.execPath, ...args];
  await import(pathToFileURL(lockRun).href); // waits, runs the command and ends the process
  process.exit(spawnSync(process.execPath, args, { stdio: 'inherit' }).status ?? 1); // only if it ever stops doing that
}

/** For tools that work in this process: wait for a GPU slot and hold it until release(). Under the lock already: nothing to do. */
export async function takeGpu(label = 'qa') {
  if (underLock()) return { waitedMs: 0, heldMs: () => 0, release: async () => {} };
  const t0 = Date.now();
  const child = spawn(process.execPath, [join(root, 'tools', 'lock-run.mjs'), 'gpu', '--', process.execPath, join(root, 'tools', 'qa', 'lib', 'hold.mjs'), label.replace(/["\r\n]/g, ' ')], {
    stdio: ['pipe', 'pipe', 'inherit'],
    windowsHide: true,
  });
  child.stdin.on('error', () => {});
  const exited = new Promise((r) => child.once('exit', r));
  await new Promise((ok, fail) => {
    let text = '';
    child.stdout.on('data', (d) => { text += d; if (text.includes('LOCKED')) ok(); });
    child.once('error', fail);
    child.once('exit', (code) => fail(new QaError(`could not get the GPU lock (lock-run exited with ${code})`, code || 1)));
  });
  const t1 = Date.now();
  let released = null;
  process.once('exit', () => { try { child.stdin.end(); } catch { /* gone */ } });
  return {
    waitedMs: t1 - t0,
    heldMs: () => Date.now() - t1,
    release: () => (released ??= (child.stdin.end(), Promise.race([exited, new Promise((r) => { setTimeout(r, 5000).unref(); })]))),
  };
}

// ---------- the browser ----------

/** Headless Chrome or Edge with WebGL proven to run on the 4090. Throws QaError code 3 if it doesn't. The AMD chip is off limits. */
export async function launchChrome({ channel = 'chrome', args = [] } = {}) {
  needGpu('a browser');
  const { chromium } = await import('playwright-core');
  const browser = await chromium.launch({ channel, headless: true, args: ['--use-angle=d3d11', '--force_high_performance_gpu', '--ignore-gpu-blocklist', '--enable-gpu', ...args] });
  try {
    const page = await browser.newPage();
    const renderer = await webglRenderer(page);
    await page.close();
    if (!renderer?.includes(WANT_GPU)) throw new QaError(`WebGL is not on the "${WANT_GPU}" but on "${renderer ?? 'nothing (no WebGL2)'}". Pictures must render on the 4090, not the AMD adapter or SwiftShader.`, 3);
    return { browser, renderer };
  } catch (e) {
    await browser.close().catch(() => {});
    throw e;
  }
}

/** The unmasked adapter string, from a canvas of our own with default attributes. */
export function webglRenderer(page) {
  return page.evaluate(() => {
    const gl = document.createElement('canvas').getContext('webgl2');
    if (!gl) return null;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const name = gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return name;
  });
}

const isFavicon = (u) => /\/favicon\.ico(\?|$)/.test(u ?? '');

/** Report console errors, page errors, crashes and failed requests to `onError(text)`; warnings to `onWarning(text)`. */
export function watchErrors(page, onError, onWarning = () => {}) {
  page.on('console', (msg) => {
    const type = msg.type();
    if (type !== 'error' && type !== 'warning') return;
    const loc = msg.location();
    const where = loc?.url ? `  (${loc.url}${loc.lineNumber ? ':' + loc.lineNumber : ''})` : '';
    if (type === 'error') { if (!isFavicon(loc?.url)) onError(`console.error: ${msg.text()}${where}`); }
    else onWarning(`${msg.text()}${where}`);
  });
  page.on('pageerror', (e) => onError(`page error: ${e.stack || e.message || e}`));
  page.on('crash', () => onError('page crashed'));
  page.on('requestfailed', (req) => {
    const why = req.failure()?.errorText ?? 'failed';
    if (!isFavicon(req.url()) && why !== 'net::ERR_ABORTED') onError(`request failed: ${req.url()}  ${why}`);
  });
}
