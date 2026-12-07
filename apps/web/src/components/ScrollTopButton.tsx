import { ArrowUp } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { useI18n } from '../i18n/context';
import styles from './ScrollTopButton.module.css';
import { nextDirection, showScrollTop, type Direction } from './scrollTop';

const reducedMotion = () =>
  window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/** Whether "back to top" is worth showing now, from the window's scroll. */
function useScrollTopVisible(): boolean {
  const [visible, setVisible] = useState(false);
  const direction = useRef<Direction>({ goingUp: false, anchor: 0 });
  useEffect(() => {
    let frame = 0;
    const update = () => {
      frame = 0;
      const y = window.scrollY;
      direction.current = nextDirection(direction.current, y);
      const page = document.documentElement.scrollHeight;
      const goingUp = direction.current.goingUp;
      setVisible(showScrollTop({ y, viewport: window.innerHeight, page, goingUp }));
    };
    const handleScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', handleScroll);
      cancelAnimationFrame(frame);
    };
  }, []);
  return visible;
}

/** Back to the top of a long page, shown only far down and on the way back up. */
export function ScrollTopButton({ target }: { target: string }) {
  const { t } = useI18n();
  const visible = useScrollTopVisible();
  if (!visible) return null;
  const handleClick = () => {
    window.scrollTo({ top: 0, behavior: reducedMotion() ? 'auto' : 'smooth' });
    // The button goes away up there, so focus moves to the top of the page instead of nowhere.
    document.getElementById(target)?.focus({ preventScroll: true });
  };
  return (
    <button
      type="button"
      className={styles.button}
      aria-label={t('back_to_top')}
      title={t('back_to_top')}
      onClick={handleClick}
    >
      <ArrowUp size={20} aria-hidden="true" />
    </button>
  );
}
