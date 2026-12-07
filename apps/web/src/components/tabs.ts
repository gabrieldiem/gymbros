import {
  CalendarDays,
  Coins,
  Database,
  Footprints,
  MapPin,
  Mountain,
  SlidersHorizontal,
  Trophy,
  UserRound,
  UserRoundCog,
  type LucideIcon,
} from 'lucide-react';

import type { MessageKey } from '../i18n/en';
import type { IconName } from './Icon';

export type Tab = { to: string; icon: IconName; label: MessageKey; primary?: boolean };

/** Inside Quests: what stays useful every week. Deep links, so the nav can go straight to them. */
export const CLIMB_SECTIONS: readonly { to: string; label: MessageKey; icon: LucideIcon }[] = [
  { to: '/climb', label: 'climb_section', icon: Mountain },
  { to: '/climb/steps', label: 'steps_title', icon: Footprints },
];

export const QUEST_SECTIONS: readonly { to: string; label: MessageKey; icon: LucideIcon }[] = [
  { to: '/quests', label: 'nav_weekly', icon: CalendarDays },
  { to: '/quests/achievements', label: 'nav_achievements', icon: Trophy },
  { to: '/quests/points', label: 'nav_points', icon: Coins },
];

/** Profile and settings, one page each, under the You tab. The first is where it opens. */
export const SETTINGS_SECTIONS: readonly { to: string; label: MessageKey; icon: LucideIcon }[] = [
  { to: '/me/settings/profile', label: 'settings_profile', icon: UserRound },
  { to: '/me/settings/gyms', label: 'settings_gyms', icon: MapPin },
  { to: '/me/settings/app', label: 'settings_app', icon: SlidersHorizontal },
  { to: '/me/settings/data', label: 'settings_data', icon: Database },
  { to: '/me/settings/account', label: 'settings_account', icon: UserRoundCog },
];

/** The five tabs, in nav order. Train is the primary action (raised centre button on mobile). */
export const TABS: readonly Tab[] = [
  { to: '/climb', icon: 'climb', label: 'nav_climb' },
  { to: '/crew', icon: 'crew', label: 'nav_crew' },
  { to: '/train', icon: 'plus', label: 'nav_train', primary: true },
  { to: '/quests', icon: 'flag', label: 'nav_quests' },
  { to: '/me', icon: 'bars', label: 'nav_you' },
];

/** From this width the dock becomes a side rail (NavRail.module.css). */
export const DESKTOP_RAIL = '(min-width: 960px)';
