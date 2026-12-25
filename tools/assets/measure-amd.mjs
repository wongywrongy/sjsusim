#!/usr/bin/env node
console.error('[measure-amd] Nothing measured: the AMD chip is off limits (owner\'s order). Use "node tools/assets/measure-load.mjs" and "node labs/perf/run.mjs --cpu 4" instead.');
process.exit(2);
