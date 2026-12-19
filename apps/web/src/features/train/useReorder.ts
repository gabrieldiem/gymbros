import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
} from 'react';

/** `list` with the item at `from` taken out and put back at `to`. */
export function move<T>(list: T[], from: number, to: number): T[] {
  const next = [...list];
  const [item] = next.splice(from, 1);
  if (item === undefined) return list;
  next.splice(to, 0, item);
  return next;
}

/** Where the dragged item lands: after every other item whose middle it has passed. */
export function dropIndex(centers: number[], from: number, center: number): number {
  return centers.filter((c, i) => i !== from && c < center).length;
}

/** `step` is how far the others slide to make room: the grabbed card's height and the gap. */
type Drag = { from: number; over: number; dy: number; step: number };
type Session = {
  pointerId: number;
  clientY: number;
  /** Measured once the cards have folded: page coordinates. */
  tops: number[];
  heights: number[];
  gap: number;
  startY: number;
};

/** Close to these edges, the page scrolls on its own. The bottom one clears the floating bars. */
const EDGE_TOP = 90;
const EDGE_BOTTOM = 170;
const MAX_SPEED = 14;

/**
 * Drag a handle to reorder a list, or press the up and down arrows on it. While dragging, the
 * list is `dragging` so its items can fold to one line and fit on the screen.
 */
export function useReorder(count: number, onMove: (from: number, to: number) => void) {
  const list = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const latest = useRef<Drag | null>(null);
  const session = useRef<Session | null>(null);
  // Where the moved item should end up on screen, and which handle gets focus back.
  const landing = useRef<{ index: number; top: number } | null>(null);
  const focusHandle = useRef<number | null>(null);

  const items = () => [
    ...(list.current?.querySelectorAll<HTMLElement>(':scope > [data-sort-item]') ?? []),
  ];

  const update = useCallback(() => {
    const s = session.current;
    const d = latest.current;
    if (!s || !d || !s.tops.length) return;
    const dy = s.clientY + window.scrollY - s.startY;
    const centers = s.tops.map((top, i) => top + (s.heights[i] ?? 0) / 2);
    const over = dropIndex(centers, d.from, (centers[d.from] ?? 0) + dy);
    latest.current = { from: d.from, over, dy, step: (s.heights[d.from] ?? 0) + s.gap };
    setDrag(latest.current);
  }, []);

  const finish = useCallback(
    (commit: boolean) => {
      const d = latest.current;
      session.current = null;
      latest.current = null;
      setDrag(null);
      if (!d || !commit || d.over === d.from) return;
      const row = items()[d.from]?.getBoundingClientRect();
      landing.current = { index: d.over, top: row ? row.top : 0 };
      navigator.vibrate?.(10);
      onMove(d.from, d.over);
    },
    [onMove],
  );

  // Once the cards have folded: keep the grabbed one under the finger, and measure every slot.
  const dragging = drag !== null;
  useLayoutEffect(() => {
    const s = session.current;
    const d = latest.current;
    if (!dragging || !s || !d) return;
    const grabbed = items()[d.from]?.getBoundingClientRect();
    if (grabbed) {
      window.scrollBy({ top: grabbed.top + grabbed.height / 2 - s.clientY, behavior: 'instant' });
    }
    const rects = items().map((item) => item.getBoundingClientRect());
    s.tops = rects.map((r) => r.top + window.scrollY);
    s.heights = rects.map((r) => r.height);
    const [first, second] = rects;
    s.gap = first && second ? second.top - first.bottom : 0;
    s.startY = s.clientY + window.scrollY;
  }, [dragging]);

  useEffect(() => {
    if (!dragging) return;
    const onPointerMove = (event: globalThis.PointerEvent) => {
      const s = session.current;
      if (!s || event.pointerId !== s.pointerId) return;
      s.clientY = event.clientY;
      update();
    };
    const onPointerUp = (event: globalThis.PointerEvent) => {
      if (event.pointerId === session.current?.pointerId) finish(true);
    };
    const onPointerCancel = (event: globalThis.PointerEvent) => {
      if (event.pointerId === session.current?.pointerId) finish(false);
    };
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Escape') finish(false);
    };
    let frame = 0;
    const autoScroll = () => {
      const s = session.current;
      if (s) {
        const y = s.clientY;
        const bottom = window.innerHeight - EDGE_BOTTOM;
        const speed =
          y < EDGE_TOP
            ? -MAX_SPEED * Math.min(1, (EDGE_TOP - y) / EDGE_TOP)
            : y > bottom
              ? MAX_SPEED * Math.min(1, (y - bottom) / EDGE_BOTTOM)
              : 0;
        if (speed) {
          window.scrollBy({ top: speed, behavior: 'instant' });
          update();
        }
      }
      frame = requestAnimationFrame(autoScroll);
    };
    frame = requestAnimationFrame(autoScroll);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    window.addEventListener('pointercancel', onPointerCancel);
    window.addEventListener('keydown', onKey);
    const select = document.body.style.userSelect;
    document.body.style.userSelect = 'none';
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointercancel', onPointerCancel);
      window.removeEventListener('keydown', onKey);
      document.body.style.userSelect = select;
    };
  }, [dragging, finish, update]);

  // After a move: the moved item stays where it was dropped on screen, and keeps the focus.
  useLayoutEffect(() => {
    const land = landing.current;
    if (land && !dragging) {
      landing.current = null;
      const item = items()[land.index];
      if (item) {
        const top = item.getBoundingClientRect().top;
        window.scrollBy({ top: top - land.top, behavior: 'instant' });
      }
    }
    const focus = focusHandle.current;
    if (focus !== null) {
      focusHandle.current = null;
      items()[focus]?.querySelector<HTMLElement>('[data-drag-handle]')?.focus();
    }
  });

  const handleProps = (index: number) => ({
    'data-drag-handle': '',
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      if (event.pointerType === 'mouse' && event.button !== 0) return;
      event.preventDefault();
      session.current = {
        pointerId: event.pointerId,
        clientY: event.clientY,
        tops: [],
        heights: [],
        gap: 0,
        startY: 0,
      };
      latest.current = { from: index, over: index, dy: 0, step: 0 };
      setDrag(latest.current);
    },
    onKeyDown: (event: KeyboardEvent<HTMLElement>) => {
      const to = event.key === 'ArrowUp' ? index - 1 : event.key === 'ArrowDown' ? index + 1 : -1;
      if (to < 0 || to >= count) return;
      event.preventDefault();
      focusHandle.current = to;
      onMove(index, to);
    },
  });

  /** Slides the dragged item with the finger, and the others out of its way. */
  const itemStyle = (index: number): CSSProperties | undefined => {
    if (!drag) return undefined;
    const { from, over, dy, step } = drag;
    if (index === from) return { transform: `translateY(${dy}px)` };
    if (from < index && index <= over) return { transform: `translateY(${-step}px)` };
    if (over <= index && index < from) return { transform: `translateY(${step}px)` };
    return undefined;
  };

  return { list, drag, handleProps, itemStyle };
}
