import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { makeMe, mockApi, renderApp } from './renderApp';

const PENDING = makeMe({ terms_accepted: false, terms_version: '2026-12-06' });

describe('Accepting the terms', () => {
  it('comes before the app, and only an explicit tick lets you through', async () => {
    let accepted: unknown;
    mockApi({
      'GET /api/me': [200, PENDING],
      'POST /api/me/terms': (body) => {
        accepted = body;
        return [200, { ...PENDING, terms_accepted: true }];
      },
    });
    renderApp('/climb');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Before you train' }),
    ).toBeVisible();
    expect(screen.getByText(/you take on that risk yourself/)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Terms of service' })).toHaveAttribute(
      'href',
      '/terms',
    );
    const go = screen.getByRole('button', { name: 'Accept and continue' });
    expect(go).toBeDisabled();
    await userEvent.click(screen.getByRole('checkbox', { name: /I train at my own risk/ }));
    await userEvent.click(go);
    await waitFor(() => expect(accepted).toEqual({ version: '2026-12-06' }));
    await waitFor(() =>
      expect(screen.queryByRole('heading', { name: 'Before you train' })).toBeNull(),
    );
  });

  it('says so when the terms changed while the page was open', async () => {
    mockApi({
      'GET /api/me': [200, PENDING],
      'POST /api/me/terms': [409, { detail: { code: 'terms_outdated' } }],
    });
    renderApp('/accept');
    await userEvent.click(await screen.findByRole('checkbox'));
    await userEvent.click(screen.getByRole('button', { name: 'Accept and continue' }));
    expect(await screen.findByText(/The terms changed while this page was open/)).toBeVisible();
  });
});
