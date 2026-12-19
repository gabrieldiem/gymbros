import { describe, expect, it } from 'vitest';

import type { Exercise } from '../src/api/train';
import { searchExercises } from '../src/features/train/exerciseSearch';
import {
  barOf,
  disksOf,
  editSet,
  forServer,
  isSuggestion,
  loadOf,
  repeatSource,
  repeated,
  withBar,
} from '../src/features/train/barbell';
import { formatElapsed, formatPrevious, lineItemText } from '../src/features/train/format';
import { countPlates, platesPerSide } from '../src/features/train/plates';
import { dropIndex, move } from '../src/features/train/useReorder';
import { formatNumber, translate } from '../src/i18n/translate';

const EXERCISES: Exercise[] = [
  {
    id: 'squat',
    name: 'Back squat',
    group: 'Legs',
    type: 'w',
    barbell: true,
    ppl: 'legs',
    aliases_es: ['sentadilla trasera', 'sentadilla'],
  },
  {
    id: 'latpull',
    name: 'Lat pulldown',
    group: 'Back',
    type: 'w',
    barbell: false,
    ppl: 'pull',
    aliases_es: ['jalón al pecho'],
  },
  {
    id: 'pullup',
    name: 'Pull-up',
    group: 'Back',
    type: 'bw',
    barbell: false,
    ppl: 'pull',
    aliases_es: ['dominadas'],
  },
  {
    id: 'lsit',
    name: 'L-sit',
    group: 'Core',
    type: 'h',
    barbell: false,
    ppl: null,
    aliases_es: ['escuadra'],
    hold_s_per_rep: 2,
  },
  {
    id: 'run',
    name: 'Treadmill run',
    group: 'Cardio',
    type: 'c',
    barbell: false,
    ppl: null,
    aliases_es: ['cinta'],
  },
];

function ex(index: number): Exercise {
  const exercise = EXERCISES[index];
  if (!exercise) throw new Error(`no exercise ${index}`);
  return exercise;
}

const en = { t: translate.bind(null, 'en'), n: (v: number) => formatNumber('en', v) };
const es = { t: translate.bind(null, 'es'), n: (v: number) => formatNumber('es', v) };

describe('platesPerSide', () => {
  it('loads the heaviest plates first, is just the bar at or under 20 kg, and reports leftovers', () => {
    expect(platesPerSide(140)).toEqual({ perSide: [25, 25, 10], leftoverKg: 0 });
    expect(platesPerSide(102.5)).toEqual({ perSide: [25, 15, 1.25], leftoverKg: 0 });
    expect(platesPerSide(20).perSide).toEqual([]);
    expect(platesPerSide(10).perSide).toEqual([]);
    expect(platesPerSide(21)).toEqual({ perSide: [], leftoverKg: 1 });
    expect(countPlates([25, 25, 10])).toEqual([
      [25, 2],
      [10, 1],
    ]);
  });
});

describe('searchExercises', () => {
  it('matches English names and Spanish aliases, ignoring accents and case', () => {
    expect(searchExercises(EXERCISES, 'sentadilla').map((e) => e.id)).toEqual(['squat']);
    expect(searchExercises(EXERCISES, 'JALON').map((e) => e.id)).toEqual(['latpull']);
    expect(searchExercises(EXERCISES, 'pull').map((e) => e.id)).toEqual(['latpull', 'pullup']);
    expect(searchExercises(EXERCISES, '')).toHaveLength(EXERCISES.length);
    expect(searchExercises(EXERCISES, 'zzz')).toEqual([]);
  });
});

describe('formatElapsed', () => {
  it('formats minutes and hours', () => {
    expect(formatElapsed(65_000)).toBe('1:05');
    expect(formatElapsed(3_723_000)).toBe('1:02:03');
    expect(formatElapsed(-5)).toBe('0:00');
  });
});

