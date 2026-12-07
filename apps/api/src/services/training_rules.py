"""Pure training rules shared by scoring, pre-fill and history: e1RM, load, overload, weeks."""

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from services.catalog import Exercise

BARBELL_STEP_KG = 2.5
# 20 km/h run-equivalent. Faster is a typo, and a typo mustn't pay or set an unbeatable PR.
_MAX_EFFORT_KM_PER_MINUTE = 1 / 3
# Below this (a 250 m swim) a distance is too short to compare fairly.
_MIN_PR_EFFORT_KM = 1.0
_RIEGEL_EXPONENT = 1.06
# A workout nobody has logged anything in for this long was left open: nobody trains that long
# without touching the logger. Overridden by game.idle_workout_hours.
DEFAULT_IDLE_AFTER = timedelta(hours=4)


@dataclass(frozen=True, slots=True)
class LoggedSet:
    """One set as logged: load + reps, or minutes + km for cardio."""

    load_kg: float | None = None
    reps: int | None = None
    minutes: int | None = None
    km: float | None = None
    done: bool = False
    # The bar inside load_kg, for showing disks + bar. Scoring only reads load_kg.
    bar_kg: float | None = None


def is_completed(exercise: Exercise, logged: LoggedSet) -> bool:
    """Checked off and not empty (reps for lifts, minutes for cardio)."""
    if not logged.done:
        return False
    if exercise.is_cardio or exercise.is_stretch:
        return (logged.minutes or 0) > 0
    return (logged.reps or 0) > 0


def effective_load(exercise: Exercise, load_kg: float | None, bodyweight_kg: float) -> float:
    """Bodyweight exercises and holds lift the body plus any added load."""
    added = load_kg or 0.0
    return bodyweight_kg + added if exercise.type in ("bw", "h") else added


def effective_reps(exercise: Exercise, reps: int | None) -> float:
    """Reps, or for a hold its seconds as the bodyweight reps they're worth."""
    if exercise.is_hold and exercise.hold_s_per_rep:
        return (reps or 0) / exercise.hold_s_per_rep
    return float(reps or 0)


def set_volume(exercise: Exercise, logged: LoggedSet, bodyweight_kg: float) -> float:
    """Load × reps, with a hold's seconds turned into reps."""
    load = effective_load(exercise, logged.load_kg, bodyweight_kg)
    return load * effective_reps(exercise, logged.reps)


def estimated_1rm(load_kg: float, reps: float) -> float:
    """Epley: load × (1 + reps / 30)."""
    return load_kg * (1 + reps / 30)


def effort_km(exercise: Exercise, logged: LoggedSet) -> float:
    """The distance as run-equivalent km, so sports compare: a swim km counts as 4."""
    if exercise.is_timed:
        return (logged.minutes or 0) * exercise.minute_effort_km
    distance = (logged.km or 0.0) * exercise.km_factor
    return min(distance, (logged.minutes or 0) * _MAX_EFFORT_KM_PER_MINUTE)


def endurance_score(exercise: Exercise, logged: LoggedSet) -> float | None:
    """The cardio counterpart of e1RM: higher when you go further or faster.

    Riegel's formula says time grows with distance^1.06, so distance^1.06 / time compares a fast
    5 km with a slower 10 km. None when the effort is too short to count.
    """
    if exercise.is_timed:
        return None  # Nothing to beat but the clock, and longer isn't a record.
    effort = effort_km(exercise, logged)
    if effort < _MIN_PR_EFFORT_KM:
        return None
    return 1000 * effort**_RIEGEL_EXPONENT / (logged.minutes or 1)


def overload(exercise: Exercise, last: LoggedSet) -> LoggedSet:
    """The pre-filled set for next time: +2.5 kg on barbell lifts, else +1 rep; cardio +1 min.

    Stretching pays the same however long it is, so there's nothing to beat.
    """
    if exercise.is_stretch:
        return LoggedSet(minutes=last.minutes)
    if exercise.is_cardio:
        return LoggedSet(minutes=(last.minutes or 0) + 1, km=last.km)
    if exercise.barbell and last.load_kg:
        return LoggedSet(load_kg=last.load_kg + BARBELL_STEP_KG, reps=last.reps, bar_kg=last.bar_kg)
    return replace(last, reps=(last.reps or 0) + 1, done=False, minutes=None, km=None)


def is_idle(last_active: datetime, now: datetime, idle_after: timedelta) -> bool:
    """Left open: nothing logged since `last_active` for longer than `idle_after`. It isn't
    training now, and the member is asked what to do with it."""
    return now - last_active > idle_after


def week_start(moment: datetime, time_zone: str) -> date:
    """The Monday of the crew-local week that contains `moment` (must be timezone-aware)."""
    local = moment.astimezone(ZoneInfo(time_zone)).date()
    return local - timedelta(days=local.weekday())


def local_noon(day: date, time_zone: str) -> datetime:
    """When a past workout counts as done: the day is all we ask for, and noon stays clear of
    the dawn and night badges."""
    return datetime.combine(day, time(12, 0), ZoneInfo(time_zone))


def performed_at(performed_on: date | None, time_zone: str, now: datetime) -> datetime:
    """When a workout counts as done: its past day, or now for one happening now."""
    return local_noon(performed_on, time_zone) if performed_on else now


def past_days(now: datetime, time_zone: str, days: int) -> tuple[date, ...]:
    """The days a forgotten workout can be logged for, newest first. Today isn't one of them."""
    today = now.astimezone(ZoneInfo(time_zone)).date()
    return tuple(today - timedelta(days=back) for back in range(1, days + 1))


def week_end(moment: datetime, time_zone: str) -> datetime:
    """When the crew-local week that contains `moment` ends: the next Monday at 00:00."""
    monday = week_start(moment, time_zone) + timedelta(days=7)
    return datetime.combine(monday, time(0, 0), ZoneInfo(time_zone))


def goal_streak_before(this_week: date, workouts_by_week: dict[date, int], target: int) -> int:
    """Consecutive goal weeks (≥ target workouts) ending the week before `this_week`."""
    streak = 0
    week = this_week - timedelta(weeks=1)
    while workouts_by_week.get(week, 0) >= target:
        streak += 1
        week -= timedelta(weeks=1)
    return streak
