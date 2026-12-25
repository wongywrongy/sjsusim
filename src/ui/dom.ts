/** Small DOM helpers and the few drawn signs. No framework. */
export type Kid = Node | string | null | undefined | false | Kid[];

const add = (el: HTMLElement, kid: Kid): void => {
  if (Array.isArray(kid)) for (const k of kid) add(el, k);
  else if (kid) el.append(kid);
};

/** h('button', { class: 'row', onclick: go }, 'Map'). `on...` adds a listener; the rest are attributes or, for a few, properties. */
export function h<K extends keyof HTMLElementTagNameMap>(tag: K, props: Record<string, unknown> = {}, ...kids: Kid[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v as EventListener);
    else if (k === 'innerHTML') el.innerHTML = v as string;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  add(el, kids);
  return el;
}

const svg = (body: string, cls = '') => `<svg viewBox="0 0 24 24" class="${cls}" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;

/** One arrow for the whole project, turned to where it points: 0 up, 90 right. */
export const arrow = (deg: number) => svg(`<path transform="rotate(${Math.round(deg)} 12 12)" d="M12 20.5v-17M4.8 10.7 12 3.5l7.2 7.2"/>`, 'arrow');

export const icon = {
  plus: svg('<path d="M12 4.5v15M4.5 12h15"/>'),
  minus: svg('<path d="M4.5 12h15"/>'),
  whole: svg('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>'),
  pause: svg('<path d="M8.5 5v14M15.5 5v14"/>'),
  mouse: svg('<rect x="6.5" y="2.8" width="11" height="18.4" rx="5.5" stroke-width="2"/><path stroke-width="2" d="M12 6.5v3.5"/>'),
  stick: svg('<circle cx="12" cy="12" r="10" stroke-width="2"/><path stroke-width="2" d="M12 12l3.6-3.6"/><circle cx="16" cy="8" r="2.6" fill="currentColor" stroke="none"/>'),
  drag: svg('<path stroke-width="2" d="M6 8.5 2.5 12 6 15.5M18 8.5 21.5 12 18 15.5M3 12h4.5M16.5 12H21"/><circle cx="12" cy="12" r="2.6" fill="currentColor" stroke="none"/>'),
  menu: svg('<path stroke-width="2.4" d="M4.5 7h15M4.5 12h15M4.5 17h15"/>'),
  view: svg('<path stroke-width="2.2" d="M4 4.5h10v9H4zM10 13.5v6h10v-9h-6"/>'),
};
export type Icon = keyof typeof icon;

/** A drawn sign as an element. */
export const sign = (markup: string): Node => h('span', { innerHTML: markup, class: 'ic' }).firstChild!;

/** "© {OpenStreetMap} contributors" with the braces turned into the required link. */
export function osmLine(text: string, cls: string): HTMLElement {
  const [before = '', name = 'OpenStreetMap', after = ''] = text.split(/[{}]/);
  return h('small', { class: cls }, before, h('a', { href: 'https://www.openstreetmap.org/copyright', target: '_blank', rel: 'noopener' }, name), after);
}
