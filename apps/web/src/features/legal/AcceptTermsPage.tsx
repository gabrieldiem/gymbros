import { Check, LogOut } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { useLogout } from '../../api/auth';
import { useAcceptTerms, useMe } from '../../api/me';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import styles from './AcceptTermsPage.module.css';

const POINTS: MessageKey[] = [
  'accept_point_risk',
  'accept_point_yours',
  'accept_point_advice',
  'accept_point_doctor',
  'accept_point_game',
];

/** Asked once per version of the terms, before anything else: the time of agreeing is recorded. */
export function AcceptTermsPage() {
  const { t } = useI18n();
  const version = useMe().data?.terms_version ?? '';
  const accept = useAcceptTerms();
  const logout = useLogout();
  const [agreed, setAgreed] = useState(false);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (agreed) accept.mutate(version);
  }

  return (
    <section className={styles.page} aria-labelledby="page-title">
      <h1 id="page-title">{t('accept_title')}</h1>
      <p className={styles.sub}>{t('accept_sub')}</p>
      <ul className={styles.points}>
        {POINTS.map((key) => (
          <li key={key}>{t(key)}</li>
        ))}
      </ul>
      <p className={styles.read}>
        {t('accept_read')}{' '}
        <Link to="/terms" target="_blank" rel="noopener">
          {t('legal_terms')}
        </Link>
        {' · '}
        <Link to="/privacy" target="_blank" rel="noopener">
          {t('legal_privacy')}
        </Link>
      </p>
      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={styles.agree}>
          <input
            type="checkbox"
            required
            checked={agreed}
            onChange={(e) => setAgreed(e.target.checked)}
          />
          <span>{t('accept_checkbox')}</span>
        </label>
        <FormError error={accept.error} />
        <Button type="submit" icon={Check} wide disabled={!agreed || accept.isPending}>
          {accept.isPending ? t('accepting') : t('accept_cta')}
        </Button>
      </form>
      <p className={styles.out}>
        <Button icon={LogOut} variant="quiet" onClick={() => logout.mutate()}>
          {t('accept_decline')}
        </Button>
      </p>
    </section>
  );
}
