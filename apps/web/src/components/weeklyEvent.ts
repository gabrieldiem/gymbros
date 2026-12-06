import type { WeeklyEvent } from '../api/train';
import type { MessageKey } from '../i18n/en';

type EventCopy = {
  name: MessageKey;
  desc: MessageKey;
  /** On a routine with exercises the event boosts. */
  tag: MessageKey;
  /** The row in "How you earn points"; `{w}` is the name. */
  earn: MessageKey;
  cta: MessageKey;
};

/**
 * The copy of each event in `apps/api/src/resources/weekly_events.json`, by id.
 * tests/weeklyEvent.test.ts fails if an event there has no copy here.
 */
export const WEEKLY_EVENT_COPY: Record<string, EventCopy> = {
  leg_day_x2: {
    name: 'ev_leg_day_x2',
    desc: 'ev_leg_day_x2_desc',
    tag: 'ev_leg_day_x2_tag',
    earn: 'ev_leg_day_x2_earn',
    cta: 'ev_leg_day_x2_cta',
  },
  push_day_x2: {
    name: 'ev_push_day_x2',
    desc: 'ev_push_day_x2_desc',
    tag: 'ev_push_day_x2_tag',
    earn: 'ev_push_day_x2_earn',
    cta: 'ev_push_day_x2_cta',
  },
  pull_day_x2: {
    name: 'ev_pull_day_x2',
    desc: 'ev_pull_day_x2_desc',
    tag: 'ev_pull_day_x2_tag',
    earn: 'ev_pull_day_x2_earn',
    cta: 'ev_pull_day_x2_cta',
  },
  cardio_x2: {
    name: 'ev_cardio_x2',
    desc: 'ev_cardio_x2_desc',
    tag: 'ev_cardio_x2_tag',
    earn: 'ev_cardio_x2_earn',
    cta: 'ev_cardio_x2_cta',
  },
};

/** The copy of an event, or null when there's no event or this build doesn't know it yet. */
export function eventCopy(id: string | null | undefined): EventCopy | null {
  return (id && WEEKLY_EVENT_COPY[id]) || null;
}

/** Whether the server says this exercise pays the event's bonus. Marks only; points come from the
 * server. */
export function eventBoosts(event: WeeklyEvent | null | undefined, exerciseId: string): boolean {
  return Boolean(event?.exercise_ids.includes(exerciseId));
}
