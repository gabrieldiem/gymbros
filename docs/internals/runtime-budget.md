# Runtime budget

Production shares a 2 GB box with other stacks, so this stack is sized to about 100 MB idle (measured 2026-11-22). The values live in [`deploy/compose.edge.yaml`](../../deploy/compose.edge.yaml) and the Dockerfiles. This page explains why they are what they are, and what quietly depends on them.

## The choices

- **One uvicorn worker** (`WEB_CONCURRENCY=1`). Each extra worker costs about 110 MB, plus about 45 MB for a supervisor. Load-tested on 1 CPU and 256 MB, one worker serves about 370 requests a second, CPU-bound. An open screen polls about 0.2 times a second, so throughput isn't the limit.
- **A small database footprint:**
  - a connection pool of `DB_POOL_SIZE` 4 + `DB_MAX_OVERFLOW` 4;
  - Postgres with `shared_buffers` 32 MB, `max_connections` 20 and one I/O worker;
  - `MALLOC_ARENA_MAX=2`;
  - one nginx worker;
  - memory caps of 256, 256 and 64 MB (postgres, api, web).
- **Heavy imports load only when used.** Alembic and Pillow are imported when needed, not at start.
- **Slim, not Alpine, for the api.** Alpine was measured and saves only about 3 MB.
- **Images live in Postgres** (avatars, workout and comment photos). There is no file storage in the stack.
- **Polling, not a push channel.** Polling keeps no connection open per screen.
- **`/api/mcp` is hand-written.** It's stateless Streamable HTTP: one JSON-RPC message per POST, JSON answers, no sessions and no SDK.

## What depends on one worker

These are correct only because there is a single api process. Adding workers means moving them to Postgres first:

- **The agent-key rate limit** (`services/rate_limit.py`) counts in memory.
- **The Nominatim client** keeps its one-request-a-second limit and its cache in memory. That limit is Nominatim's usage policy, not a choice of ours.

The email digest loop also runs in every worker, but it's already safe with several: each send is claimed in `digest_sends` (see [points-and-claims.md](points-and-claims.md)).

## Uploads are bounded before they're decoded

Decoding an image takes about 14 MB per megapixel. One big upload, or three at once, could get the api OOM-killed. So `clean_upload` in `services/images.py`:

- refuses anything over 4 MP;
- decodes one image at a time, off the event loop.

A workout photo is at most 2 MB, and nginx allows 3 MB under `/api`.
