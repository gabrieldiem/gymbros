/** Where the page is, for deciding whether "back to top" is worth showing. */
export type ScrollState = {
  /** How far down the page is scrolled, in px. */
  y: number;
  /** The visible height. */
  viewport: number;
  /** The whole page's height. */
  page: number;
  /** The last clear move was upwards. */
  goingUp: boolean;
};

/** Further down than this many screens, getting back up by hand takes a few swipes. */
const FAR_SCREENS = 1.5;
/** This close to the end counts as the bottom of the page. */
const BOTTOM_PX = 80;
/** Smaller moves than this are jitter, not a change of direction. */
const MIN_MOVE_PX = 8;

/**
 * Only when it helps: far down the page, and either heading back up or at the bottom. Scrolling
 * down hides it, so it never sits over what you're reading or logging.
 */
export function showScrollTop({ y, viewport, page, goingUp }: ScrollState): boolean {
  if (y < viewport * FAR_SCREENS) return false;
  const atBottom = y + viewport >= page - BOTTOM_PX;
  return goingUp || atBottom;
}

export type Direction = { goingUp: boolean; anchor: number };

/**
 * The direction after scrolling to `y`, measured from `anchor`, where the last clear move ended.
 * Moves smaller than a few px keep the direction and the anchor, so they can add up.
 */
export function nextDirection(previous: Direction, y: number): Direction {
  if (Math.abs(y - previous.anchor) < MIN_MOVE_PX) return previous;
  return { goingUp: y < previous.anchor, anchor: y };
}
