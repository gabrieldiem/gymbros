import { Outlet } from 'react-router';

import { OfflineBanner } from '../features/train/OfflineBanner';
import { useProfileLanguage } from '../i18n/useLanguage';
import { ActiveWorkoutBar } from './ActiveWorkoutBar';
import { AnimatedPage } from './AnimatedPage';
import styles from './AppShell.module.css';
import { FestiveGarland } from './FestiveGarland';
import { HealthStatus } from './HealthStatus';
import { InstallBanner } from './InstallBanner';
import { UpdateBanner } from './UpdateBanner';
import { NavRail } from './NavRail';
import { NotificationToasts } from './NotificationToasts';
import { PullToRefresh } from './PullToRefresh';
import { ScrollTopButton } from './ScrollTopButton';
import { DESKTOP_RAIL } from './tabs';
import { TopBar } from './TopBar';
import { useMediaQuery } from './useMediaQuery';

export function AppShell() {
  useProfileLanguage();
  const desktop = useMediaQuery(DESKTOP_RAIL);
  return (
    <div className={styles.app}>
      <NavRail />
      {/* Focusable only from code: where "back to top" leaves you. */}
      <main id="main" tabIndex={-1} className={styles.main}>
        <FestiveGarland className={styles.garland} corner />
        <TopBar />
        <OfflineBanner />
        <UpdateBanner />
        <InstallBanner />
        <AnimatedPage>
          <Outlet />
        </AnimatedPage>
        {!desktop && (
          <footer className={styles.footer}>
            <HealthStatus />
          </footer>
        )}
      </main>
      <ScrollTopButton target="main" />
      <ActiveWorkoutBar />
      <NotificationToasts />
      {!desktop && <PullToRefresh />}
    </div>
  );
}
