import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

import { eventBoosts, eventCopy, WEEKLY_EVENT_COPY } from '../src/components/weeklyEvent';
import { en } from '../src/i18n/en';
import { es } from '../src/i18n/es';

const DEFINED = (
  JSON.parse(
    readFileSync(resolve(__dirname, '../../api/src/resources/weekly_events.json'), 'utf8'),
  ) as { events: { id: string }[] }
).events.map((event) => event.id);

describe('weekly event copy', () => {
  it('has a name, description, tag, earn row and call to action for every event the api defines', () => {
    for (const id of DEFINED) {
      const copy = WEEKLY_EVENT_COPY[id];
      expect(copy, id).toBeDefined();
      for (const key of Object.values(copy ?? {})) {
        expect(en[key], key).toBeTruthy();
        expect(es[key], key).toBeTruthy();
      }
    }
  });

  it('knows nothing it would show for an event it has no copy for', () => {
    expect(eventCopy('volume_x2')).toBeNull();
    expect(eventCopy(null)).toBeNull();
  });

  it('marks only the exercises the server says the event boosts', () => {
    const event = { id: 'pull_day_x2', boost: 'sets' as const, exercise_ids: ['row', 'curl'] };
    expect(eventBoosts(event, 'row')).toBe(true);
    expect(eventBoosts(event, 'bench')).toBe(false);
    expect(eventBoosts(null, 'row')).toBe(false);
  });
});
