import { useMemo } from 'react';

import { useMe } from '../api/me';
import { festivityOn, type Festivity } from './festivity';

/** Today's festivity in the crew's time zone, or this device's before you're in a crew. */
export function useFestivity(): Festivity | null {
  const zone = useMe().data?.crew?.time_zone;
  return useMemo(() => festivityOn(new Date(), zone), [zone]);
}
