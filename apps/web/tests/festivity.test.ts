import { describe, expect, it } from 'vitest';

import { easterSunday, festivityOn } from '../src/components/festivity';

const BA = 'America/Argentina/Buenos_Aires';
/** Noon in Buenos Aires on that day, so the crew's calendar day is the one written. */
const on = (date: string, zone = BA) =>
  festivityOn(new Date(`${date}T15:00:00Z`), zone)?.id ?? null;

describe('festivities (docs/PRODUCT.md → Festivities)', () => {
  it('Christmas runs December 1 to 30, then New Year until January 15', () => {
    expect(on('2026-11-30')).toBeNull();
    expect(on('2026-12-01')).toBe('christmas');
    expect(on('2026-12-30')).toBe('christmas');
    expect(on('2026-12-31')).toBe('new_year');
    expect(on('2027-01-15')).toBe('new_year');
    expect(on('2027-01-16')).toBeNull();
  });

  it('New Year greets the year that is starting, on either side of midnight', () => {
    expect(festivityOn(new Date('2026-12-31T15:00:00Z'), BA)?.year).toBe(2027);
    expect(festivityOn(new Date('2027-01-10T15:00:00Z'), BA)?.year).toBe(2027);
  });

  it('Carnival and Easter move with Easter Sunday', () => {
    expect(new Date(easterSunday(2027) * 86_400_000).toISOString().slice(0, 10)).toBe('2027-03-28');
    expect(on('2027-02-05')).toBeNull();
    expect(on('2027-02-06')).toBe('carnival');
    expect(on('2027-02-09')).toBe('carnival');
    expect(on('2027-02-10')).toBeNull();
    expect(on('2027-03-20')).toBeNull();
    expect(on('2027-03-21')).toBe('easter');
    expect(on('2027-03-28')).toBe('easter');
    expect(on('2027-03-29')).toBeNull();
  });

  it('Argentine dates only show for a crew in Argentina', () => {
    expect(on('2027-05-24')).toBe('patrias');
    expect(festivityOn(new Date('2027-07-09T15:00:00Z'), BA)?.greeting).toBe('fest_patrias_jul');
    expect(on('2027-07-20')).toBe('friends_day');
    expect(on('2027-09-21')).toBe('spring');
    expect(on('2027-05-25', 'Europe/Madrid')).toBeNull();
    expect(on('2027-09-21', 'Europe/Madrid')).toBeNull();
    expect(on('2027-10-31', 'Europe/Madrid')).toBe('halloween');
  });

  it('the day is the crew’s, not UTC’s', () => {
    // 01:00 UTC on December 1 is still November 30 in Buenos Aires.
    expect(festivityOn(new Date('2026-12-01T01:00:00Z'), BA)).toBeNull();
    expect(festivityOn(new Date('2026-12-01T01:00:00Z'), 'Europe/Madrid')?.id).toBe('christmas');
  });
});
