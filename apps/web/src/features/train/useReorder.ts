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
  /** How far below the card's top the finger took hold of it. */
  grab: number;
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

/** The fold's duration, from `--dur`: 0 with reduced motion. */
function foldMs(element: Element): number {
  const value = getComputedStyle(element).getPropertyValue('--dur').trim();
  const n = parseFloat(value);
  if (Number.isNaN(n)) return 0;
  return value.endsWith('ms') ? n : n * 1000;
}

/**
 * While the cards fold or unfold, scroll so the item at `index` stays at `top()` on screen, every
 * frame, until the fold has run its course and the list stops changing height. Then `done`.
 * Returns a way to stop early. Height alone isn't enough: on a transition's first frames it
 * hasn't changed yet.
 */
function pinWhileResizing(
  list: HTMLElement,
  index: number,
  top: () => number,
  done?: () => void,
): () => void {
  let frame = 0;
  let lastHeight = -1;
  let still = 0;
  const until = performance.now() + foldMs(list);
  const step = () => {
    const item = list.querySelectorAll<HTMLElement>(':scope > [data-sort-item]')[index];
    if (item) {
      const off = item.getBoundingClientRect().top - top();
      if (Math.abs(off) >= 0.5) window.scrollBy({ top: off, behavior: 'instant' });
    }
    const height = list.getBoundingClientRect().height;
    still = height === lastHeight ? still + 1 : 0;
    lastHeight = height;
    if (still >= 2 && performance.now() >= until) {
      done?.();
      return;
    }
    frame = requestAnimationFrame(step);
  };
  step();
  return () => cancelAnimationFrame(frame);
}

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
  const stopLanding = useRef<(() => void) | null>(null);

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
      if (!d) return;
      // Where the card was let go: it stays there while the others unfold around it.
      const row = items()[d.from]?.getBoundingClientRect();
      const moved = commit && d.over !== d.from;
      landing.current = { index: moved ? d.over : d.from, top: row ? row.top : 0 };
      if (!moved) return;
      navigator.vibrate?.(10);
      onMove(d.from, d.over);
    },
    [onMove],
  );

  // While the cards fold, the grabbed one stays under the finger. Once they have, measure every
  // slot: the drag only starts moving things from there.
  const dragging = drag !== null;
  useLayoutEffect(() => {
    const s = session.current;
    const d = latest.current;
    const root = list.current;
    if (!dragging || !s || !d || !root) return;
    return pinWhileResizing(
      root,
      d.from,
      () => s.clientY - s.grab,
      () => {
        const rects = items().map((item) => item.getBoundingClientRect());
        s.tops = rects.map((r) => r.top + window.scrollY);
        s.heights = rects.map((r) => r.height);
        const [first, second] = rects;
        s.gap = first && second ? second.top - first.bottom : 0;
        s.startY = s.clientY + window.scrollY;
      },
    );
  }, [dragging]);

  useEffect(() => () => stopLanding.current?.(), []);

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
      // Not while the cards are still folding.
      if (s?.tops.length) {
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

  // After a drop: the card stays where it was let go while the others unfold, and a moved one
  // keeps the focus.
  useLayoutEffect(() => {
    const land = landing.current;
    const root = list.current;
    if (land && !dragging && root) {
      landing.current = null;
      stopLanding.current?.();
      stopLanding.current = pinWhileResizing(root, land.index, () => land.top);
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
      stopLanding.current?.();
      const card = event.currentTarget.closest('[data-sort-item]')?.getBoundingClientRect();
      session.current = {
        pointerId: event.pointerId,
        clientY: event.clientY,
        grab: card ? event.clientY - card.top : 0,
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
