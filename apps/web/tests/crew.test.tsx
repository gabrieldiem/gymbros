import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { FEED, HOF, INBOX, WORKOUT_POST } from './crewFixtures';
import { makeMe, mockApi, renderApp } from './renderApp';
import { CATALOG } from './trainFixtures';
import { notificationText } from '../src/features/crew/format';

function crewApi(extra: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    'GET /api/me': [200, makeMe()],
    'GET /api/catalog': [200, CATALOG],
    'GET /api/feed': [200, FEED],
    'GET /api/crew/hall-of-fame': [200, HOF],
    'GET /api/notifications': [200, { items: [], unread: 0 }],
    'GET /api/workouts/active': [200, null],
    ...extra,
  });
}

function lastBody(fetchMock: ReturnType<typeof mockApi>, url: string) {
  const call = [...fetchMock.mock.calls].reverse().find(([u]) => u === url);
  return call ? (JSON.parse(String(call[1]?.body)) as unknown) : undefined;
}

describe('Crew feed', () => {
  it('shows workout posts with stats, PRs, exercises, comments and a photo', async () => {
    crewApi({
      'GET /api/feed': [
        200,
        {
          ...FEED,
          items: FEED.items.map((item) =>
            item.id === WORKOUT_POST.id
              ? { ...item, photo_url: '/api/workouts/w9/photo?v=3' }
              : item,
          ),
        },
      ],
    });
    renderApp('/crew');
    expect(await screen.findByRole('heading', { level: 1, name: 'Activity' })).toBeVisible();
    expect(screen.getByText('What Iron Ridge has been up to.')).toBeVisible();
    const post = (await screen.findByRole('heading', { name: 'Push day' })).closest(
      'li',
    ) as HTMLElement;
    expect(post).toHaveTextContent('Maxo');
    expect(post).toHaveTextContent('+198');
    expect(post).toHaveTextContent('64 min');
    expect(post).toHaveTextContent('6,820 kg');
    expect(post).toHaveTextContent('+6% volume');
    expect(post).toHaveTextContent('New PR: Bench press 90 kg + bar × 3');
    expect(post).toHaveTextContent('90+bar×3, 85+bar×5');
    await userEvent.click(within(post).getByRole('button', { name: '1 comments' }));
    expect(within(post).getByText('Light weight baby')).toBeVisible();
    expect(screen.getByText(/reached Iron rank/)).toBeVisible();
    expect(within(post).getByRole('img', { name: /^Gym photo from / })).toHaveAttribute(
      'src',
      '/api/workouts/w9/photo?v=3',
    );
  });

  it('toggles a reaction optimistically and sends it, on your own posts too', async () => {
    // Like in a chat, you can react to what you posted.
    const fetchMock = crewApi({
      'GET /api/feed': [200, { ...FEED, items: [{ ...WORKOUT_POST, is_mine: true }] }],
      'POST /api/feed/f1/reactions': [
        200,
        {
          emoji: [
            { emoji: '👊', count: 3, mine: false },
            { emoji: '🔥', count: 3, mine: true },
          ],
        },
      ],
    });
    renderApp('/crew');
    const fire = await screen.findByRole('button', { name: 'Fire, 2' });
    expect(screen.getByRole('button', { name: 'Add a reaction' })).toBeVisible();
    await userEvent.click(fire);
    expect(await screen.findByRole('button', { name: 'Fire, 3' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(lastBody(fetchMock, '/api/feed/f1/reactions')).toEqual({ kind: '🔥' });
  });

  it('sends a quick reply and shows it in the thread', async () => {
    const fetchMock = crewApi({
      'POST /api/feed/f1/comments': [
        201,
        {
          id: 'c2',
          author: { user_id: 'u1', display_name: 'Gabi', initials: 'GA', color: 'volt' },
          body: null,
          quick_key: 'q_respect',
          created_at: new Date().toISOString(),
        },
      ],
    });
    renderApp('/crew');
    const post = (await screen.findByRole('heading', { name: 'Push day' })).closest(
      'li',
    ) as HTMLElement;
    await userEvent.click(within(post).getByRole('button', { name: '1 comments' }));
    await userEvent.click(within(post).getByRole('button', { name: 'Respect 🫡' }));
    expect(await within(post).findAllByText('Respect 🫡')).toHaveLength(2);
    expect(lastBody(fetchMock, '/api/feed/f1/comments')).toEqual({ quick_key: 'q_respect' });
  });

  it('nudges an inactive member and confirms with a toast', async () => {
    const fetchMock = crewApi({ 'POST /api/crew/nudges': [201, { user_id: 'matex' }] });
    renderApp('/crew');
    expect(await screen.findByText(/hasn’t logged a workout in 3 days/)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Nudge' }));
    expect(await screen.findByText('Nudge sent to Matex.')).toBeVisible();
    expect(lastBody(fetchMock, '/api/crew/nudges')).toEqual({ user_id: 'matex' });
  });
});

describe('Hall of fame', () => {
  it('shows the most improved podium and crew records', async () => {
    crewApi();
    renderApp('/crew');
    await userEvent.click(await screen.findByRole('button', { name: 'Hall of fame' }));
    const improved = await screen.findByRole('region', { name: 'Most improved this month' });
    expect(improved).toHaveTextContent('Matex');
    expect(improved).toHaveTextContent('+18%');
    const records = screen.getByRole('region', { name: 'Crew records' });
    expect(records).toHaveTextContent('Heaviest Back squat');
    expect(records).toHaveTextContent('120 kg + bar × 3');
    expect(records).toHaveTextContent('You hold this one');
    expect(records).toHaveTextContent('14 weeks');
    expect(records).toHaveTextContent('412 pts');
  });
});

describe('Notifications', () => {
  it('shows the unread count, opens the inbox and marks it read', async () => {
    const fetchMock = crewApi({
      'GET /api/notifications': [200, INBOX],
      'POST /api/notifications/read': [204, null],
    });
    renderApp('/crew');
    await userEvent.click(await screen.findByRole('button', { name: 'Alerts, 1 unread' }));
    const dialog = screen.getByRole('dialog', { name: 'Alerts' });
    expect(dialog).toHaveTextContent('Maxo passed you on ATUS Climb. Go get it back.');
    expect(dialog).toHaveTextContent('Santi reacted 🔥 to your workout.');
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/notifications/read',
        expect.objectContaining({ method: 'POST' }),
      ),
    );
    expect(screen.getByRole('button', { name: 'Alerts' })).toBeInTheDocument();
  });
});

describe('Steps on the feed', () => {
  const STEPS_POST = {
    ...WORKOUT_POST,
    id: 's1',
    kind: 'steps',
    photo_url: null,
    comments: [],
    vars: { steps: 30000, points: 120, days: 3, start_date: '2026-11-01', end_date: '2026-11-03' },
  };
  const open = (post: object, routes = {}) => {
    const fetchMock = crewApi({ 'GET /api/feed': [200, { ...FEED, items: [post] }], ...routes });
    renderApp('/crew');
    return fetchMock;
  };

  it('shows who, how many, which days and what it paid, and takes reactions and comments', async () => {
    const fetchMock = open(STEPS_POST, {
      'POST /api/feed/s1/reactions': [200, { emoji: [{ emoji: '🔥', count: 1, mine: true }] }],
    });
    const title = await screen.findByRole('heading', { name: '30,000 steps' });
    const post = title.closest('li') as HTMLElement;
    expect(post).toHaveTextContent('+120');
    expect(post).toHaveTextContent(/3 days/);
    expect(post).toHaveTextContent(WORKOUT_POST.actor.display_name);
    await userEvent.click(within(post).getByRole('button', { name: /^Fire/ }));
    expect(lastBody(fetchMock, '/api/feed/s1/reactions')).toEqual({ kind: '🔥' });
    await userEvent.click(within(post).getByRole('button', { name: /comments?$/i }));
    expect(within(post).getByRole('textbox')).toBeVisible();
  });

  it('says a single day plainly', async () => {
    open({
      ...STEPS_POST,
      vars: { steps: 9000, points: 36, days: 1, start_date: '2026-11-03', end_date: '2026-11-03' },
    });
    const title = await screen.findByRole('heading', { name: '9,000 steps' });
    expect(title.closest('li')).not.toHaveTextContent(/days/);
  });
});

describe('Notifications about steps', () => {
  const text = (key: string, vars: object) =>
    notificationText({ key, vars } as never, (k, v) => `${k}:${JSON.stringify(v)}`);

  it('don’t call them a workout', () => {
    expect(text('n_comment', { name: 'Maxo', item: 'steps' })).toContain('n_comment_steps');
    expect(text('n_react', { name: 'Maxo', kind: '🔥', item: 'steps' })).toContain('n_react_steps');
    expect(text('n_comment', { name: 'Maxo', item: 'workout' })).toContain('n_comment:');
    expect(text('n_react', { name: 'Maxo', kind: '🔥', item: 'workout' })).toContain('n_react:');
  });
});
