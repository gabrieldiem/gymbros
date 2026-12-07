# Glossary

Use these names in code (tables, classes, endpoints), API fields and UI copy. Add a term here before using a new one.

| Term | Meaning | Code name |
|---|---|---|
| Crew | The group of friends competing together (5 people). Has a name, time zone and invite code | `crew` |
| Member | A user inside a crew | `member` |
| Invite code | The code a member shares so a friend can join the crew (case-insensitive, 8 characters when generated) | `invite_code` |
| ATUS Climb | The trail-map leaderboard. Also the name of the first tab | `climb` |
| Camp | A rank checkpoint on the trail (Rookie … Legend) | `rank` (index 0 to 10; 0 to 6 in week mode) |
| Rope order | The ranked list of members under the map | `standings` |
| Climb change | How a finished workout moved you on the all-time rope: points and camp before and after, who you passed | `climb` |
| What's new | The list of shipped features, and the one quiet notification that announces them | `whats_new` |
| Workout | One logged gym session: name, start, end, exercises | `workout` |
| Disks | The total weight of the plates on a barbell, which is what the logger shows. Disks + bar is the load that scoring reads | `load_kg` − `bar_kg` |
| Gym | A named place a member trains, one of them their default. Shown to the crew | `gym` |
| Past workout | A workout logged later for one of the last 7 days. It counts on that day | `workout.performed_on` |
| Routine | A saved template of exercises (Push day, Pull day, Leg day, Cardio) | `routine` |
| Exercise | A catalog movement with type, group and barbell flag | `exercise` |
| Set | One entry inside a workout exercise: load + reps, or minutes + km; done or not | `set` |
| Volume | Σ load × reps over completed sets, in kg | `volume_kg` |
| e1RM | Estimated one-rep max, Epley: load × (1 + reps/30) | `e1rm` |
| PR | Personal record: best e1RM ever for a lift, best endurance score for cardio | `personal_record` |
| Hold | An exercise held still for seconds (L-sit, Front lever), logged where a lift logs reps; `hold_s_per_rep` seconds count as one bodyweight rep | `is_hold`, `hold_s_per_rep` |
| Invite link | A crew's shareable link, `/invite/<code>` | `invite` |
| Backoffice | The admin area at `/admin`, for accounts in `ADMIN_EMAILS` | `admin` |
| Effort km | Cardio distance as run-equivalent km, so sports compare: a swim km counts as 4 | `effort_km` |
| Endurance score | The cardio counterpart of e1RM: effort km^1.06 / minutes × 1000 | `endurance_score` |
| Last time | The previous session's sets for the same exercise, used for pre-fill and comparison | `previous_sets` |
| Overload | The pre-filled bump over last time (+2.5 kg barbell, +1 rep, +1 min) | `overload` |
| Week | Monday 00:00 to Sunday 23:59 in crew time | `week_start` (date) |
| Weekly goal | 3 workouts in a week | `weekly_target` |
| Goal week | A week where the member hit the weekly goal | `goal_week` |
| Goal streak | Consecutive goal weeks | `goal_streak` |
| Over target | Workouts beyond 3 in a week | `over_target` |
| Point event | One immutable scoring line (key, vars, points, workout?) | `point_event` |
| Line item | A point event as shown on the finish screen | `line_item` |
| Live points | What the in-progress workout would pay if finished now, computed by the API on every save | `live_points` |
| Completed set | A checked set with reps > 0 (minutes > 0 for cardio). Only these count for points | `is_completed` |
| Quest | A weekly personal challenge with progress and a bonus | `quest` |
| Crew quest | A weekly shared target for the whole crew | `crew_quest` |
| Duel | A 1v1 challenge until Sunday by points or bench volume, with a stake | `duel` |
| Bounty | A bonus for passing the current all-time leader | `bounty` |
| Weekly event | The week's twist, taken in turn from the rotation: Leg day x2, Push day x2, Pull day x2, Cardio x2 | `weekly_event` |
| Badge (Achievement in the UI) | A one-time achievement with points | `badge` |
| Stake | What the loser of a duel owes (protein shakes, racking plates…), stored as a key | `stake_key` |
| Bonus | Points paid after a workout on top of its own score: quests, crew quest, bounty, badges | `bonus_items` |
| Nudge | A poke at a member who hasn't trained in a few days | `nudge` |
| Quick reply | A canned comment (Light weight 💪, Beast mode…) stored as a key and shown in each reader's language | `quick_key` |
| Notification | An inbox entry (key + vars + link) about something that happened to you in the crew | `notification` |
| Crew record | The crew's best: heaviest lifts, longest goal streak, biggest single session | `crew_record` |
| Reaction | 👊 (`fist`) or 🔥 (`fire`) on a feed item | `reaction` |
| Feed item | A workout, badge, rank-up or nudge event in the Activity tab (`/crew`) | `feed_item` |
| Recap | The story-style summary of last week | `recap` |
| Training now | A member with a workout in progress and something logged in it within `game.idle_workout_hours` | `active_workout` |
| Left open | A workout in progress with nothing logged for `game.idle_workout_hours`: not training now, and its owner is asked to finish, resume or discard it | `idle` |
| Discard | Throw away a workout still in progress; it never paid anything | `discard` |
| Delete (a workout) | Take back a finished workout within the edit window, with what it paid | `WorkoutRemover.delete` |
| Most improved | Ranking by improvement against yourself over the last 4 weeks | `improvement` |
