import { describe, expect, it } from 'vitest';

import {
  endedAt,
  idleAfterMs,
  isLeftOpen,
  touched,
  withLeftOpen,
} from '../src/features/train/leftOpen';
import { makeWorkout } from './trainFixtures';

const HOUR = 3_600_000;
const NOW = new Date('2026-11-03T12:00:00Z');
const ago = (ms: number) => new Date(NOW.getTime() - ms).toISOString();

describe('A workout only this phone has, left open', () => {
  it('waits the hours the server last said, or 4', () => {
    expect(idleAfterMs(undefined)).toBe(4 * HOUR);
    const week = { workouts: 0, target: 3, event: null, event_ends_at: null, past_days: [] };
    expect(idleAfterMs({ ...week, idle_workout_hours: 6 })).toBe(6 * HOUR);
  });

  it('counts from the last thing logged, or from the start if nothing was', () => {
    const started = makeWorkout({ started_at: ago(5 * HOUR) });
    expect(isLeftOpen(started, NOW, 4 * HOUR)).toBe(true);
    const logged = { ...started, last_active_at: ago(HOUR) };
    expect(isLeftOpen(logged, NOW, 4 * HOUR)).toBe(false);
    expect(withLeftOpen(logged, NOW, 4 * HOUR).idle).toBe(false);
    expect(withLeftOpen(started, NOW, 4 * HOUR).idle).toBe(true);
  });

  it('starts its clock again when you log in it, but not one still being logged', () => {
    const left = makeWorkout({ started_at: ago(7 * HOUR), last_active_at: ago(6 * HOUR) });
    const again = touched(left, NOW, 4 * HOUR);
    expect(again.started_at).toBe(NOW.toISOString());
    expect(again.last_active_at).toBe(NOW.toISOString());
    expect(again.idle).toBe(false);
    // One still being logged keeps its clock.
    const going = makeWorkout({ started_at: ago(HOUR), last_active_at: ago(60_000) });
    expect(touched(going, NOW, 4 * HOUR).started_at).toBe(going.started_at);
  });

  it('ends with the last thing logged, not when it was finished', () => {
    const left = makeWorkout({ started_at: ago(7 * HOUR), last_active_at: ago(6 * HOUR) });
    expect(endedAt(left, NOW, 4 * HOUR).toISOString()).toBe(ago(6 * HOUR));
    const going = { ...left, last_active_at: ago(60_000) };
    expect(endedAt(going, NOW, 4 * HOUR)).toBe(NOW);
  });
});