describe('formatPrevious', () => {
  const set = (
    load_kg: number | null,
    reps: number | null,
    minutes: number | null = null,
    km: number | null = null,
  ) => ({
    load_kg,
    reps,
    minutes,
    km,
    done: true,
  });
  it('shows load × reps, bodyweight and cardio', () => {
    expect(formatPrevious(ex(0), set(102.5, 5), es.n)).toBe('82,5 × 5');
    expect(formatPrevious(ex(2), set(0, 10), en.n)).toBe('BW × 10');
    expect(formatPrevious(ex(2), set(10, 6), en.n)).toBe('+10 × 6');
    expect(formatPrevious(ex(4), set(null, null, 25, 4.2), en.n)).toBe('25 min, 4.2 km');
    expect(formatPrevious(ex(3), set(0, 20), en.n)).toBe('20 s');
    expect(formatPrevious(ex(3), set(5, 15), en.n)).toBe('+5 × 15 s');
    expect(formatPrevious(ex(0), undefined, en.n)).toBe('–');
  });
});

describe('lineItemText', () => {
  it('renders API line items in each language', () => {
    const item = (key: string, vars: Record<string, string | number> = {}) => ({
      key,
      vars,
      points: 0,
    });
    expect(lineItemText(item('ln_show'), EXERCISES, en.t, en.n)).toBe('Showed up');
    expect(lineItemText(item('ln_sets', { n: 1 }), EXERCISES, en.t, en.n)).toBe('1 completed set');
    expect(lineItemText(item('ln_sets', { n: 12 }), EXERCISES, es.t, es.n)).toBe(
      '12 sets completados',
    );
    expect(lineItemText(item('ln_vol', { kg: 3880 }), EXERCISES, es.t, es.n)).toBe(
      '3.880 kg movidos',
    );
    expect(lineItemText(item('ln_leg_event', { n: 4 }), EXERCISES, es.t, es.n)).toBe(
      'Leg day x2: 4 sets de piernas',
    );
    expect(
      lineItemText(item('ln_event', { event: 'pull_day_x2', n: 6 }), EXERCISES, en.t, en.n),
    ).toBe('Pull day x2: 6 sets');
    expect(
      lineItemText(
        item('ln_event_cardio', { event: 'cardio_x2', minutes: 45 }),
        EXERCISES,
        es.t,
        es.n,
      ),
    ).toBe('Cardio x2: 45 minutos de cardio');
    expect(
      lineItemText(
        item('ln_pr', { exercise_id: 'squat', load_kg: 137.5, reps: 5 }),
        EXERCISES,
        es.t,
        es.n,
      ),
    ).toBe('Nuevo PR: Back squat 117,5 kg + barra × 5');
    expect(
      lineItemText(
        item('ln_pr', { exercise_id: 'pullup', load_kg: 10, reps: 6 }),
        EXERCISES,
        en.t,
        en.n,
      ),
    ).toBe('New PR: Pull-up +10 kg × 6');
    expect(
      lineItemText(
        item('ln_pr', { exercise_id: 'lsit', load_kg: 0, reps: 25 }),
        EXERCISES,
        es.t,
        es.n,
      ),
    ).toBe('Nuevo PR: L-sit 25 s');
    expect(lineItemText(item('ln_goal', { n: 3 }), EXERCISES, en.t, en.n)).toBe(
      'Weekly goal hit: 3 of 3',
    );
    expect(lineItemText(item('ln_streak', { weeks: 1 }), EXERCISES, en.t, en.n)).toBe(
      'Goal streak: 1 week',
    );
    expect(lineItemText(item('ln_better', { pct: 8 }), EXERCISES, en.t, en.n)).toBe(
      'Better than last time (+8%)',
    );
    expect(lineItemText(item('ln_future_thing'), EXERCISES, en.t, en.n)).toBe('Bonus');
  });
});

