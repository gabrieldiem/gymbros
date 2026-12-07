# Auth and access

Who can call what, and the traps around secrets. The code is in [`routes/auth.py`](../../apps/api/src/routes/auth.py), [`dependencies.py`](../../apps/api/src/dependencies.py) and the `services/` it wires up.

## Google is the only way in

There are no passwords. `users.password_hash` is unused and nullable until a later migration drops it (GYM-59).

- **The sign-in attempt** (state, nonce, PKCE verifier, language) lives in a one-time `gymbros_oauth` cookie, not in the database.
- **Finding the account:** by `users.google_sub`, else by linking the verified email, else creating a new one. Linking by email only accepts addresses Google says are verified.
- **Failures** redirect to `/login?auth_error=google`. They never show a raw error page.

`POST /api/auth/dev-login` signs in by email alone, for demo and e2e accounts. It answers 404 unless `DEV_LOGIN_ENABLED`, and production refuses to start with it on.

## Sessions are tokens the database can't replay

The cookie holds a random token. The `auth_sessions` table holds only its HMAC with `SESSION_SECRET`, so a database dump doesn't hand out live sessions. The same token works as `Authorization: Bearer` (for Swagger and curl), and the header wins when both are sent.

**`SESSION_SECRET` keys three things:** sessions, agent API keys and the signed unsubscribe links in emails already sent. Rotating it signs everyone out, breaks every agent key and breaks every old unsubscribe link. Treat it as permanent.

## Secrets in query strings stay out of logs

Google's code and state, and the signed unsubscribe link, arrive in a query string. Both access logs hide the query on those paths: uvicorn through `access_log.py`, nginx through its `hide_secrets` format. The deploy smoke test checks it. **A new route that takes a secret in its query has to be added to both, and to the smoke test.**

## Terms come before everything

A signed-in account accepts the current `legal.terms_version` on `/accept` before any other route. Bumping the version asks everyone again. An api older than the gate sends no flag, and the web counts a missing flag as accepted, so a rollback doesn't lock people out.

## Authorization happens at the route

- **Crew data:** a member only reads and writes their own crew, and the route checks it.
- **Admin:** `get_current_admin` guards every `/api/admin/*` route, from the `ADMIN_EMAILS` env var. The web's admin gate only decides what to show. A test walks every admin route in the OpenAPI spec, so a new one can't miss the guard.

## Agent keys are a separate door

Personal API keys (`gbk_…`) open only `/api/agent/*` and `/api/mcp`, through their own Bearer scheme (`get_agent_access`). A key never opens the rest of the API, and a session never opens these. That's why a key can't create keys: making one needs a session.

Keys are stored as an HMAC, like sessions. Revoking a key deletes its row, so the next request is refused. Each key is rate-limited in memory, which is only correct with one worker (see [runtime-budget.md](runtime-budget.md)). `/api/mcp` refuses requests from a foreign `Origin`.

## Nothing from the client is trusted as-is

- **Uploads** are recognized by their bytes, never by the content type the client sends. They are rebuilt from their pixels, which drops every bit of metadata (`services/images.py`).
- **Pasted map links** are followed one hop at a time, and only to maps hosts (`clients/map_link_client.py`), so a link can't make the server fetch anything else.
- **Email previews** in the backoffice render admin-written HTML inside an iframe with `sandbox=""` (`features/admin/EmailComposer.tsx`). Keep the sandbox empty: the preview must never run script or reach the app's origin.
