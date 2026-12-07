import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { makeMe, mockApi, renderApp } from './renderApp';

const openMenu = async () => {
  await userEvent.click(await screen.findByRole('button', { name: /^Your profile/ }));
  return screen.findByRole('menu');
};

describe('Feedback', () => {
  it('sends what you wrote, and thanks you', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'POST /api/feedback': [201, null],
    });
    renderApp('/climb');
    const menu = within(await openMenu());
    await userEvent.click(menu.getByRole('menuitem', { name: 'Send feedback' }));
    const sheet = within(await screen.findByRole('dialog', { name: 'Send feedback' }));
    expect(sheet.getByRole('button', { name: 'Send' })).toBeDisabled();
    await userEvent.click(sheet.getByRole('button', { name: 'Bug' }));
    await userEvent.type(sheet.getByLabelText('What’s on your mind?'), 'The map is slow');
    await userEvent.click(sheet.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText('Thanks. We got it.')).toBeVisible();
    const call = fetchMock.mock.calls.find(([url]) => url === '/api/feedback');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ kind: 'bug', body: 'The map is slow' });
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });
});

describe('Unsubscribing from an email', () => {
  it('asks first, because mail apps open links on their own', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [401, { detail: { code: 'not_authenticated' } }],
      'POST /api/email/unsubscribe?u=u1&t=abc': [204, null],
    });
    renderApp('/unsubscribe?u=u1&t=abc');
    const stop = await screen.findByRole('button', { name: 'Stop them' });
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false);
    await userEvent.click(stop);
    expect(await screen.findByText(/You won’t get these emails any more/)).toBeVisible();
  });

  it('says so when the link is bad', async () => {
    mockApi({
      'GET /api/me': [401, { detail: { code: 'not_authenticated' } }],
      'POST /api/email/unsubscribe?u=u1&t=bad': [401, { detail: { code: 'not_authenticated' } }],
    });
    renderApp('/unsubscribe?u=u1&t=bad');
    await userEvent.click(await screen.findByRole('button', { name: 'Stop them' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/That link didn’t work/);
  });
});

describe('Your gyms in settings', () => {
  const openSettings = async () => {
    renderApp('/me/settings/gyms');
    return within(await screen.findByRole('region', { name: 'Profile and settings' }));
  };

  it('makes another the default and removes one', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'GET /api/me/gyms': [
        200,
        [
          { id: 'g1', name: 'Smart Fit', is_default: true },
          { id: 'g2', name: 'Home', is_default: false },
        ],
      ],
      'PATCH /api/me/gyms/g2': [200, { id: 'g2', name: 'Home', is_default: true }],
      'DELETE /api/me/gyms/g1': [204, null],
    });
    const sheet = await openSettings();
    await userEvent.click(await sheet.findByRole('radio', { name: 'Make Home your default' }));
    await userEvent.click(sheet.getByRole('button', { name: 'Remove Smart Fit' }));
    await waitFor(() => {
      const calls = fetchMock.mock.calls.map(
        ([url, init]) => `${init?.method ?? 'GET'} ${String(url)}`,
      );
      expect(calls).toContain('PATCH /api/me/gyms/g2');
      expect(calls).toContain('DELETE /api/me/gyms/g1');
    });
  });

  it('opens a gym on the map from its row', async () => {
    mockApi({
      'GET /api/me': [200, makeMe()],
      'GET /api/me/gyms': [
        200,
        [{ id: 'g1', name: 'Smart Fit', is_default: true, location: { lat: -34.5, lon: -58.4 } }],
      ],
    });
    const sheet = await openSettings();
    const link = await sheet.findByRole('link', { name: 'Open Smart Fit in Google Maps' });
    expect(link).toHaveAttribute(
      'href',
      'https://www.google.com/maps/search/?api=1&query=-34.5,-58.4',
    );
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });
});

