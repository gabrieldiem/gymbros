import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useFinishWorkout } from '../src/api/train';
import { clearOfflineData, getOutbox, type StoredDraft } from '../src/features/train/offlineStore';
import { mockApi } from './renderApp';
import { FINISHED, makeWorkout } from './trainFixtures';

const NO_SIGNAL = (): [number, unknown] => {
  throw new TypeError('Failed to fetch');
};
const LIFT = { load_kg: 60, bar_kg: 20, reps: 5, minutes: null, km: null, done: true };
const RUN = { load_kg: null, bar_kg: null, reps: null, minutes: 30, km: 5, done: true };

function draftOf(...sets: StoredDraft['exercises'][number]['sets']): StoredDraft {
  return {
    name: 'Push day',
    gym: null,
    exercises: [{ exercise_id: 'bench', sets, previous_sets: [] }],
  };
}

function renderFinish() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return renderHook(() => useFinishWorkout(), { wrapper }).result;
}

beforeEach(() => clearOfflineData());
afterEach(() => {
  vi.useRealTimers();
  clearOfflineData();
});

describe('Finishing a workout', () => {
  it('saves the last change before asking the server to finish', async () => {
    const order: string[] = [];
    mockApi({
      'POST /api/workouts/w1/finish': () => {
        order.push('finish');
        return [200, FINISHED];
      },
    });
    const flush = () =>
      new Promise<void>((resolve) =>
        setTimeout(() => {
          order.push('saved');
          resolve();
        }, 50),
      );
    const finish = renderFinish();
    const outcome = await finish.current.mutateAsync({
      workout: makeWorkout(),
      draft: draftOf(LIFT),
      flush,
    });
    expect(order).toEqual(['saved', 'finish']);
    expect(outcome).toEqual({ queued: false, result: FINISHED });
  });

  it('keeps it on the phone when saving takes longer than 8 seconds', async () => {
    vi.useFakeTimers();
    const fetchMock = mockApi({ 'POST /api/workouts/w1/finish': [200, FINISHED] });
    const finish = renderFinish();
    const outcome = finish.current.mutateAsync({
      workout: makeWorkout(),
      draft: draftOf(LIFT),
      flush: () => new Promise<void>(() => {}),
    });
    await vi.advanceTimersByTimeAsync(7_999);
    expect(getOutbox()).toEqual([]);
    await vi.advanceTimersByTimeAsync(1);
    await expect(outcome).resolves.toEqual({ queued: true });
    expect(getOutbox().map((w) => w.id)).toEqual(['w1']);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('queues a cardio-only workout with no signal: minutes count as done', async () => {
    mockApi({ 'POST /api/workouts/w1/finish': NO_SIGNAL });
    const finish = renderFinish();
    const outcome = await finish.current.mutateAsync({
      workout: makeWorkout(),
      draft: draftOf(RUN),
      flush: () => Promise.resolve(),
    });
    expect(outcome).toEqual({ queued: true });
    expect(getOutbox()[0]?.exercises[0]?.sets[0]).toMatchObject({ minutes: 30, done: true });
  });

  it('won’t queue a set checked off with nothing in it', async () => {
    mockApi({ 'POST /api/workouts/w1/finish': NO_SIGNAL });
    const finish = renderFinish();
    const error = await finish.current
      .mutateAsync({
        workout: makeWorkout(),
        draft: draftOf({ ...RUN, minutes: null }),
        flush: () => Promise.resolve(),
      })
      .catch((e: unknown) => e);
    expect(error).toMatchObject({ status: 409, body: { detail: { code: 'workout_empty' } } });
    expect(getOutbox()).toEqual([]);
  });
});
