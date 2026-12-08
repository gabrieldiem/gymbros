/** Scrolled less than this counts as the top of the page: the header is still in view. */
const TOP_PX = 200;

/** Anywhere but the top: on every page that scrolls, going up or down. */
export function showScrollTop(y: number): boolean {
  return y > TOP_PX;
}
