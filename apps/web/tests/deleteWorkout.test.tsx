import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { createQueryClient } from '../src/api/queryClient';
import { WorkoutDetailSheet } from '../src/features/me/WorkoutDetailSheet';
import { Providers } from '../src/Providers';
import { makeMe, mockApi } from './renderApp';
import { CATALOG } from './trainFixtures';

const SOON = new Date(Date.now() + 60 * 60 * 1000).toISOString();

const DETAIL = {
  id: 'w1',
  name: 'Push day',
  gym: null,
  photo_url: null,
  performed_on: null,
  finished_at: '2026-11-02T12:00:00Z',
  duration_min: 40,
  points: 1250,
  sets: 1,
  volume_kg: 300,
  exercises: [],
  line_items: [{ key: 'ln_show', vars: {}, points: 1250 }],
  editable_until: SOON,
};

function open(detail: object, routes: Parameters<typeof mockApi>[0] = {}) {
  const onClose = vi.fn();
  const fetchMock = mockApi({
    'GET /api/me': [200, makeMe()],
    'GET /api/me/gyms': [200, []],
    'GET /api/catalog': [200, CATALOG],
    'GET /api/me/workouts/w1': [200, detail],
    ...routes,
  });
  render(
    <Providers client={createQueryClient()}>
      <WorkoutDetailSheet workoutId="w1" title="Push day" onClose={onClose} />
    </Providers>,
  );
  return { fetchMock, onClose };
}

const deletes = (fetchMock: ReturnType<typeof mockApi>) =>
  fetchMock.mock.calls.filter(
    ([url, init]) => String(url) === '/api/me/workouts/w1' && init?.method === 'DELETE',
  );

describe('Deleting a finished workout', () => {
  it('is offered with editing, and says what it takes back first', async () => {
    const { fetchMock } = open(DETAIL);
    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    const sheet = within(await screen.findByRole('dialog', { name: 'Delete this workout?' }));
    expect(sheet.getByText(/^Its 1,250 points come off the climb/)).toBeVisible();
    await userEvent.click(sheet.getByRole('button', { name: 'Cancel' }));
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Delete this workout?' })).toBeNull(),
    );
    expect(deletes(fetchMock)).toHaveLength(0);
  });

  it('deletes after confirming and closes the details', async () => {
    const { fetchMock, onClose } = open(DETAIL, { 'DELETE /api/me/workouts/w1': [204, null] });
    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    const sheet = within(await screen.findByRole('dialog', { name: 'Delete this workout?' }));
    await userEvent.click(sheet.getByRole('button', { name: 'Delete workout' }));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(deletes(fetchMock)).toHaveLength(1);
  });

  it('shows why when the time is up', async () => {
    open(DETAIL, {
      'DELETE /api/me/workouts/w1': [409, { detail: { code: 'workout_edit_expired' } }],
    });
    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    const sheet = within(await screen.findByRole('dialog', { name: 'Delete this workout?' }));
    await userEvent.click(sheet.getByRole('button', { name: 'Delete workout' }));
    expect(await sheet.findByText('The time to edit this workout has passed.')).toBeVisible();
  });

  it('is not offered once the time is up', async () => {
    open({ ...DETAIL, editable_until: null });
    await screen.findByText(/^Total/);
    expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull();
  });
});
