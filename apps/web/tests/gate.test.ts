import { describe, expect, it } from 'vitest';

import { gateRedirect, type Allow } from '../src/features/auth/gate';
import { makeMe } from './renderApp';

const member = makeMe();
const noCrew = makeMe({ crew: null });

describe('gateRedirect', () => {
  it('asks for the terms before anything else once signed in', () => {
    const pending = makeMe({ terms_accepted: false });
    for (const allow of ['guest', 'join', 'hello', 'member', 'admin'] as const) {
      expect(gateRedirect(allow, pending, false)).toBe('/accept');
      expect(gateRedirect(allow, makeMe({ terms_accepted: false, crew: null }), false)).toBe(
        '/accept',
      );
    }
    expect(gateRedirect('terms', pending, false)).toBeNull();
  });

  it('leaves the terms step once they are accepted, for wherever comes next', () => {
    expect(gateRedirect('terms', makeMe({ terms_accepted: true }), false)).toBe('/climb');
    expect(gateRedirect('terms', makeMe({ terms_accepted: true, crew: null }), false)).toBe(
      '/join',
    );
    expect(gateRedirect('terms', null, false)).toBe('/');
  });

  it('asks nothing of a server that predates the terms step', () => {
    expect(gateRedirect('member', makeMe(), false)).toBeNull();
    expect(gateRedirect('terms', makeMe(), false)).toBe('/climb');
  });

  it('takes an invited admin to the join screen, not the backoffice', () => {
    const admin = makeMe({ is_admin: true, crew: null });
    expect(gateRedirect('member', admin, false, true)).toBe('/join');
    expect(gateRedirect('guest', admin, false, true)).toBe('/join');
    expect(gateRedirect('member', admin, false, false)).toBe('/admin');
  });

  it.each<[Allow, ReturnType<typeof makeMe> | null, boolean, string | null]>([
    ['guest', null, false, null],
    ['guest', makeMe({ is_admin: true, crew: null }), false, '/admin'],
    ['guest', makeMe({ is_admin: true }), false, '/climb'],
    ['member', makeMe({ is_admin: true, crew: null }), false, '/admin'],
    ['hello', makeMe({ is_admin: true, crew: null }), false, '/admin'],
    ['member', makeMe({ is_admin: true }), false, null],
    ['join', makeMe({ is_admin: true, crew: null }), false, null],
    ['admin', null, false, '/'],
    ['admin', member, false, '/climb'],
    ['admin', makeMe({ is_admin: true }), false, null],
    ['admin', makeMe({ is_admin: true, crew: null }), false, null],
    ['guest', member, false, '/climb'],
    ['guest', noCrew, false, '/join'],
    ['join', null, false, '/'],
    ['join', noCrew, false, null],
    ['join', member, false, '/climb'],
    ['hello', null, false, '/'],
    ['hello', noCrew, false, '/join'],
    ['hello', member, true, null],
    ['member', null, false, '/'],
    ['member', noCrew, false, '/join'],
    ['member', member, false, null],
    ['member', member, true, '/hello'],
  ])('%s with %o (hello pending: %s) → %s', (allow, me, pending, expected) => {
    expect(gateRedirect(allow, me, pending)).toBe(expected);
  });
});
