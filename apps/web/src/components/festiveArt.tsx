// The festive drawings: a garland tile that repeats along the top edge, and an accessory for the
// logo. Static on purpose: nothing loops (docs/DESIGN.md → Motion).
import type { ReactNode } from 'react';

import type { FestivityId } from './festivity';

const C = {
  volt: '#FFE600',
  red: '#FF3B1F',
  cyan: '#00D1FF',
  pink: '#FF4FD8',
  purple: '#B48CFF',
  chalk: '#F2F2EE',
  green: '#3DDC84',
  leaf: '#4FB06E',
  orange: '#FF8A1F',
  gold: '#FFC94D',
  celeste: '#75AADB',
};

/** Seeded, so the confetti lands the same way on every render. */
function seeded(seed: number): () => number {
  let s = seed;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

function star(x: number, y: number, r: number, fill: string, key?: number): ReactNode {
  const d = `M${x} ${y - r}Q${x} ${y} ${x + r} ${y}Q${x} ${y} ${x} ${y + r}Q${x} ${y} ${x - r} ${y}Q${x} ${y} ${x} ${y - r}Z`;
  return <path key={key} d={d} fill={fill} />;
}

function flower(x: number, y: number, r: number, petal: string, core: string): ReactNode {
  return (
    <g key={`${x}-${y}`}>
      {[0, 1, 2, 3, 4].map((i) => {
        const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
        return (
          <circle
            key={i}
            cx={x + Math.cos(a) * r}
            cy={y + Math.sin(a) * r}
            r={r * 0.78}
            fill={petal}
          />
        );
      })}
      <circle cx={x} cy={y} r={r * 0.6} fill={core} />
    </g>
  );
}

function bat(x: number, y: number, s: number, fill: string): ReactNode {
  return (
    <path
      key={x}
      transform={`translate(${x} ${y}) scale(${s})`}
      fill={fill}
      d="M0-1.6C.5-2.6 1.4-2.6 1.6-1.4 3.2-3.4 6-3.6 8-2 6.4-1.4 5.8.2 6 1.4 4.8.4 3.4.4 2.6 1.6 2 .8 1 .6 0 1.6-1 .6-2 .8-2.6 1.6-3.4.4-4.8.4-6 1.4-5.8.2-6.4-1.4-8-2-6-3.6-3.2-3.4-1.6-1.4-1.4-2.6-.5-2.6 0-1.6Z"
    />
  );
}

function egg(x: number, y: number, w: number, fill: string, band: string): ReactNode {
  const zig = `M${-w * 0.95} ${-w * 0.05}l${w * 0.38} ${-w * 0.4} ${w * 0.38} ${w * 0.4} ${w * 0.38} ${-w * 0.4} ${w * 0.38} ${w * 0.4} ${w * 0.38} ${-w * 0.4}`;
  return (
    <g key={x} transform={`translate(${x} ${y})`}>
      <path
        d={`M0 ${-w * 1.3}C${w} ${-w * 1.3} ${w * 1.1} ${w * 0.9} 0 ${w}C${-w * 1.1} ${w * 0.9} ${-w} ${-w * 1.3} 0 ${-w * 1.3}Z`}
        fill={fill}
      />
      <path d={zig} fill="none" stroke={band} strokeWidth={w * 0.22} strokeLinejoin="round" />
    </g>
  );
}

/** A string that sags `depth` px between hooks every `span` px. */
function sag(width: number, span: number, top: number, depth: number) {
  let d = `M0 ${top}`;
  for (let x = 0; x < width; x += span)
    d += ` Q${x + span / 2} ${top + depth * 2} ${x + span} ${top}`;
  return {
    d,
    at: (x: number) => {
      const t = (x % span) / span;
      return top + 4 * depth * t * (1 - t);
    },
  };
}

function range(n: number): number[] {
  return Array.from({ length: n }, (_, i) => i);
}

export type Tile = { width: number; art: ReactNode };

function christmas(): Tile {
  const s = sag(312, 156, 3, 9);
  const colors = [C.red, C.volt, C.green, C.cyan];
  return {
    width: 312,
    art: (
      <>
        <path d={s.d} fill="none" stroke="#2F5E3C" strokeWidth="1.6" />
        {range(12).map((i) => {
          const x = 13 + i * 26;
          const y = s.at(x);
          const c = colors[i % colors.length];
          return (
            <g key={i}>
              <circle cx={x} cy={y + 8} r="7" fill={c} opacity=".18" />
              <rect x={x - 2} y={y} width="4" height="3" rx="1" fill="#4A4A46" />
              <ellipse cx={x} cy={y + 8} rx="3.4" ry="5" fill={c} />
              <ellipse cx={x - 1} cy={y + 6.5} rx="1" ry="1.6" fill="#fff" opacity=".55" />
            </g>
          );
        })}
      </>
    ),
  };
}

function newYear(): Tile {
  const rnd = seeded(7);
  const colors = [C.volt, C.chalk, C.cyan, C.pink, C.purple, C.gold];
  return {
    width: 240,
    art: (
      <>
        {range(26).map((i) => {
          const x = 4 + rnd() * 232;
          const y = Math.pow(rnd(), 1.6) * 28 + 3;
          const fill = colors[i % colors.length];
          const opacity = 0.55 + rnd() * 0.45;
          return rnd() < 0.6 ? (
            <rect
              key={i}
              x={x}
              y={y}
              width={3 + rnd() * 3}
              height="2"
              rx=".6"
              fill={fill}
              opacity={opacity}
              transform={`rotate(${rnd() * 180} ${x} ${y})`}
            />
          ) : (
            <circle key={i} cx={x} cy={y} r={1 + rnd() * 1.3} fill={fill} opacity={opacity} />
          );
        })}
        {star(60, 12, 4.5, C.gold, 1)}
        {star(180, 20, 3.5, C.chalk, 2)}
      </>
    ),
  };
}

function carnival(): Tile {
  const rnd = seeded(11);
  const colors = [C.pink, C.cyan, C.volt, C.purple, C.green, C.orange];
  return {
    width: 240,
    art: (
      <>
        {range(3).map((k) => {
          let d = `M-60 ${5 + k * 7}`;
          for (let x = -60; x < 300; x += 60) d += ` q15 ${k % 2 ? 7 : -7} 30 0 t30 0`;
          return (
            <path
              key={k}
              d={d}
              fill="none"
              stroke={colors[k * 2]}
              strokeWidth="1.6"
              strokeLinecap="round"
              opacity=".7"
            />
          );
        })}
        {range(9).map((i) => (
          <circle
            key={i}
            cx={4 + rnd() * 232}
            cy={3 + rnd() * 28}
            r={1 + rnd()}
            fill={colors[i % colors.length]}
          />
        ))}
      </>
    ),
  };
}

function easter(): Tile {
  const s = sag(180, 180, 3, 8);
  const colors: [string, string][] = [
    ['#FFB3C7', '#FF7FA3'],
    ['#B5E8FF', '#6FC9F2'],
    ['#FFF1A8', '#F2CC3D'],
    ['#C9B6FF', '#9C7FF0'],
    ['#B8F0C8', '#5CCB82'],
    ['#FFD3B0', '#F59E5B'],
  ];
  return {
    width: 180,
    art: (
      <>
        <path d={s.d} fill="none" stroke="#6B6257" strokeWidth="1.3" />
        {colors.map(([fill, band], i) => egg(15 + i * 30, s.at(15 + i * 30) + 10, 5, fill, band))}
      </>
    ),
  };
}

function patrias(): Tile {
  const s = sag(144, 144, 3, 8);
  return {
    width: 144,
    art: (
      <>
        <path d={s.d} fill="none" stroke="#9AA4AE" strokeWidth="1.2" />
        {range(8).map((i) => {
          const x = 2 + i * 18;
          const y1 = s.at(x);
          const y2 = s.at(x + 14);
          return (
            <path
              key={i}
              d={`M${x} ${y1}L${x + 14} ${y2}L${x + 7} ${(y1 + y2) / 2 + 16}Z`}
              fill={i % 2 ? C.chalk : C.celeste}
            />
          );
        })}
      </>
    ),
  };
}

function friendsDay(): Tile {
  const s = sag(220, 220, 4, 7);
  const crew = [C.volt, C.red, C.cyan, C.pink, C.purple];
  return {
    width: 220,
    art: (
      <>
        <path d={s.d} fill="none" stroke="#5B5B57" strokeWidth="1.4" />
        {range(10).map((i) => {
          const x = 11 + i * 22;
          const y = s.at(x) + 1;
          return (
            <g key={i}>
              <circle cx={x} cy={y} r="6" fill={crew[i % crew.length]} />
              <circle cx={x - 1.8} cy={y - 1.8} r="1.6" fill="#fff" opacity=".45" />
            </g>
          );
        })}
      </>
    ),
  };
}

function spring(): Tile {
  let d = 'M0 6';
  for (let x = 0; x < 120; x += 40) d += ' q10 8 20 0 t20 0';
  const petals = ['#FFB3D9', C.chalk, '#FFD9A8', '#C9B6FF'];
  let flowers = 0;
  return {
    width: 120,
    art: (
      <>
        <path d={d} fill="none" stroke="#3E8E57" strokeWidth="1.6" />
        {range(6).map((i) => {
          const x = 10 + i * 20;
          const y = 6 + (i % 2 ? 3.6 : -3.6);
          if (i % 3 === 1) {
            const tilt = i % 2 ? 35 : -35;
            return (
              <ellipse
                key={i}
                cx={x}
                cy={y + 5}
                rx="2.4"
                ry="4.6"
                transform={`rotate(${tilt} ${x} ${y + 5})`}
                fill={C.leaf}
              />
            );
          }
          return flower(x, y + 4, 3.2, petals[flowers++ % petals.length] ?? C.chalk, C.gold);
        })}
      </>
    ),
  };
}

function halloween(): Tile {
  return {
    width: 280,
    art: (
      <>
        {range(4).map((i) =>
          bat(35 + i * 70, 8 + ((i * 5) % 3) * 7, 1.5 + (i % 2) * 0.3, i % 2 ? C.purple : C.orange),
        )}
      </>
    ),
  };
}

export const GARLANDS: Record<FestivityId, Tile> = {
  christmas: christmas(),
  new_year: newYear(),
  carnival: carnival(),
  easter: easter(),
  patrias: patrias(),
  friends_day: friendsDay(),
  spring: spring(),
  halloween: halloween(),
};

function cobweb(): ReactNode {
  const spokes = range(6).map((a) => Math.PI / 2 + (Math.PI / 2) * (a / 5));
  const ring = (r: number) =>
    spokes
      .map((t, a) => {
        const x = 60 + Math.cos(t) * r;
        const y = Math.sin(t) * r;
        if (!a) return `M${x} ${y}`;
        const k = r * 0.82;
        return `Q${60 + Math.cos(t - 0.157) * k} ${Math.sin(t - 0.157) * k} ${x} ${y}`;
      })
      .join(' ');
  return (
    <svg width="60" height="54" viewBox="0 0 60 54">
      <g fill="none" stroke="#4A4A46" strokeWidth="1">
        {spokes.map((t, i) => (
          <path key={i} d={`M60 0L${60 + Math.cos(t) * 54} ${Math.sin(t) * 54}`} />
        ))}
        {[14, 27, 40].map((r) => (
          <path key={r} d={ring(r)} />
        ))}
      </g>
      <path d="M26 0V26" stroke="#6A6A66" strokeWidth=".8" />
      <circle cx="26" cy="30" r="3.6" fill={C.purple} />
      <g stroke={C.purple} strokeWidth=".9">
        {[-1, 1].flatMap((k) =>
          [-2, 0, 2].map((dy) => (
            <path key={`${k}${dy}`} d={`M26 ${30 + dy * 0.6}l${k * 5} ${dy - 1.5}`} />
          )),
        )}
      </g>
    </svg>
  );
}

/** Drawn once at the right end of the garland, not repeated. */
export const GARLAND_CORNERS: Partial<Record<FestivityId, ReactNode>> = { halloween: cobweb() };

/** Drawn in the logo's 34×34 box, where the peak is at (12, 8). */
export const LOGO_ART: Record<FestivityId, ReactNode> = {
  christmas: (
    <>
      <path d="M6.5 9.5C8 3 13 -1.5 20.5 -0.5 17 1.5 16.8 4.5 17.5 7Z" fill={C.red} />
      <path d="M6 10.2 18 6.8" stroke={C.chalk} strokeWidth="3.4" strokeLinecap="round" />
      <circle cx="21" cy="-0.6" r="2.4" fill={C.chalk} />
    </>
  ),
  new_year: (
    <>
      <path d="M7.5 10 13.5 -4 17.5 8Z" fill={C.purple} />
      <path d="M9.3 5.8 15.6 3.4M11.2 1.4 14.8 0" stroke={C.chalk} strokeWidth="1.3" />
      <path d="M7 10.2 18 7.6" stroke={C.gold} strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="13.5" cy="-4.5" r="1.9" fill={C.gold} />
      {star(24, 2, 4, C.gold)}
      {star(29, 8, 2.4, C.chalk)}
    </>
  ),
  carnival: (
    <>
      <path
        d="M12 8c-3-4 1-7 4-5s0 6-3 4-1-6 3-7 7 1 9-1"
        fill="none"
        stroke={C.pink}
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      <path
        d="M8 4c2-2 0-4 3-6"
        fill="none"
        stroke={C.cyan}
        strokeWidth="1.4"
        strokeLinecap="round"
      />
      <circle cx="27" cy="6" r="1.3" fill={C.cyan} />
      <circle cx="5" cy="8" r="1.1" fill={C.purple} />
      <circle cx="24" cy="12" r="1" fill={C.green} />
    </>
  ),
  easter: (
    <>
      <ellipse cx="9.6" cy="1.6" rx="2.3" ry="6.6" transform="rotate(-16 9.6 1.6)" fill={C.chalk} />
      <ellipse cx="9.6" cy="2.2" rx="1" ry="4.4" transform="rotate(-16 9.6 2.2)" fill="#FFB3C7" />
      <ellipse cx="15.2" cy="2" rx="2.3" ry="6.6" transform="rotate(18 15.2 2)" fill={C.chalk} />
      <ellipse cx="15.2" cy="2.6" rx="1" ry="4.4" transform="rotate(18 15.2 2.6)" fill="#FFB3C7" />
    </>
  ),
  patrias: (
    <>
      <path d="M24.5 25 22.5 33.5 25 32 26.5 34.5 27.5 25Z" fill={C.celeste} />
      <circle cx="26" cy="23" r="5.6" fill={C.celeste} />
      <circle cx="26" cy="23" r="3.6" fill={C.chalk} />
      <circle cx="26" cy="23" r="1.8" fill={C.celeste} />
    </>
  ),
  friends_day: (
    <>
      <path d="M3.5 27.5Q17 21 31 27.5" fill="none" stroke="#5B5B57" strokeWidth="1" />
      {[C.red, C.cyan, C.pink, C.purple, C.chalk, C.red].map((fill, i) => {
        const x = 6 + i * 4.6;
        const y = 27.5 - Math.sin(((x - 3.5) / 27.5) * Math.PI) * 3.3;
        return <circle key={i} cx={x} cy={y} r="2" fill={fill} />;
      })}
    </>
  ),
  spring: (
    <>
      {flower(12, 2.5, 2.6, '#FFB3D9', C.gold)}
      {flower(24.5, 9, 1.7, C.chalk, C.gold)}
      <ellipse cx="16.5" cy="5.6" rx="1.3" ry="2.6" transform="rotate(50 16.5 5.6)" fill={C.leaf} />
    </>
  ),
  halloween: (
    <>
      <path d="M5 10.2C9 9 15 8 20 6.6" stroke={C.purple} strokeWidth="2.6" strokeLinecap="round" />
      <path d="M8.5 9.2 11 1C12 -3 15 -5 19 -4 15.5 -2.5 14.5 1 15.5 7.6Z" fill={C.purple} />
      <path d="M9.2 7.4 15.2 6" stroke={C.orange} strokeWidth="1.6" />
      {bat(27, 5, 0.6, C.orange)}
    </>
  ),
};
