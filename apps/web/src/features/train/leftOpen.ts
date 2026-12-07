import type { Week, Workout } from '../../api/train';

/**
 * Left open: nothing logged in a workout for `idle_workout_hours`. The server decides it for the
 * workouts it knows about (`training_rules.is_idle`); one started with no signal is only on this
 * phone, so the phone applies the same rule to it, with the hours the server last said.
 */
const DEFAULT_IDLE_HOURS = 4;
const HOUR_MS = 3_600_000;

export function idleAfterMs(week: Week | undefined): number {
  return (week?.idle_workout_hours ?? DEFAULT_IDLE_HOURS) * HOUR_MS;
}

function lastActive(workout: Workout): number {
  return Date.parse(workout.last_active_at ?? workout.started_at);
}

export function isLeftOpen(workout: Workout, now: Date, idleMs: number): boolean {
  return now.getTime() - lastActive(workout) > idleMs;
}

/** The workout as the logger shows it now: asking what to do with it if it was left open. */
export function withLeftOpen(workout: Workout, now: Date, idleMs: number): Workout {
  return { ...workout, idle: isLeftOpen(workout, now, idleMs) };
}

/** Something was logged now, or the member chose to carry on. One left open starts its clock
 * again: the hours it sat open weren't training. */
export function touched(workout: Workout, now: Date, idleMs: number): Workout {
  const at = now.toISOString();
  const startedAt = isLeftOpen(workout, now, idleMs) ? at : workout.started_at;
  return { ...workout, started_at: startedAt, last_active_at: at, idle: false };
}

/** When finishing it now ends it: one left open ended with the last thing logged in it. */
export function endedAt(workout: Workout, now: Date, idleMs: number): Date {
  return isLeftOpen(workout, now, idleMs) ? new Date(lastActive(workout)) : now;
}
