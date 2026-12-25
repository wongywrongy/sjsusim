// Shared by every QA tool that opens a browser: the GPU locks, Chrome on a chosen graphics adapter, and error collection.
// Same safeguards as tools/shot.mjs. Pictures are taken on the RTX 4090 under the lock "gpu". What only has to run, not to
// look right, uses the integrated AMD chip under the lock "igpu" (as tools/assets/lib/chrome.mjs does), so nobody who
// needs the 4090 waits for it.
import { execFileSync, spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
export const DEV_SERVER = 'http://127.0.0.1:5170';
const WANT_GPU = process.env.SHOT_GPU_MATCH || 'RTX 4090';

/** An error with the exit code the tool should end with. */
export class QaError extends Error {
  constructor(message, code = 1) {
    super(message);
    this.code = code;
  }
}

// ---------- the lock ----------

const lockOwner = (name) => {
  try {
    const o = JSON.parse(readFileSync(join(tmpdir(), `sjsu-campus-${name}.lock`, 'owner.json'), 'utf8'));
    process.kill(o.pid, 0);
    return o;
  } catch {
    return null;
  }
};

function heldByAncestor(owner) {
  if (process.ppid === owner.pid) return true; // `lock-run.mjs gpu -- node tools/qa/...`, the usual case
  const parents = new Map();
  try {
    const out = process.platform === 'win32'
      ? execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', 'Get-CimInstance Win32_Process | ForEach-Object { "$($_.ProcessId) $($_.ParentProcessId)" }'], { encoding: 'utf8', timeout: 20_000, windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] })
      : execFileSync('ps', ['-A', '-o', 'pid=,ppid='], { encoding: 'utf8', timeout: 20_000 });
    for (const line of out.split(/\r?\n/)) {
      const [p, pp] = line.trim().split(/\s+/).map(Number);
      if (p) parents.set(p, pp);
    }
  } catch { /* no process list: behave as if not under the lock */ }
  for (let pid = process.ppid, hops = 0; pid && hops < 16; pid = parents.get(pid), hops++) if (pid === owner.pid) return true;
  return false;
}

/**
 * Wait for a GPU lock ("gpu": the 4090, "igpu": the integrated chip) and hold it until release(). The lock itself is tools/lock-run.mjs, as for everyone; this only
 * keeps it open while the tool works, so parsing, encoding and contact sheets happen before and after, not under it.
 * If this process already runs under the lock, nothing is taken and release() does nothing.
 */
export async function takeGpu(label = 'qa', name = 'gpu') {
  const given = name === 'gpu' && process.env.SJSU_GPU_LOCKED === '1';
  const owner = given ? null : lockOwner(name);
  if (given || (owner && heldByAncestor(owner))) return { waitedMs: 0, heldMs: () => 0, release: async () => {} };

  const t0 = Date.now();
  const child = spawn(process.execPath, [join(root, 'tools', 'lock-run.mjs'), name, '--', process.execPath, join(root, 'tools', 'qa', 'lib', 'hold.mjs'), label.replace(/["\r\n]/g, ' ')], {
    stdio: ['pipe', 'pipe', 'inherit'],
    windowsHide: true,
  });
  child.stdin.on('error', () => {});
  const exited = new Promise((r) => child.once('exit', r));
  await new Promise((ok, fail) => {
    let text = '';
    child.stdout.on('data', (d) => {
      text += d;
      if (text.includes('LOCKED')) ok();
    });
    child.once('error', fail);
    child.once('exit', (code) => fail(new QaError(`could not get the lock "${name}" (lock-run exited with ${code})`, code || 1)));
  });
  const t1 = Date.now();
  let released = null;
  const release = () => (released ??= (child.stdin.end(), Promise.race([exited, new Promise((r) => setTimeout(r, 5000))])));
  process.once('exit', () => { try { child.stdin.end(); } catch { /* gone */ } });
  return { waitedMs: t1 - t0, heldMs: () => Date.now() - t1, release };
}

// ---------- the browser ----------

/** Windows' number for the integrated AMD chip. It changes with every restart. */
function amdLuid() {
  const list = "Get-ChildItem 'HKLM:\\SOFTWARE\\Microsoft\\DirectX' | ForEach-Object { Get-ItemProperty $_.PSPath } | Where-Object { $_.VendorId -eq 4098 } | ForEach-Object { $_.AdapterLuid }";
  const id = /\d+/.exec(execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', list], { encoding: 'utf8', timeout: 30_000, windowsHide: true }))?.[0];
  if (!id) throw new QaError('Windows lists no AMD adapter', 3);
  return `${BigInt(id) >> 32n},${BigInt(id) & 0xffffffffn}`;
}

/** Headless Chrome or Edge with WebGL proven to run on the 4090, or on the AMD chip. Throws QaError code 3 if it doesn't. */
export async function launchChrome({ channel = 'chrome', args = [], adapter = '4090' } = {}) {
  const amd = false; // the integrated AMD chip is off limits (owner's order): everything runs on the 4090
  const { chromium } = await import('playwright-core');
  const browser = await chromium.launch({ channel, headless: true, args: ['--use-angle=d3d11', amd ? `--use-adapter-luid=${amdLuid()}` : '--force_high_performance_gpu', '--ignore-gpu-blocklist', '--enable-gpu', ...args] });
  try {
    const page = await browser.newPage();
    const renderer = await webglRenderer(page);
    await page.close();
    if (amd ? !/AMD|Radeon/i.test(renderer ?? '') : !renderer?.includes(WANT_GPU)) throw new QaError(`WebGL is not on the "${amd ? 'AMD chip' : WANT_GPU}" but on "${renderer ?? 'nothing (no WebGL2)'}".${amd ? '' : ' Pictures must render on the 4090, not the AMD adapter or SwiftShader.'}`, 3);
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
