// Snapshots of the working tree in a SEPARATE, private git repository, so any moment of the build can be rebuilt later.
//
// The project's own .git belongs to the lead. Every git call here names its own --git-dir, --work-tree and index file,
// drops any GIT_* variable it inherited, and ignores the user's git settings (which hold a real name and address).
// watch.test.mjs proves that the project's .git does not change by one byte.
//
//   Rebuild a moment:  git --git-dir=making-of/raw/history.git log --oneline
//                      git --git-dir=making-of/raw/history.git archive <commit> -o some/empty/folder/moment.tar
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

// The project's .gitignore decides what is left out. These are a second fence around what must never get in.
const NEVER = ['refs', '.tmp', 'making-of', 'node_modules', '.venv', 'data/lidar', 'data/cache'];

function runner(root, gitDir) {
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^GIT_/i.test(k)));
  const settings = join(gitDir, 'recorder.gitconfig');
  Object.assign(env, {
    GIT_INDEX_FILE: join(gitDir, 'index'),
    GIT_CONFIG_NOSYSTEM: '1',
    GIT_CONFIG_GLOBAL: settings,
    GIT_AUTHOR_NAME: 'recorder', GIT_AUTHOR_EMAIL: 'recorder@localhost',
    GIT_COMMITTER_NAME: 'recorder', GIT_COMMITTER_EMAIL: 'recorder@localhost',
    GIT_TERMINAL_PROMPT: '0',
  });
  const git = (args, { bare = false, ok = [0] } = {}) => {
    const where = bare ? [`--git-dir=${gitDir}`] : [`--git-dir=${gitDir}`, `--work-tree=${root}`];
    const res = spawnSync('git', [...where, ...args], { cwd: root, env, encoding: 'utf8', windowsHide: true, timeout: 180_000, maxBuffer: 64 << 20 });
    if (res.error) throw res.error;
    if (!ok.includes(res.status)) throw new Error(`git ${args[0]} failed (${res.status}): ${(res.stderr || res.stdout || '').trim().split('\n').slice(-3).join(' | ')}`);
    return { status: res.status, out: res.stdout.trim(), err: res.stderr.trim() };
  };
  return { git, settings };
}

/**
 * Commit the working tree under `root` into the shadow repository `gitDir`.
 * Returns { commit, files } where files is how many changed, or files 0 and the previous commit if nothing did.
 */
export function snapshot(root, gitDir, label) {
  root = resolve(root);
  gitDir = resolve(gitDir);
  if (gitDir === join(root, '.git') || gitDir.startsWith(join(root, '.git') + (process.platform === 'win32' ? '\\' : '/'))) throw new Error('refusing to use the project\'s own .git');
  mkdirSync(gitDir, { recursive: true });
  const { git, settings } = runner(root, gitDir);
  if (!existsSync(settings)) {
    writeFileSync(settings, '[core]\n\tautocrlf = false\n\tsafecrlf = false\n\tlongpaths = true\n\tfileMode = false\n\tquotePath = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n[advice]\n\taddIgnoredFile = false\n');
  }
  if (!existsSync(join(gitDir, 'HEAD'))) git(['init', '--quiet', '--bare', '--initial-branch=history', gitDir], { bare: true });
  mkdirSync(join(gitDir, 'info'), { recursive: true });
  writeFileSync(join(gitDir, 'info', 'exclude'), NEVER.map((p) => `/${p}/\n`).join(''));

  // A killed run can leave this behind. Only this tool uses this index, and only one instance runs at a time.
  const lock = join(gitDir, 'index.lock');
  if (existsSync(lock) && Date.now() - statSync(lock).mtimeMs > 10 * 60_000) rmSync(lock);

  // --ignore-errors: a file another agent holds open is left for the next snapshot instead of stopping this one.
  const add = git(['add', '--all', '--ignore-errors', '--', '.'], { ok: [0, 1, 128] });
  // If .gitignore ever loses a line, take those files out again before they are committed.
  if (git(['ls-files', '--cached', '--', ...NEVER]).out) git(['rm', '-r', '--quiet', '--cached', '--ignore-unmatch', '--', ...NEVER]);
  const head = git(['rev-parse', '--verify', '--quiet', 'HEAD'], { ok: [0, 1] }).out;
  const changed = git(head ? ['diff', '--cached', '--name-only', 'HEAD'] : ['ls-files', '--cached']).out;
  const files = changed ? changed.split('\n').length : 0;
  const skipped = add.status === 0 ? '' : add.err.split('\n').filter((l) => /^(error|fatal)/.test(l)).slice(0, 3).join(' | ');
  if (files === 0) return { commit: head, files: 0, skipped };
  git(['commit', '--quiet', '--no-verify', '-m', label]);
  return { commit: git(['rev-parse', 'HEAD']).out, files, skipped };
}
