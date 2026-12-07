import { ChevronLeft } from 'lucide-react';
import { useEffect } from 'react';
import { Link, Navigate, NavLink, useLocation, useParams } from 'react-router';

import { cx } from '../../../components/cx';
import { SETTINGS_SECTIONS } from '../../../components/tabs';
import { useSlidingIndicator } from '../../../components/useSlidingIndicator';
import { useI18n } from '../../../i18n/context';
import styles from './SettingsPage.module.css';
import {
  AccountSettings,
  AppSettings,
  DataSettings,
  GymSettings,
  ProfileSettings,
} from './SettingsSections';

const CONTENT = {
  profile: ProfileSettings,
  gyms: GymSettings,
  app: AppSettings,
  data: DataSettings,
  account: AccountSettings,
} as const;

type Section = keyof typeof CONTENT;

const isSection = (value: string | undefined): value is Section =>
  value !== undefined && value in CONTENT;

/** Underline tabs on a phone, a list beside the page on a wide screen. */
function SettingsNav() {
  const { t, lang } = useI18n();
  const { pathname } = useLocation();
  const nav = useSlidingIndicator<HTMLElement>('[aria-current="page"]', `${pathname}:${lang}`);
  // The tabs scroll sideways on a phone: keep the current one in view. Only the row moves.
  useEffect(() => {
    const row = nav.current;
    const current = row?.querySelector<HTMLElement>('[aria-current="page"]');
    if (!row || !current || row.scrollWidth <= row.clientWidth) return;
    const left = current.offsetLeft - (row.clientWidth - current.offsetWidth) / 2;
    row.scrollTo?.({ left: Math.max(0, left) });
  }, [nav, pathname]);
  return (
    <nav ref={nav} className={styles.nav} aria-label={t('settings_sections')}>
      <span className={styles.thumb} aria-hidden="true" />
      {SETTINGS_SECTIONS.map((section) => (
        <NavLink key={section.to} to={section.to} end className={cx(styles.link)}>
          <section.icon size={16} aria-hidden="true" />
          {t(section.label)}
        </NavLink>
      ))}
    </nav>
  );
}

/** Your profile and settings, a page per section, under the You tab. */
export function SettingsPage() {
  const { t } = useI18n();
  const { section } = useParams();
  if (!isSection(section)) return <Navigate to={SETTINGS_SECTIONS[0]?.to ?? '/me'} replace />;
  const Content = CONTENT[section];
  const current = SETTINGS_SECTIONS.find((s) => s.to.endsWith(`/${section}`));
  return (
    <section className={styles.page} aria-labelledby="page-title">
      <header className={styles.head}>
        <Link to="/me" className={styles.back}>
          <ChevronLeft size={18} aria-hidden="true" />
          {t('nav_you')}
        </Link>
        <h1 id="page-title">{t('settings')}</h1>
      </header>
      <SettingsNav />
      <div className={styles.body}>
        {current && <h2 className={styles.title}>{t(current.label)}</h2>}
        <Content />
      </div>
    </section>
  );
}
