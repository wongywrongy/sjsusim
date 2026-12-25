/** "What do I press", drawn for the device in use. */
import type { Devices, Hint } from './device';
import { type Icon, h, icon, sign } from './dom';
import type { ActionInput } from './hud';
import { S } from './strings';

/** A key cap, a round pad button "(A" or a drawn sign "#mouse". */
export function cap(key: string): HTMLElement {
  if (key.startsWith('#')) return h('kbd', { class: 'drawn', role: 'img', 'aria-label': S[`sign_${key.slice(1)}` as keyof typeof S] }, sign(icon[key.slice(1) as Icon]));
  return key.startsWith('(') ? h('kbd', { class: 'round' }, key.slice(1)) : h('kbd', {}, key);
}

export const helpList = (lines: Hint[]): HTMLElement => h('ul', { class: 'help' }, ...lines.map(([keys, label]) => h('li', {}, h('span', { class: 'keys' }, ...keys.map(cap)), label)));

/** The sign for one control: what a prompt shows next to its text. Touch needs none, the prompt itself is the button. */
export function controlSign(d: Devices, input: ActionInput): HTMLElement | null {
  if (d.current === 'touch') return null;
  if (d.current === 'pad') return cap(input === 'map' ? '#view' : input === 'menu' ? '#menu' : `(${d.face[{ jump: 0, run: 1, use: 2, other: 3 }[input]]}`);
  return cap({ use: 'E', other: 'R', jump: S.keySpace, run: S.keyShift, map: 'M', menu: S.keyEsc }[input]);
}
