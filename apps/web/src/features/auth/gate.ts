import type { Me } from '../../api/types';

/**
 * Who may see a route:
 * - guest: signed out (the landing page, login)
 * - join: signed in without a crew
 * - hello: signed in with a crew (the one-time crew welcome)
 * - member: signed in with a crew (the five tabs)
 * - admin: accounts in ADMIN_EMAILS, crew or not (the API enforces it; this only routes)
 * - terms: signed in, until the current terms are accepted. Every other signed-in route waits
 *   for that, so nobody trains with the app before agreeing to train at their own risk.
 *
 * An admin doesn't need a crew, so one without a crew lands on the backoffice instead of being
 * asked for an invite code, unless they followed an invite link. They can also open the join
 * screen themselves.
 */
export type Allow = 'guest' | 'join' | 'hello' | 'member' | 'admin' | 'terms';

const withoutCrew = (me: Me, invited: boolean) => (me.is_admin && !invited ? '/admin' : '/join');
/** A server that predates the terms step sends no flag: nothing to accept then. */
const needsTerms = (me: Me) => me.terms_accepted === false;
const home = (me: Me, invited: boolean) => (me.crew ? '/climb' : withoutCrew(me, invited));

/** Where to send the user instead, or null to render the route. */
export function gateRedirect(
  allow: Allow,
  me: Me | null,
  helloPending: boolean,
  invited = false,
): string | null {
  if (allow === 'guest') return me ? (needsTerms(me) ? '/accept' : home(me, invited)) : null;
  if (!me) return '/';
  if (allow === 'terms') return needsTerms(me) ? null : home(me, invited);
  if (needsTerms(me)) return '/accept';
  if (allow === 'admin') return me.is_admin ? null : '/climb';
  if (allow === 'join') return me.crew ? '/climb' : null;
  if (!me.crew) return withoutCrew(me, invited);
  if (allow === 'member' && helloPending) return '/hello';
  return null;
}
