# GYMBROS: product spec

This is the source of truth for game rules and product behaviour.

## Who and why

Five friends (Gabi, Santi, Maxo, Jose, Matex) train at the gym and want friendly competition that pushes each of them to get better. The core idea is **better than yesterday**: there is no season and no finish line. You climb a lifetime mountain, and the most respected stat is how much you improved against your own past self.

## Navigation (five tabs)

| Tab | EN / ES | Purpose |
|---|---|---|
| ATUS Climb | ATUS Climb / ATUS Climb | Trail map leaderboard, your standing, weekly goal, "you vs 4 weeks ago", who is training now, rope order list |
| Activity | Activity / Actividad | What the rest of the crew is doing. Feed (workouts, PRs, badges, nudges) with reactions and comments; Hall of fame (most improved, crew records) |
| Train | Train / Entrenar | Pick a routine or empty workout, log sets, plate calculator, Finish always in reach, finish → points breakdown → climb animation |
| Quests | Quests / Retos | Three sections: this week (crew quest, weekly quests, duels), achievements (each one's condition, reward and your progress), points (what every task pays and an hour of each sport) |
| You | You / Tú | Profile stats, you vs 4 weeks ago, heatmap, weekly tonnage chart, PRs with progress chart, rank ladder, history (tap a workout for its exercises, sets and points), settings |

Desktop (≥960 px) shows a side rail with Train as the primary button and the Quests sections nested under Quests. Mobile shows a floating dock with Train as the raised centre button, and a sticky section bar inside Quests. Achievements is also in the profile menu. The code and API call achievements `badge`; the UI says Achievements / Logros.

On every page that scrolls, a small round **Back to top** button sits at the bottom right whenever you're past the top, whichever way you're scrolling. It rises above whatever floats there: the bar back to your workout, or the logger's Finish and Discard.

## Weekly goal

- **Target: 3 workouts per week.** Exceeding it is allowed and rewarded.
- Each person shows 3 pips for the week, plus one extra pip per workout over 3.
- A **goal week** is a week with ≥3 workouts. The **goal streak** counts consecutive goal weeks.
- A week runs Monday 00:00 to Sunday 23:59 in the crew's time zone.

## Scoring

Points are computed server-side when a workout is finished. Values live in `apps/api/settings.json` → `scoring`.

| Rule | Points | Notes |
|---|---|---|
| Showed up | 50 | Workout with ≥1 completed set |
| Completed set | 5 each | Cardio entries count as one set |
| Weekly event: a set event (Leg, Push or Pull day x2) | +5 per set it boosts | Only in a week with that event (see Weekly event) |
| Weekly event: Cardio x2 | +2 per cardio minute | Only in a Cardio x2 week; doubles the cardio minute rate |
| Volume | 1 per 100 kg | Σ load × reps; bodyweight load = 80 kg + added kg (v1: fixed 80, profile bodyweight later) |
| Cardio time | 2 per minute | |
| Cardio distance | 8 per run-equivalent km | A swim km counts as 4, a rowing km as 0.8. Capped at 20 km/h equivalent, so a typo can't pay |
| PR | 100 per exercise | Best e1RM in the workout beats the stored PR. e1RM = load × (1 + reps / 30) (Epley). The first log of an exercise only sets the baseline (no points; see BACKLOG *Decide*) |
| Weekly goal hit | 150 | On the 3rd workout of the week |
| Goal streak | 20 × streak weeks, max 100 | Paid together with the weekly goal |
| Over target | 50 | Each workout after the 3rd in a week |
| Better than last time | 25 | Volume beats the previous session of the same routine |
| Stretching | 25 | Fixed, however long (5 or 10 minutes), once per crew-local day. Doesn't count as a set |
| Weekly quest complete | quest bonus (100 to 200) | Once per quest per week |
| Crew quest complete | 200 to everyone | Crew total for the week reaches the goal (4,000) |
| Bounty | 150 | Pass the current leader (all-time) while a bounty is active |
| Badge unlocked | badge points (50 to 500) | Once per badge, ever |

**One hour of any sport pays about the same.** At an ordinary pace, 60 minutes pays 255 for a 10 km run, a 2.5 km swim or a 12.5 km row, against 250 for a 12-tonne, 16-set lifting session. Time always pays, so a longer session earns more in total; over the same time, going further pays more. Logging no distance pays time only. `test_an_hour_of_cardio_pays_about_the_same_as_an_hour_of_lifting` holds this in place: retune the numbers together.

**Cardio PRs and "better than last time" match lifting.** A cardio PR beats your best endurance score for that exercise, the counterpart of e1RM: run-equivalent km^1.06 / minutes × 1000 (Riegel's formula), so going faster over the same distance or further at the same pace both count. Efforts under 1 run-equivalent km (a 250 m swim) don't count, and the first log only sets the baseline. "Better than last time" compares work, where one run-equivalent km counts as the 800 kg that pay the same points.

The finish screen lists every line item (an i18n key plus variables) and the total, plus "+X% volume vs last time".

A completed set is one with reps > 0 (minutes > 0 for cardio). A workout needs at least one completed set to be finished; otherwise discard it. While logging, the app shows the points the workout would pay if finished now (computed by the API).

**Balance note:** a jackpot day (3rd workout + streak + PR + quest + bounty + badge) reaches about 1,200 pts against a typical 150 to 250. This is intentional for now; the balance pass is in `BACKLOG.md`.

## Low signal and offline

Gyms are often in basements, so logging never depends on the connection.

- **The app opens with no signal.** The shell and what's needed to train (you, the catalog, your workout, your gyms, the routines as they'd start, ATUS Climb) are kept on the phone for a week. Other screens say they can't load.
- **Every edit is on the phone first.** A reload never loses a set. The logger says when something is only on the phone.
- **A workout can start with no signal**, loaded from what the phone knows, and it stays on the phone until you finish it. Points show once it arrives, because only the server scores. Photos need signal; add one later from the workout's details.
- **Finishing always works.** If the server can't be reached within a few seconds, the workout waits on the phone and sends itself when there's signal, with a message saying what it paid. It's dated when it really happened: its week, goal and day-based rules go by that time, not when it arrived. Times more than a week old count as now.
- **Nothing counts twice.** A workout arrives whole in one request, and sending it again is safe. If the server refuses one, the member sees it and can discard it.
- **Low signal mode** in settings (also automatic on a phone asking to save data, or on 2G) refreshes the crew's activity every 2 minutes instead of 20 seconds.
- Signing out or deleting the account clears all of this from the phone.

## Gyms

Each member has their own list of up to 10 named gyms, managed in settings, with one default (the first you add, until you pick another; deleting the default hands it to the oldest left). A workout starts at your default and you can change it or choose "No gym", when you start or while logging. Your crew sees the gym in Training now and on the feed post. A workout keeps the name and place it was logged with, so changing or deleting a gym doesn't change your history.

A gym can be put on a map, which is optional: search for it, paste a Google Maps or OpenStreetMap link, use your location, or tap the map. Small gyms often aren't in the free search, so the last three matter. Friends get a link that opens the place in Google Maps. None of this uses a paid API: the map and search are OpenStreetMap's, credited on the map, and the Google link is a plain link with no key.

## Workout photos

One photo per workout, added while logging or later from its details on the You tab, and replaceable or removable by its owner. It's resized on your device (1280 px at most) before it's sent, which also drops its metadata, including where it was taken. Your crew sees it on your feed post; nobody outside the crew can open it. It's deleted with the workout or the account. Admins can't remove one yet (GYM-66).

## Stretching

Add it to any workout, or log it alone from its own routine. You tap how long you did (5 or 10 minutes) and it pays fixed points, once per crew-local day, so it can't be farmed.

Alone, it pays only those points. It isn't a workout: it doesn't count towards the weekly goal, pips, streak, over-target bonus or the workout badges (it does count for Limber and Rubber band), and it doesn't tell the crew you're coming. Its points do count on ATUS Climb, and it shows in your history and the feed. A second session on a day that already paid has nothing to pay, so it can't be finished.

## Entering sets

- **No box to tick:** a set counts as soon as it has reps (minutes for cardio). The numbers a routine loads are grey suggestions worth nothing until you log them, so a set you skip never scores.
- **Repeat:** one tap on the second column logs that row: its own suggestion, else the set above it, else that set from last time. Typing one number in a suggested row logs it with the other suggested number.
- **Order:** drag an exercise by the grip beside its name to move it, in the logger and when editing a workout. While you drag, every card folds to its name so the whole workout fits on screen. Its sets move with it.
- **Remove a row:** the trash button at the end of the row. An exercise always keeps one row; to drop it, remove the exercise.
- **Disks and bar:** on a barbell lift you enter the total weight of the disks, the number shown everywhere you read a barbell lift ("40 kg + bar × 5"). The bar sits beside it and can be 20, 15 or 10 kg, and the row you're on shows the full weight and the kg per side. Points, PRs and badges read the whole weight, bar included, so changing how it's shown changed no scores. Reps with no disks count as the empty bar. Other lifts show plain kg.

## Logging stays about tracking

The logger only records what you did: there's no rest timer (it was removed because it crowded the screen while logging). **Finish workout** and **Discard** are always in reach: they float together at the bottom of the screen, above the dock, while you scroll through the exercises, and settle after the last one. Finish takes most of the width; Discard is red with a trash icon, so the two can't be mistaken for each other, and it still asks before throwing anything away.

## Editing a workout

You can change a finished workout for 2 days after you logged it (`game.edit_workout_days`), from its details on your profile: the sets, exercises, name and gym. For a past day, the 2 days start when you logged it, not on the day it's for.

Saving works the points out again as things stood when it was logged: the PRs, goal count and last session it was measured against then, not anything logged since. Only that workout's own lines change.

- A PR moves with its set. If you lower the set that held it, the PR goes back to your next best.
- Quests, the crew quest, the bounty and badges already paid stay, and an edit can earn ones newly reached. They aren't taken back: the crew trusts what anyone logs, as it does for a past day.
- The crew sees the same post with the corrected numbers, marked Edited. Nobody gets a notification.
- A workout can't be emptied. It has to keep at least one completed set.
- A duel already settled isn't reopened.

## Deleting a workout

Logged one by mistake? For the same 2 days you can edit it, you can delete it from its details on your profile, after confirming. It's as if it had never been logged:

- Its points come off the climb, and its post comes off the feed with its reactions, comments and photo. A PR it held goes back to your next best set, or goes if there's none.
- Workouts you logged after it are worked out again without it: the weekly goal, the over-target bonus and the streak move to whichever workout now reaches them, a later set that's now your best pays its PR, and "better than last time" compares with the session before. Their posts show the new points, without Edited.
- A weekly quest its week no longer completes is taken back, whichever workout paid it. A badge it unlocked is taken back, with its post, if you no longer reach it.
- The crew quest, the bounty and duel winnings stay: they were paid to or with other members.
- A rank-up already on the feed stays there.
- A workout still in progress isn't deleted, it's discarded.

## A workout left open

Someone starts a workout and forgets it, or was just trying the app. A workout with nothing logged in it for 4 hours (`game.idle_workout_hours`) was left open:

- **It isn't training now.** It leaves the Training now chips, the red dot on the climb and the dot on the rail, so nobody "has been training" for days.
- **Nothing is deleted.** It may hold real sets someone forgot to finish, so it waits for its owner.
- **The app asks.** The next time they open Train it says the workout was left open and offers three ways out: **Finish it**, dated at the last thing logged in it (so it counts on that day and its length is real; if that was more than 7 days ago it counts as now, with no length, like a workout synced late); **Keep logging**, which starts its clock again from now; or **Discard it**. The bar on other tabs says it was left open. Logging anything in it picks it up again too, like Keep logging.
- **The same on a phone with no signal.** A workout started with no signal is only on the phone until it's finished, so the phone applies the same rule to it, with the hours the server last sent (`/api/workouts/week`): it asks, Keep logging restarts its clock there, and Finish it sends it ended at the last thing logged. A synced workout that ended more than 7 days ago counts as now, with no length.

## Past workouts

Forgot to log one? From Train you can log a workout for any of the last 7 days (`game.past_workout_days`, in the crew's time zone). Today isn't one of them: that's a normal workout.

- **It counts on the day you picked**, at noon crew time, so it can't earn the dawn or night badges. Its points, pips, goal, streak, over-target bonus, weekly quests and crew quest all belong to that day's week, so a forgotten workout doesn't break a streak.
- **It's compared with what came before that day:** "better than last time" and the last-time column use the session before it. A PR still has to beat your stored best, and it's dated that day.
- **What's about now stays now:** bounty, badges and "passed" compare where you stand when the points arrive, and they land in this week.
- **Nothing is redone:** bonuses already paid aren't recalculated (a streak paid this week stays as paid), and a settled duel stays settled.
- **The crew can see it:** it's posted to the feed when you log it, with the day it was for and no duration. It isn't "training now", the crew isn't told you're coming, and a goal in a week that's over isn't announced.
- **Logging it:** routines pre-fill what you did last time as it was, without the overload. There's no clock or rest timer.
- **Changing the day:** an open workout can move to any of those days, or back to today, from the logger ("Change day"), until you finish it. The sets you logged stay; the last-time column and the live points follow the new day. A workout moved to a past day stops being "training now", but a crew already told you were coming isn't told again.

## Repeating a workout

The Train start screen lists your last few workouts, one per set of exercises (three Push days show once), newest first. Tapping one starts it again: the same name, routine and exercises, custom ones included, each with the sets you completed exactly as they were (no overload: a repeat repeats; starting the routine is what loads numbers to beat). The sets come in already logged, as ordinary numbers that count right away, so you change or remove only what went differently. Exercises you skipped are left out. Today or a past day, it's the same. With no signal it starts from the sets `GET /api/workouts/recent` already sent, so the phone repeats it too.

## Progressive overload

When a routine starts, every set is pre-filled from the last session:

- Barbell lifts: +2.5 kg, same reps
- Other weighted lifts and bodyweight: same load, +1 rep
- Cardio: +1 minute, same distance

The logger shows your current PR on each exercise, the last-time values per set and a "Loaded to beat last time" hint.

## Ranks (lifetime, ATUS Climb camps)

Seven camps at 1,500-point steps up to Unstoppable at 9,000 (`game.rank_step`, `game.rank_count`), then four higher camps, each further than the one before (`game.high_camps`), with the summit, Legend, at 50,000, the same as the Legend badge. Adding the higher camps changed nobody's rank. The camps sit evenly along the trail, so a marker's place is read between the two camps around it. In "This week" mode the map keeps seven even camps on a 1,500-point week.

| # | EN | ES | From |
|---|---|---|---|
| 0 | Rookie | Novato | 0 |
| 1 | Grinder | Guerrero | 1,500 |
| 2 | Iron | Hierro | 3,000 |
| 3 | Steel | Acero | 4,500 |
| 4 | Beast | Bestia | 6,000 |
| 5 | Titan | Titán | 7,500 |
| 6 | Unstoppable | Imparable | 9,000 |
| 7 | Colossus | Coloso | 12,000 (+3,000) |
| 8 | Mythic | Mítico | 18,000 (+6,000) |
| 9 | Immortal | Inmortal | 30,000 (+12,000) |
| 10 | Legend | Leyenda | 50,000 (+20,000) |

## ATUS Climb (the leaderboard)

- A topographic SVG map with a winding trail from Rookie (bottom) to Legend (summit). Each person's marker sits along the trail by points. Markers that would overlap are nudged along the trail's normal.
- Toggle between **All time** and **This week**.
- Your marker is volt yellow with a halo. A red dot means training now. 🎯 marks the bounty target.
- After finishing a workout, your marker animates up the trail, and a toast announces who you passed.
- The side panel shows your rank, points, goal pips, the gap to the person above, your lead over the person below, the next camp, "You vs 4 weeks ago" (strength %, volume %, workouts), and a weekly recap entry.
- Rope order: the ranked list with each person's pips and status.

## Festivities

The app dresses up a little for each festivity: a thin garland along the top edge, an accessory on the logo, and a greeting for the crew on ATUS Climb. Nothing moves, and nothing changes points. Days are the crew's calendar days, in its time zone.

- **Christmas:** December 1 to 30.
- **New Year:** December 31 to January 15.
- **Carnival:** the Saturday to Tuesday before Ash Wednesday.
- **Easter:** Holy Week, Palm Sunday to Easter Sunday.
- **Halloween:** October 25 to 31.
- **For crews in Argentina only:** the national days (May 25, June 20 and July 9, each with the day before), Friends' Day (July 18 to 20) and spring (September 21 to 27).

## Self-improvement

- **You vs 4 weeks ago:** strength (mean e1RM change across squat, bench and deadlift), volume (last 3 weeks vs the 3 before), workouts (last 4 weeks vs the 4 before).
- **Most improved** (Hall of fame): ranks the crew by improvement against themselves this month, so last place on the rope can win it.
- **Better than last time** bonus and badge.

## Social

- **Feed:** finished workouts (title, duration, sets, kg, +% vs last time, PR banner, expandable exercise list), badge unlocks, rank-ups and inactivity nudges ("Matex hasn't trained in 3 days" with a Nudge button).
- **Reactions:** 👊 and 🔥 (toggle), comments with quick replies.
- **Notifications** (inbox + toast): someone passed you, someone close behind and training now, new bounty, weekly recap ready, reactions, comments on your post and on posts you commented on, duel accepted, goal hit, an admin changing your points.
- **Training now:** live "who's at the gym" chips with their current activity.
- **What's new:** when a feature ships, members hear about it once, as one bell notification that opens the What's new page (also in the profile menu). Several features since your last visit roll into one notification. It never toasts, pops up or emails, and it isn't sent to someone who joined after the feature came out.
- **Weekly recap:** story-style slides (crew total, biggest climber, heaviest PR, your week, most improved, this week's event). This is the one place where the bold, loud visual treatment is allowed.

Reactions work like a chat: any emoji, on posts and comments, on your own too. Hovering one shows its name and who used it, and the picker's search forgives typos. The picker's data comes from this server, not a CDN. A post can be answered with a picture. The Hype crew badge counts posts of others you reacted to, not emoji, so piling them on earns nothing.

Every uploaded image is rebuilt from its pixels on the server, so location, camera, dates and anything else in the file are gone whatever the client sends. Images are stored without a file name and served as `gymbros-<hash>.jpg`.

## Competition mechanics

- **Weekly quests** (reset Monday): Leg day twice (150), Push, pull and legs (120), Move 20 tonnes (200), Run 20 km or swim 5 km (200), Sixty cardio minutes (100).
- **Crew quest:** the crew climbs 4,000 pts in a week → +200 each. Shown as a stacked bar per person.
- **Duels:** a 1v1 until Sunday night, by points or by bench volume, with a stake ("Loser buys the protein shakes"). The opponent accepts or declines. The winner gets 150 once the week is over (paid into the new week); a tie pays nobody.
- **Bounty:** every week the bounty is on the all-time leader; the first member to pass them that week takes 150 (then it's claimed until Monday). Checked after quests and the crew quest, before badges.
- **Weekly event:** one twist per crew-local week, shown as a timed event with how long it has left until Sunday night. The events take turns, in the order of `game.weekly_events` in settings.json: **Leg day x2** (every set of a Legs exercise), **Push day x2** and **Pull day x2** (every set of an exercise the catalog marks push or pull, whatever its group), each paying `scoring.event_set_bonus` (+5) per set, and **Cardio x2** (`scoring.event_cardio_minute_bonus`, +2 per cardio minute, which doubles the minute rate, so runners and swimmers get a week too). It pays in any workout, whatever the routine, and the exercises it boosts are marked x2 in the logger and the exercise picker. Stretching and custom exercises never count.
  - **Schedule.** `game.weekly_event_anchor` (a Monday, 2026-11-30) gets the first event and each week after it the next, starting over at the end; weeks before the anchor count as Leg day x2, the only event before the rotation. The schedule depends only on the date, so a restart or a deploy picks up where the calendar is.
  - **A week keeps its event.** The first time a crew's week is needed, its event is stored (`weekly_events`, one row per crew and week). A changed rotation only reaches weeks that haven't started, and a workout logged or edited into last week pays last week's event.
  - `GAME_WEEKLY_EVENTS=none` turns events off. The definitions live in `resources/weekly_events.json`; names and descriptions in the web catalogs.

## Badges (45)

| Badge | Condition | Pts |
|---|---|---|
| First tracks | First workout | 50 |
| Better than yesterday | Beat last-time volume on 5 workouts | 150 |
| Two plates | Back squat 140 kg × 1 | 200 |
| Hundred tonnes | 100 t lifetime volume | 150 |
| Iron month | 4 goal weeks in a row | 150 |
| Plate club | Bench press 100 kg | 200 |
| Ten K | Run 10 km in one go | 200 |
| Full mile | Swim 1.5 km in one go | 200 |
| The long road | Run 100 km or swim 25 km in total | 150 |
| Dawn patrol | 5 workouts finished before 07:00 | 100 |
| Leg day loyalist | 10 leg days | 150 |
| Bounty hunter | Claim a bounty | 100 |
| Rope team | 3 crew quests | 200 |
| Hype crew | 50 reactions given | 50 |
| Trash talker | 10 comments | 50 |
| Night owl | Finish a workout after 22:00 | 75 |
| Comeback | Return after 14 days away | 100 |
| Unstoppable | Reach 9,000 pts | 300 |
| Limber | Stretch in 10 sessions (alone or in a workout) | 100 |
| Quarter million | Log 250,000 steps in total | 150 |
| Engine | 5 hours of timed sports (Muay Thai, boxing, HIIT, jump rope, stair climber) | 150 |
| Iron hold | Hold for 20 minutes in total (L-sit, front lever, crow pose…) | 150 |

Every kind of training has one: lifting, running, swimming, all cardio, stretching, steps, timed sports and calisthenics holds. Steps are checked when you log them, the rest when a workout or stretching session is finished.

### The hard tier (23)

The same measures, much further: months or a year of training, or a lift most people never reach. Each is listed right after its easy version and drawn with a double outline. Comeback has none, so leaving isn't rewarded.

| Badge | Condition | Pts |
|---|---|---|
| Lifer | 200 workouts | 400 |
| Never satisfied | Beat last-time volume on 50 workouts | 300 |
| Three plates | Back squat 180 kg × 1 | 400 |
| Thousand tonnes | 1,000 t lifetime volume | 400 |
| Iron season | 26 goal weeks in a row | 500 |
| Big bench | Bench press 140 kg | 400 |
| Two hundred club | Deadlift 200 kg | 400 |
| Half marathon | Run 21.1 km in one go | 400 |
| Open water | Swim 5 km in one go | 400 |
| Thousand kilometres | Run 1,000 km or swim 250 km in total | 500 |
| Sunrise regular | 50 workouts finished before 07:00 | 300 |
| Leg day legend | 100 leg days | 400 |
| Most wanted | Claim 10 bounties | 400 |
| Summit team | 25 crew quests | 400 |
| Hype machine | 500 reactions given | 200 |
| Commentator | 100 comments | 150 |
| Night shift | 25 workouts finished after 22:00 | 300 |
| Legend | Reach 50,000 pts | 500 |
| Rubber band | Stretch in 100 sessions | 300 |
| Two million steps | Log 2,000,000 steps in total | 400 |
| Fight camp | 50 hours of timed sports | 400 |
| Statue | Hold for 3 hours in total | 400 |
| Sixty-second L-sit | An L-sit held 60 s in one set | 300 |

## Steps

Log steps for a day, or a total for a period such as the last 3 days, on a calendar, from today back as far as a past workout can go (`game.past_workout_days`).

The balance: 1 point every 250 steps (`scoring.steps_per_point`), up to 20,000 steps a day (`scoring.steps_daily_cap`), so a 10,000 step day pays 40 and a week of them about what one solid workout pays. Steps add to training and never replace it:

- A day counts once. A period can't overlap days already logged.
- Past the cap more steps pay nothing, and a period's cap is its days times the daily one, since a total can't say how the steps were spread.
- Steps go into ATUS Climb like any points, split between weeks by days when a period crosses one. They don't count as a workout, so they don't touch the weekly goal, quests or the workout badges; they have their own, Quarter million, checked when you log them.
- The crew sees each entry on the Activity tab, and can react and comment like on any post. Logging steps notifies nobody. Taking an entry back takes its post, and what was said under it.
- Something logged can be taken back, with its points, for 2 days (`game.edit_workout_days`).

`/climb/steps` is a section of ATUS Climb, one tap from the points climb, with the crew on its own climb by steps, the same mountain with camps up to a summit of 70,000 this week (`game.steps_week_summit`, 10,000 a day) or 1,500,000 all time (`game.steps_all_summit`), opening on all time like the points climb, and your last two weeks day by day. A total for a period is spread evenly over its days wherever steps are counted by day or week.

## Timed sports, no weight and custom exercises

Point balance rules for anything that isn't a lift with a weight or a distance:

- **Timed sports** (Muay Thai, boxing, HIIT, jump rope, stair climber) log minutes only. Each minute pays like cardio, plus an effort credit (`minute_effort_km` in the catalog, 8 km an hour), so an hour pays about 232 points, in line with a 10 km run at about 250. They count as a workout towards the weekly goal, and have no PR: longer isn't a record.
- **No weight**: any weighted exercise can be done with just your body (`load_kg` 0, no bar). Sets pay as usual, with no volume and no PR, because there's no weight to measure.
- **Holds** (L-sit, Hanging L-sit, Front lever, Crow pose, Crane pose, Planche lean) log seconds per set, plus any added kg, and are stored where a lift keeps its reps. Each has `hold_s_per_rep` in the catalog: the seconds that count as one rep of bodyweight (80 kg + added), so a solid hold (20 s of L-sit, 10 s of front lever, 30 s of crow) pays like a set of 10 bodyweight reps, and an hour of holds pays about what an hour of lifting does. The harder the hold, the fewer seconds a rep takes. A longer hold is a PR, measured the same way; the first one sets the baseline. Holds have no e1RM chart, and pre-fill adds a second.
- **Custom exercises** have a name the member types, stored on the sets (`custom_name`). They pay nothing, because a name anyone can type can't be balanced. A workout of only custom exercises can be finished and appears on the feed, but pays nothing, unlocks nothing and doesn't count towards the weekly goal.

## Exercise catalog (v1)

Each exercise has an id, an English name, a group (Chest, Legs, Back, Shoulders, Arms, Core, Calisthenics, Cardio, Mobility; the exercise picker lists them under these headings), a type (`w` weight × reps, `bw` bodyweight ± kg × reps, `h` a hold: bodyweight + kg × seconds, `c` cardio minutes + km, `s` stretching minutes), a `barbell` flag, a push/pull/legs class, and for cardio a `km_factor`.

Bench press, Incline dumbbell press, Cable fly, Back squat, Romanian deadlift, Leg press, Walking lunge, Leg curl, Deadlift, Barbell row, Pull-up, Lat pulldown, Overhead press, Lateral raise, Barbell curl, Dips, Outdoor run, Treadmill run, Rowing machine, Pool swim, Stretching.

Routines: Push day (bench, ohp, incline, dips), Pull day (deadlift, row, pull-up, curl), Leg day (squat, rdl, leg press, lunge), Calisthenics (parallette push-up, L-sit, front lever, crow pose, planche lean), Cardio (treadmill, rower), Run (outdoor run), Swim (pool swim), Stretching, and Empty workout.

## i18n

- English and Spanish are complete for every screen, line item, feed event, notification and recap slide.
- **Spanish uses classic English gym terms.** Exercise names stay in English (Bench press, Back squat, RDL…), and so do routine names (Push day, Pull day, Leg day) and the core vocabulary: sets, reps, PR, 1RM, spotter, "Light weight", "Beast mode". Sentences around them stay Spanish: "Nuevo PR: Bench press 110 kg × 3", "12 sets completados", "Nunca se salta el leg day". Muscle groups and the general UI are Spanish (Pecho, Piernas, Retos, Actividad).
- Exercise search also matches Spanish aliases (typing "sentadilla" finds Back squat).
- Numbers use the locale format (`3,880` / `3.880`).

## Public landing page

Anyone can see `/` without signing in: a sample crew on the real map and rope order with a demo that finishes a workout, an hour of each sport compared, what every task pays and every achievement. All numbers come from the public `GET /api/rules`, so the page can't drift from what the game pays.

## Joining a crew

A crew's invite link (`/invite/<code>`) shows the crew's name and size before signing in, and joins you to the crew once you're signed in, whether your account is new or existing. Share it from the profile menu. Typing the code still works. It's one crew per person: if you're already in another crew the link says so and moves nobody.

An invite code can have a maximum number of uses and an expiry. A code that's used up or expired stops working and says why. People who already joined stay.

## Email

Sent through Resend. Nothing goes out without `RESEND_API_KEY` on the server, and the backoffice says so.

- **Welcome email:** when someone signs up with Google. It can be turned off in the backoffice.
- **Weekly digest:** on Monday morning, from an hour chosen in the backoffice, in each crew's time zone: your week, the crew's total, the biggest climber and the heaviest PR, in your language. **It starts off** until an admin turns it on. A crew with no points last week gets nothing. Each member gets it once a week, however many servers are looking. If sending fails, it tries again on the next look that Monday.
- **Messages from admins:** the backoffice can write to everyone, one crew or one person, in plain text. It shows how many people a message reaches before sending, and the log keeps the subject, not who got it or what it said.
- **Stopping them:** the digest and messages from admins can be turned off in settings or from the link in each email, without signing in. Mail apps can offer one-click unsubscribe. People who stopped them are skipped. The welcome email and invites aren't affected.

## Privacy policy

The code is open and anyone can run a copy, so the legal pages never name a person. “We” means whoever runs that copy, and the contact address is set when building (`VITE_CONTACT_EMAIL`).

`/privacy` follows Google's OAuth verification requirements (support.google.com/cloud/answer/13806988): what Google data is accessed, how it's used, who it's shared with, how it's protected, retention and deletion, and a Limited Use statement. It's plain HTML, linked from the home page and from settings. Everything it says has to be true of the code: when data handling changes, change the policy and tell members in the app before the change applies.

## Terms and training at your own risk

`/terms` makes clear that GYMBROS is a hobby project, not advice, and that each person trains at their own risk and is responsible for what they do: separate sections on acceptance (and a parent or guardian for minors), no medical or coaching advice, the risk of exercise and accepting it, your own responsibility, points as only a game, other people and services (including tools and AI agents given an API key), no warranty, limitation of liability, a release, an indemnity, what the law keeps, and ending. `/privacy` adds that training data isn't a medical record and that no system is perfectly secure.

**Accepting them is explicit and recorded.** After signing in, and before anything else, `/accept` lists the key points, links the full texts and asks for a tick ("I train at my own risk and I alone am responsible for what I do"); the button stays off until then. The version (`legal.terms_version`) and time are stored on the account and included in Download my data. Changing the version asks everyone again; declining logs out.

These texts are a good-faith draft, not legal advice: how far a waiver holds depends on where people live (consumer law in many countries keeps liability for injury that can't be waived), so the person running a copy should have them reviewed.

## Your account

The avatar opens a menu with your profile, achievements, what's new, Profile and settings, feedback, inviting friends and log out. Profile and settings is also a button on the You tab. It's a page of its own under the You tab (`/me/settings/…`), one section at a time: **Profile**, **Gyms**, **App** (language, low signal, emails), **Your data** (download, AI agents) and **Account** (who you're signed in as, log out, the terms, deleting your account). On a phone the sections are tabs at the top that scroll sideways; on a wide screen they're a list beside the page. It opens on Profile, which shows how your crew sees you as you change it.

- **Your profile:** your name; your picture, either uploaded or up to two characters as a person counts them, so emoji work (a family emoji is one); and your color, from eleven presets or any color from the picker. A new name changes your characters only if you never chose your own. An uploaded picture is cropped square and resized on your device before it's sent, which also drops its metadata, and only you, your crew and admins can see it.
- **The other sections:** your gyms and language, downloading your data, and deleting your account and everything in it by typing your email.
- **Your data:** Download my data gives you a JSON file with every finished session (its sets as logged, gym, day and what it paid), every step entry (its days, steps and points), your PRs and your gyms. Photos appear as links, which need you signed in.
- **Send feedback:** in the menu, an idea, a bug or anything else, up to 10 a day. Admins read it in the backoffice and it goes when the account goes.
- **AI agents:** in settings, make a personal API key for an AI agent (Claude Code, Codex, Gemini CLI or anything that speaks MCP or HTTP) so it can read your training and log workouts and steps you describe in words. See below.

## AI agents

A member connects an agent with a personal API key, made in settings under AI agents.

- **A key** has a name, can be read only or also log workouts and steps, and stops working after 30 days, 90 days, a year, or never (90 by default). Up to 10 per account, only after accepting the terms. It's shown once, with what to paste into Claude Code, Codex, Gemini CLI or any other client, and then only its last 4 characters. Revoking it cuts access on the next request; so does it expiring, or the terms changing until they're accepted again. Keys go with the account.
- **What an agent can do:** see who it acts as, today and the days a workout can be logged for (the same as Change day); search the catalog in English or Spanish; read routines, stats, PRs, the climb and recent workouts; preview what a workout would pay; and, with a key that can write, log a workout that's already done or steps. A logged workout goes through the same path as one sent from a phone with no signal: scored by the server, posted to the feed, counted for the goal, quests and badges. An agent never sends points.
- **Two ways in:** MCP at `/api/mcp` (what agents use) and plain HTTP under `/api/agent` (for scripts), both with the key as a Bearer token and described at `/api/docs`. Each key gets 120 requests a minute. A key opens nothing else in the API, and a signed-in session doesn't open these.
- **Taking one back:** with a key that can write, an agent can delete a workout logged by mistake, for the same 2 days and with the same effects as deleting it in the app.
- **Not yet:** agents can't edit a workout, or save routines of your own (there are none in the app yet); they use the built-in routines and log what you did.

## Backoffice

`/admin` is for the accounts listed in the `ADMIN_EMAILS` server setting. Nobody can grant it from the app.

- **Overview:** accounts, crews, workouts, and the last 7 days.
- **Crews:** create, rename, change the time zone. Set a custom invite code (4 to 12 letters and digits), maximum uses and an expiry, or replace the code with a random one. A new code stops the old one working and starts counting from zero; members stay. Email someone the invite link: they join when they open it and sign in. If the email can't be sent, the link is offered to copy.
- **Accounts:** search, adjust points with a reason (±5,000, counted like any other points; the member gets a notification with the amount and the reason), remove from a crew (history stays), delete.
- **Feedback:** what members sent, newest first, with who sent it, to mark as handled.
- **Email:** the welcome email and weekly digest on or off, the digest's hour, a test digest to yourself, and a box to write to members.
- **Log:** every change, with who made it. It stores ids, so a deleted account leaves no personal data behind.

## Not in v1

Decided against: a kg/lb toggle (the crew lifts in kg), and photo or video proof for PRs (the crew trusts what anyone logs; a mistake is fixed by editing or deleting the workout within 2 days).

Not yet, tracked in `BACKLOG.md`: multiple crews per user, push notifications, Apple/Google Health import.
