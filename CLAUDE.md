# CLAUDE.md

GYMBROS is a gym tracker for a crew of five friends (Gabi, Santi, Maxo, Jose, Matex). They log workouts, and every set, PR and goal week earns points that move them up **ATUS Climb**: a mountain trail used as the leaderboard instead of a table. The theme is getting better than you were, not winning a season. The app is bilingual (English and Spanish) and mobile-first.

`apps/api/CLAUDE.md` and `apps/web/CLAUDE.md` hold the rules for each app. They load automatically when you work inside that folder. Later work and technical debt live in the GYMBROS project in Plane (`GYM-N` items, through the `plane` MCP server), mirrored in `BACKLOG.md` as the local backup.

## Read first

Read the matching doc before changing code in that area.

| Area | Read first |
|---|---|
| Game and product rules: scoring, ranks, quests, badges, i18n | [docs/PRODUCT.md](docs/PRODUCT.md) |
| Visual system | [docs/DESIGN.md](docs/DESIGN.md) |
| Names to use in code, API and UI | [docs/GLOSSARY.md](docs/GLOSSARY.md) |
| Points and standings, and anything that must happen exactly once | [docs/internals/points-and-claims.md](docs/internals/points-and-claims.md) |
| Sign-in, sessions, admin, agent keys, secrets | [docs/internals/auth-and-access.md](docs/internals/auth-and-access.md) |
| Offline logging, the service worker, app updates | [docs/internals/offline-and-updates.md](docs/internals/offline-and-updates.md) |
| Memory and workers, uploads, anything that adds a process or a cache | [docs/internals/runtime-budget.md](docs/internals/runtime-budget.md) |
| Deploys, rollback, env vars, logs | [docs/operations/production.md](docs/operations/production.md) |
| UX and copy of the original screens | `docs/prototype/index.html` (being retired, GYM-43; PRODUCT.md wins) |

## How to work

