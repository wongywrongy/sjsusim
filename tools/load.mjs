// HALF LOAD: the owner's order (Dec 27, 2026) after two hard crashes: this project never uses more than half of this PC.
//  - Processor: every job is pinned to half of the threads (the second half, so Windows and the owner keep the first).
//  - Graphics card: one job at a time, and it starts only while the card is under half load. No Cycles on it, see blender.mjs.
//  - Memory: a job starts only while MIN_FREE_GB stay free.
//   node tools/load.mjs               shows the load now
//   node tools/load.mjs watch [sec]   samples every 2 s and prints the highest and mean values (default 60 s)
//   node tools/load.mjs pin <pid>     pins a running process; what it starts later inherits that
import { execFile, execFileSync } from 'node:child_process';
import { cpus, freemem, totalmem } from 'node:os';
import { fileURLToPath } from 'node:url';

export const LIMIT = 50;        // percent of the processor and of the graphics card
export const MIN_FREE_GB = 9;   // of 31; Windows and the owner's programs use about 13 on their own
const threads = cpus().length;
const half = Math.floor(threads / 2);
const mask = ((1n << BigInt(half)) - 1n) << BigInt(threads - half);

/** Pins a process to half of the threads, at a priority below the owner's programs. Children inherit both. */
export function pin(pid = process.pid) {
  if (process.platform !== 'win32') return;
  if (pid === process.pid && process.env.SJSU_PINNED) return; // started by a pinned process
  execFileSync('powershell', ['-NoProfile', '-Command', `$p=Get-Process -Id ${Number(pid)}; $p.ProcessorAffinity=[IntPtr]${mask}; $p.PriorityClass='BelowNormal'`], { stdio: ['ignore', 'ignore', 'inherit'], windowsHide: true });
  if (pid === process.pid) process.env.SJSU_PINNED = '1';
}

const ticks = () => cpus().reduce((a, c) => { const t = c.times, all = t.user + t.nice + t.sys + t.idle + t.irq; return { idle: a.idle + t.idle, all: a.all + all }; }, { idle: 0, all: 0 });
const card = () => new Promise((done) => execFile('nvidia-smi', ['--query-gpu=utilization.gpu,power.draw', '--format=csv,noheader,nounits'], { windowsHide: true }, (e, out) => {
  const [gpu, watt] = e ? [0, 0] : out.trim().split('\n')[0].split(',').map(Number);
  done({ gpu, watt });
}));

/** The load of the whole PC over `ms`: processor and graphics card in percent, watts of the card, free memory in GB. */
export async function load(ms = 1500) {
  const a = ticks();
  await new Promise((r) => setTimeout(r, ms));
  const b = ticks(), g = await card();
  return { cpu: Math.round(100 * (1 - (b.idle - a.idle) / Math.max(1, b.all - a.all))), ...g, freeGB: +(freemem() / 2 ** 30).toFixed(1) };
}

/** Null if there is room for one more job, else the reason in words. */
export async function noRoom(kind) {
  if (freemem() < MIN_FREE_GB * 2 ** 30) return `only ${(freemem() / 2 ** 30).toFixed(1)} GB of memory free, ${MIN_FREE_GB} needed`;
  const l = await load();
  if (l.cpu > LIMIT - 10) return `processor at ${l.cpu} %`;
  if (kind === 'gpu' && l.gpu > LIMIT - 10) return `graphics card at ${l.gpu} %`;
  return null;
}

if (process.argv[1] && fileURLToPath(import.meta.url).toLowerCase() === process.argv[1].toLowerCase()) {
  const [what, n] = process.argv.slice(2);
  if (what === 'pin') pin(Number(n));
  else if (what === 'watch') {
    const all = [], end = Date.now() + (Number(n) || 60) * 1000;
    while (Date.now() < end) all.push(await load(2000));
    const of = (k) => all.map((x) => x[k]), max = (k) => Math.max(...of(k)), mean = (k) => Math.round(of(k).reduce((s, v) => s + v, 0) / all.length);
    console.log(`processor max ${max('cpu')} % mean ${mean('cpu')} %, card max ${max('gpu')} % mean ${mean('gpu')} %, ${Math.round(max('watt'))} W at most, least free memory ${Math.min(...of('freeGB'))} of ${(totalmem() / 2 ** 30).toFixed(0)} GB`);
  } else console.log(await load());
}
