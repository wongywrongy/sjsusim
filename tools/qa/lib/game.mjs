// Open the running game in a browser and load the in-page probe (probe.js) into it.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { QaError, root, watchErrors } from './gpu.mjs';

const here = dirname(fileURLToPath(import.meta.url));

/** Serve /__qa/* to pages of this context from our own files, whatever site they come from. */
export async function serveProbe(context) {
  await context.route('**/__qa/*', (route) => {
    const name = new URL(route.request().url()).pathname.split('/').pop();
    const file = name === 'three.core.js' ? join(root, 'node_modules/three/build/three.core.js') : join(here, name);
    return route.fulfill({ contentType: 'text/javascript', body: readFileSync(file) });
  });
  // Other agents save files all the time; the dev server must not reload the page in the middle of a check.
  await context.routeWebSocket(/^wss?:\/\/[^/]+\/\?token=/, () => {});
}

/** Load probe.js. It brings its own copy of three's core; three's warning about two copies is about us, not the game. */
export const loadProbe = (page) =>
  page.evaluate(async () => {
    if (window.__qa) return;
    const theirs = window.__THREE__;
    delete window.__THREE__;
    await import('/__qa/probe.js');
    window.__THREE__ = theirs;
  });

/** Open the game at a view and wait until it is ready. Errors and warnings are collected in the returned arrays. */
export async function openGame(browser, base, { view = '', size = [1920, 1080], probe = true, readyTimeout = 60_000 } = {}) {
  const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, deviceScaleFactor: 1 });
  await serveProbe(context);
  const page = await context.newPage();
  const errors = [];
  const warnings = [];
  watchErrors(page, (t) => errors.push(t), (t) => warnings.push(t));
  const url = new URL(`/${view ? `?${view.replace(/^\?/, '')}` : ''}`, base).href;
  const t0 = Date.now();
  const response = await page.goto(url, { waitUntil: 'load', timeout: 60_000 }).catch((e) => { throw new QaError(`could not load ${url}: ${String(e.message).split('\n')[0]}`, 5); });
  if (response && response.status() >= 400) throw new QaError(`${url} answered HTTP ${response.status()}`, 5);
  await page.waitForFunction(() => window.__ready === true && !!window.__game, null, { timeout: readyTimeout, polling: 'raf' }).catch(() => {
    throw new QaError(`the game was not ready after ${readyTimeout / 1000} s${errors.length ? `; first error: ${errors[0]}` : ''}`, 4);
  });
  const readyMs = Date.now() - t0;
  if (probe) await loadProbe(page);
  return { context, page, errors, warnings, readyMs, url };
}

/** Stop a run that hangs, so it can't hold the GPU for everyone. Returns a function that calls it off. */
export function hardLimit(ms, label, cleanup = () => {}) {
  const t = setTimeout(() => {
    console.error(`[${label}] FAILED: hard timeout after ${ms / 1000} s; closing the browser to release the GPU`);
    Promise.resolve(cleanup()).catch(() => {}).finally(() => process.exit(124));
    setTimeout(() => process.exit(124), 5000).unref();
  }, ms);
  return () => clearTimeout(t);
}
