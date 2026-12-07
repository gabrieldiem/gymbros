# Offline and app updates

Gyms have bad signal. Logging and finishing a workout must always work on the phone, and a deploy must never take a workout away mid-session. These rules cross the web app, the service worker, nginx and the api.

## What the phone keeps

- **Queries.** An allowlist of queries survives a reload in `localStorage` for a week ([`api/persistence.ts`](../../apps/web/src/api/persistence.ts)): what opening the app and logging a workout need, and nothing else. Signing out clears it, along with everything below.
- **Workouts** ([`features/train/offlineStore.ts`](../../apps/web/src/features/train/offlineStore.ts)):
  - drafts the server hasn't got yet;
  - a workout started with no signal (`Workout.local`);
  - the outbox of finished workouts waiting to be sent.
- **Network modes.** Queries use `networkMode: 'offlineFirst'` and mutations `'always'`, so a request is always attempted and fails fast. Every request has a timeout (`api/client.ts`).

## Sending a finished workout is safe to repeat

`POST /api/workouts/{id}/sync` takes a whole workout in one transaction and creates it already finished. When it already has that workout it answers 409 `workout_finished`, and the phone drops its copy, because the earlier answer was just lost. A sync can arrive while another workout is open. Agents log through the same path (`WorkoutFinisher.sync`).

## Finishing never makes you wait

Finishing first waits for the autosave queue to flush, so the server scores what was last logged. It waits up to 8 s, then keeps the workout on the phone to send later. A workout with nothing completed isn't queued: it would only be refused later, so the phone refuses it now with the server's own `workout_empty` code.

## The phone applies the server's rules where it must

A workout only the phone has can still be left open. The phone applies the same idle rule as the server ([`features/train/leftOpen.ts`](../../apps/web/src/features/train/leftOpen.ts), with `idle_workout_hours` from `/api/workouts/week`), and finishing one ends it at the last thing logged. **If the server's rule changes, change this one with it.** Points are the exception: the phone never computes them (see [points-and-claims.md](points-and-claims.md)).

## Updates reach people without interrupting them

- **The service worker** precaches the app shell and never `/api`. nginx serves `sw.js`, `index.html` and the manifest with `no-cache`, so a new deploy is seen on the next check.
- **A reload alone doesn't update.** A waiting service worker doesn't take over on a reload by itself. So a version found while the app is opening is applied straight away (`ApplyUpdateOnOpen`), and that's what makes an ordinary reload pick up a deploy.
- **A version found later waits for the member,** who gets a banner offering to reload (`UpdateBanner`).
- **A workout in progress holds back both.**

## Live data polls

Standings, the feed and the inbox poll, through `liveInterval`: slower in low data mode, and not at all with no connection. There is no push channel yet (SSE is GYM-18). The reason is the memory budget, in [runtime-budget.md](runtime-budget.md).
