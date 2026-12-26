// Poses of the game for a picture in Blender: node blender/people/next/pose.mjs name=clip:round[:seconds[:yaw,pitch]] ...
// Runs the game's own code (src/people/look/motion.ts) and writes the bones to high/bones.json; posed.py moves the meshes.
import { readFileSync, writeFileSync, rmSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';

const here = new URL('.', import.meta.url), root = new URL('../../../', here);
const out = new URL('high/look.mjs', here);
await build({
  stdin: { contents: `export * from './src/people/look/motion'; export { Rig } from './src/people/rig'; export { Motions } from './src/people/motion'; export { WEAR } from './src/people/look/recipe';`, resolveDir: new URL('.', root).pathname.replace(/^\/(\w:)/, '$1'), loader: 'ts' },
  bundle: true, format: 'esm', outfile: out.pathname.replace(/^\/(\w:)/, '$1'), logLevel: 'error',
});
const { Rig, Motions, Acting, WEAR } = await import(pathToFileURL(out.pathname.replace(/^\/(\w:)/, '$1')).href);
rmSync(out);
const b = readFileSync(new URL('public/data/people/clips.bin', root));
const motions = new Motions(JSON.parse(readFileSync(new URL('public/data/people/clips.json', root), 'utf8')), b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const joints = JSON.parse(readFileSync(new URL('high/joints.json', here), 'utf8'));
const rig = new Rig(joints);
const act = new Acting(rig, motions, WEAR);
const poses = {};
for (const a of process.argv.slice(2)) {
  const [name, what] = a.split('=');
  const [clip, round, seconds = '0', head = '0,0'] = what.split(':');
  act.play(clip, Number(round), Number(seconds));
  act.look(...head.split(',').map((x) => (Number(x) * Math.PI) / 180));
  const m = new Float32Array(joints.length * 8);
  rig.write(m, 0);
  poses[name] = { bones: [...m], head: [0, 0], joint: rig.at('head'), feet: [...rig.at('foot_l'), ...rig.at('foot_r')].map((x) => +x.toFixed(3)), hands: [...rig.at('hand_l'), ...rig.at('hand_r')].map((x) => +x.toFixed(3)), hip: rig.at('pelvis').map((x) => +x.toFixed(3)) };
  console.log(name, clip, round, 'feet', poses[name].feet.join(' '), 'hands', poses[name].hands.join(' '), 'hip', poses[name].hip.join(' '));
}
writeFileSync(new URL('high/bones.json', here), JSON.stringify(poses));
