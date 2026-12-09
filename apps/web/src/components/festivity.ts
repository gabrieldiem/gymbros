import type { MessageKey } from '../i18n/en';

export type FestivityId =
  | 'new_year'
  | 'carnival'
  | 'easter'
  | 'patrias'
  | 'friends_day'
  | 'spring'
  | 'halloween'
  | 'christmas';

/** What the app dresses up for today, and the greeting the crew sees on ATUS Climb. */
export type Festivity = {
  id: FestivityId;
  greeting: MessageKey;
  /** The year the festivity ends in: the one New Year welcomes. */
  year: number;
};

type Rule = {
  id: FestivityId;
  greeting: MessageKey;
  /** First and last day, as day numbers, of the festivity that ends in year `y`. */
  span: (y: number) => [number, number];
  /** Argentine dates, and spring in September, only make sense for a crew in Argentina. */
  argentina?: true;
};

const DAY_MS = 86_400_000;

function day(y: number, m: number, d: number): number {
  return Math.round(Date.UTC(y, m - 1, d) / DAY_MS);
}

/** Easter Sunday in the Gregorian calendar (the anonymous algorithm), as a day number. */
export function easterSunday(y: number): number {
  const a = y % 19;
  const b = Math.floor(y / 100);
  const c = y % 100;
  const h =
    (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const l = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const month = Math.floor((h + l - 7 * m + 114) / 31);
  return day(y, month, ((h + l - 7 * m + 114) % 31) + 1);
}

// The ranges are the product rule in docs/PRODUCT.md (Festivities). None of them overlap.
const RULES: Rule[] = [
  { id: 'new_year', greeting: 'fest_new_year', span: (y) => [day(y - 1, 12, 31), day(y, 1, 15)] },
  {
    id: 'carnival',
    greeting: 'fest_carnival',
    // The long weekend: Saturday to Shrove Tuesday, before Ash Wednesday.
    span: (y) => [easterSunday(y) - 50, easterSunday(y) - 47],
  },
  {
    id: 'easter',
    greeting: 'fest_easter',
    // Holy Week: Palm Sunday to Easter Sunday.
    span: (y) => [easterSunday(y) - 7, easterSunday(y)],
  },
  {
    id: 'patrias',
    greeting: 'fest_patrias_may',
    span: (y) => [day(y, 5, 24), day(y, 5, 25)],
    argentina: true,
  },
  {
    id: 'patrias',
    greeting: 'fest_patrias_jun',
    span: (y) => [day(y, 6, 19), day(y, 6, 20)],
    argentina: true,
  },
  {
    id: 'patrias',
    greeting: 'fest_patrias_jul',
    span: (y) => [day(y, 7, 8), day(y, 7, 9)],
    argentina: true,
  },
  {
    id: 'friends_day',
    greeting: 'fest_friends_day',
    span: (y) => [day(y, 7, 18), day(y, 7, 20)],
    argentina: true,
  },
  {
    id: 'spring',
    greeting: 'fest_spring',
    span: (y) => [day(y, 9, 21), day(y, 9, 27)],
    argentina: true,
  },
  { id: 'halloween', greeting: 'fest_halloween', span: (y) => [day(y, 10, 25), day(y, 10, 31)] },
  { id: 'christmas', greeting: 'fest_christmas', span: (y) => [day(y, 12, 1), day(y, 12, 30)] },
];

/** The calendar day it is in `timeZone`, or on this device when there is no zone or it's unknown. */
function today(now: Date, timeZone: string | undefined): { y: number; m: number; d: number } {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone,
      year: 'numeric',
      month: 'numeric',
      day: 'numeric',
    }).formatToParts(now);
    const part = (type: Intl.DateTimeFormatPartTypes) =>
      Number(parts.find((p) => p.type === type)?.value);
    return { y: part('year'), m: part('month'), d: part('day') };
  } catch {
    return { y: now.getFullYear(), m: now.getMonth() + 1, d: now.getDate() };
  }
}

function inArgentina(timeZone: string | undefined): boolean {
  return Boolean(
    timeZone && (timeZone.startsWith('America/Argentina/') || timeZone === 'America/Buenos_Aires'),
  );
}

/** The festivity on `now`'s calendar day in the crew's time zone, if there is one. */
export function festivityOn(now: Date, timeZone?: string): Festivity | null {
  const { y, m, d } = today(now, timeZone);
  const t = day(y, m, d);
  const argentina = inArgentina(timeZone);
  for (const rule of RULES) {
    if (rule.argentina && !argentina) continue;
    // A range that ends next year (New Year's Eve) is found from either side of midnight.
    for (const year of [y, y + 1]) {
      const [from, to] = rule.span(year);
      if (t >= from && t <= to) return { id: rule.id, greeting: rule.greeting, year };
    }
  }
  return null;
}
