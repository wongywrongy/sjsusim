// The recorder's Vite config. It takes the project's own config as it is and changes only what is listed here.
//
//   npx vite --config labs/making-of/vite.config.ts          the pass viewer on http://127.0.0.1:5177/labs/making-of/
//                                                            (the project server on 45170 has it too, while a job keeps it up: tools/with-server.mjs)
//   vite build --config labs/making-of/vite.config.ts        what checkpoint.mjs does with a snapshot: the game, plus
//                                                            making-of.js (passes.ts) beside it, into RECORDER_OUT
import { resolve } from 'node:path';
import { type ConfigEnv, defineConfig, type Plugin, type UserConfig } from 'vite';
import project from '../../vite.config';

export default defineConfig(async (env: ConfigEnv): Promise<UserConfig> => {
  const base = (await (typeof project === 'function' ? project(env) : project)) as UserConfig;
  const root = base.root ?? '.';
  const cacheDir = resolve(root, '.tmp/making-of/vite');
  if (env.command === 'build') {
    return {
      ...base,
      cacheDir,
      // Early snapshots copied three.js decoder files out of node_modules, which a snapshot doesn't have. checkpoint.mjs serves them.
      plugins: (base.plugins ?? []).filter((p) => (p as Plugin | null)?.name !== 'sjsu:decoders'),
      build: {
        ...base.build,
        outDir: process.env.RECORDER_OUT ?? resolve(root, '.tmp/making-of/site'),
        emptyOutDir: true,
        copyPublicDir: false, // served from where it is
        reportCompressedSize: false,
        minify: false,
        rolldownOptions: {
          input: { main: resolve(root, 'index.html'), 'making-of': resolve(root, 'labs/making-of/passes.ts') },
          output: { entryFileNames: (c) => (c.name === 'making-of' ? 'making-of.js' : 'assets/[name]-[hash].js') },
        },
      },
    };
  }
  return {
    ...base,
    cacheDir,
    // Live reload is off: other agents edit src/ while this takes pictures.
    server: { ...base.server, port: Number(process.env.RECORDER_PORT) || 5177, strictPort: true, hmr: false, watch: null },
  };
});
