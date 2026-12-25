#!/usr/bin/env node
// Lists of pictures of /labs/ui/ for the shared screenshot tool:
//
//   node labs/ui/tools/screens.mjs all | node tools/qa/shots.mjs - --out .tmp/ui/shots/all
//   node labs/ui/tools/screens.mjs "screen=map&scene=night" 390x844 | node tools/qa/shots.mjs - --out .tmp/ui/shots/one
//
// Sets: all (every screen, noon and night, four sizes), day, night, big (200% text, and 200% browser zoom), long (German,
// long names), touch, extra.
const SIZES = ['1920x1080', '1440x900', '844x390', '390x844'];
const phone = (size) => size === '844x390' || size === '390x844';
const SCREENS = ['loading&load=0.43', 'ready', 'play', 'prompt&two=1', 'home', 'map', 'settings', 'credits', 'fatal'];

const shot = (query, size) => ({
  url: '/labs/ui/?lab',
  size,
  eval: `__lab('${query}')`,
  file: `${size}_${query.replace(/(screen|scene|device|lang)=/g, '').replace(/=/g, '').replace(/[&,.% ]+/g, '-')}.png`,
});
const cross = (screens, scenes, sizes, more = '') => sizes.flatMap((size) => scenes.flatMap((scene) => screens.map((s) => shot(`screen=${s}&scene=${scene}${phone(size) ? '&device=touch&safe=1' : ''}${more}`, size))));

const SETS = {
  all: () => cross(SCREENS, ['noon', 'night'], SIZES),
  day: () => cross(SCREENS, ['noon'], SIZES),
  night: () => cross(SCREENS, ['night'], SIZES),
  // Text at twice the size; then the whole page at 200%, which is what a browser's zoom does to a 1440x900 window.
  big: () => [...cross([...SCREENS, 'settings&scroll=0.35', 'settings&scroll=1'], ['noon'], SIZES, '&text=200'), ...cross(SCREENS, ['noon'], ['720x450'])],
  long: () => cross(['loading&load=0.43', 'ready', 'prompt&two=1&long=1', 'home&at=150,-120,300&long=1', 'map&long=1&spot=Interdisciplinary Science Building and', 'settings'], ['noon'], SIZES, '&lang=de'),
  touch: () => cross(['play', 'stick', 'stick&run=1', 'prompt', 'message&long=1'], ['noon', 'night'], ['844x390', '390x844']),
  extra: () => [
    ...cross(['armed&load=0.86', 'tip', 'settings&focus=Quality', 'settings&scroll=1', 'credits&scroll=0.4', 'map&spot=Clark', 'map&route=1', 'map&fail=1', 'home&device=pad', 'prompt&device=pad&two=1'], ['noon'], ['1440x900']),
    ...cross(['settings&scroll=0.5', 'settings&scroll=1', 'credits&scroll=0.4', 'map&spot=Clark', 'map&route=1'], ['noon'], ['844x390', '390x844']),
  ],
};

const [set = 'all', ...sizes] = process.argv.slice(2);
console.log(JSON.stringify(SETS[set]?.() ?? (sizes.length ? sizes : SIZES).map((size) => shot(set, size))));
