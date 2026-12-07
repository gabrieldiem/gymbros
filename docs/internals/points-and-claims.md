# Points and once-only work

Why standings are computed the way they are, and how work that must happen exactly once stays that way with several workers, tabs and retries. The game rules themselves are in [PRODUCT.md](../PRODUCT.md).

## Points are a ledger

Every point is a row in `point_events`; standings, week totals, the climb and the recap are sums over it. Nothing keeps a running total.

- **Why:** editing a workout, deleting one, an admin adjustment and a rollback stay correct by replacing or removing rows. A counter would need every one of those paths to patch it by the right amount.
- **Each row carries its crew-local `week_start`,** fixed when it's written. A week's total never depends on re-deriving weeks from timestamps, so a crew changing time zone doesn't move old points.
- **A row belongs to what earned it** (`workout_id`, `step_entry_id`), so removing the thing removes its points. Crew quest, bounty and duel lines survive their workout being deleted: their `workout_id` goes null, because they were earned by the week, not by that session.

## Scoring is pure and server-only

[`services/scoring_service.py`](../../apps/api/src/services/scoring_service.py) takes the workout, its history, the week and the rules, and returns line items. It reads no database and no clock (`ScoringContextBuilder` gathers the inputs), which is what lets every rule in PRODUCT.md have a plain unit test.

The client never computes points, not even offline: an open workout shows the server's `live_points`, and a phone with no signal says points come when there's signal. Agents go through the same finisher as the app.

## A workout's day decides its week

A past workout (`performed_on`) is dated at noon crew time on that day, and pays its goal and quests into that day's week, not the week it was logged in. `BonusService` locks the older week first, so a late log can't deadlock with a normal finish in the current week.

## Editing and deleting keep history honest

- An edit replaces the workout's own lines and rescores it against what was logged *before* it. Bonuses already paid stay paid.
- A delete rescores every workout logged after it, moves the PRs it held to the next best, and takes back the week's quests and badges that are no longer earned (`take_back_unearned`).
- Both are allowed only for `game.edit_workout_days` after the first point event, so old weeks settle.

## Stored keys are forever

Line items, feed items and notifications store i18n keys plus variables. A row written today may be read by the previous image after a rollback, and by every future version. **Never rename a stored key or value.** Add a new one and keep rendering the old: old rows still carry `ln_leg_event`, and the 👊 and 🔥 reactions are still stored as `fist` and `fire`.

## Once-only work is claimed in Postgres

Production runs one uvicorn worker today, but a request can be retried, two tabs can be open, and the digest loop runs in each worker. So anything that must happen once is claimed in the database, never with a check-then-insert or an in-memory flag. Use one of the patterns already here:

| Pattern | Used for |
|---|---|
| Advisory transaction lock (`PointEventRepository.lock`, keyed by crew and week, or by member) | Crew quest and bounty payouts, step entries |
| Status-guarded `UPDATE … RETURNING` | Settling a duel (paid at most once), consuming an invite use, claiming the what's new notification (`users.whats_new_seen`) |
| `INSERT … ON CONFLICT DO NOTHING` on a natural key | A crew's weekly event (`weekly_events`), a member's weekly digest (`digest_sends`) |
| Idempotent endpoint | Offline sync answers 409 `workout_finished` when it already has the workout |

"Passed you" and the bounty compare all-time snapshots taken before the workout and after every bonus is stored, so a bonus can't make someone appear passed twice.

## Schedules are computed, then pinned

The weekly event rotation is a pure function of the week (weeks since `game.weekly_event_anchor`, modulo the rotation), so a restart or deploy changes nothing. A crew's week is stored the first time it's needed, so a deploy that changes the rotation only reaches weeks that haven't started.

Duels settle lazily, when anyone in the crew loads `/api/duels` after the week ends. There is no scheduler for them.
