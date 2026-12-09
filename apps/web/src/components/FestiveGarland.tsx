import { useId } from 'react';

import { cx } from './cx';
import { GARLAND_CORNERS, GARLANDS } from './festiveArt';
import styles from './FestiveGarland.module.css';
import { useFestivity } from './useFestivity';

const HEIGHT = 36;

/** A thin festive strip along the top edge, repeating to any width. The caller places it. */
export function FestiveGarland({
  className,
  corner = false,
}: {
  className?: string | undefined;
  corner?: boolean;
}) {
  const festivity = useFestivity();
  // useId's colons and guillemets don't survive url(#…).
  const pattern = `fest${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  if (!festivity) return null;
  const tile = GARLANDS[festivity.id];
  const end = corner && GARLAND_CORNERS[festivity.id];
  return (
    <div className={cx(styles.garland, className)} data-festivity={festivity.id} aria-hidden="true">
      <svg width="100%" height={HEIGHT}>
        <defs>
          <pattern id={pattern} width={tile.width} height={HEIGHT} patternUnits="userSpaceOnUse">
            {tile.art}
          </pattern>
        </defs>
        <rect width="100%" height={HEIGHT} fill={`url(#${pattern})`} />
      </svg>
      {end && <div className={styles.corner}>{end}</div>}
    </div>
  );
}
