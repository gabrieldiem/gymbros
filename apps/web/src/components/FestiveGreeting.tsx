import {
  Egg,
  Flag,
  Flower2,
  Ghost,
  Gift,
  PartyPopper,
  Sparkles,
  Users,
  type LucideIcon,
} from 'lucide-react';

import { useI18n } from '../i18n/context';
import type { FestivityId } from './festivity';
import styles from './FestiveGreeting.module.css';
import { useFestivity } from './useFestivity';

const ICONS: Record<FestivityId, LucideIcon> = {
  christmas: Gift,
  new_year: Sparkles,
  carnival: PartyPopper,
  easter: Egg,
  patrias: Flag,
  friends_day: Users,
  spring: Flower2,
  halloween: Ghost,
};

/** A line for the crew on today's festivity, if there is one. */
export function FestiveGreeting() {
  const { t } = useI18n();
  const festivity = useFestivity();
  if (!festivity) return null;
  const Icon = ICONS[festivity.id];
  return (
    <p className={styles.greeting} data-festivity={festivity.id}>
      <Icon size={16} aria-hidden="true" />
      {/* A string, so the year isn't grouped like a number (2.027). */}
      {t(festivity.greeting, { year: String(festivity.year) })}
    </p>
  );
}
