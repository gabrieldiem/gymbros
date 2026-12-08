import { act, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { createQueryClient } from '../src/api/queryClient';
import { ScrollTopButton } from '../src/components/ScrollTopButton';
import { showScrollTop } from '../src/components/scrollTop';
import { Providers } from '../src/Providers';
import { makeMe, mockApi } from './renderApp';

describe('when back to top shows', () => {
  it('stays hidden at the top of the page', () => {
    expect(showScrollTop(0)).toBe(false);
    expect(showScrollTop(200)).toBe(false);
  });

  it('shows anywhere past the top, near it or far down', () => {
    expect(showScrollTop(201)).toBe(true);
    expect(showScrollTop(9200)).toBe(true);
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

  it('shows past the top whichever way you scroll, and takes you back up', async () => {
    expect(screen.queryByRole('button', { name: 'Back to top' })).toBeNull();
    await scrollWindow(400);
    expect(screen.getByRole('button', { name: 'Back to top' })).toBeVisible();
    await scrollWindow(4000);
    expect(screen.getByRole('button', { name: 'Back to top' })).toBeVisible();
    await scrollWindow(100);
    expect(screen.queryByRole('button', { name: 'Back to top' })).toBeNull();
    await scrollWindow(4000);
    await userEvent.click(screen.getByRole('button', { name: 'Back to top' }));
    expect(scrollTo).toHaveBeenCalledWith(expect.objectContaining({ top: 0 }));
    expect(document.getElementById('main')).toHaveFocus();
  });
});
