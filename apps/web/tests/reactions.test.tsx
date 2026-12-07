import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import enData from 'emojibase-data/en/data.json';
import esData from 'emojibase-data/es/data.json';

import { emojiName, toNames, type EmojiEntry } from '../src/api/emojiNames';
import { createQueryClient } from '../src/api/queryClient';
import { toggledReactions, type EmojiCount } from '../src/api/social';
import { buildEmojiSearch, searchEmoji } from '../src/features/crew/emojiSearch';
import { ReactionBar } from '../src/features/crew/ReactionBar';
import { Thread } from '../src/features/crew/Thread';
import { Providers } from '../src/Providers';
import { makeMe, mockApi } from './renderApp';

// The real picker needs a real browser (the e2e tests have one).
vi.mock('../src/features/crew/EmojiSheet', () => ({
  default: ({ onPick }: { onPick: (emoji: string) => void }) => (
    <button type="button" onClick={() => onPick('🇦🇷')}>
      pick a flag
    </button>
  ),
}));

const show = (node: React.ReactNode) => {
  const fetchMock = mockApi({ 'GET /api/me': [200, makeMe()] });
  render(<Providers client={createQueryClient()}>{node}</Providers>);
  return fetchMock;
};

describe('Toggling an emoji', () => {
  it('adds a new one, and takes yours off', () => {
    const none = { emoji: [] };
    const one = toggledReactions(none, '😂');
    expect(one.emoji).toEqual([{ emoji: '😂', count: 1, mine: true }]);
    expect(toggledReactions(one, '😂').emoji).toEqual([]);
  });

  it('keeps others’ when you take yours off', () => {
    const two = { emoji: [{ emoji: '😂', count: 2, mine: true }] };
    expect(toggledReactions(two, '😂').emoji).toEqual([{ emoji: '😂', count: 1, mine: false }]);
  });

  it('joins others on an emoji already there', () => {
    const theirs = { emoji: [{ emoji: '😂', count: 1, mine: false }] };
    expect(toggledReactions(theirs, '😂').emoji).toEqual([{ emoji: '😂', count: 2, mine: true }]);
  });
});

