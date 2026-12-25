// Holds the GPU lock for a QA tool. Started as `lock-run.mjs gpu -- node hold.mjs <label>` by takeGpu() in gpu.mjs.
// Says "LOCKED" once the lock is ours, then waits until the tool closes our stdin (or dies, which closes it too).
process.stdout.write('LOCKED\n');
process.stdin.resume();
process.stdin.on('end', () => process.exit(0));
process.stdin.on('close', () => process.exit(0));
process.stdin.on('error', () => process.exit(0));
setTimeout(() => process.exit(0), Number(process.env.QA_HOLD_MAX_MS ?? 15 * 60_000)); // never hold it forever
