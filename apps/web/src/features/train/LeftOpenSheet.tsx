import { Flag, Play, Trash2 } from 'lucide-react';

import type { Workout } from '../../api/train';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Sheet } from '../../components/Sheet';
import { useI18n } from '../../i18n/context';
import { formatMoment } from '../../i18n/formatDay';
import styles from './WorkoutLogger.module.css';

type Props = {
  workout: Workout;
  finishing: boolean;
  discarding: boolean;
  error: unknown;
  onFinish: () => void;
  onKeep: () => void;
  onDiscard: () => void;
  /** Decide later: it stays open, and logging anything in it picks it up again. */
  onClose: () => void;
};

/** A workout with nothing logged in it for hours: finish it as it was, carry on, or throw it away. */
export function LeftOpenSheet(props: Props) {
  const { workout, finishing, discarding, error, onFinish, onKeep, onDiscard, onClose } = props;
  const { t, lang } = useI18n();
  const last = workout.last_active_at ?? workout.started_at;
  return (
    <Sheet title={t('left_open_title')} onClose={onClose}>
      <p className={styles.leftOpenBody}>
        {t('left_open_body', { name: workout.name, when: formatMoment(lang, last) })}
      </p>
      <div className={styles.confirm}>
        <FormError error={error} />
        <Button icon={Flag} wide disabled={finishing} onClick={onFinish}>
          {finishing ? t('finishing') : t('left_open_finish')}
        </Button>
        <small className={styles.leftOpenHint}>{t('left_open_finish_hint')}</small>
        <Button icon={Play} variant="ghost" wide onClick={onKeep}>
          {t('left_open_keep')}
        </Button>
        <small className={styles.leftOpenHint}>{t('left_open_keep_hint')}</small>
        <Button
          icon={Trash2}
          variant="ghost"
          className={styles.discard}
          wide
          disabled={discarding}
          onClick={onDiscard}
        >
          {t('left_open_discard')}
        </Button>
      </div>
    </Sheet>
  );
}
