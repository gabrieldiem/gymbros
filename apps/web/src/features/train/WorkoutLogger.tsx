import { CalendarDays, Flag, Trash2, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import type { Catalog, Week, Workout } from '../../api/train';
import { CountUp } from '../../components/CountUp';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Sheet } from '../../components/Sheet';
import { useI18n } from '../../i18n/context';
import { formatDay } from '../../i18n/formatDay';
import { formatElapsed } from './format';
import { GymSelect } from './GymSelect';
import { LeftOpenSheet } from './LeftOpenSheet';
import { PastDaySheet } from './PastDaySheet';
import { useWorkoutDraft, type Draft } from './useWorkoutDraft';
import { WorkoutExercises } from './WorkoutExercises';
import { WorkoutPhoto } from './WorkoutPhoto';
import styles from './WorkoutLogger.module.css';

type Props = {
  workout: Workout;
  catalog: Catalog;
  week: Week | undefined;
  finishing: boolean;
  finishError: unknown;
  discarding: boolean;
  onFinish: (flush: () => Promise<void>, draft: Draft) => void;
  onDiscard: () => void;
  /** Carry on with a workout left open: its clock starts again. */
  onResume: () => void;
};

function useElapsed(startedAt: string): string {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return formatElapsed(now - Date.parse(startedAt));
}

/** Shows "+N" next to the live points whenever the server's total goes up. */
function usePointsGain(points: number): { gain: number; key: number } {
  const previous = useRef(points);
  const [state, setState] = useState({ gain: 0, key: 0 });
  useEffect(() => {
    const gain = points - previous.current;
    previous.current = points;
    if (gain > 0) setState((s) => ({ gain, key: s.key + 1 }));
  }, [points]);
  return state;
}

function nthText(t: ReturnType<typeof useI18n>['t'], week: Week | undefined): string {
  if (!week) return '';
  const nth = week.workouts + 1;
  const tag = nth === week.target ? t('goal_tag') : nth > week.target ? t('over_tag') : '';
  return `, ${t('workout_n', { n: nth })}${tag}`;
}

export function WorkoutLogger(props: Props) {
  const {
    workout,
    catalog,
    week,
    finishing,
    finishError,
    discarding,
    onFinish,
    onDiscard,
    onResume,
  } = props;
  const { t, n, lang } = useI18n();
  const { draft, update, livePoints, status, flush } = useWorkoutDraft(workout);
  const past = draft.performed_on;
  const [changingDay, setChangingDay] = useState(false);
  const elapsed = useElapsed(workout.started_at);
  const gain = usePointsGain(livePoints);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  // Asked once, when you come back to a workout left open, not while you're logging in it.
  const [leftOpen, setLeftOpen] = useState(() => Boolean(workout.idle) && !workout.local);
  const exerciseById = (id: string) => catalog.exercises.find((e) => e.id === id);
  // A workout started with no signal has no week of its own from the server: this week's, then.
  const event = workout.weekly_event ?? week?.event ?? null;
  const stretchOnly =
    draft.exercises.length > 0 &&
    draft.exercises.every((e) => exerciseById(e.exercise_id)?.type === 's');

  return (
    <section aria-labelledby="logger-title">
      <h1 id="logger-title" className="sr-only">
        {draft.name || t('wk_default')}
      </h1>
      <div className={styles.head}>
        <div className={styles.grow}>
          <input
            className={styles.name}
            value={draft.name}
            maxLength={60}
            aria-label={t('workout_name')}
            onChange={(e) => update((d) => ({ ...d, name: e.target.value }))}
          />
          <span className={styles.meta}>
            <span>
              {past ? (
                t('past_for', { day: formatDay(lang, past) })
              ) : (
                <>
                  {/* Its clock means nothing until it's picked up again. */}
                  {workout.idle ? t('left_open_bar') : <span role="timer">{elapsed}</span>}
                  {stretchOnly ? `, ${t('stretch_only')}` : nthText(t, week)}
                </>
              )}
            </span>
            {Boolean(week?.past_days.length) && (
              <button type="button" className={styles.day} onClick={() => setChangingDay(true)}>
                <CalendarDays size={14} aria-hidden="true" />
                {t('past_change')}
              </button>
            )}
          </span>
          <GymSelect value={draft.gym} onChange={(gym) => update((d) => ({ ...d, gym }))} />
        </div>
        <div className={styles.live} aria-live="polite">
          {gain.gain > 0 && (
            <span key={gain.key} className={styles.float} aria-hidden="true">
              +{n(gain.gain)}
            </span>
          )}
          {workout.local ? (
            <span className={styles.localPoints}>{t('offline_points')}</span>
          ) : (
            <>
              <b data-testid="live-points">
                <CountUp value={livePoints} format={n} durationMs={500} />
              </b>
              <span>{t('pts_so_far')}</span>
            </>
          )}
        </div>
      </div>

      <WorkoutExercises
        exercises={draft.exercises}
        onChange={(change) => update((d) => ({ ...d, exercises: change(d.exercises) }))}
        catalog={catalog}
        past={past !== null}
        event={event}
      />

      {!workout.local && <WorkoutPhoto workoutId={workout.id} url={workout.photo_url} />}

      <p className={styles.status} role="status">
        {status === 'saving' ? t('saving') : status === 'error' ? t('save_failed') : ''}
      </p>
      <FormError error={finishError} />
      {/* Both stick above the dock while you scroll, and settle here at the end of the workout. */}
      <div className={styles.finishBar} data-floats="finish-bar">
        <Button
          icon={Trash2}
          variant="ghost"
          className={styles.discard}
          onClick={() => setConfirmDiscard(true)}
        >
          {t('discard')}
        </Button>
        <Button icon={Flag} onClick={() => onFinish(flush, draft)} disabled={finishing}>
          {finishing ? t('finishing') : t('finish')}
        </Button>
      </div>
      <p className={styles.risk}>{t('train_own_risk')}</p>

      {changingDay && week && (
        <PastDaySheet
          days={week.past_days}
          withToday
          current={past}
          onPick={(day) => {
            update((d) => ({ ...d, performed_on: day }));
            setChangingDay(false);
          }}
          onClose={() => setChangingDay(false)}
        />
      )}
      {leftOpen && (
        <LeftOpenSheet
          workout={workout}
          finishing={finishing}
          discarding={discarding}
          error={finishError}
          onFinish={() => onFinish(flush, draft)}
          onKeep={() => {
            onResume();
            setLeftOpen(false);
          }}
          onDiscard={onDiscard}
          onClose={() => setLeftOpen(false)}
        />
      )}
      {confirmDiscard && (
        <Sheet title={t('discard_q')} onClose={() => setConfirmDiscard(false)}>
          <div className={styles.confirm}>
            <Button
              icon={Trash2}
              className={styles.danger}
              wide
              disabled={discarding}
              onClick={onDiscard}
            >
              {t('discard_yes')}
            </Button>
            <Button icon={X} variant="quiet" wide onClick={() => setConfirmDiscard(false)}>
              {t('cancel')}
            </Button>
          </div>
        </Sheet>
      )}
    </section>
  );
}
