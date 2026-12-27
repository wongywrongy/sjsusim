/** Reading and checking interior files. Pure. A file that is wrong says so in one readable list. */
import type { InteriorData, InteriorIndex, KitData, UV } from './types';

const num = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const str = (v: unknown): v is string => typeof v === 'string' && v.length > 0;
const uv = (p: unknown): p is UV => Array.isArray(p) && p.length >= 2 && num(p[0]) && num(p[1]);
const ring = (r: unknown): r is UV[] => Array.isArray(r) && r.length >= 3 && r.every(uv);

class Problems {
  readonly list: string[] = [];
  need(ok: boolean, what: string): void {
    if (!ok) this.list.push(what);
  }
  throwIfAny(file: string): void {
    if (this.list.length) throw new Error(`${file}: ${this.list.length} problem(s): ${this.list.slice(0, 12).join('; ')}`);
  }
}

export function checkIndex(json: unknown): InteriorIndex {
  const j = json as Partial<InteriorIndex> | null;
  if (!j || j.version !== 1 || !Array.isArray(j.buildings) || !str(j.kit)) throw new Error('interiors/index.json: expected { version: 1, kit, buildings: [...] }');
  const p = new Problems();
  for (const b of j.buildings) {
    p.need(str(b?.id) && str(b.data) && ring(b.outline) && (b.ground ?? []).every(ring) && Array.isArray(b.doors), `building ${b?.id}: needs id, data, outline, doors`);
    for (const d of b?.doors ?? []) p.need(new RegExp(`^${b.id}:\\d+$`).test(d.id) && num(d.x) && num(d.z) && num(d.y) && num(d.bearingDeg) && num(d.width) && str(d.level) && str(d.room), `door ${d.id}: needs an id like ${b.id}:1, x, y, z, bearingDeg, width, level, room`);
  }
  p.throwIfAny('interiors/index.json');
  return j as InteriorIndex;
}

export function checkKit(json: unknown, file = 'interiors/kit.json'): KitData {
  const k = json as Partial<KitData> | null;
  if (!k || k.version !== 1 || !str(k.model) || !k.items) throw new Error(`${file}: expected { version: 1, model, items }`);
  const p = new Problems();
  for (const [id, item] of Object.entries(k.items)) {
    p.need(Array.isArray(item.size) && item.size.length === 3 && item.size.every(num), `${id}: size`);
    p.need((item.solid ?? []).every((s) => s.length === 6 && s.every(num) && s[2] > s[0] && s[3] > s[1] && s[5] > s[4]), `${id}: solid boxes are [x0, y0, x1, y1, bottom, top]`);
    p.need((item.spots ?? []).every((s) => uv(s.p) && num(s.yawDeg)), `${id}: spots need p and yawDeg`);
  }
  p.throwIfAny(file);
  return k as KitData;
}

/** The shared kit plus the one a building brings along. The shared kit itself does not change. */
export function addKit(shared: KitData | null, own: KitData, file = 'extra kit'): KitData {
  const twice = Object.keys(own.items).filter((id) => shared?.items[id]);
  if (twice.length) throw new Error(`${file}: the shared kit already has ${twice.join(', ')}. Give ${twice.length > 1 ? 'them' : 'it'} another id`);
  if (own.pictures) {
    const [a, b] = [shared?.surfaces, own.surfaces];
    if (!b || (a && (JSON.stringify(b.layers.slice(0, a.layers.length)) !== JSON.stringify(a.layers) || JSON.stringify(b.rows.slice(0, a.rows.length)) !== JSON.stringify(a.rows)))) throw new Error(`${file}: its surface table must start with the shared one. Build it again`);
    return { ...(shared ?? own), items: { ...shared?.items, ...own.items }, extra: own.model, surfaces: b, pictures: own.pictures };
  }
  if (own.surfaces && shared?.surfaces && JSON.stringify(own.surfaces) !== JSON.stringify(shared.surfaces)) throw new Error(`${file}: made with another surface table. Build it again, or leave "surfaces" out`);
  return { ...(shared ?? own), items: { ...shared?.items, ...own.items }, extra: own.model };
}

