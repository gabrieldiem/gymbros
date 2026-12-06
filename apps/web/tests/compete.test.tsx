import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { columnPath, heatLevel, niceMax } from '../src/features/me/charts';
import { lineItemText } from '../src/features/train/format';
import { formatNumber, translate } from '../src/i18n/translate';
import { CLIMB_ALL } from './climbFixtures';
import { BADGES, BOARD, DUEL_IN, RECAP, STATS } from './competeFixtures';
import { makeMe, mockApi, renderApp } from './renderApp';
import { CATALOG } from './trainFixtures';

function api(extra: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    'GET /api/me': [200, makeMe()],
    'GET /api/catalog': [200, CATALOG],
    'GET /api/quests': [200, BOARD],
    'GET /api/badges': [200, BADGES],
    'GET /api/duels': [200, []],
    'GET /api/notifications': [200, { items: [], unread: 0 }],
    'GET /api/workouts/active': [200, null],
    'GET /api/climb?mode=all': [200, CLIMB_ALL],
    'GET /api/crew/training-now': [200, []],
    'GET /api/recap': [200, RECAP],
    'GET /api/me/stats': [200, STATS],
    ...extra,
  });
}

describe('Quests tab', () => {
  it("shows this week's event, whichever it is", async () => {
    api({ 'GET /api/quests': [200, { ...BOARD, weekly_event: 'cardio_x2' }] });
    renderApp('/quests');
    expect(await screen.findByRole('heading', { name: 'Cardio x2' })).toBeVisible();
    expect(screen.getByText(/Every cardio minute pays double/)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Do some cardio' })).toBeVisible();
  });

  it('shows no event card in a week without one', async () => {
    api({ 'GET /api/quests': [200, { ...BOARD, weekly_event: null }] });
    renderApp('/quests');
    await screen.findByRole('region', { name: 'Crew climbs 4,000 pts this week' });
    expect(screen.queryByText('Timed event')).toBeNull();
  });

  it('shows the crew quest, event, bounty and weekly quests', async () => {
    api();
    renderApp('/quests');
    const crew = await screen.findByRole('region', { name: 'Crew climbs 4,000 pts this week' });
    expect(crew).toHaveTextContent('1,345 pts to go.');
    expect(within(crew).getByText(/Maxo 620/)).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Leg day x2' })).toBeVisible();
    expect(screen.getByRole('link', { name: 'Train legs' })).toBeVisible();
    expect(screen.getByText(/Maxo leads with 4,310 pts/)).toBeVisible();
    const legs = screen.getByRole('progressbar', { name: 'Leg day, twice' });
    expect(legs).toHaveAttribute('aria-valuenow', '1');
    expect(screen.getByText('1 of 2')).toBeVisible();
    expect(screen.getByText('12.4 of 20 t')).toBeVisible();
    expect(screen.getByText('Complete')).toBeVisible();
  });

  it('accepts a duel you were challenged to', async () => {
    const fetchMock = api({
      'GET /api/duels': [200, [DUEL_IN]],
      'POST /api/duels/d1/accept': [200, { ...DUEL_IN, status: 'active' }],
    });
    renderApp('/quests');
    const duel = await screen.findByRole('article', { name: 'Bench duel with Maxo' });
    expect(duel).toHaveTextContent('Maxo challenged you.');
    expect(duel).toHaveTextContent('Loser buys the protein shakes.');
    await userEvent.click(within(duel).getByRole('button', { name: 'Accept' }));
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/duels/d1/accept',
        expect.objectContaining({ method: 'POST' }),
      ),
    );
  });

  it('sends a challenge', async () => {
    const fetchMock = api({ 'POST /api/duels': [201, DUEL_IN] });
    renderApp('/quests');
    await userEvent.click(await screen.findByRole('button', { name: 'Start a duel' }));
    const sheet = screen.getByRole('dialog', { name: 'Start a duel' });
    await userEvent.click(within(sheet).getByRole('button', { name: /Matex/ }));
    await userEvent.click(within(sheet).getByRole('button', { name: 'Bench volume' }));
    await userEvent.click(
      within(sheet).getByRole('button', { name: 'Loser buys the post-gym burritos.' }),
    );
    await userEvent.click(within(sheet).getByRole('button', { name: 'Send challenge' }));
    expect(await screen.findByText('Duel request sent to Matex.')).toBeVisible();
    const call = fetchMock.mock.calls.find(([u, i]) => u === '/api/duels' && i?.method === 'POST');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      opponent_id: 'matex',
      metric: 'bench_volume',
      stake: 'stake_burritos',
    });
  });

  it('lists badges with progress and details', async () => {
    api();
    renderApp('/quests');
    await userEvent.click(
      await within(await screen.findByRole('navigation', { name: 'Main' })).findByRole('link', {
        name: 'Achievements',
      }),
    );
    expect(screen.getByText('You have 1 of 2. Each one pays out once.')).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: /^Hundred tonnes/ }));
    const sheet = screen.getByRole('dialog', { name: 'Hundred tonnes' });
    expect(sheet).toHaveTextContent('Move 100 tonnes in total.');
    expect(sheet).toHaveTextContent('82.4 / 100');
    expect(sheet).toHaveTextContent('+150 pts, once');
    expect(sheet).toHaveTextContent('3 have it');
  });
});

