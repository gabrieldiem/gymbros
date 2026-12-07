# Backlog

Work that matters but isn't the current task. The source of truth is the **GYMBROS** project in Plane (workspace `gabrieldiem`, items `GYM-N`); this file is the local backup and mirrors it. The `backlog` skill (`.claude/skills/backlog/SKILL.md`) describes how to add, triage, pick up and close items.

Format: ``- [ ] `GYM-N` **Short title** (area, size S/M/L): why it matters / what done looks like. _Added YYYY-MM-DD_``

## Decide

Product or technical decisions that are still open. If one blocks work, pick the safest default, note it here, and continue.

- [ ] `GYM-6` **Spanish slang** (i18n, S): Spanish rank names (Novato … Imparable) and other words the crew actually uses. _Added 2026-10-31_

## Later

- [ ] `GYM-15` **Scoring balance pass** (game, M): a jackpot day reaches about 1,200 pts against 150 to 250 for a normal day. Simulate a month for 5 profiles and flatten it if one day decides the week; also check cardio against real workouts (from GYM-61). _Added 2026-10-31_
- [ ] `GYM-16` **Bodyweight from profile** (game, S): bodyweight exercises assume an 80 kg load. Use each member's bodyweight. _Added 2026-10-31_
- [ ] `GYM-18` **Live updates via SSE** (api+web, M): replace 20 s polling for standings, feed and "training now". _Added 2026-10-31_
- [ ] `GYM-19` **Web push notifications** (web, M): "Maxo passed you" when the app is closed. _Added 2026-10-31_
- [ ] `GYM-20` **Custom routines** (product, M): custom exercises exist and any finished workout can be repeated; saving your own routine to start from is still missing. _Added 2026-10-31_
- [ ] `GYM-22` **Health app import** (product, L): Apple Health / Google Fit cardio. _Added 2026-10-31_
- [ ] `GYM-26` **Leave or switch crew** (product, S): one crew per user. An admin can remove someone from a crew in the backoffice, but members can't leave by themselves. _Added 2026-10-31_
- [ ] `GYM-31` **Climber sheet** (web, M): tapping a marker or rope row in the prototype opens a profile sheet (head to head, last workout, best lift, gap, Start a duel, Nudge). Unblocked: duels and nudges exist now. _Added 2026-10-31_
- [ ] `GYM-32` **YOU tag can overlap a marker** (web, S): on the map, the "YOU" label above your marker can touch a neighbour nudged just above it (same as the prototype). Offset the tag away from neighbours. _Added 2026-10-31_
- [ ] `GYM-36` **Delete own comment / undo nudge** (product, S): neither exists. _Added 2026-10-31_
- [ ] `GYM-38` **Weekly recap notification** (api, S): "Your weekly recap is ready" isn't sent; the recap is a card on ATUS Climb. Send it on the first request after Monday 00:00. _Added 2026-10-31_
- [ ] `GYM-39` **Duel settlement needs a visit** (api, S): duels settle when someone in the crew opens the Quests tab after the week. A small scheduled job would pay winners on Monday morning even if nobody opens it. _Added 2026-10-31_
- [ ] `GYM-56` **Split the JS bundle per tab** (web, S): the build is one 426 KB JS chunk (132 KB gzipped). Lazy-load each tab's route so the first paint only parses Climb; check the precache size and e2e after. _Added 2026-10-31_
- [ ] `GYM-60` **Blue/green deploys with no downtime** (infra, M): a version that passes the smoke test but fails in production causes an outage until the previous one is restored, up to a few minutes. Start the new version beside the old one and switch Caddy only once it is healthy. Needs room on the box for both. _Added 2026-11-01_
- [ ] `GYM-64` **Cardio is missing from the You tab and most improved** (game+web, M): points are fair across sports, but the stats read lifts and tonnage only, and feed posts show minutes but not distance. Someone who only runs or swims sees empty stats and can't win most improved. _Added 2026-11-02_
- [ ] `GYM-66` **Moderate comments in the backoffice** (product, S): admins can delete an account but not a single comment. Workout photos need the same: only their owner can remove one. Add it, with an audit log entry. _Added 2026-11-02_

