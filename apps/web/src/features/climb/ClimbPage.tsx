import { Infinity as AllTime, RotateCw, UserPlus } from 'lucide-react';
import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router';

import { useClimb, type ClimbChange, type ClimbMode } from '../../api/climb';
import { useMe } from '../../api/me';
import { useActiveWorkout, useCatalog, useWeek } from '../../api/train';
import { RecapStories } from '../recap/RecapStories';
import { Button } from '../../components/Button';
import { FestiveGreeting } from '../../components/FestiveGreeting';
import { LoadingBlock } from '../../components/QueryState';
import { Segmented } from '../../components/Segmented';
import { SevenDaysIcon } from '../../components/SevenDaysIcon';
import { useToast } from '../../components/toast';
import { useShareInvite } from '../../components/useShareInvite';
import { TimedEventChip } from '../../components/TimedEvent';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { campsOf, trailFraction } from './camps';
import { ClimbNav } from './ClimbNav';
import styles from './ClimbPage.module.css';
import { RopeOrder } from './RopeOrder';
import { StandingPanel } from './StandingPanel';
import { TrailMap } from './TrailMap';
import { TrainingNow } from './TrainingNow';

type ClimbState = { climb?: ClimbChange } | null;

function useClimbMessage() {
  const { t, n } = useI18n();
  return (change: ClimbChange) => {
    const gained = n(change.points_after - change.points_before);
    const message = change.passed.length
      ? t('climbed_pass', { n: gained, names: change.passed.join(t('and')) })
      : t('climbed', { n: gained });
    if (change.camp_after <= change.camp_before) return message;
    return `${t('rank_up', { rank: t(`rank_${change.camp_after}` as MessageKey) })} ${message}`;
  };
}

export function ClimbPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const showToast = useToast();
  const climbMessage = useClimbMessage();
  const [mode, setMode] = useState<ClimbMode>('all');
  const climb = useClimb(mode);
  const me = useMe().data;
  const shareInvite = useShareInvite();
  const training = Boolean(useActiveWorkout().data);
  const catalog = useCatalog().data;
  const week = useWeek().data;
  const [recapOpen, setRecapOpen] = useState(false);
  const change = (location.state as ClimbState)?.climb;
  const camps = climb.data ? campsOf(climb.data) : [];

  const handleClimbDone = () => {
    if (!change) return;
    showToast(climbMessage(change));
    navigate(location.pathname, { replace: true, state: null });
  };

  const modeToggle = (
    <Segmented
      overlay
      label={t('mode_label')}
      value={mode}
      onChange={setMode}
      options={[
        { value: 'all', label: t('mode_all'), icon: AllTime },
        { value: 'week', label: t('mode_week'), icon: SevenDaysIcon },
      ]}
    />
  );

  return (
    <>
      <ClimbNav />
      <section className={styles.hero} aria-labelledby="page-title">
        <h1 id="page-title">
          <span>{t('hero1')}</span> <span className={styles.volt}>{t('hero2')}</span>
        </h1>
        <p>{t('hero_sub')}</p>
        {week?.event && (
          <div className={styles.row}>
            <TimedEventChip eventId={week.event.id} endsAt={week.event_ends_at} />
          </div>
        )}
        <FestiveGreeting />
      </section>
      {climb.data ? (
        <div className={styles.grid}>
          <TrailMap
            key={mode}
            standings={climb.data.standings}
            camps={camps}
            climbFrom={
              change && mode === 'all' ? trailFraction(change.points_before, camps) : undefined
            }
            onClimbDone={handleClimbDone}
            corner={modeToggle}
          />
          <aside>
            {me && (
              <StandingPanel
                climb={climb.data}
                myAvatar={{
                  initials: me.initials,
                  color: me.color,
                  avatar_url: me.avatar_url ?? null,
                }}
                training={training}
                onRecap={() => setRecapOpen(true)}
              />
            )}
            {climb.data.standings.length === 1 && shareInvite && (
              <section className={styles.alone} aria-labelledby="alone-title">
                <h2 id="alone-title">{t('invite_alone_title')}</h2>
                <p>{t('invite_alone_sub')}</p>
                <Button icon={UserPlus} variant="ghost" wide onClick={() => void shareInvite()}>
                  {t('invite_alone_cta')}
                </Button>
              </section>
            )}
            <TrainingNow myId={me?.id} />
            <div className={styles.rope}>
              <RopeOrder standings={climb.data.standings} target={climb.data.weekly_target} />
            </div>
          </aside>
        </div>
      ) : climb.isError ? (
        <div className={styles.error} role="alert">
          <p>{t('climb_failed')}</p>
          <Button icon={RotateCw} variant="ghost" onClick={() => void climb.refetch()}>
            {t('retry')}
          </Button>
        </div>
      ) : (
        <LoadingBlock rows={2} />
      )}
      {recapOpen && (
        <RecapStories exercises={catalog?.exercises ?? []} onClose={() => setRecapOpen(false)} />
      )}
    </>
  );
}
