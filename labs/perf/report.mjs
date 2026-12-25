/** A run report as text. No frame rate: it would be the RTX 4090's. */
const n = (v) => v.toLocaleString('en-US');

export function printReport(r) {
  const row = (name, s, unit = '') => console.log(`  ${name.padEnd(34)}${[s.median, s.p95, s.p99, s.max].map((v) => n(v).padStart(11)).join('')}  ${unit}`);
  console.log(`\nScripted run: ${r.meters} m in ${r.seconds} s, ${r.quality}, ${r.size}`);
  console.log(`  graphics  ${r.setup.gpu}  [${r.setup.renderer}]`);
  console.log(`  network   ${r.setup.network}`);
  console.log(`  CPU       ${r.setup.cpu}`);
  console.log(`\n  ${''.padEnd(34)}${['median', 'p95', 'p99', 'longest'].map((h) => h.padStart(11)).join('')}`);
  row('main thread per frame', r.main, 'ms');
  row('  of that, streaming', r.streaming, 'ms');
  row('draw calls, all passes', r.calls);
  row('triangles, all passes', r.triangles);
  row('  buildings alone: draw calls', r.own.calls);
  row('  buildings alone: triangles', r.own.triangles);
  row('building geometry on the GPU', r.geometryMB, 'MB');
  row('models on the GPU', r.modelMB, 'MB');
  row('sent to the GPU per frame', r.uploadMBPerFrame, 'MB');
  console.log(`\n  the route comes within ${r.closest.meters} m of a building (${r.closest.id})`);
  console.log(`  ${r.frames} frames; main-thread tasks over 50 ms: ${r.longTasks.length ? r.longTasks.join(', ') + ' ms' : 'none'}`);
  console.log(`  downloaded ${r.downloadedMB} MB in ${r.files} files; ${r.dropped} levels dropped, ${r.cancelled} downloads cancelled, ${r.failed} failed`);
  for (const l of r.late) console.log(`  within ${l.withinMeters} m: ${l.longest > 0 ? `a tile was behind for at most ${l.longest} s (${l.longestId}); something was behind ${(l.shareOfTime * 100).toFixed(0)}% of the time` : 'every tile was always at the level it should be'}`);
  for (const m of r.models) console.log(`  hand-made models within ${m.withinMeters} m: ${m.passed} passed, ${m.longest > 0 ? `not in full for ${m.seconds} s in all, longest ${m.longest} s (${m.longestId})` : 'every one always in full'}`);
  console.log(`  models drawn as a plain block, at any distance: ${r.plainSeconds} s in all`);
  console.log(`\n  heaviest frame, at ${r.heaviest.at} s: ${n(r.heaviest.calls)} draws, ${n(r.heaviest.triangles)} triangles`);
  for (const d of r.heaviest.by.slice(0, 14)) console.log(`    ${d.what.padEnd(34)}${n(d.calls).padStart(6)} draws ${n(d.triangles).padStart(11)} triangles`);
  if (r.slowDraws.length) console.log(`\n  draws that blocked for more than 30 ms:`);
  for (const d of r.slowDraws) console.log(`    ${String(d.ms).padStart(5)} ms at ${d.at} s  ${d.what}`);
  if (r.holes) {
    const h = r.holes;
    const ids = [...new Set(h.missing.map((m) => m.id))];
    console.log(`  missing buildings: ${ids.length === 0 ? 'none' : ids.map((id) => { const s = h.missing.filter((m) => m.id === id); return `${id} in ${s.length} pictures, first at ${s[0].at} s, ${s[0].distance} m away`; }).join('; ')}`);
    console.log(`    ${h.checks} pictures compared with the manifest, ${n(h.buildingsChecked)} buildings looked at, ${n(h.rays)} rays, ${n(h.through)} went through (${((100 * h.through) / Math.max(1, h.rays)).toFixed(2)}%)`);
  }
  console.log(`\n  slowest frames: ${r.worst.map((w) => `${w.main} ms at ${w.at} s (streaming ${w.streaming}, ${w.uploadMB} MB)`).join('; ')}\n`);
}
