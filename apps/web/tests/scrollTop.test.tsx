import { act, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { createQueryClient } from '../src/api/queryClient';
import { ScrollTopButton } from '../src/components/ScrollTopButton';
import { nextDirection, showScrollTop } from '../src/components/scrollTop';
import { Providers } from '../src/Providers';
import { makeMe, mockApi } from './renderApp';

describe('when back to top is worth showing', () => {
  const page = { viewport: 800, page: 10_000 };

  it('stays hidden near the top, even going up', () => {
    expect(showScrollTop({ ...page, y: 1000, goingUp: true })).toBe(false);
  });

  it('shows far down on the way back up', () => {
    expect(showScrollTop({ ...page, y: 3000, goingUp: true })).toBe(true);
  });

  it('stays out of the way while scrolling down', () => {
    expect(showScrollTop({ ...page, y: 3000, goingUp: false })).toBe(false);
  });

  it('shows at the bottom of a long page', () => {
    expect(showScrollTop({ ...page, y: 9200, goingUp: false })).toBe(true);
  });

  it('ignores jitter but follows a real move', () => {
    const down = { goingUp: false, anchor: 3000 };
    expect(nextDirection(down, 2995)).toBe(down);
    expect(nextDirection(down, 2990)).toEqual({ goingUp: true, anchor: 2990 });
    expect(nextDirection({ goingUp: true, anchor: 2990 }, 3100)).toEqual({
      goingUp: false,
      anchor: 3100,
    });
  });
});

describe('the back to top button', () => {
  const scrollTo = vi.fn();

  /** Scrolls, then lets the frame that reads the scroll run, as a browser would. */
  async function scrollWindow(y: number) {
    await act(async () => {
      Object.defineProperty(window, 'scrollY', { configurable: true, value: y });
      fireEvent.scroll(window);
      await Promise.resolve();
    });
  }

  beforeEach(() => {
    // Later, never during the scroll handler: that's how browsers run a frame.
    vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => {
      queueMicrotask(() => run(0));
      return 1;
    });
    window.scrollTo = scrollTo as unknown as typeof window.scrollTo;
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 800 });
    Object.defineProperty(document.documentElement, 'scrollHeight', {
      configurable: true,
      value: 10_000,
    });
    mockApi({ 'GET /api/me': [200, makeMe()] });
    render(
      <Providers client={createQueryClient()}>
        <main id="main" tabIndex={-1} />
        <ScrollTopButton target="main" />
      </Providers>,
    );
  });

  afterEach(async () => {
    await scrollWindow(0);
    vi.unstubAllGlobals();
    scrollTo.mockReset();
  });

  it('appears far down on the way up, and takes you to the top', async () => {
    await scrollWindow(4000);
    expect(screen.queryByRole('button', { name: 'Back to top' })).toBeNull();
    await scrollWindow(3900);
    await userEvent.click(screen.getByRole('button', { name: 'Back to top' }));
    expect(scrollTo).toHaveBeenCalledWith(expect.objectContaining({ top: 0 }));
    expect(document.getElementById('main')).toHaveFocus();
  });

  it('goes away when you scroll down again', async () => {
    await scrollWindow(4000);
    await scrollWindow(3900);
    expect(screen.getByRole('button', { name: 'Back to top' })).toBeVisible();
    await scrollWindow(4100);
    expect(screen.queryByRole('button', { name: 'Back to top' })).toBeNull();
  });
});
