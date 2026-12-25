// Everything that moves on the making-of page. No libraries, no requests: the page opens by double-click.
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

// ---------- before and after ----------
function place(box, percent) {
  const x = Math.min(100, Math.max(0, percent));
  box.style.setProperty('--x', `${x}%`);
  const input = box.querySelector('input');
  input.value = x;
}
for (const box of $$('.cmp')) {
  const follow = (e) => { const r = box.getBoundingClientRect(); place(box, ((e.clientX - r.left) / r.width) * 100); };
  box.addEventListener('pointerdown', (e) => { box.setPointerCapture(e.pointerId); follow(e); });
  box.addEventListener('pointermove', (e) => { if (box.hasPointerCapture(e.pointerId)) follow(e); });
  box.querySelector('input').addEventListener('input', (e) => place(box, +e.target.value));
}

// ---------- a big picture and the thumbnails that choose what is in it ----------
const loaded = new Set();
const preload = (src) => { if (src && !loaded.has(src)) { loaded.add(src); new Image().src = src; } };
for (const viewer of $$('.viewer')) {
  const box = viewer.querySelector('.cmp'), note = viewer.querySelector('.line p');
  const film = viewer.querySelector('video'), filmButton = viewer.querySelector('.plain');
  const [right, left] = [box.querySelector('img:not(.l)'), box.querySelector('img.l')];
  const showFilm = (on) => {
    film.hidden = !on; box.hidden = on;
    filmButton.textContent = on ? 'Back to the comparison' : 'Play as a film';
    if (on) film.play().catch(() => {}); else film.pause();
  };
  for (const b of $$('.thumb', viewer)) {
    b.addEventListener('pointerenter', () => { preload(b.dataset.r); preload(b.dataset.l); });
    b.addEventListener('click', () => {
      for (const o of $$('.thumb', viewer)) o.setAttribute('aria-pressed', String(o === b));
      Object.assign(left, { src: b.dataset.l, alt: b.dataset.lt });
      Object.assign(right, { src: b.dataset.r, alt: b.dataset.rt });
      box.querySelector('.tl').textContent = b.dataset.lt;
      box.querySelector('.tr').textContent = b.dataset.rt;
      note.textContent = b.dataset.note ?? '';
      place(box, b.dataset.x ?? 50);
      if (film) { film.src = b.dataset.film; film.poster = b.dataset.r; showFilm(false); }
    });
  }
  filmButton?.addEventListener('click', () => showFilm(film.hidden));
}

// ---------- one picture, chosen with buttons ----------
for (const shot of $$('.shot[data-set]')) {
  const set = JSON.parse(shot.dataset.set), picked = JSON.parse(shot.dataset.picked);
  const img = shot.querySelector('img'), text = shot.querySelector('figcaption');
  for (const b of $$('.choices button', shot)) {
    b.addEventListener('pointerenter', () => preload(set[Object.values({ ...picked, [b.dataset.group]: b.dataset.value }).join('_')]?.src));
    b.addEventListener('click', () => {
      picked[b.dataset.group] = b.dataset.value;
      for (const o of $$(`.choices button[data-group="${b.dataset.group}"]`, shot)) o.setAttribute('aria-pressed', String(o === b));
      const p = set[Object.values(picked).join('_')];
      Object.assign(img, { src: p.src, alt: p.text });
      text.textContent = p.text;
    });
  }
}

// ---------- pictures open large ----------
const dialog = document.querySelector('dialog');
for (const b of $$('[data-large]')) b.addEventListener('click', () => {
  const img = b.querySelector('img');
  dialog.querySelector('img').src = b.dataset.large;
  dialog.querySelector('img').alt = img.alt;
  dialog.querySelector('p').textContent = img.alt;
  dialog.showModal();
});
dialog.addEventListener('click', () => dialog.close());

// ---------- videos run only while they can be seen ----------
if (!calm) {
  const seen = new IntersectionObserver((list) => { for (const e of list) if (e.isIntersecting) e.target.play().catch(() => {}); else e.target.pause(); }, { threshold: 0.35 });
  for (const v of $$('video[data-auto]')) seen.observe(v);
}

// ---------- numbers: hover, touch or arrow keys ----------
const tip = document.getElementById('tip');
function showTip(x, y, value, lines) {
  tip.replaceChildren(Object.assign(document.createElement('b'), { textContent: value }), ...lines.map((l) => Object.assign(document.createElement('span'), { textContent: l })));
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = `${Math.min(innerWidth - w - 8, Math.max(8, x + 14))}px`;
  tip.style.top = `${Math.max(8, y - h - 12)}px`;
  tip.style.visibility = 'visible';
}
const hideTip = () => { tip.style.visibility = 'hidden'; };
for (const plot of $$('.plot')) {
  const data = JSON.parse(plot.dataset.points), cross = plot.querySelector('.cross');
  let at = data.length - 1;
  const show = (i) => {
    at = Math.min(data.length - 1, Math.max(0, i));
    const p = data[at], r = plot.getBoundingClientRect();
    cross.style.left = `${p.x}%`;
    cross.style.visibility = 'visible';
    showTip(r.left + (r.width * p.x) / 100, r.top + r.height * (1 - p.y / 100), p.value, [p.when, ...(p.more ? [p.more] : [])]);
  };
  const hide = () => { cross.style.visibility = 'hidden'; hideTip(); };
  plot.addEventListener('pointermove', (e) => {
    const r = plot.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * 100;
    show(data.reduce((best, p, i) => (Math.abs(p.x - x) < Math.abs(data[best].x - x) ? i : best), 0));
  });
  plot.addEventListener('pointerleave', hide);
  plot.addEventListener('focus', () => show(at));
  plot.addEventListener('blur', hide);
  plot.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); show(at + (e.key === 'ArrowLeft' ? -1 : 1)); } });
}
for (const row of $$('[data-tip]')) {
  const [value, ...lines] = JSON.parse(row.dataset.tip);
  row.addEventListener('pointermove', (e) => showTip(e.clientX, e.clientY, value, lines));
  row.addEventListener('pointerleave', hideTip);
  row.addEventListener('focus', () => { const r = row.getBoundingClientRect(); showTip(r.left + r.width / 2, r.top, value, lines); });
  row.addEventListener('blur', hideTip);
}