export function checkInterior(json: unknown): InteriorData {
  const d = json as InteriorData;
  const p = new Problems();
  const name = `interior ${d?.id ?? '?'}`;
  p.need(d?.version === 1, 'version must be 1');
  p.throwIfAny(name);
  p.need(num(d.frame?.x) && num(d.frame?.z) && num(d.frame?.yawDeg), 'frame needs x, z, yawDeg');
  p.need(d.heights === 'local-y', 'heights must be "local-y" (metres of world Y)');
  p.need(ring(d.outline), 'outline must be a ring');
  p.need(d.kit === undefined || str(d.kit), 'kit must be a path like data/interiors/<name>_kit.json');
  for (const k of ['levels', 'surfaces', 'walls', 'blocks', 'doors', 'rooms', 'zones', 'lights', 'windows', 'spots'] as const) p.need(Array.isArray(d[k]), `${k} must be a list`);
  p.throwIfAny(name);

  const zones = new Set(d.zones.map((z) => z.id));
  const levels = new Set(d.levels.map((l) => l.id));
  const rooms = new Set(d.rooms.map((r) => r.id));
  const once = (list: { id: string }[], what: string) => {
    const seen = new Set<string>();
    for (const o of list) {
      p.need(!seen.has(o.id), `${what} ${o.id}: id used twice`);
      seen.add(o.id);
    }
  };
  once(d.surfaces, 'surface');
  once(d.rooms, 'room');
  once(d.doors, 'door');
  once(d.spots, 'spot');
  for (const s of d.surfaces) {
    p.need(ring(s.ring) && (s.holes ?? []).every(ring), `surface ${s.id}: bad outline`);
    p.need(num(s.h) !== (Array.isArray(s.slope) && s.slope.length === 6 && s.slope.every(num)), `surface ${s.id}: needs h or slope, not both`);
  }
  d.walls.forEach((w, i) => p.need(Array.isArray(w) && (w.length === 6 || (w.length === 7 && w[6] === 1)) && w.every(num) && w[5] > w[4], `wall ${i}: needs [u0, v0, u1, v1, bottom, top] and maybe 1 for clear`));
  d.blocks.forEach((b, i) => p.need(ring(b.ring) && b.hi > b.lo, `block ${i}: bad outline or heights`));
  for (const o of d.doors) {
    p.need(uv(o.a) && uv(o.b) && uv(o.out) && num(o.h) && num(o.height), `door ${o.id}: needs a, b, out, h, height`);
    p.need(rooms.has(o.room) || (o.kind === 'shut' && str(o.room)), `door ${o.id}: unknown room ${o.room}`);
    p.need(!o.from || rooms.has(o.from), `door ${o.id}: unknown room ${o.from}`);
    p.need(levels.has(o.level), `door ${o.id}: unknown level ${o.level}`);
    p.need(!o.zone || zones.has(o.zone), `door ${o.id}: unknown zone ${o.zone}`);
    p.need(!o.outside || new RegExp(`^${d.id}:\\d+$`).test(o.id), `door ${o.id}: an outside door's id is "${d.id}:<n>"`);
    p.need(!o.outside || o.kind === 'shut' || !!o.zone, `door ${o.id}: an outside door that opens needs the zone behind it`);
  }
  for (const r of d.rooms) p.need(ring(r.ring) && r.hi > r.lo && zones.has(r.zone) && levels.has(r.level) && str(r.use), `room ${r.id}: bad outline, heights, level, use or zone`);
  for (const s of d.spots) p.need(s.p?.length === 3 && s.p.every(num) && num(s.yawDeg) && rooms.has(s.room), `spot ${s.id}: needs p, yawDeg and a room that exists`);
  for (const r of d.closed ?? []) p.need(rooms.has(r), `closed: unknown room ${r}`);
  for (const z of d.zones) for (const s of z.sees) p.need(zones.has(s), `zone ${z.id}: sees unknown zone ${s}`);
  p.throwIfAny(name);
  return d;
}
