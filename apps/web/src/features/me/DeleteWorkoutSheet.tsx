import { Trash2, X } from 'lucide-react';

import type { WorkoutDetail } from '../../api/compete';
import { useDeleteWorkout } from '../../api/train';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Sheet } from '../../components/Sheet';
import { useToast } from '../../components/toast';
import { useI18n } from '../../i18n/context';
import styles from './WorkoutDetail.module.css';

type Props = { workout: WorkoutDetail; onClose: () => void; onDeleted: () => void };

/** Says what deleting takes back before it does: the server works out the rest. */
export function DeleteWorkoutSheet({ workout, onClose, onDeleted }: Props) {
  const { t, n } = useI18n();
  const remove = useDeleteWorkout(workout.id);
  const showToast = useToast();
  const handleDelete = () =>
    remove.mutate(undefined, {
      onSuccess: () => {
        showToast(t('workout_deleted'));
        onDeleted();
      },
    });

  return (
    <Sheet title={t('delete_workout_q')} onClose={onClose}>
      <div className={styles.editor}>
        <p className={styles.note}>{t('delete_workout_body', { points: n(workout.points) })}</p>
        <FormError error={remove.error} />
        <Button
          icon={Trash2}
          className={styles.danger}
          wide
          disabled={remove.isPending}
          onClick={handleDelete}
        >
          {t('delete_workout_yes')}
        </Button>
        <Button icon={X} variant="quiet" wide onClick={onClose}>
          {t('cancel')}
        </Button>
      </div>
    </Sheet>
  );
}
