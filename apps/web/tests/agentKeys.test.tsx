import { QueryClient } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { AgentKeysSection } from '../src/features/me/AgentKeysSection';
import { setupSnippet } from '../src/features/me/agentSetup';
import { Providers } from '../src/Providers';
import { mockApi } from './renderApp';

const KEY = {
  id: 'k1',
  name: 'Claude',
  hint: 'Wx9z',
  can_write: true,
  created_at: '2026-12-06T10:00:00Z',
  last_used_at: null,
  expires_at: '2027-03-06T10:00:00Z',
};
const TOKEN = 'gbk_abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGH';

function renderSection() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <Providers client={client}>
      <MemoryRouter>
        <AgentKeysSection />
      </MemoryRouter>
    </Providers>,
  );
}

describe('AI agent keys', () => {
  it('makes a key, shows it once with how to connect an agent, then lists it', async () => {
    let sent: unknown;
    let keys: unknown[] = [];
    mockApi({
      'GET /api/me/api-keys': () => [200, keys],
      'POST /api/me/api-keys': (body) => {
        sent = body;
        keys = [KEY];
        return [201, { ...KEY, token: TOKEN }];
      },
    });
    const writeText = vi.fn(async () => {});
    Object.assign(navigator, { clipboard: { writeText } });
    renderSection();
    await userEvent.click(await screen.findByRole('button', { name: 'New key' }));
    await userEvent.type(screen.getByLabelText('Name'), 'Claude');
    await userEvent.click(screen.getByRole('button', { name: '1 year' }));
    await userEvent.click(screen.getByRole('button', { name: 'Make key' }));
    await waitFor(() =>
      expect(sent).toEqual({ name: 'Claude', can_write: true, expires_in_days: 365 }),
    );
    expect(await screen.findByText(TOKEN)).toBeVisible();
    expect(screen.getByText(/claude mcp add --transport http gymbros/)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Copy key' }));
    expect(writeText).toHaveBeenCalledWith(TOKEN);
    await userEvent.click(screen.getByRole('button', { name: 'Gemini CLI' }));
    expect(screen.getByText(/"httpUrl"/)).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(screen.queryByText(TOKEN)).toBeNull();
    const row = (await screen.findByText('Claude')).closest('li');
    if (!row) throw new Error('the key is listed');
    expect(within(row).getByText(/Read and write · …Wx9z/)).toBeVisible();
    expect(within(row).getByText(/Never used/)).toBeVisible();
  });

  it('revokes a key only after confirming', async () => {
    let revoked = false;
    mockApi({
      'GET /api/me/api-keys': () => [200, revoked ? [] : [KEY]],
      'DELETE /api/me/api-keys/k1': () => {
        revoked = true;
        return [204, null];
      },
    });
    renderSection();
    await userEvent.click(await screen.findByRole('button', { name: 'Revoke Claude' }));
    expect(screen.getByText(/lose access straight away/)).toBeVisible();
    expect(revoked).toBe(false);
    await userEvent.click(screen.getByRole('button', { name: 'Revoke' }));
    await waitFor(() => expect(screen.queryByText('Claude')).toBeNull());
    expect(revoked).toBe(true);
  });

  it('says when there are too many keys', async () => {
    mockApi({
      'GET /api/me/api-keys': [200, []],
      'POST /api/me/api-keys': [409, { detail: { code: 'too_many_api_keys' } }],
    });
    renderSection();
    await userEvent.click(await screen.findByRole('button', { name: 'New key' }));
    await userEvent.type(screen.getByLabelText('Name'), 'One more');
    await userEvent.click(screen.getByRole('button', { name: 'Make key' }));
    expect(await screen.findByText(/You already have 10 keys/)).toBeVisible();
  });
});

describe('Agent setup snippets', () => {
  const origin = 'https://gymbros.example';

  it('point every agent at the MCP endpoint with the key', () => {
    expect(setupSnippet('claude', origin, TOKEN)).toBe(
      `claude mcp add --transport http gymbros ${origin}/api/mcp --header "Authorization: Bearer ${TOKEN}"`,
    );
    const gemini = JSON.parse(setupSnippet('gemini', origin, TOKEN));
    expect(gemini.mcpServers.gymbros).toEqual({
      httpUrl: `${origin}/api/mcp`,
      headers: { Authorization: `Bearer ${TOKEN}` },
    });
    const codex = setupSnippet('codex', origin, TOKEN);
    expect(codex).toContain(`url = "${origin}/api/mcp"`);
    expect(codex).toContain(`export GYMBROS_API_KEY="${TOKEN}"`);
    expect(setupSnippet('http', origin, TOKEN)).toContain(`${origin}/api/agent/me`);
  });
});
