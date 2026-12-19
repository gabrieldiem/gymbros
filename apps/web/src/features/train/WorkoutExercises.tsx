import { GripVertical, Plus } from 'lucide-react';
import { useId, useState, type ReactNode } from 'react';

import type { Catalog, SetData, WeeklyEvent } from '../../api/train';
import { Button } from '../../components/Button';
import { cx } from '../../components/cx';
import { eventBoosts } from '../../components/weeklyEvent';
import { useI18n } from '../../i18n/context';
import { ExerciseCard } from './ExerciseCard';
import { ExercisePicker } from './ExercisePicker';
import { PlateCalculator } from './PlateCalculator';
import { StretchCard } from './StretchCard';
import { move, useReorder } from './useReorder';
import type { DraftExercise } from './useWorkoutDraft';
import styles from './WorkoutLogger.module.css';

let lastKey = 0;
const newKey = () => `exercise-${++lastKey}`;

type Props = {
  exercises: DraftExercise[];
  onChange: (change: (exercises: DraftExercise[]) => DraftExercise[]) => void;
  catalog: Catalog;
  /** It already happened, so there's nothing to beat. */
  past: boolean;
  /** The event of the workout's week: the exercises it boosts are marked x2. */
  event: WeeklyEvent | null;
};

/** The exercises of a workout and adding more, in the logger and when editing a finished one. */
export function WorkoutExercises({ exercises, onChange, catalog, past, event }: Props) {
  const { t } = useI18n();
  const [picking, setPicking] = useState(false);
  const [plates, setPlates] = useState<{ disks: number; bar: number } | null>(null);
  const [moved, setMoved] = useState('');
  // A key per exercise that moves with it, so a card isn't rebuilt when the order changes and
  // can unfold where it lands. Kept in step with every change made here; anything else that
  // changes the count (a draft loading) gets fresh keys for the new ones.
  const [keys, setKeys] = useState(() => exercises.map(newKey));
  if (keys.length !== exercises.length) {
    setKeys(exercises.map((_, i) => keys[i] ?? newKey()));
  }
  const hint = useId();
  const exerciseById = (id: string) => catalog.exercises.find((e) => e.id === id);
  const nameOf = (entry: DraftExercise) =>
    entry.custom_name ?? exerciseById(entry.exercise_id)?.name ?? '';

  const moveExercise = (from: number, to: number) => {
    const entry = exercises[from];
    onChange((list) => move(list, from, to));
    setKeys((current) => move(current, from, to));
    if (entry) {
      setMoved(t('moved_ex', { name: nameOf(entry), n: to + 1, total: exercises.length }));
    }
  };
  const { list, drag, handleProps, itemStyle } = useReorder(exercises.length, moveExercise);
  const handle = (index: number, entry: DraftExercise): ReactNode =>
    exercises.length > 1 && (
      <button
        type="button"
        className={styles.grip}
        aria-label={t('reorder_ex', { name: nameOf(entry) })}
        aria-describedby={hint}
        {...handleProps(index)}
      >
        <GripVertical size={18} aria-hidden="true" />
      </button>
    );
  const folded = drag !== null;

  const setSets = (index: number, sets: SetData[]) =>
    onChange((list) => list.map((e, i) => (i === index ? { ...e, sets } : e)));
  const removeExercise = (index: number) => {
    onChange((list) => list.filter((_, i) => i !== index));
    setKeys((current) => current.filter((_, i) => i !== index));
  };
  const addExercise = (id: string, customName?: string) => {
    const exercise = exerciseById(id);
    const single = exercise?.type === 'c' || exercise?.type === 's';
    const empty: SetData = {
      load_kg: null,
      reps: null,
      minutes: exercise?.default_minutes ?? null,
      km: null,
      done: false,
    };
    const sets = Array.from({ length: single ? 1 : 3 }, () => ({ ...empty }));
    setKeys((current) => [...current, newKey()]);
    onChange((list) => [
      ...list,
      {
        exercise_id: id,
        sets,
        previous_sets: [],
        ...(customName ? { custom_name: customName } : {}),
      },
    ]);
    setPicking(false);
  };

  return (
    <>
      {/* While one is dragged, every card folds to its name, so the whole list fits on screen. */}
      <div ref={list} className={styles.exercises} data-dragging={folded ? '' : undefined}>
        {exercises.map((entry, i) => {
          const exercise = exerciseById(entry.exercise_id);
          const firstSet = entry.sets[0];
          let card: ReactNode = null;
          if (exercise?.type === 's' && firstSet) {
            card = (
              <StretchCard
                exercise={exercise}
                set={firstSet}
                onChange={(set) => setSets(i, [set])}
                onRemove={() => removeExercise(i)}
                handle={handle(i, entry)}
                compact={folded}
              />
            );
          } else if (exercise) {
            card = (
              <ExerciseCard
                exercise={exercise}
                entry={entry}
                onChange={(sets) => setSets(i, sets)}
                onRemove={() => removeExercise(i)}
                past={past}
                bonus={eventBoosts(event, exercise.id)}
                onPlates={(disks, bar) => setPlates({ disks, bar })}
                handle={handle(i, entry)}
                compact={folded}
              />
            );
          }
          return (
            <div
              key={keys[i] ?? `${entry.exercise_id}-${i}`}
              data-sort-item=""
              className={cx(styles.sortItem, drag?.from === i && styles.lifted)}
              style={itemStyle(i)}
            >
              {card}
            </div>
          );
        })}
      </div>
      <p id={hint} hidden>
        {t('reorder_hint')}
      </p>
      <p className="sr-only" aria-live="polite">
        {moved}
      </p>
      {exercises.length === 0 && <p className={styles.empty}>{t('no_ex')}</p>}
      <Button
        icon={Plus}
        variant="ghost"
        wide
        className={styles.add}
        onClick={() => setPicking(true)}
      >
        {t('add_ex')}
      </Button>
      {picking && (
        <ExercisePicker
          exercises={catalog.exercises}
          event={event}
          onPick={addExercise}
          onPickCustom={(name) => addExercise('custom', name)}
          onClose={() => setPicking(false)}
        />
      )}
      {plates && (
        <PlateCalculator
          initialDisks={plates.disks}
          barKg={plates.bar}
          onClose={() => setPlates(null)}
        />
      )}
    </>
  );
}