describe('Workout details', () => {
  it('opens from your history with what you did and what it paid', async () => {
    mockApi({
      'GET /api/me': [200, makeMe()],
      'GET /api/catalog': [200, CATALOG],
      'GET /api/me/stats': [200, STATS],
      'GET /api/me/workouts/w1': [
        200,
        {
          id: 'w1',
          name: 'Leg day',
          gym: 'Smart Fit',
          photo_url: '/api/workouts/w1/photo?v=1',
          performed_on: null,
          finished_at: '2026-10-30T18:00:00Z',
          duration_min: 52,
          points: 175,
          sets: 1,
          volume_kg: 300,
          exercises: [
            {
              exercise_id: 'squat',
              sets: [{ load_kg: 60, bar_kg: 20, reps: 5, minutes: null, km: null }],
            },
          ],
          line_items: [
            { key: 'ln_show', vars: {}, points: 50 },
            { key: 'ln_sets', vars: { n: 1 }, points: 125 },
          ],
        },
      ],
    });
    renderApp('/me');
    await userEvent.click(await screen.findByRole('button', { name: /^Leg day/ }));
    const sheet = within(await screen.findByRole('dialog', { name: 'Leg day' }));
    expect(await sheet.findByText('40+bar×5')).toBeVisible();
    expect(sheet.getByText('At Smart Fit')).toBeVisible();
    expect(sheet.getByRole('img', { name: 'Your gym photo' })).toBeVisible();
    expect(sheet.getByText('52 min')).toBeVisible();
    expect(sheet.getByText('Showed up')).toBeVisible();
    expect(sheet.getByText('+175')).toBeVisible();
  });
});