describe('barbell weight', () => {
  const row = (load_kg: number | null, reps: number | null, bar_kg?: number) => ({
    load_kg,
    reps,
    minutes: null,
    km: null,
    done: false,
    bar_kg: bar_kg ?? null,
  });

  it('splits the whole weight into disks and bar', () => {
    expect(disksOf(60, 20)).toBe(40);
    expect(loadOf(40, 20)).toBe(60);
    expect(disksOf(10, 20)).toBe(0);
  });

  it('uses the bar on the sets, else the standard one, and keeps the disks on another bar', () => {
    expect(barOf([row(null, null), row(55, 5, 15)])).toBe(15);
    expect(barOf([row(60, 5)])).toBe(20);
    expect(withBar([row(60, 5, 20), row(null, null)], 15)).toEqual([
      row(55, 5, 15),
      row(null, null, 15),
    ]);
  });

  it('repeats its own suggestion, else the set above, else that set last time', () => {
    const above = { ...row(60, 5), done: true };
    const last = row(50, 8);
    const suggested = row(70, 3);
    expect(repeatSource([above, suggested], [last, last], 1)).toBe(suggested);
    expect(repeatSource([above, row(null, null)], [last, last], 1)).toBe(above);
    expect(repeatSource([row(null, null), row(null, null)], [last, last], 1)).toBe(last);
    expect(repeatSource([row(null, null)], [last], 0)).toBe(last);
    expect(repeatSource([row(null, null)], [], 0)).toBeUndefined();
    // An empty set from last time is nothing to repeat.
    expect(repeatSource([row(null, null)], [row(null, null)], 0)).toBeUndefined();
  });
});

describe('logging a set without ticking it', () => {
  const lift = { id: 'bench', type: 'w', barbell: true } as Exercise;
  const machine = { id: 'press', type: 'w', barbell: false } as Exercise;
  const cardio = { id: 'run', type: 'c', barbell: false } as Exercise;
  const set = (over = {}) => ({
    load_kg: null,
    reps: null,
    minutes: null,
    km: null,
    done: false,
    ...over,
  });

  it('counts a lift once it has reps, and cardio once it has minutes', () => {
    expect(editSet(lift, set(), 'load_kg', 40, 20).done).toBe(false);
    expect(editSet(lift, set({ load_kg: 60 }), 'reps', 5, 20).done).toBe(true);
    expect(editSet(machine, set({ reps: 5, done: true }), 'reps', null, 20).done).toBe(false);
    expect(editSet(cardio, set(), 'km', 5, 20).done).toBe(false);
    expect(editSet(cardio, set({ km: 5 }), 'minutes', 30, 20).done).toBe(true);
    // Reps with nothing loaded are the empty bar, on a barbell only.
    expect(editSet(lift, set(), 'reps', 10, 15)).toMatchObject({ load_kg: 15, bar_kg: 15 });
    expect(editSet(machine, set(), 'reps', 10, 15).load_kg).toBeNull();
  });

  it('treats a loaded row as a suggestion until it’s touched, keeping the rest of it', () => {
    expect(isSuggestion(set({ load_kg: 60, reps: 5 }))).toBe(true);
    expect(isSuggestion(set())).toBe(false);
    expect(isSuggestion(set({ load_kg: 60, reps: 5, done: true }))).toBe(false);
    expect(isSuggestion(editSet(lift, set({ load_kg: 60 }), 'load_kg', 50, 20))).toBe(false);
    // Touching one number keeps the rest of what was suggested.
    const next = editSet(lift, set({ load_kg: 60, bar_kg: 20, reps: 5 }), 'load_kg', 50, 20);
    expect(next).toMatchObject({ load_kg: 70, reps: 5, done: true });
  });

  it('logs what repeat copies, but never sends what only this screen needs', () => {
    const logged = repeated(lift, set(), set({ load_kg: 60, bar_kg: 20, reps: 5 }), 20);
    expect(logged).toMatchObject({ load_kg: 60, reps: 5, done: true, started: true });
    expect(forServer([logged])[0]).not.toHaveProperty('started');
  });
});

describe('dragging an exercise', () => {
  // Three folded cards, 60px apart, with their middles at 30, 90 and 150.
  const centers = [30, 90, 150];

  it('lands after every card whose middle it has passed', () => {
    expect(dropIndex(centers, 0, 30)).toBe(0);
    expect(dropIndex(centers, 0, 89)).toBe(0);
    expect(dropIndex(centers, 0, 91)).toBe(1);
    expect(dropIndex(centers, 0, 400)).toBe(2);
    expect(dropIndex(centers, 2, 89)).toBe(1);
    expect(dropIndex(centers, 2, -50)).toBe(0);
  });

  it('takes the exercise out and puts it back where it lands', () => {
    expect(move(['a', 'b', 'c'], 0, 2)).toEqual(['b', 'c', 'a']);
    expect(move(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b']);
    expect(move(['a', 'b', 'c'], 1, 1)).toEqual(['a', 'b', 'c']);
  });
});