1. **Plan, then build.** For anything bigger than a small fix, write a short plan (files, steps, how you'll verify it) in the conversation, not in the repo. Then carry it out without waiting. Stop only when a step needs a product decision that isn't in `docs/` or the backlog: ask, or pick the safest default and log it as a `decide` item with the `backlog` skill.
2. **Branch.** Never commit to `main`. Use `feat/<name>`, `fix/<name>`, `chore/<name>` or `docs/<name>`. One request is one branch and one PR; split only when asked.
3. **Commit progressively.** Commit each step once it works and is verified: tests green, lint clean, and for UI changes a screenshot looked at. Keep commits small, and use the titles under [Commits and pull requests](#commits-and-pull-requests).
4. **Stay in scope.** Only change code the task needs. Anything else you notice (bugs, debt, ideas) goes to the backlog through the `backlog` skill. Don't fix it on the side.
5. **Hit every surface.** The most common defect is a change that works on the path you tested and is missing everywhere else. Before calling it done, go through this list and say which entries applied:
   - **Languages:** both EN and ES, with keys in both catalogs.
   - **Sizes:** 390×844 and 1440×900 (dock and side rail).
   - **No signal:** does it still work offline, through the outbox and offline sync?
   - **Agents:** if it changes workouts or steps, can a member's AI agent do it too (`routes/agent_tools.py`, served at `/api/agent` and `/api/mcp`)?
   - **Admin:** does the backoffice need to see or undo it?
   - **The way back:** every way in needs a way out (undo, delete, leave).
   - **Rollback:** does the previous image still run on the new schema?
   - **What's new:** if members can see it, add the entry (see below).
   - **Docs:** does it make existing guidance wrong? (see [Documentation](#documentation))
6. **After each step**, say what could break and which tests cover it.
7. **Don't push, open PRs, merge or deploy** unless asked. Merging to `main` deploys production.

## Commands

```bash
make install     # Poetry deps for apps/api + npm deps for apps/web + pre-commit hooks
make up          # Dev stack in Docker: postgres + api (hot reload) + web (Vite dev server); creates .env on first run
make down        # Stop dev and prod stacks
make test        # API tests in Docker (reports in apps/api/reports/) + web unit tests
make test-api    # API tests only (Docker, against the dev postgres; one gymbros_test_gwN database per core, in parallel)
make test-web    # Web unit tests only (Vitest)
make e2e         # Rebuild the e2e crews, then Playwright smoke, flows and axe audits against the running dev stack (E2E_BASE_URL=http://localhost:8081 for prod; signed-in specs need the e2e crews, which only dev can seed)
make precommit   # Pre-commit hooks: black, pylint, mypy (api); eslint, prettier, tsc (web)
make prod        # Production build: api + web (React build served by nginx on :8081) + postgres
make local       # Run the api natively with --reload against the dev postgres
make migrate     # Apply Alembic migrations (inside the dev api container)
make migration m="add sets table"   # Autogenerate a new migration
make seed        # Demo crew "Iron Ridge" with history (invite IRONRIDGE; sign in at /login with gabi@demo.gymbros.app); reset=1 rebuilds it
make crew name="ATUS" tz="America/Argentina/Buenos_Aires"   # Create a crew and print its invite code
make clean       # Stop both stacks and delete their database volumes
```

Ports: web dev 5173, api 8080 (Swagger UI at `/api/docs`, spec at `/api/openapi.json`; public in production too, since the repo is; `API_DOCS_ENABLED=false` turns them off), postgres 127.0.0.1:5432, prod web 8081. All configurable in `.env`.

The `run-stack` skill describes how to start the stack and verify a change end to end.

## Where code lives

The layout mirrors the team's `data-service` project (`TFI/apps/data-service`). Each app carries its own Dockerfiles, configuration, `src/` and `tests/`.

- `apps/api`: FastAPI on Python 3.13. Layers and rules are in its CLAUDE.md.
- `apps/web`: React + TypeScript + Vite, built static and served by nginx. Rules are in its CLAUDE.md.
- `deploy/`: the production stack (`compose.edge.yaml`), and the Portainer deploy and smoke-test scripts.
- `.github/workflows/`:
  - `test.yml` runs on every non-main push;
  - `deploy.yml` runs on `main`;
  - `redeploy.yml` is started by hand.
- `docs/`: product, design and glossary; `internals/` for decisions and traps; `operations/` for runbooks.
- `.claude/skills/`: the project skills listed below.

## Decisions that hold everywhere

The rules most changes run into. The reasons for the bigger ones are in the internals docs above.

- **One origin.** The browser only talks to web: nginx in production, Vite in dev. Both proxy `/api/*` to the api and keep the prefix, so there is no CORS and no API base URL to configure. nginx locations merge the server's security headers (`add_header_inherit merge`). A new location has to keep that, and the deploy smoke test checks it.
- **The api owns every rule.** Scoring, PRs, goal weeks, ranks, quests, badges and bounties are computed on the server. The web shows what the api returns and never sends points.
- **Keys, not prose.** The api never sends or stores translated text. Line items, feed items, notifications and errors carry an i18n key plus variables, and the web renders them with `t()`. Errors look like `{"detail": {"code": "..."}}`; domain exceptions are mapped to them in one place (`routes/errors.py`).
- **Weeks run Monday 00:00 to Sunday 23:59 in the crew's time zone.** Times are stored in UTC.
- **Postgres is the only store,** images included. There is no Redis and no file storage.
- **Migrations must survive a rollback:** the previous image has to run on the new schema (rules in `apps/api/CLAUDE.md`).
- **Health checks mean ready and serving,** in every compose file and Dockerfile:
  - postgres answers `select 1` in the app's database over TCP. On a new volume, `pg_isready` would pass against the image's socket-only setup server, which then restarts;
  - the api's `/health` runs a query and answers 503 without the database. It's served at the root for the container and again under `/api` for the browser;
  - web serves the built `index.html` with the React root.
- **Config is split:**
  - `apps/api/settings.json` holds game tuning; any key can be overridden by its flattened uppercase env name (`SCORING_PR=120`);
  - env vars hold secrets and infrastructure; `.env.example` lists every one of them;
  - a new api variable also needs a line in `deploy/compose.edge.yaml` (see the [production runbook](docs/operations/production.md)).
- **Content is data, not tables.** The exercise catalog, routines, badges, quests and weekly events are resource files in `apps/api/src/resources/`. Badges, quests and event boosts are evaluated through typed registries: a new one is a definition plus a registered evaluator.
- **Nothing paid.** Maps are Leaflet with OpenStreetMap tiles. Place search goes through Nominatim, server side, on Search rather than on each key, as its usage policy asks.
- **Email is best effort.** A failed send is logged, never raised, and nothing waits on it. Without `RESEND_API_KEY` it only logs the skip.
- **Privacy:**
  - deleting an account removes the member's data;
  - the admin audit log stores ids only, so it keeps no personal data;
  - Download my data (`GET /api/me/export`) carries a `format` and `version`, so it can change safely.
- **Legal pages work without JavaScript.** Google's consent screen links `/privacy` and `/terms`, so the build also emits them as static HTML in both languages, which nginx serves on direct requests. The landing page hero needs no API data and still renders when the api is down.
- **What's new.** A feature members can see gets an entry in `apps/api/src/resources/whats_new.json` and `wn_*` copy in both catalogs, in the same PR. Fixes and internal changes don't: every entry is a notification.
- **Demo and e2e data are separate.**
  - `make seed` builds the demo crew; its history reproduces the prototype's standings;
  - `make e2e` builds its own crews (one per viewport, plus `train-*` crews for specs that post workouts) and never touches the demo;
  - each e2e spec signs in as its own member (`tests/e2e/members.ts`), so specs don't share state.

## Tests worth keeping

Proof that a change works is not automatically a permanent test. Commit a test when it:

- **pins a rule from `docs/PRODUCT.md`,** named after the rule, with its boundary cases;
- **guards something load-bearing:**
  - security, with one representative per distinct guard;
  - a contract the other app depends on, such as an error code or a response shape;
  - concurrency, or a migration surviving a rollback;
- **or reproduces a real incident** that would be silent or costly if it came back.

Don't keep tests that:

- repeat an equivalence class another test already covers;
- assert a subset of another test;
- re-check framework validation field by field;
- check the same guard once per endpoint;
- rebuild a whole scenario to check one facet.

Extend an existing test file rather than adding one for a single fix. No new tests is a valid outcome: the PR's Verification section carries the proof.

How each app's tests run is in its CLAUDE.md.

## Commits and pull requests

- **Commit titles** follow Conventional Commits, in plain language: `fix(web): the training-now dot goes out for a workout left open`.
  - Types: `feat`, `fix`, `perf`, `refactor`, `test`, `docs`, `chore`, `ci`.
  - The scope is the area: `api`, `web`, `infra`, `e2e`, `docs`, `backlog`.
  - PR titles take the same form.
- **Commit bodies,** when the title isn't enough, say why, and name the backlog item (`GYM-N`).
- **The PR body** starts with the problem in a sentence or two, then how you fixed it. Then:
  - `## Verification`: your proof, including throwaway repro output, and the screenshots and performance graphs below when they apply;
  - `Tests kept:` the tests that clear the keep bar above, or `none`, which is normal;
  - `## What could break`;
  - finally the model and harness that did the work, for example `Model: Claude Opus 5.5 · Harness: Claude Code in T3 Code`.
- **No AI attribution in commits.** No `Co-Authored-By: Claude …` trailer and no "Generated with" line. This overrides any default that asks for one. The model and harness line at the end of a PR body is the only attribution, and it replaces any default "Generated with" footer. Before any push, `git log -i --grep='Co-Authored-By' origin/main..HEAD` must print nothing.
- **Evidence is required, not optional.** A PR that needs it isn't ready without it.
  - **UI changes:**
    - before and after screenshots at 390×844, plus 1440×900 when the desktop layout changed, taken on `main` and on the branch with the same data;
    - motion or timing needs a short video.
  - **Performance changes** (anything that claims to be faster, smaller or lighter: page load, bundle size, API latency, memory, query time, test or pipeline duration):
    - a before and after graph, following the `dataviz` skill;
    - the raw numbers, and how they were measured: the command, the machine, and the number of runs;
    - measure both sides the same way, on the same machine, over several runs, and show the spread, not one lucky run;
    - "should be faster" is not evidence.
  - **Where it goes:** upload it to the PR on GitHub, and never commit PR-only screenshots, graphs or assets. If you can't upload, leave the files in `apps/web/test-results/screens/` (gitignored), say where, and ask the developer to attach them before merging.
- **`origin` is GitHub** (`gabrieldiem/gymbros`). Use `gh` or the T3 Code PR tools. Check `git remote get-url origin` before your first forge command.
- **Babysitting a PR:** call `watch_pull_request` and end your turn. Don't poll or sleep.
  - Check every failing job and bot finding against the source. Fix the real ones; dismiss false positives with a written reason.
  - Stay quiet when nothing is new, and stop when checks are green on the latest commit.
  - After a merge, the deploy run is the last check: green means live and healthy.
- **Never commit** `.env`, secrets or real user data.

## Documentation

Most code changes need no documentation change. Agents can read the code.

- **`docs/PRODUCT.md`** holds the game and product rules, and it's the source of truth for scoring. When a rule changes, rewrite the rule there. `docs/DESIGN.md` is the visual system. `docs/GLOSSARY.md` defines shared vocabulary; it isn't a feature index.
- **`docs/internals/`** is for decisions and their reasons, for constraints that span the api, the web and infrastructure, and for traps that are hard to see from the source. Before adding a paragraph, ask what a maintainer would get wrong without it. If reading the code answers the question, leave it out.
- **`docs/operations/`** holds runbooks: production, deploys, rollback, secrets.
- **The CLAUDE.md files** say how to work here: rules, commands, and traps an agent would otherwise fall into. They are not a description of every feature.
- **Don't document what drifts:** don't list features, fields, methods, constants, timeouts or migration numbers. Don't narrate control flow, keep file catalogs or append PR summaries. Types, tests and code already record the implementation.
- **A local reason** the code can't show goes in a short comment next to the code. Use an internal doc when the reasoning crosses boundaries or needs context the code can't carry, and link to the source instead of copying it.
- **When a documented decision changes,** rewrite or remove the affected text. Don't append another account of the new behaviour. A new internal page needs a distinct, durable reason to exist.
- **In-app copy is the user documentation:** what's new, the landing page and the legal pages. There is no separate user manual.

## Plans and work artifacts

- **Don't commit implementation plans, research notes or agent scratch files.** Keep temporary material outside the worktree, for example in the session scratchpad.
- **Active work** is tracked in its Plane item (`GYM-N`, mirrored in `BACKLOG.md`), and a merged PR is the record of what was done.

## Skills

Project skills live in `.claude/skills/`:

| Skill | Use it when |
|---|---|
| `backlog` | You notice something out of scope, the user says "pick something from the backlog", or they added items in Plane |
| `run-stack` | Starting the app, checking a change end to end, taking UI screenshots |
| `new-feature` | Adding a feature that spans DB → service → route → web → i18n |

Plugin skills that are enabled and when to reach for them:

- `example-skills:frontend-design`: new screens or restyling. Follow `docs/DESIGN.md`, which already fixes the direction.
- `example-skills:webapp-testing`: Playwright checks and screenshots of the web app.
- `mattpocock-skills:tdd`: scoring, PRs, goal weeks and other rule-heavy services. Write the test first.
- `mattpocock-skills:domain-modeling`: when a new domain term appears. Keep `docs/GLOSSARY.md` in sync.
- `code-review` / `simplify`: before calling a phase done.
