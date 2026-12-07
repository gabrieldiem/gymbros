# Production

How GYMBROS runs in production, how a change gets there, and what to do when it goes wrong.

## Where it runs

- **Site:** https://gymbros.gabrieldiem.com.
- **Stack:** the Portainer stack `gymbros` (postgres + api + web from [`deploy/compose.edge.yaml`](../../deploy/compose.edge.yaml)), on an AWS Lightsail box in São Paulo.
- **TLS:** Caddy terminates it on the host and forwards to web on `127.0.0.1:8090`.
- **Logs:** Portainer or Dozzle. Both access logs hide the query string on the paths that carry secrets (see [auth-and-access.md](../internals/auth-and-access.md)).
- **Sizing:** why the stack is as small as it is is in [runtime-budget.md](../internals/runtime-budget.md).

## How a change gets there

Merging to `main` is a deploy. `deploy.yml` runs, in order:

1. **The tests** (`test.yml`), the same six jobs as on a branch.
2. **Images:** each one is built, Trivy-scanned and pushed to `registry.gabrieldiem.com` as `gymbros-{api,web}:<sha>`.
3. **`smoke`:** `deploy/smoke-test.sh` starts `compose.edge.yaml` with the new images on a throwaway database. It checks:
   - health;
   - the security headers;
   - that no secret reaches the access logs.
4. **`deploy`:** `deploy/portainer-deploy.sh <sha>`:
   - checks that Portainer has every required variable;
   - sends the stack with `IMAGE_TAG=<sha>`;
   - waits for the containers to be healthy on that tag;
   - checks `/api/health`.

A green run means the new version is live and healthy. After merging, check that run, then `curl -s https://gymbros.gabrieldiem.com/api/health`.

**The latest merge wins.** A new push to `main` cancels the run in progress and any waiting one. The exception is a `deploy` job that has already started: it finishes first, because cancelling a Portainer update could take the site down (`prod-deploy` concurrency group).

## When a deploy fails

- **Before production is touched** (tests, images or smoke fail): nothing changed and the site stays up.
- **Portainer fails before replacing the containers:** they're left alone.
- **Portainer fails after replacing them:** the script restores the previous stack file and tag, and checks them. This is tested against a fake Portainer in `deploy/test_portainer_deploy.py`.
- **The database may already be migrated.** The previous api image starts even when the database is ahead of it, which is why migrations must survive a rollback (rules in [`apps/api/CLAUDE.md`](../../apps/api/CLAUDE.md)).

To roll back by hand, or to apply changed environment variables, run the **Redeploy** workflow (`redeploy.yml`) with an existing image tag. It takes turns with deploys in the same concurrency group.

## Configuration and secrets

- **Where they live:** env vars and secrets are set in Portainer (Stacks → gymbros → Environment variables) and interpolated into `compose.edge.yaml`. Never commit values.
- **Adding a variable:**
  1. add it to `.env.example`;
  2. add a `NAME: ${NAME}` line under the api service in `compose.edge.yaml`;
  3. set it in Portainer before the deploy that needs it.
- **Required:** the deploy script fails before touching production if Portainer is missing a required variable. `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` must be set.
- **`SESSION_SECRET` is permanent.** Rotating it signs everyone out and breaks every agent key and every unsubscribe link already sent.
- **Game tuning** is in `apps/api/settings.json`. Any key can be overridden by its flattened uppercase name (`SCORING_PR=120`), with no code change.
- **GitHub `prod` environment:**
  - secrets: `REGISTRY_CI_PASSWORD`, `PORTAINER_API_KEY`;
  - variables: `PORTAINER_URL`, `PORTAINER_STACK_ID`, `PORTAINER_ENDPOINT_ID`.

## Checking a production build locally

`make prod` builds both images and serves the built app through nginx on http://localhost:8081, with its own Postgres.