## Tech debt

- [ ] `GYM-?` **Queries lose their timeout on older Safari** (web, S): `withTimeout` in `src/api/client.ts` keeps only the caller's signal when `AbortSignal.any` is missing (Safari before 17.4, still on older iPhones), and every query passes TanStack's signal, so on those phones a query with one bar of signal hangs for good. Combine the two by hand (an `AbortController` aborted by either) when `any` is missing, and test it with `any` removed. _Added 2026-12-07, not in Plane yet_
- [ ] `GYM-97` **Run the e2e suite in CI** (infra, M): `make e2e` only runs locally, so GYM-94 went unnoticed for a day. Start the stack in `test.yml` and run Playwright on pull requests. _Added 2026-12-07_
- [ ] `GYM-95` **Remove stale pylint suppressions and fail on new ones** (api, S): about 70 `# pylint: disable=` comments no longer suppress anything under the pyproject limits, and would hide a real violation if that code grows. Remove them, then turn on `useless-suppression` with `fail-on`. _Added 2026-12-06_
- [ ] `GYM-91` **Navbar indicator e2e is flaky under full-suite load** (web, S): `tests/e2e/smoke.spec.ts` "navbar: the indicator…" failed once in a full `make e2e` run (2.4 px off after a full load of /quests/achievements) and passed 8 of 8 alone. Likely placed before web fonts settle; `useSlidingIndicator` should re-measure on `document.fonts.ready`. _Added 2026-11-22_
- [ ] `GYM-43` **Retire the prototype** (docs, S): `docs/prototype/index.html` no longer matches the app and PRODUCT.md wins. Stop calling it the source of truth in CLAUDE.md, apps/web/CLAUDE.md, DESIGN.md and the skills, then delete it (GYM-90 folded in). _Added 2026-10-31_
- [ ] `GYM-45` **Clear the dev-tool npm audit findings** (web, S): 14 findings (1 critical cross-spawn) in eslint and vite-plugin-pwa only; `--omit=dev` is clean. `npm audit fix` resolves them without breaking changes; then lint, test and build. _Added 2026-10-31_
- [ ] `GYM-49` **Pylint inference on table modules** (api, S): every `db/tables` module disables `unsubscriptable-object` because astroid mis-infers `Mapped[...]` in CI's file order (#41 scoped it there). Remove those lines when astroid fixes it. _Added 2026-10-31_
- [ ] `GYM-59` **Drop users.password_hash** (api, S): nothing reads it since Google sign-in. It stays nullable for one release so the migration can be rolled back; drop it once Google sign-in has worked in production, as it still holds old argon2 hashes. _Added 2026-11-01_
- [ ] `GYM-68` **Cap how long server logs are kept** (infra, S): Docker logs are capped at 30 MB per service. Still to do: check what Caddy keeps on the host, then state the real retention period in the privacy policy. _Added 2026-11-02_
- [ ] `GYM-?` **Lint and type-check the API tests** (api, S): pre-commit and CI run pylint and mypy on `apps/api/src` only, so the tests drift (mypy already finds an unannotated list in `tests/application/test_auth_endpoints.py`). Run mypy on `tests` too, and pylint with a test profile that allows missing docstrings. _Added 2026-12-07, not in Plane yet_
- [ ] `GYM-?` **Create jsdom once per Vitest worker** (web, S): building the jsdom environment is 30 to 40% of the web test time (Vitest's own report), once per file. Try `pool: 'vmThreads'` (keeps isolation per file) and keep it if the suite stays green and gets faster. _Added 2026-12-07, not in Plane yet_
- [ ] `GYM-?` **Get the Vite config ready for the native config loader** (web, S): Vite warns that `__dirname` and extensionless imports in `vite.config.ts` (and the legal and i18n modules it loads) won't work once `configLoader: 'native'` becomes the default in a coming major. Use `import.meta.dirname` and add the extensions. _Added 2026-12-07, not in Plane yet_

## Done

Move items here with the date and the commit or PR that closed them.

- [x] `GYM-?` **Web tests that time out under load**: two waited on animations (the admin totals' 900 ms count-up, since jsdom has no `matchMedia` and the app read that as "animate") and the others on a first full page render past Testing Library's 1 s default. Tests now run with reduced motion and a 3 s async budget (`tests/setup.ts`); the suite passed with three busy loops on two cores. Closed 2026-12-07 on fix/backlog-top-four.
- [x] `GYM-?` **Untested rules and paths found while pruning**: scoring tests for timed sports, weightless sets and custom exercises; the finish waits for the last save, gives it 8 s and queues a cardio-only workout (`tests/finishWorkout.test.tsx`); a hanging request aborts (`tests/apiClient.test.ts`); a Bearer header wins over the cookie; the agent and edit refusals assert their codes; the past-day offline test checks the week it landed in; tag flags, non-object JWT claims, `g.co` and the consent unwrap. Closed 2026-12-07 on fix/backlog-top-four.
- [x] `GYM-?` **Tests keep what a refused request wrote**: the test session commits or rolls back each request like `get_session`; three tests that leaned on the leak were fixed, and the refused-edit test now checks the workout is untouched. Closed 2026-12-07 on fix/backlog-top-four.
- [x] `GYM-?` **The training-now dot ignores a workout left open**: the Train button's dot now goes out for a workout left open, like the workout bar and the climb; the climb's "Back to workout" stays, since the workout is still open. Closed 2026-12-07 on fix/backlog-top-four.
- [x] `GYM-94` **Invite-limits e2e doesn't accept the terms**: both new visitors accept the terms on `/accept` before `/join`, and the test gets the slow budget for its three sign-ins. Closed 2026-12-07 on chore/backlog-73-74-94-96.
- [x] `GYM-96` **Run the API tests at a fixed clock**: every test starts on the Wednesday 15:00 UTC nearest the real time (mid-week in any time zone, close to Postgres `now()`), the `clock` fixture moves it per test and `TEST_CLOCK_START` replays a moment; the week-edge workarounds are gone. Closed 2026-12-07 on chore/backlog-73-74-94-96.
- [x] `GYM-74` **API access log keeps Google sign-in codes**: uvicorn's and nginx's access logs hide the query string of the Google callback and unsubscribe links (and the referer that carries one); the deploy smoke test checks no code reaches either log. Closed 2026-12-07 on chore/backlog-73-74-94-96.
- [x] `GYM-73` **nginx drops security headers on the app shell**: every location merges the server's headers (`add_header_inherit merge`), and the deploy smoke test checks the app shell can't be framed. Closed 2026-12-07 on chore/backlog-73-74-94-96.
- [x] `GYM-98` **A workout started with no signal can't be left open**: the phone applies the server's left-open rule (`features/train/leftOpen.ts`, hours from `/api/workouts/week`) and Finish it ends it at the last thing logged. Closed 2026-12-07 on chore/backlog-88-89-98.
- [x] `GYM-89` **Update packages and language versions**: React Router 8, jsdom 31, jest-dom 8, emojibase-data 18, @types/node 26 (engines Node 26), every other web and api package to its latest. TypeScript stays on 6.0 because typescript-eslint supports < 6.1; Python stays on 3.13. Closed 2026-12-07 on chore/backlog-88-89-98.
- [x] `GYM-88` **Include steps in Download my data**: the export lists every step entry with its days, steps, points and when it was logged. Closed 2026-12-07 on chore/backlog-88-89-98.
- [x] `GYM-1` **Crew name**: obsolete: crews are named when created (`make crew`); Iron Ridge is only the demo crew. Closed 2026-12-07.
- [x] `GYM-3` **Units**: decided: kg only, the crew lifts in kg. Closed 2026-12-07.
- [x] `GYM-4` **Anti-cheat**: decided: trust the crew, no proof; edit and delete fix mistakes. Closed 2026-12-07.
- [x] `GYM-10` **First log of an exercise and PR points**: decided: kept the default (first log sets the baseline, pays nothing). Closed 2026-12-07.
- [x] `GYM-11` **Most improved formula**: decided: kept the default (mean of strength and volume change). Closed 2026-12-07.
- [x] `GYM-12` **Who hears about a goal hit**: decided: kept the default (the crew hears about a goal hit). Closed 2026-12-07.
- [x] `GYM-13` **Bounty rules**: decided: kept the default (all-time leader, first to pass takes it). Closed 2026-12-07.
- [x] `GYM-14` **Badges earned by seeded history**: decided: kept the default (seeded badges, no extra points). Closed 2026-12-07.
- [x] `GYM-61` **Cardio point balance**: decided: kept the default; checking it against real workouts moved to GYM-15. Closed 2026-12-07.
- [x] `GYM-69` **How past workouts score**: decided: kept the defaults in PRODUCT.md (counts on the day picked). Closed 2026-12-07.
- [x] `GYM-71` **Where uploaded pictures live**: decided: pictures stay in Postgres. Closed 2026-12-07.
- [x] `GYM-72` **Phone clocks decide when an offline workout happened**: decided: kept the default (same trust as past workouts). Closed 2026-12-07.
- [x] `GYM-93` **What deleting a workout should take back from the crew**: decided: shared bonuses and rank-up posts stay after a delete (PRODUCT.md, Deleting a workout). Closed 2026-12-07.
- [x] `GYM-2` **Weekly event name**: one name per event in both languages. Closed 2026-12-07 in #33.
- [x] `GYM-17` **More weekly events**: Leg, Push, Pull day x2 and Cardio x2 rotate weekly. Closed 2026-12-07 in #33.
- [x] `GYM-62` **Leg day x2 pays only lifters**: Cardio x2 is in the rotation. Closed 2026-12-07 in #33.
- [x] `GYM-53` **Drop the targeted apk upgrade in the web image**: the web image moved to nginx:mainline-alpine-slim, no apk line. Closed 2026-12-07 in f98c07e.
- [x] `GYM-92` **MCP whoami tool returns stats instead of whoami**: cancelled: not a bug (whoami calls `t.whoami()`; I misread two tools run together). 2026-12-07.
- [x] `GYM-44` **Node 22.22+ for latest web deps**: cancelled: Node is 26 everywhere; the React Router 8 and jsdom 30 bumps moved to GYM-89. 2026-12-07.
- [x] `GYM-90` **Bring the prototype's header and tabs up to date**: cancelled: folded into GYM-43, retiring the prototype. 2026-12-07.
- [x] `GYM-40` **Event and bounty sheets**: cancelled: the Quests cards and timed event chip cover it. 2026-12-07.
- [x] `GYM-42` **Tonnage chart y-axis**: cancelled: speculative; tooltip and table give exact values. 2026-12-07.
- [x] `GYM-41` **Crew palette contrast**: cancelled: members pick any colour now, and charts name who's who. 2026-12-07.
- [x] `GYM-33` **Climb standings query cost**: cancelled: five friends, load-tested at ~370 requests/s. 2026-12-07.
- [x] `GYM-35` **Notification fan-out to the actor's camp-mates**: cancelled: too vague, nobody asked for it. 2026-12-07.
- [x] `GYM-55` **Prototype storage has no migrations**: irrelevant now that the app has Postgres and Alembic. Closed 2026-10-31 in 8750db0.
- [x] `GYM-28` **Rest timer length setting**: already built in Phase 5 (rest time in the You tab settings). Closed 2026-10-31 in 2b4477b.
- [x] `GYM-46` **Poetry hangs on keyring in headless shells**: `make install` runs Poetry with the null keyring backend. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-50` **Bonus lock has no concurrency test**: `tests/test_bonus_lock.py` races two committed finishes; the second waits on the lock and the crew quest pays once. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-52` **Precache size**: the service worker precaches only the latin font subset (815 → 662 KiB, 35 → 21 entries). Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-54` **pip-vendored HIGHs in the api image**: the runtime image has no pip (venv built with `no-pip`, base pip uninstalled); Trivy HIGHs 49 → 44, all Debian base. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-47` **E2E depends on the demo seed**: `make e2e` rebuilds one e2e crew per viewport (`cli.py seed-e2e`) and each spec logs in as its own member. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-48` **E2E logs real workouts**: `make e2e` rebuilds one e2e crew per viewport (`cli.py seed-e2e`) and each spec logs in as its own member. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-51` **E2E specs share demo members**: `make e2e` rebuilds one e2e crew per viewport (`cli.py seed-e2e`) and each spec logs in as its own member. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-25` **Expired session cleanup**: every login and sign-up deletes expired `auth_sessions` rows. Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-37` **Old notifications cleanup**: marking the inbox read deletes your notifications older than `social.notification_days` (60). Closed 2026-10-31 on chore/backlog-tech-debt.
- [x] `GYM-23` **Login rate limiting**: no longer applies: the password endpoints are gone and Google handles credentials. Cancelled 2026-11-01 on feat/google-auth.
- [x] `GYM-24` **Password reset**: no longer applies: there are no passwords to reset. Cancelled 2026-11-01 on feat/google-auth.
- [x] `GYM-57` **Feed says "Tú desbloqueó" for your own badge**: your own badge and rank posts read in second person. Closed 2026-11-02 on feat/motion-menu.
- [x] `GYM-8` **Who creates a crew**: crews can be created in the app from the backoffice; `make crew` still works. Closed 2026-11-02 on feat/invites.
- [x] `GYM-5` **Hosting**: answered by the deploy setup: Portainer on Lightsail at gymbros.gabrieldiem.com. Closed 2026-11-02.
- [x] `GYM-7` **Production migrations**: the default stands: the api image migrates when it starts. Closed 2026-11-02.
- [x] `GYM-9` **Crew time zone**: no longer a decision: each crew's time zone is set in the backoffice. Closed 2026-11-02.
- [x] `GYM-21` **Hero height on mobile**: no longer true: at 390×844 the map starts at y=319, with 451 px visible. Cancelled 2026-11-02.
- [x] `GYM-30` **Prototype: first-time PR**: duplicate of GYM-10. Cancelled 2026-11-02.
- [x] `GYM-67` **Legal pages still say badges**: closed 2026-11-02 in 6748084.
- [x] `GYM-63` **App stays on the old version after a deploy**: closed 2026-11-02 in c9ddaf5.
- [x] `GYM-34` **Reply notifications for commenters**: closed 2026-11-02 in 55637b1.
- [x] `GYM-65` **Point adjustments are silent**: closed 2026-11-02 in 55637b1.
- [x] `GYM-27` **Show the current PR in the logger**: closed 2026-11-02 in d95005a.
- [x] `GYM-29` **Offline logging**: closed 2026-11-02 in f48399e.
- [x] `GYM-58` **Which emails should GYMBROS send**: answered 2026-11-02: welcome, weekly digest and messages from admins, in 06a8909.
- [x] `GYM-70` **Skipped exercises wipe last time and the pre-fill**: closed 2026-11-02 in d32999d.
- [x] `GYM-75` **Log steps by day or period, with a calendar and a steps climb**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-76` **Muay Thai and other timed sports**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-77` **Log a set with no weight**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-78` **Add the exercises a member couldn't find**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-79` **Custom exercises by name, with no points**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-80` **Cancel a workout from the banner**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-81` **React with any emoji on posts and comments**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-82` **Answer a post with an image**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-83` **Strip metadata from every uploaded image and give it a standard name**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-84` **Colour picker from a package, showing a custom colour**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-85` **Edited tag last, showing what changed**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-86` **Don't name who runs GYMBROS in the legal pages**: closed 2026-11-03 on feat/steps (f770543).
- [x] `GYM-87` **Adjustable width for backoffice columns**: closed 2026-11-03 on feat/steps (f770543).