describe('The reaction bar', () => {
  it('shows what’s been used, the usual two even at zero, and marks yours', async () => {
    show(
      <ReactionBar
        reactions={[
          { emoji: '🔥', count: 2, mine: true },
          { emoji: '😂', count: 1, mine: false },
        ]}
        always={['👊', '🔥']}
        onToggle={vi.fn()}
      />,
    );
    expect(await screen.findByRole('button', { name: 'Fist bump, 0' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    expect(screen.getByRole('button', { name: 'Fire, 2' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: '😂, 1' })).toBeVisible();
  });

  it('adds any emoji from the picker', async () => {
    const onToggle = vi.fn();
    show(<ReactionBar reactions={[]} onToggle={onToggle} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Add a reaction' }));
    await userEvent.click(await screen.findByRole('button', { name: 'pick a flag' }));
    expect(onToggle).toHaveBeenCalledWith('🇦🇷');
  });
});

describe('An emoji’s name', () => {
  const DATA = [
    {
      emoji: '😂',
      label: 'face with tears of joy',
      skins: [],
    },
    {
      emoji: '❤️',
      label: 'red heart',
    },
    {
      emoji: '👋',
      label: 'waving hand',
      skins: [{ emoji: '👋🏽', label: 'waving hand: medium skin tone' }],
    },
  ];

  it('is found with or without the invisible selector, and for skin tones', () => {
    const names = toNames(DATA, 'en');
    expect(emojiName(names, '😂')).toBe('Face with tears of joy');
    expect(emojiName(names, '❤️')).toBe('Red heart');
    expect(emojiName(names, '❤')).toBe('Red heart');
    expect(emojiName(names, '👋🏽')).toBe('Waving hand: medium skin tone');
    expect(emojiName(names, '🛸')).toBeUndefined();
    expect(emojiName(undefined, '😂')).toBeUndefined();
  });

  const bar = () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'GET /emoji/en/data.json': [200, DATA],
    });
    render(
      <Providers client={createQueryClient()}>
        <ReactionBar
          reactions={[
            { emoji: '😂', count: 1, mine: false },
            { emoji: '🛸', count: 1, mine: false },
          ]}
          always={['👊']}
          onToggle={vi.fn()}
        />
      </Providers>,
    );
    return fetchMock;
  };
  const asked = (fetchMock: ReturnType<typeof mockApi>) =>
    fetchMock.mock.calls.some(([url]) => String(url).includes('/emoji/'));

  it('shows on hover, loading the names only then, and knows the usual ones already', async () => {
    const fetchMock = bar();
    const pill = await screen.findByRole('button', { name: '😂, 1' });
    // The usual ones are named in our own words, with nothing to download.
    expect(screen.getByText('Fist bump')).toBeInTheDocument();
    expect(asked(fetchMock)).toBe(false);
    expect(screen.queryByText('Face with tears of joy')).toBeNull();
    fireEvent.pointerEnter(pill, { pointerType: 'mouse' });
    expect(await screen.findByText('Face with tears of joy')).toBeInTheDocument();
    expect(pill).toHaveAccessibleDescription('Face with tears of joy');
    expect(asked(fetchMock)).toBe(true);
    // One it can't name shows nothing, not a blank tip.
    const unknown = screen.getByRole('button', { name: '🛸, 1' });
    fireEvent.pointerEnter(unknown, { pointerType: 'mouse' });
    expect(unknown).not.toHaveAccessibleDescription();
  });

  it('doesn’t make a phone download every name for a tap', async () => {
    const fetchMock = bar();
    const pill = await screen.findByRole('button', { name: '😂, 1' });
    fireEvent.pointerEnter(pill, { pointerType: 'touch' });
    await act(() => new Promise((done) => setTimeout(done, 20)));
    expect(asked(fetchMock)).toBe(false);
  });
});

describe('Who reacted', () => {
  it('names everyone, you first, without needing the emoji names', async () => {
    mockApi({ 'GET /api/me': [200, makeMe()] });
    const reactions: EmojiCount[] = [
      { emoji: '🛸', count: 3, mine: true, names: ['Maxo', 'Santi'] },
      { emoji: '🚀', count: 1, mine: false, names: ['Maxo'] },
      { emoji: '🎉', count: 1, mine: true, names: [] },
      // A server that doesn't send names yet: nothing to say.
      { emoji: '🌵', count: 1, mine: false },
    ];
    render(
      <Providers client={createQueryClient()}>
        <ReactionBar reactions={reactions} onToggle={vi.fn()} />
      </Providers>,
    );
    const pill = (emoji: string) => screen.findByRole('button', { name: new RegExp(`^${emoji}`) });
    expect(await pill('🛸')).toHaveAccessibleDescription('You, Maxo and Santi');
    expect(await pill('🚀')).toHaveAccessibleDescription('Maxo');
    expect(await pill('🎉')).toHaveAccessibleDescription('You');
    expect(await pill('🌵')).not.toHaveAccessibleDescription();
  });
});

describe('Searching for an emoji, with the real data', () => {
  // The first row of the results: what you see without looking for it.
  const first = (data: EmojiEntry[], query: string, count = 8) =>
    searchEmoji(buildEmojiSearch(data), query)
      .slice(0, count)
      .map((e) => e.emoji);
  const SPANISH = esData as EmojiEntry[];
  const ENGLISH = enData as EmojiEntry[];

  it.each([
    ['cohte', '🚀'],
    ['corazon', '❤️'],
    ['corason', '❤️'],
    ['risa', '😂'],
    ['fugo', '🔥'],
  ])('finds “%s” in Spanish', (query, emoji) => {
    expect(first(SPANISH, query)).toContain(emoji);
  });

  it.each([
    ['rcoket', '🚀'],
    ['fiire', '🔥'],
    ['lauhg', '😂'],
  ])('finds “%s” in English', (query, emoji) => {
    expect(first(ENGLISH, query)).toContain(emoji);
  });

  it('finds nothing in nonsense, rather than everything', () => {
    expect(first(ENGLISH, 'qqzzxx')).toEqual([]);
  });

  it('leaves out what isn’t an emoji to pick, and what many phones can’t draw', () => {
    const data = [
      { emoji: '🚀', label: 'rocket', group: 5, version: 1 },
      { emoji: 'R', label: 'rocket part', version: 1 },
      { emoji: '🪄', label: 'rocket new', group: 5, version: 99 },
    ];
    expect(first(data, 'rocket')).toEqual(['🚀']);
  });
});

describe('A thread', () => {
  const COMMENT = {
    id: 'c1',
    author: { user_id: 'u', display_name: 'Maxo', initials: 'MX', avatar_url: null, color: 'red' },
    body: 'Look',
    quick_key: null,
    created_at: new Date().toISOString(),
    photo_url: '/api/feed/comments/c1/photo?v=1',
    reactions: { emoji: [{ emoji: '😂', count: 1, mine: false }] },
  };

  it('shows the picture in a comment, and sends an emoji on it to that comment', async () => {
    const fetchMock = show(<Thread itemId="i1" comments={[COMMENT as never]} />);
    expect(await screen.findByRole('img', { name: /Maxo/ })).toHaveAttribute(
      'src',
      COMMENT.photo_url,
    );
    await userEvent.click(screen.getByRole('button', { name: '😂, 1' }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([url]) => String(url).includes('/comments/c1/'));
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({ kind: '😂' });
    });
  });

  it('offers answering with a picture, and says so when a file can’t be opened as one', async () => {
    show(<Thread itemId="i1" comments={[]} />);
    expect(await screen.findByRole('button', { name: 'Answer with a picture' })).toBeEnabled();
    const file = new File(['nope'], 'x.png', { type: 'image/png' });
    fireEvent.change(document.querySelector('input[type="file"]') as HTMLInputElement, {
      target: { files: [file] },
    });
    expect(await screen.findByRole('alert')).toHaveTextContent(/can’t be opened/);
  });
});
