import { describe, expect, it } from 'vitest';
import { nightFactor as shellNight } from '../app/sun';
import fixture from './horizons.fixture.json';
import { DEFAULT_DATE, type Vec3, isDaylightTime, nightFactor, parseDate, skyAt, skyAtClock, sunTimes, today, utcFromClock } from './solar';

const RAD = Math.PI / 180;
const site = { lat: fixture.site.lat, lon: fixture.site.lon };
type Row = [time: string, azimuth: number, elevation: number, extra: number];
const sunRows = fixture.sun as unknown as Record<string, Row[]>;
const moonRows = fixture.moon as unknown as Record<string, Row[]>;

const toward = (azimuth: number, elevation: number): Vec3 => ({
  x: Math.cos(elevation * RAD) * Math.sin(azimuth * RAD),
  y: Math.sin(elevation * RAD),
  z: -Math.cos(elevation * RAD) * Math.cos(azimuth * RAD),
});
/** Angle between two unit vectors in degrees; stays exact for tiny angles. */
const angle = (a: Vec3, b: Vec3) => (2 * Math.asin(Math.min(1, Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z) / 2))) / RAD;

describe('sun against JPL Horizons', () => {
  for (const [day, rows] of Object.entries(sunRows)) {
    it(`${day}: every half hour of daylight within 0.1 degrees`, () => {
      const up = rows.filter((r) => r[3] > 0);
      expect(up.length).toBeGreaterThan(18);
      let worst = 0;
      for (const [time, az, el] of up) worst = Math.max(worst, angle(skyAt(Date.parse(time), site).sun.dir, toward(az, el)));
      console.info(`[light] sun ${day}: largest error ${worst.toFixed(3)} deg over ${up.length} samples`);
      expect(worst).toBeLessThan(0.1);
    });
    it(`${day}: twilight within 0.05 degrees (no refraction on either side)`, () => {
      const twilight = rows.filter((r) => r[3] <= 0);
      expect(twilight.length).toBeGreaterThan(2);
      for (const [time, , , airless] of twilight) expect(Math.abs(skyAt(Date.parse(time), site).sun.trueElevation - airless)).toBeLessThan(0.05);
    });
  }

  it('from the clock on campus, on both sides of daylight saving', () => {
    // 13:00 PDT = 20:00 UT; 13:00 PST = 21:00 UT; 18:00 PDT = 01:00 UT the next day (a low sun).
    const cases: [string, number, string, string][] = [
      ['2026-09-22', 13, '2026-09-22', '2026-09-22T20:00Z'],
      ['2026-12-21', 13, '2026-12-21', '2026-12-21T21:00Z'],
      ['2026-06-21', 9, '2026-06-21', '2026-06-21T16:00Z'],
      ['2026-03-10', 18, '2026-03-10', '2026-03-11T01:00Z'],
    ];
    for (const [date, hours, table, ut] of cases) {
      const row = sunRows[table]!.find((r) => r[0] === ut)!;
      const mine = skyAtClock(parseDate(date)!, hours, site).sun;
      expect(angle(mine.dir, toward(row[1], row[2])), `${date} ${hours}:00`).toBeLessThan(0.1);
    }
  });

  it('puts the sun in the right part of the world frame', () => {
    const noon = skyAtClock(DEFAULT_DATE, 13).sun.dir;
    expect(noon.z).toBeGreaterThan(0.55); // south is +Z
    expect(Math.abs(noon.x)).toBeLessThan(0.02);
    expect(skyAtClock(DEFAULT_DATE, 8).sun.dir.x).toBeGreaterThan(0.9); // morning sun in the east, +X
    expect(skyAtClock(DEFAULT_DATE, 18).sun.dir.x).toBeLessThan(-0.9);
  });

  it('finds sunset between the two samples that bracket it', () => {
    const t = sunTimes(DEFAULT_DATE, site);
    expect(t.sunset).toBeGreaterThan(19);
    expect(t.sunset).toBeLessThan(19.2);
    expect(t.noon).toBeCloseTo(13, 1);
    expect(t.sunrise).toBeGreaterThan(6.8);
    expect(t.sunrise).toBeLessThan(7);
  });
});

describe('moon against JPL Horizons', () => {
  it('direction within 0.5 degrees and phase within 2%', () => {
    for (const rows of Object.values(moonRows)) {
      for (const [time, az, el, lit] of rows) {
        if (el < 1) continue;
        const { moon } = skyAt(Date.parse(time), site);
        expect(angle(moon.dir, toward(az, el)), time).toBeLessThan(0.5);
        expect(Math.abs(moon.illuminated * 100 - lit), time).toBeLessThan(2);
      }
    }
  });
});

describe('clock time', () => {
  it('matches the time zone database for every day of 2026 to 2028', () => {
    const local = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' });
    for (let ms = Date.UTC(2026, 0, 1); ms < Date.UTC(2029, 0, 1); ms += 86_400_000) {
      const d = new Date(ms);
      const date = { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate() };
      for (const hours of [0.5, 3.5, 13, 22.25]) {
        const p = Object.fromEntries(local.formatToParts(utcFromClock(date, hours)).map((x) => [x.type, Number(x.value)]));
        expect([p.year, p.month, p.day, p.hour! + p.minute! / 60]).toEqual([date.year, date.month, date.day, hours]);
      }
    }
  });
  it('changes on the right Sundays', () => {
    expect(isDaylightTime({ year: 2026, month: 3, day: 8 }, 1.9)).toBe(false);
    expect(isDaylightTime({ year: 2026, month: 3, day: 8 }, 3)).toBe(true);
    expect(isDaylightTime({ year: 2026, month: 10, day: 31 }, 12)).toBe(true);
    expect(isDaylightTime({ year: 2026, month: 11, day: 1 }, 3)).toBe(false);
  });
  it('reads dates and refuses impossible ones', () => {
    expect(parseDate('2026-09-22')).toEqual(DEFAULT_DATE);
    // 06:30 UTC on the 25th is still the evening of the 24th on campus.
    expect(today(new Date('2026-12-25T06:30:00Z'))).toEqual({ year: 2026, month: 12, day: 24 });
    for (const bad of ['', '2026-02-30', '22/9/2026', null]) expect(parseDate(bad)).toBeNull();
  });
});

it('keeps the night curve of the app shell, which times the lit windows', () => {
  for (let e = -20; e <= 20; e += 0.5) expect(nightFactor(e)).toBeCloseTo(shellNight(e * RAD), 10);
});
