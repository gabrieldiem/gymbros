import { Link } from 'react-router';

import { useI18n } from '../i18n/context';
import styles from './Brand.module.css';
import { cx } from './cx';
import { LOGO_ART } from './festiveArt';
import { Logo } from './Logo';
import { useFestivity } from './useFestivity';

type Props = { size?: number; className?: string | undefined };

export function Brand({ size = 30, className }: Props) {
  const { t } = useI18n();
  const festivity = useFestivity();
  return (
    <Link to="/climb" className={cx(styles.brand, className)} aria-label={t('brand')}>
      <Logo size={size}>{festivity && LOGO_ART[festivity.id]}</Logo>
      <b aria-hidden="true">{t('brand')}</b>
    </Link>
  );
}