describe('Profile menu', () => {
  it('opens from the avatar, which shows your initials, and shows who you are', async () => {
    mockApi({ 'GET /api/me': [200, makeMe({ initials: 'GD' })] });
    renderApp('/climb');
    const avatar = await screen.findByRole('button', { name: /Your profile/ });
    expect(avatar).toHaveAttribute('aria-haspopup', 'menu');
    expect(avatar).toHaveTextContent('GD');
    const menu = within(await openMenu());
    expect(menu.getByText('Gabi')).toBeVisible();
    expect(menu.getByText('gabi@example.com')).toBeVisible();
    expect(menu.getAllByRole('menuitem').map((item) => item.textContent)).toEqual([
      'Your profile',
      'Achievements',
      'What’s new',
      'Profile and settings',
      'Send feedback',
      'Invite friends',
      'Log out',
    ]);
  });

  it('logs out from the menu', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'POST /api/auth/logout': [204, null],
    });
    renderApp('/climb');
    const menu = within(await openMenu());
    await userEvent.click(menu.getByRole('menuitem', { name: 'Log out' }));
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Climb with your crew.' }),
    ).toBeVisible();
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/auth/logout',
        expect.objectContaining({ method: 'POST' }),
      ),
    );
  });

  it('moves with the arrow keys, wrapping, and closes with Escape or a click elsewhere', async () => {
    mockApi({ 'GET /api/me': [200, makeMe()] });
    renderApp('/climb');
    await openMenu();
    expect(screen.getByRole('menuitem', { name: 'Your profile' })).toHaveFocus();
    await userEvent.keyboard('{ArrowDown}');
    expect(screen.getByRole('menuitem', { name: 'Achievements' })).toHaveFocus();
    await userEvent.keyboard('{ArrowUp}{ArrowUp}');
    expect(screen.getByRole('menuitem', { name: 'Log out' })).toHaveFocus();
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('menu')).toBeNull();
    expect(screen.getByRole('button', { name: /^Your profile/ })).toHaveFocus();
    await openMenu();
    await userEvent.click(document.body);
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull());
  });

  it('renames you and picks a color on the Profile page', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'PATCH /api/me': (body) => [200, makeMe(body as object)],
    });
    renderApp('/me/settings/profile');
    const dialog = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    const name = dialog.getByLabelText(/Your name/);
    expect(dialog.getByRole('button', { name: 'Save' })).toBeDisabled();
    await userEvent.clear(name);
    await userEvent.type(name, 'Gabo');
    await userEvent.click(dialog.getByRole('button', { name: 'Save' }));
    await dialog.findByDisplayValue('Gabo');
    await userEvent.click(dialog.getByRole('button', { name: 'Blue' }));
    const bodies = fetchMock.mock.calls
      .filter(([, init]) => init?.method === 'PATCH')
      .map(([, init]) => JSON.parse(String(init?.body)) as unknown);
    expect(bodies).toEqual([{ display_name: 'Gabo' }, { color: 'cyan' }]);
  });

  it('takes any two characters, counting an emoji as one', async () => {
    const fetchMock = mockApi({
      'GET /api/me': [200, makeMe()],
      'PATCH /api/me': (body) => [200, makeMe(body as object)],
    });
    renderApp('/me/settings/profile');
    const dialog = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    const field = dialog.getByLabelText(/Your two characters/);
    fireEvent.change(field, { target: { value: '👨‍👩‍👧‍👦🔥💪' } });
    expect(field).toHaveValue('👨‍👩‍👧‍👦🔥');
    await userEvent.click(dialog.getByRole('button', { name: 'Save' }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
      expect(JSON.parse(String(call?.[1]?.body))).toEqual({ initials: '👨‍👩‍👧‍👦🔥' });
    });
  });

  it('opens Profile and settings as a page, on Profile, with every section', async () => {
    mockApi({ 'GET /api/me': [200, makeMe()] });
    renderApp('/climb');
    const menu = within(await openMenu());
    await userEvent.click(menu.getByRole('menuitem', { name: 'Profile and settings' }));
    const page = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    expect(page.getByRole('heading', { level: 2, name: 'Profile' })).toBeVisible();
    expect(page.getByText('How your crew sees you')).toBeVisible();
    const sections = within(page.getByRole('navigation', { name: 'Settings sections' }));
    expect(sections.getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Profile',
      'Gyms',
      'App',
      'Your data',
      'Account',
    ]);
    expect(sections.getByRole('link', { name: 'Profile' })).toHaveAttribute('aria-current', 'page');
    await userEvent.click(sections.getByRole('link', { name: 'Your data' }));
    // A new page each time, so the region is found again.
    const data = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    const download = await data.findByRole('link', { name: 'Download my data' });
    expect(download).toHaveAttribute('href', '/api/me/export');
    expect(download).toHaveAttribute('download');
    await userEvent.click(
      within(data.getByRole('navigation', { name: 'Settings sections' })).getByRole('link', {
        name: 'Account',
      }),
    );
    const account = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    expect(await account.findByRole('heading', { level: 2, name: 'Account' })).toBeVisible();
    expect(account.getByText('Signed in as gabi@example.com')).toBeVisible();
    expect(account.getByRole('link', { name: 'Privacy policy' })).toHaveAttribute(
      'href',
      '/privacy',
    );
    expect(account.getByRole('link', { name: 'Terms of service' })).toHaveAttribute(
      'href',
      '/terms',
    );
  });

  it('sends an unknown section to Profile', async () => {
    mockApi({ 'GET /api/me': [200, makeMe()] });
    renderApp('/me/settings/nope');
    const page = within(await screen.findByRole('region', { name: 'Profile and settings' }));
    expect(page.getByRole('heading', { level: 2, name: 'Profile' })).toBeVisible();
  });

  it('shows an uploaded picture instead of your characters', async () => {
    mockApi({ 'GET /api/me': [200, makeMe({ avatar_url: '/api/avatars/u1?v=1' })] });
    renderApp('/climb');
    await screen.findByRole('button', { name: /^Your profile/ });
    const trigger = screen.getByRole('button', { name: /^Your profile/ });
    expect(trigger.querySelector('img')).toHaveAttribute('src', '/api/avatars/u1?v=1');
  });
});
