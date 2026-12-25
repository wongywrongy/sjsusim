/**
 * Clock time on campus. `GameContext.time.hours` is what a clock in San José shows, daylight saving included, which is
 * how the Light track reads it (src/light/solar.ts). The browser's own time zone never matters here.
 */
export interface CampusDate {
  year: number;
  month: number;
  day: number;
}

/** The day the campus shows unless it follows the clock: the same one as in src/light/solar.ts, first week of autumn. */
export const TERM_DAY: CampusDate = { year: 2026, month: 9, day: 22 };

const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Los_Angeles', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });

/** The date and the hour (0 to 24, with a fraction) in San José. */
export function campusNow(at: Date = new Date()): { hours: number; date: CampusDate } {
  const p: Record<string, number> = {};
  for (const { type, value } of parts.formatToParts(at)) p[type] = Number(value);
  return { hours: (p.hour! % 24) + p.minute! / 60 + p.second! / 3600, date: { year: p.year!, month: p.month!, day: p.day! } };
}

/** "1:30 PM", or "13:30" where people write it that way. Never broken over two lines. */
export function clockLabel(hours: number, locale?: string): string {
  const minutes = Math.floor((((hours % 24) + 24) % 24) * 60 + 1e-6);
  return new Date(minutes * 60_000).toLocaleTimeString(locale, { hour: 'numeric', minute: '2-digit', timeZone: 'UTC' }).replace(/\s/g, '\u00a0');
}

/** Sunrise and sunset in clock hours, good to a few minutes. Only the time slider's day and night colors use it. */
export function sunHours({ year, month, day }: CampusDate): { rise: number; set: number } {
  const noonUtc = Date.UTC(year, month - 1, day, 20);
  const n = (noonUtc - Date.UTC(year, 0, 1)) / 86_400_000;
  const g = (2 * Math.PI * n) / 365;
  const decl = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g);
  const equation = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const lat = (37.3352 * Math.PI) / 180;
  const half = (Math.acos(Math.cos(1.5853) / (Math.cos(lat) * Math.cos(decl)) - Math.tan(lat) * Math.tan(decl)) * 12) / Math.PI;
  const offset = campusNow(new Date(noonUtc)).hours - 20; // -8, or -7 in summer
  const noon = 12 + offset + 121.8832 / 15 - equation / 60;
  return { rise: noon - half, set: noon + half };
}
