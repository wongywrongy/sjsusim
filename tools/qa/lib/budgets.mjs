// The limits every track works toward (tools/assets/budgets.json), as pass / warn / fail items of a part.
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { root } from './gpu.mjs';
import { readJson } from './world.mjs';

const file = join(root, 'tools/assets/budgets.json');
export const budgets = existsSync(file) ? readJson(file) : null;

/** Compare one measured number with its limit: over it is a failure, over 85% of it a warning. */
export function addBudget(part, key, value, what, { level = 'medium', digits = 0, more = {} } = {}) {
  const limit = budgets?.limits?.[key]?.[level];
  if (!limit || !Number.isFinite(value)) return;
  const show = (v) => v.toLocaleString('en-US', { maximumFractionDigits: digits });
  const share = value / limit;
  const text = `${what}: ${show(value)} of the ${show(limit)} allowed at ${level} quality (${Math.round(share * 100)}%)`;
  part.add(share > 1 ? 'fail' : share > 0.85 ? 'warn' : 'pass', `budget:${key}`, text, { rank: share > 1 ? 50 + Math.min(20, share * 5) : 15, ...more });
  part.numbers[`budget_${key}`] = { value, limit, level };
}