describe('Weekly recap', () => {
  it('opens from ATUS Climb and steps through the slides', async () => {
    api();
    renderApp('/climb');
    await userEvent.click(await screen.findByRole('button', { name: /Last week/ }));
    const story = await screen.findByRole('dialog', { name: 'Weekly recap' });
    expect(story).toHaveTextContent('4,870');
    await userEvent.click(within(story).getByRole('button', { name: 'Next slide' }));
    expect(story).toHaveTextContent('Santi');
    expect(story).toHaveTextContent('+812 pts, 5 workouts');
    await userEvent.click(within(story).getByRole('button', { name: 'Next slide' }));
    expect(story).toHaveTextContent('110 kg');
    expect(story).toHaveTextContent('Maxo, Bench press 90 kg + bar × 3');
    await userEvent.click(within(story).getByRole('button', { name: 'Next slide' }));
    expect(story).toHaveTextContent('4 / 3');
    expect(story).toHaveTextContent('From 3rd to 2nd on the rope.');
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Weekly recap' })).toBeNull();
  });

  it('uses the bounty value from the API on the last slide', async () => {
    api();
    renderApp('/climb');
    await userEvent.click(await screen.findByRole('button', { name: /Last week/ }));
    const story = await screen.findByRole('dialog', { name: 'Weekly recap' });
    for (let i = 0; i < 5; i++)
      await userEvent.click(within(story).getByRole('button', { name: 'Next slide' }));
    expect(story).toHaveTextContent('Plus a 200 pt bounty on Maxo.');
  });

  it('can be closed while the recap fails to load, and the app is usable again', async () => {
    api({ 'GET /api/recap': [500, { detail: 'boom' }] });
    renderApp('/climb');
    await userEvent.click(await screen.findByRole('button', { name: /Last week/ }));
    const story = await screen.findByRole('dialog', { name: 'Weekly recap' });
    expect(await within(story).findByRole('alert')).toBeVisible();
    expect(document.getElementById('root')).toHaveAttribute('inert');
    await userEvent.click(within(story).getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog', { name: 'Weekly recap' })).toBeNull();
    expect(document.getElementById('root')).not.toHaveAttribute('inert');
  });
});

describe('You tab', () => {
  it('shows stats, improvement, charts, PRs, ladder and history', async () => {
    api();
    renderApp('/me');
    expect(await screen.findByRole('heading', { level: 1, name: 'Gabi' })).toBeVisible();
    expect(screen.getByText('2nd on ATUS Climb, Iron')).toBeVisible();
    expect(screen.getByText('64')).toBeVisible();
    expect(screen.getByRole('region', { name: 'You vs 4 weeks ago' })).toHaveTextContent('+11%');
    expect(screen.getByRole('img', { name: 'Weekly tonnage' })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Weekly tonnage' })).toHaveTextContent('21.3 t');
    expect(screen.getByRole('region', { name: 'Rank ladder' })).toHaveTextContent(
      'Steel620 pts to go',
    );
    expect(screen.getByRole('region', { name: 'History' })).toHaveTextContent(
      '19 sets, 9,450 kg, 72 min',
    );
  });

  it('opens a PR progress chart', async () => {
    api({
      'GET /api/me/prs/squat': [
        200,
        [
          { week_start: '2026-09-07', e1rm: 145 },
          { week_start: '2026-10-05', e1rm: 150.5 },
          { week_start: '2026-10-19', e1rm: 154 },
        ],
      ],
    });
    renderApp('/me');
    await userEvent.click(await screen.findByRole('button', { name: /Back squat/ }));
    const sheet = screen.getByRole('dialog', { name: 'Back squat' });
    expect(await within(sheet).findByRole('table')).toHaveTextContent('est. 1RM 150.5 kg');
  });

  it('changes the rest timer in settings', async () => {
    const fetchMock = api({ 'PATCH /api/me': (body) => [200, makeMe(body as object)] });
    renderApp('/me');
    await userEvent.click(await screen.findByRole('button', { name: 'Profile and settings' }));
    await userEvent.click(screen.getByRole('button', { name: '120 s' }));
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/me',
        expect.objectContaining({ body: '{"rest_seconds":120}' }),
      ),
    );
  });
});

describe('chart helpers and new line items', () => {
  it('draws columns with a rounded top and square base', () => {
    expect(columnPath(0, 10, 24, 50)).toBe('M0 60 V14 Q0 10 4 10 H20 Q24 10 24 14 V60 Z');
    expect(columnPath(0, 0, 24, 0)).toBe('');
  });

  it('rounds axis maxima', () => {
    expect([niceMax(0), niceMax(4), niceMax(18.6), niceMax(130)]).toEqual([1, 5, 20, 200]);
    expect([heatLevel(0), heatLevel(1), heatLevel(2)]).toEqual([0, 2, 3]);
  });

  it('renders quest, crew quest, bounty, badge and duel line items', () => {
    const t = translate.bind(null, 'es');
    const n = (v: number) => formatNumber('es', v);
    const item = (key: string, vars: Record<string, string | number> = {}) => ({
      key,
      vars,
      points: 0,
    });
    expect(lineItemText(item('ln_quest', { quest: 'legs2' }), [], t, n)).toBe(
      'Reto completado: Leg day, dos veces',
    );
    expect(lineItemText(item('ln_crew_quest'), [], t, n)).toBe('Reto de equipo completado');
    expect(lineItemText(item('ln_bounty', { name: 'Maxo' }), [], t, n)).toBe(
      'Recompensa cobrada: pasaste a Maxo',
    );
    expect(lineItemText(item('ln_badge', { badge: 'first' }), [], t, n)).toBe(
      'Logro: Primeros pasos',
    );
    expect(lineItemText(item('ln_duel', { name: 'Santi' }), [], t, n)).toBe('Duelo ganado a Santi');
  });
});
