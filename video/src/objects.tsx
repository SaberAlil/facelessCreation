// The objects shown by ObjectAnimation and the thumbnails: own drawings in a 100x100 box,
// with joined parts, light from the top left and soft shading. The globe uses the real
// coastlines (Natural Earth, public domain). ``t`` (frames) turns the moving parts.
import { geoGraticule10, geoOrthographic, geoPath } from 'd3-geo';
import React from 'react';
import { feature } from 'topojson-client';
import world from 'world-atlas/countries-110m.json';
import emoji from './emoji.json';

const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const mix = (a: string, b: string, u: number) => {
  const x = rgb(a), y = rgb(b);
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * u)).join(',')})`;
};
const light = (c: string, u = 0.45) => mix(c, '#FFFFFF', u);
const dark = (c: string, u = 0.4) => mix(c, '#1D163D', u);

const INK = '#2A2156', PAPER = '#FFFFFF', SHADE = '#CFC9EE', STEEL = '#A9A2D3', STEEL_DARK = '#6F68A3';
const GREEN = '#35C77B', SEA = '#3E8EF0', WARM = '#FFD866', GLASS = '#BFE6FF';

/** Ids are shared by every copy of a drawing with the same colour (same content). */
const key = (name: string, c: string) => `ob-${name}-${c.slice(1)}`;
type Stops = [number, string][];
const Lin: React.FC<{ id: string; stops: Stops; x2?: number; y2?: number }> = ({ id, stops, x2 = 0, y2 = 1 }) => (
  <linearGradient id={id} x1="0" y1="0" x2={x2} y2={y2}>
    {stops.map(([o, s]) => <stop key={o} offset={o} stopColor={s} />)}</linearGradient>);
const Ball: React.FC<{ id: string; stops: Stops }> = ({ id, stops }) => (
  <radialGradient id={id} cx=".35" cy=".3" r=".8">
    {stops.map(([o, s]) => <stop key={o} offset={o} stopColor={s} />)}</radialGradient>);
const Ground: React.FC<{ cx?: number; rx?: number; y?: number }> = ({ cx = 50, rx = 34, y = 93 }) => (
  <ellipse cx={cx} cy={y} rx={rx} ry="3.4" fill="#0D0828" opacity=".38" />);

type Draw = (c: string, t?: number) => React.ReactNode;

const telescope: Draw = (c) => {
  const k = key('tel', c);
  const leg = (x: number, y: number, fill: string) => (
    <g><path d={`M48.2 55 L51.8 55 L${x + 1.6} ${y} L${x - 1.6} ${y} Z`} fill={fill} />
      <ellipse cx={x} cy={y} rx="2.8" ry="1.6" fill={INK} /></g>);
  return (
    <g>
      <defs>
        <Lin id={`${k}a`} stops={[[0, SHADE], [0.25, PAPER], [0.6, '#E6E2F8'], [1, STEEL]]} />
        <Lin id={`${k}b`} stops={[[0, c], [0.25, light(c)], [0.6, c], [1, dark(c)]]} />
        <Lin id={`${k}c`} stops={[[0, STEEL_DARK], [0.3, SHADE], [1, STEEL_DARK]]} />
      </defs>
      <Ground rx={32} />
      {leg(50, 88, STEEL_DARK)}
      {leg(25, 92, STEEL)}
      {leg(75, 92, STEEL)}
      <path d="M40.3 72 L50 76 L59.7 72" stroke={STEEL_DARK} strokeWidth="1.4" fill="none" />
      <path d="M44 46 L56 46 L55 60 Q50 63 45 60 Z" fill={INK} />
      <g transform="rotate(-24 50 42)">
        <rect x="31" y="25" width="20" height="5.4" rx="1.6" fill={`url(#${k}c)`} />
        <rect x="49" y="24" width="4.5" height="7.4" rx="1.2" fill={INK} />
        <path d="M35 30 V35 M46 30 V35" stroke={INK} strokeWidth="1.8" />
        <rect x="1" y="37.6" width="6.5" height="9.6" rx="1.8" fill={INK} />
        <rect x="7" y="39" width="13" height="6.8" fill={`url(#${k}c)`} />
        <path d="M19 36.5 L24 33.5 L24 51.5 L19 48.5 Z" fill={INK} />
        <rect x="24" y="33.5" width="50" height="18" fill={`url(#${k}a)`} />
        <rect x="31" y="33" width="5" height="19" fill={`url(#${k}b)`} />
        <rect x="64" y="33" width="5" height="19" fill={`url(#${k}b)`} />
        <path d="M74 31 L95 30 L95 55 L74 54 Z" fill={`url(#${k}b)`} />
        <ellipse cx="95" cy="42.5" rx="3.6" ry="12.5" fill={INK} />
        <ellipse cx="95.2" cy="42.5" rx="2.5" ry="10.2" fill={GLASS} />
        <path d="M94.4 35 Q93.6 41 94.4 45" stroke={PAPER} strokeWidth="1.1" fill="none" strokeLinecap="round" />
      </g>
      <circle cx="50" cy="50" r="4.6" fill={STEEL} /><circle cx="50" cy="50" r="2" fill={INK} />
    </g>);
};

const rocket: Draw = (c, t = 0) => {
  const k = key('roc', c);
  const f = 1 + 0.07 * Math.sin(t / 2.3);
  return (
    <g transform="rotate(32 50 50)">
      <defs>
        <Lin id={`${k}a`} x2={1} y2={0} stops={[[0, SHADE], [0.35, PAPER], [0.65, '#EAE6FA'], [1, STEEL]]} />
        <Lin id={`${k}b`} x2={1} y2={0} stops={[[0, dark(c, 0.2)], [0.4, light(c, 0.35)], [1, dark(c)]]} />
        <Lin id={`${k}f`} stops={[[0, '#FFF3B0'], [0.5, '#FFB13B'], [1, '#FF5A3C']]} />
        <Ball id={`${k}g`} stops={[[0, '#EAF8FF'], [0.6, '#79C7FF'], [1, '#2D6FC4']]} />
      </defs>
      <g transform={`translate(50 73) scale(1 ${f})`}>
        <path d="M-9 0 Q-12 12 0 27 Q12 12 9 0 Z" fill={`url(#${k}f)`} />
        <path d="M-4.5 0 Q-6 8 0 16 Q6 8 4.5 0 Z" fill="#FFF8D8" /></g>
      <path d="M36 46 Q22 56 24 76 Q30 68 39 67 Z" fill={dark(c, 0.15)} />
      <path d="M64 46 Q78 56 76 76 Q70 68 61 67 Z" fill={dark(c, 0.4)} />
      <path d="M40 68 L60 68 L58 75 L42 75 Z" fill={INK} />
      <path d="M50 3 Q68 22 66 48 Q65 60 60 69 L40 69 Q35 60 34 48 Q32 22 50 3 Z" fill={`url(#${k}a)`} />
      <path d="M50 3 Q61 14 64.6 28 Q50 33 35.4 28 Q39 14 50 3 Z" fill={`url(#${k}b)`} />
      <path d="M36.6 59 Q50 64 63.4 59 L61.6 65 Q50 69.5 38.4 65 Z" fill={`url(#${k}b)`} />
      <circle cx="50" cy="43" r="9" fill={INK} /><circle cx="50" cy="43" r="6.6" fill={`url(#${k}g)`} />
      <path d="M50 58 Q53 70 50 80 Q47 70 50 58 Z" fill={dark(c, 0.25)} />
    </g>);
};

const book: Draw = (c) => {
  const k = key('boo', c);
  const line = (x: number, y: number, w: number, dy: number) => (
    <path key={`${x}-${y}`} d={`M${x} ${y} Q${x + w / 2} ${y + dy - 2} ${x + w} ${y + dy}`} stroke={STEEL} strokeWidth="1.7" fill="none" strokeLinecap="round" />);
  return (
    <g>
      <defs>
        <Lin id={`${k}a`} x2={1} y2={0} stops={[[0, PAPER], [0.75, '#F2EFFC'], [1, '#B9B1E2']]} />
        <Lin id={`${k}b`} x2={1} y2={0} stops={[[0, '#B9B1E2'], [0.25, '#F2EFFC'], [1, PAPER]]} />
      </defs>
      <Ground rx={42} y={87} />
      <path d="M4 27 Q28 20 50 30 Q72 20 96 27 L96 83 Q72 76 50 86 Q28 76 4 83 Z" fill={dark(c, 0.2)} />
      <path d="M6 25 Q28 18 50 29 L50 83 Q28 73 6 80 Z" fill={c} />
      <path d="M94 25 Q72 18 50 29 L50 83 Q72 73 94 80 Z" fill={c} />
      <path d="M10 25 Q30 18 50 28 L50 81 Q30 71 10 77 Z" fill={SHADE} />
      <path d="M90 25 Q70 18 50 28 L50 81 Q70 71 90 77 Z" fill={SHADE} />
      <path d="M11 22 Q31 14 50 26 L50 79 Q31 68 11 74 Z" fill={`url(#${k}a)`} />
      <path d="M89 22 Q69 14 50 26 L50 79 Q69 68 89 74 Z" fill={`url(#${k}b)`} />
      {[30, 38, 46, 54, 62].map((y, i) => line(17, y, i === 4 ? 17 : 26, i === 4 ? 0.5 : 3.5))}
      {[46, 54, 62].map((y, i) => line(57, y + 3.5, i === 2 ? 16 : 26, i === 2 ? -2 : -3.5))}
      <path d="M57 28.5 Q70 21.5 83 24.5 L83 38 Q70 35.5 57 41.5 Z" fill={light(c, 0.3)} />
      <path d="M57 41.5 L65 31 L71 36.4 L75 32.4 L83 38 Q70 35.5 57 41.5 Z" fill={dark(c, 0.25)} />
    </g>);
};

const lightbulb: Draw = (c) => {
  const k = key('bul', c);
  return (
    <g>
      <defs>
        <Ball id={`${k}a`} stops={[[0, '#FFFBE4'], [0.45, WARM], [1, '#F2A93B']]} />
        <radialGradient id={`${k}g`}><stop offset=".35" stopColor={WARM} stopOpacity=".55" />
          <stop offset="1" stopColor={WARM} stopOpacity="0" /></radialGradient>
        <Lin id={`${k}m`} x2={1} y2={0} stops={[[0, STEEL_DARK], [0.35, PAPER], [1, STEEL_DARK]]} />
      </defs>
      <circle cx="50" cy="40" r="49" fill={`url(#${k}g)`} />
      <path d="M50 10 C68 10 79 23 79 39 C79 53 68 58 64 71 L36 71 C32 58 21 53 21 39 C21 23 32 10 50 10 Z" fill={`url(#${k}a)`} />
      <path d="M45 71 L41 45 Q44 40 47 45 Q50 50 53 45 Q56 40 59 45 L55 71" fill="none" stroke="#C9741B" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" />
      <path d="M29 38 Q30 23 43 18.5" stroke={PAPER} strokeWidth="4" fill="none" strokeLinecap="round" opacity=".85" />
      <path d="M36 71 L64 71 L62.5 89 Q60 93 55 94 L45 94 Q40 93 37.5 89 Z" fill={`url(#${k}m)`} />
      {[75.5, 81, 86.5].map((y) => <path key={y} d={`M36 ${y} Q50 ${y + 4} 64 ${y - 1}`} stroke={INK} strokeWidth="1.8" fill="none" opacity=".6" strokeLinecap="round" />)}
      <path d="M44 94 L56 94 L53.5 98 L46.5 98 Z" fill={INK} />
      <path d="M35 69.4 H65 V73 H35 Z" fill={c} />
    </g>);
};

const atom: Draw = (c, t = 0) => {
  const k = key('ato', c);
  const A = 45, B = 16;
  const rings = [0, 60, 120];
  const balls: [number, number, boolean][] = [[45, 46, true], [55, 47, false], [50, 55, true], [44, 54, false], [56, 54, true], [50, 48, false]];
  return (
    <g>
      <defs>
        <Ball id={`${k}a`} stops={[[0, light(c, 0.7)], [0.5, c], [1, dark(c, 0.5)]]} />
        <Ball id={`${k}b`} stops={[[0, PAPER], [0.5, SHADE], [1, STEEL_DARK]]} />
        <Ball id={`${k}e`} stops={[[0, PAPER], [0.5, '#7FE9FF'], [1, '#2579C9']]} />
      </defs>
      {rings.map((r) => <ellipse key={r} cx="50" cy="50" rx={A} ry={B} fill="none" stroke={light(c, 0.25)} strokeWidth="2" opacity=".8" transform={`rotate(${r} 50 50)`} />)}
      {balls.map(([x, y, p], i) => <circle key={i} cx={x} cy={y} r="6" fill={`url(#${k}${p ? 'a' : 'b'})`} />)}
      {rings.map((r, i) => {
        const a = t / 22 + i * 2.1 + 0.6, q = (r * Math.PI) / 180;
        const x = A * Math.cos(a), y = B * Math.sin(a);
        return <circle key={r} cx={50 + x * Math.cos(q) - y * Math.sin(q)} cy={50 + x * Math.sin(q) + y * Math.cos(q)} r="4.2" fill={`url(#${k}e)`} />;
      })}
    </g>);
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const land = feature(world as any, (world as any).objects.land) as any;
const globe: Draw = (c, t = 0) => {
  const k = key('glo', c);
  const path = geoPath(geoOrthographic().translate([50, 50]).scale(43).rotate([-10 + t * 0.12, -18, 0]));
  return (
    <g>
      <defs>
        <Ball id={`${k}a`} stops={[[0, '#8CC8FF'], [0.45, SEA], [1, '#153A86']]} />
        <radialGradient id={`${k}s`} cx=".35" cy=".3" r=".85"><stop offset=".5" stopColor="#0B0A35" stopOpacity="0" />
          <stop offset="1" stopColor="#0B0A35" stopOpacity=".62" /></radialGradient>
      </defs>
      <circle cx="50" cy="50" r="46.5" fill="#9AD3FF" opacity=".22" />
      <circle cx="50" cy="50" r="43" fill={`url(#${k}a)`} />
      <path d={path(geoGraticule10()) ?? ''} fill="none" stroke={PAPER} strokeWidth=".3" opacity=".3" />
      <path d={path(land) ?? ''} fill={GREEN} stroke="#1E8F55" strokeWidth=".35" />
      <circle cx="50" cy="50" r="43" fill={`url(#${k}s)`} />
    </g>);
};

const clock: Draw = (c, t = 0) => {
  const k = key('clo', c);
  const hand = (deg: number, len: number, w: number, fill: string, tail = 5) => (
    <path d={`M50 ${50 + tail} L50 ${50 - len}`} stroke={fill} strokeWidth={w} strokeLinecap="round" transform={`rotate(${deg} 50 50)`} />);
  return (
    <g>
      <defs>
        <Lin id={`${k}r`} x2={1} stops={[[0, light(c, 0.5)], [0.5, c], [1, dark(c, 0.5)]]} />
        <Ball id={`${k}f`} stops={[[0, PAPER], [0.7, '#F3F0FD'], [1, '#D3CCF0']]} />
      </defs>
      <circle cx="50" cy="50" r="45" fill={`url(#${k}r)`} />
      <circle cx="50" cy="50" r="38.5" fill={dark(c, 0.55)} />
      <circle cx="50" cy="50" r="37" fill={`url(#${k}f)`} />
      {Array.from({ length: 60 }, (_, i) => (
        <path key={i} d={`M50 15.5 V${i % 15 === 0 ? 22 : i % 5 === 0 ? 20 : 17.2}`} stroke={INK}
          strokeWidth={i % 15 === 0 ? 2.4 : i % 5 === 0 ? 1.6 : 0.6} transform={`rotate(${i * 6} 50 50)`} />))}
      {hand(304 + t / 120, 19, 4, INK)}
      {hand(48 + t / 10, 28, 2.8, INK)}
      {hand(Math.floor(t / 30) * 6 + 200, 31, 1.2, '#F0386B', 9)}
      <circle cx="50" cy="50" r="3.2" fill={INK} /><circle cx="50" cy="50" r="1.4" fill="#F0386B" />
    </g>);
};

const coin: Draw = (c) => {
  const k = key('coi', c);
  const gold = '#F6C343';
  const flat = (x: number, y: number) => (
    <g key={`${x}-${y}`}>
      <path d={`M${x - 21} ${y} V${y + 6} A21 7 0 0 0 ${x + 21} ${y + 6} V${y} Z`} fill={`url(#${k}e)`} />
      {Array.from({ length: 13 }, (_, i) => {
        const a = (Math.PI * (i + 1)) / 14, px = x - 21 * Math.cos(a), py = y + 7 * Math.sin(a);
        return <path key={i} d={`M${px} ${py + 1} V${py + 5}`} stroke="#9A6410" strokeWidth=".7" opacity=".6" />; })}
      <ellipse cx={x} cy={y} rx="21" ry="7" fill={`url(#${k}f)`} />
      <ellipse cx={x} cy={y} rx="16.5" ry="5" fill="none" stroke="#C98A1B" strokeWidth="1" />
    </g>);
  return (
    <g>
      <defs>
        <Lin id={`${k}e`} x2={1} y2={0} stops={[[0, '#B97A16'], [0.3, '#FFE08A'], [1, '#A66A10']]} />
        <Lin id={`${k}f`} x2={1} stops={[[0, '#FFEFB5'], [0.5, gold], [1, '#E0A42C']]} />
      </defs>
      <Ground cx={46} rx={42} y={91} />
      {[80, 72.5, 65, 57.5, 50, 42.5, 35].map((y) => flat(31, y))}
      {[80, 72.5, 65].map((y) => flat(70, y))}
      <g transform="rotate(10 69 36)">
        <ellipse cx="71.5" cy="36" rx="22" ry="23.5" fill="#A66A10" />
        <ellipse cx="69" cy="36" rx="22" ry="23.5" fill={`url(#${k}f)`} />
        <ellipse cx="69" cy="36" rx="17.5" ry="19" fill="none" stroke="#C98A1B" strokeWidth="1.8" />
        <path d="M69 22.5 L72.4 31.4 L81.6 32 L74.4 38 L76.9 47.2 L69 42 L61.1 47.2 L63.6 38 L56.4 32 L65.6 31.4 Z" fill="#D2951F" />
        <path d="M52.5 30 Q55 20 63 16.5" stroke="#FFFBE6" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      </g>
    </g>);
};

/** A gear outline with proper tapered teeth; pitch radius r. */
const cog = (n: number, r: number) => {
  const step = (2 * Math.PI) / n, pts: string[] = [];
  for (let i = 0; i < n; i++) {
    ([[-0.29, r - 3.2], [-0.17, r + 3], [0.17, r + 3], [0.29, r - 3.2]] as const).forEach(([u, q]) => {
      const a = (i + u) * step;
      pts.push(`${(q * Math.cos(a)).toFixed(2)} ${(q * Math.sin(a)).toFixed(2)}`);
    });
  }
  return `M${pts.join(' L')} Z`;
};
const gear: Draw = (c, t = 0) => {
  const k = key('gea', c);
  const at = 40, spin = t * 0.5; // degrees; 12 and 8 teeth, so the small one turns 1.5 times as fast
  const q = (at * Math.PI) / 180;
  const one = (x: number, y: number, n: number, r: number, turn: number, id: string, edge: string, holes: number) => (
    <g transform={`translate(${x} ${y})`}>
      <path d={cog(n, r)} transform={`translate(1.2 2) rotate(${turn})`} fill={edge} strokeLinejoin="round" stroke={edge} />
      <path d={cog(n, r)} transform={`rotate(${turn})`} fill={`url(#${id})`} stroke={`url(#${id})`} strokeLinejoin="round" />
      <circle r={r * 0.72} fill="none" stroke={edge} strokeWidth="1.2" opacity=".7" />
      {Array.from({ length: holes }, (_, i) => (
        <circle key={i} cx={0} cy={-r * 0.5} r={r * 0.13} fill={edge} transform={`rotate(${turn + (i * 360) / holes})`} />))}
      <circle r={r * 0.26} fill={edge} /><circle r={r * 0.17} fill={INK} />
    </g>);
  return (
    <g>
      <defs>
        <Lin id={`${k}a`} x2={1} stops={[[0, light(c, 0.5)], [0.5, c], [1, dark(c, 0.25)]]} />
        <Lin id={`${k}b`} x2={1} stops={[[0, PAPER], [0.5, SHADE], [1, STEEL]]} />
      </defs>
      {one(36, 38, 12, 27, at + spin, `${k}a`, dark(c, 0.5), 6)}
      {one(36 + 45 * Math.cos(q), 38 + 45 * Math.sin(q), 8, 18, at + 180 + 22.5 - spin * 1.5, `${k}b`, STEEL_DARK, 4)}
    </g>);
};

const leaf: Draw = (c) => {
  const k = key('lea', c);
  return (
    <g>
      <defs>
        <Lin id={`${k}a`} x2={1} stops={[[0, '#8BEBA5'], [1, GREEN]]} />
        <Lin id={`${k}b`} x2={1} stops={[[0, '#2FB36D'], [1, '#157A4A']]} />
      </defs>
      <path d="M7 95 Q16 84 27 73" stroke="#8A5A33" strokeWidth="4.6" fill="none" strokeLinecap="round" />
      <path d="M26 74 C12 48 30 16 92 8 C70 32 52 48 26 74 Z" fill={`url(#${k}a)`} />
      <path d="M26 74 C54 90 88 70 92 8 C70 32 52 48 26 74 Z" fill={`url(#${k}b)`} />
      <path d="M22 78 Q54 50 89 11" stroke="#E6FFE9" strokeWidth="2" fill="none" strokeLinecap="round" opacity=".9" />
      {['M37 64 Q35 50 25 45', 'M48 54 Q46 38 35 31', 'M60 42 Q59 29 50 22', 'M72 30 Q71 22 66 16',
        'M37 64 Q49 67 58 77', 'M48 54 Q62 57 72 66', 'M60 42 Q73 45 82 50', 'M72 30 Q80 32 87 34'].map((d) => (
        <path key={d} d={d} stroke="#E6FFE9" strokeWidth="1.2" fill="none" strokeLinecap="round" opacity=".6" />))}
    </g>);
};

const magnifier: Draw = (c) => {
  const k = key('mag', c);
  return (
    <g>
      <defs>
        <Lin id={`${k}h`} x2={0} y2={1} stops={[[0, light(c, 0.35)], [0.4, c], [1, dark(c, 0.45)]]} />
        <Lin id={`${k}r`} x2={1} stops={[[0, PAPER], [0.5, STEEL], [1, STEEL_DARK]]} />
        <Ball id={`${k}g`} stops={[[0, '#FFFFFF'], [0.5, '#CFEBFF'], [1, '#8DBDE8']]} />
      </defs>
      <g transform="rotate(45 41 41)">
        <rect x="72" y="37.4" width="9" height="7.2" fill={`url(#${k}r)`} />
        <path d="M80 35.6 Q80 34.6 81 34.6 L107 33.4 Q112 34 112 41 Q112 48 107 48.6 L81 47.4 Q80 47.4 80 46.4 Z" fill={`url(#${k}h)`} />
        <path d="M84 36.8 L106 36" stroke={PAPER} strokeWidth="1.6" opacity=".6" strokeLinecap="round" />
      </g>
      <circle cx="41" cy="41" r="34" fill={`url(#${k}r)`} />
      <circle cx="41" cy="41" r="28.6" fill={STEEL_DARK} />
      <circle cx="41" cy="41" r="27.4" fill={`url(#${k}g)`} />
      <path d="M20.5 41 Q21 25 36 20.6" stroke={PAPER} strokeWidth="4.4" fill="none" strokeLinecap="round" />
      <path d="M60.5 46 Q58 56 49 60" stroke={PAPER} strokeWidth="2.4" fill="none" strokeLinecap="round" opacity=".7" />
    </g>);
};

const bagShape = (k: string, c: string) => (
  <g>
    <path d="M37 33 C37 8 63 8 63 33" fill="none" stroke={dark(c, 0.55)} strokeWidth="3" strokeLinecap="round" />
    <path d="M18 30 L70 30 L84 26 L34 26 Z" fill={dark(c, 0.6)} />
    <path d="M70 30 L84 26 L88 86 L74 92 Z" fill={dark(c, 0.35)} />
    <path d="M70 30 L78.5 60 L74 92 Z" fill={dark(c, 0.5)} />
    <path d="M18 30 L70 30 L74 92 L14 92 Z" fill={`url(#${k}a)`} />
    <path d="M18 30 L70 30 L70.4 36 L17.6 36 Z" fill={light(c, 0.35)} opacity=".7" />
    <path d="M32 37 C32 12 56 12 56 37" fill="none" stroke={PAPER} strokeWidth="3.2" strokeLinecap="round" />
    <circle cx="32" cy="37.5" r="2.3" fill={INK} /><circle cx="56" cy="37.5" r="2.3" fill={INK} />
  </g>);
const bag: Draw = (c) => {
  const k = key('bag', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, light(c, 0.3)], [0.5, c], [1, dark(c, 0.22)]]} /></defs>
      <Ground rx={42} />
      {bagShape(k, c)}
      <path d="M44 52 C40 46 30 48 31 56 C32 64 44 70 44 72 C44 70 56 64 57 56 C58 48 48 46 44 52 Z" fill={PAPER} opacity=".92" />
    </g>);
};

const mall: Draw = (c) => {
  const k = key('mal', c);
  const awning = (x: number, w: number, a: string) => {
    const n = 5, s = w / n;
    return Array.from({ length: n }, (_, i) => (
      <path key={i} d={`M${x + i * s} 59 h${s} v6 a${s / 2} ${s / 2} 0 0 1 ${-s} 0 Z`} fill={i % 2 ? PAPER : a} />));
  };
  const shop = (x: number, a: string) => (
    <g>
      <rect x={x} y="62" width="24" height="27" fill={INK} />
      <rect x={x + 1.4} y="64" width="12" height="20" fill={`url(#${k}w)`} />
      <rect x={x + 15} y="64" width="7.6" height="25" fill={`url(#${k}w)`} />
      <circle cx={x + 16.8} cy="78" r=".8" fill={INK} />
      <rect x={x + 3} y="76" width="4" height="8" fill={a} /><circle cx={x + 10} cy="80.5" r="2.6" fill={dark(a, 0.25)} />
      <path d={`M${x + 2.4} 74 L${x + 8} 65`} stroke={PAPER} strokeWidth="1.2" opacity=".7" />
      {awning(x - 1, 26, a)}
    </g>);
  return (
    <g>
      <defs>
        <Lin id={`${k}b`} stops={[[0, PAPER], [1, '#D8D2F2']]} />
        <Lin id={`${k}w`} x2={1} stops={[[0, '#E5F6FF'], [0.5, '#9FD4F7'], [1, '#5B9FD6']]} />
        <Lin id={`${k}r`} stops={[[0, light(c, 0.3)], [1, dark(c, 0.15)]]} />
      </defs>
      <Ground rx={48} y={91} />
      <rect x="3" y="42" width="94" height="47" fill={`url(#${k}b)`} />
      <rect x="1.5" y="38.5" width="97" height="5" rx="1" fill={`url(#${k}r)`} />
      <rect x="3" y="43.5" width="94" height="2" fill={INK} opacity=".18" />
      {[7, 15, 23, 72, 80, 88].map((x) => <rect key={x} x={x} y="48" width="5" height="7" rx=".6" fill={`url(#${k}w)`} />)}
      <path d="M32 89 V34 Q32 12 50 12 Q68 12 68 34 V89 Z" fill={`url(#${k}r)`} />
      <path d="M35.5 89 V35 Q35.5 16 50 16 Q64.5 16 64.5 35 V89 Z" fill={`url(#${k}w)`} />
      <path d="M50 16 V89 M42.6 19 V66 M57.4 19 V66 M35.5 34 H64.5 M35.5 50 H64.5 M35.5 66 H64.5" stroke={PAPER} strokeWidth="1.3" fill="none" />
      <path d="M40 89 V68 H60 V89 Z" fill={INK} opacity=".35" />
      <path d="M41.5 89 V69.5 H49.3 V89 Z M50.7 89 V69.5 H58.5 V89 Z" fill="#D9F1FF" />
      <path d="M48 77 V82 M52 77 V82" stroke={INK} strokeWidth="1.1" strokeLinecap="round" />
      {shop(5, '#FF5485')}
      {shop(71, '#3DDCC4')}
      <path d="M50 12 V4" stroke={STEEL} strokeWidth="1.2" /><path d="M50 4 L59 6.4 L50 9 Z" fill="#FF5485" />
      <rect x="1" y="88" width="98" height="2.6" rx="1" fill={STEEL} />
    </g>);
};

// ------------------------------------------------------------ nature and weather
const BARK = '#8A5A33', WATER = '#58B7F5';
const tree: Draw = (c) => {
  const k = key('tre', c);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#9DF0AE'], [0.5, GREEN], [1, '#12693F']]} />
        <Lin id={`${k}t`} x2={1} y2={0} stops={[[0, '#A97144'], [1, '#5E3A20']]} /></defs>
      <Ground rx={30} />
      <path d="M45 93 Q47 76 45 60 L55 60 Q53 76 55 93 Q50 90 45 93 Z" fill={`url(#${k}t)`} />
      <path d="M50 70 L64 56 M49 66 L37 55" stroke="#6E4526" strokeWidth="3.4" strokeLinecap="round" />
      {[[32, 52, 18], [68, 52, 18], [50, 56, 17], [38, 33, 18], [62, 33, 18], [50, 22, 17], [50, 42, 20]].map(([x, y, r]) =>
        <circle key={`${x}-${y}`} cx={x} cy={y} r={r} fill={`url(#${k}a)`} />)}
      {[[36, 46], [60, 28], [66, 54], [46, 24], [52, 48]].map(([x, y]) => <path key={x} d={`M${x} ${y} q3 -4 6 0`} stroke="#DFFFE4" strokeWidth="1.2" fill="none" opacity=".55" strokeLinecap="round" />)}
    </g>);
};
const rain: Draw = (c, t = 0) => {
  const k = key('rai', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, PAPER], [0.6, '#DCE6FA'], [1, '#9DB0DD']]} /><Lin id={`${k}d`} stops={[[0, '#C9EEFF'], [1, '#2C8BE0']]} /></defs>
      {[18, 32, 46, 60, 74].map((x, i) => {
        const y = 62 + ((t * 1.1 + i * 13) % 30);
        return <path key={x} d={`M${x + 4} ${y} q5 8 0 11 q-5 -3 0 -11`} fill={`url(#${k}d)`} opacity={Math.min(1, (94 - y) / 12)} />;
      })}
      <path d="M22 62 A16 16 0 0 1 22 30 A22 22 0 0 1 62 20 A19 19 0 0 1 80 31 A15.5 15.5 0 0 1 78 62 Z" fill={`url(#${k}a)`} />
      <path d="M22 37 A12 12 0 0 1 30 33 M40 25 Q46 19 54 21" stroke={PAPER} strokeWidth="3" fill="none" strokeLinecap="round" />
    </g>);
};
const sun: Draw = (c, t = 0) => {
  const k = key('sun', c);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FFF9D6'], [0.5, '#FFD34D'], [1, '#F08A24']]} /></defs>
      <g transform={`rotate(${t * 0.35} 50 50)`}>
        {Array.from({ length: 12 }, (_, i) => <path key={i} d="M46 18 L50 3 L54 18 Z" fill={i % 2 ? '#FFB13B' : WARM} transform={`rotate(${i * 30} 50 50)`} />)}</g>
      <circle cx="50" cy="50" r="28" fill={`url(#${k}a)`} />
      <path d="M33 45 Q36 33 47 30" stroke={PAPER} strokeWidth="3" fill="none" strokeLinecap="round" opacity=".8" />
    </g>);
};
const mountain: Draw = (c) => {
  const k = key('mou', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} y2={0} stops={[[0, '#8F86C9'], [0.5, '#6A62A6'], [0.5, '#4A437F'], [1, '#3A3468']]} /></defs>
      <Ground rx={46} y={88} />
      <path d="M44 88 L70 36 L98 88 Z" fill={`url(#${k}a)`} opacity=".85" />
      <path d="M62 52 L70 36 L79 52 L74 49 L70 55 L66 49 Z" fill={SHADE} />
      <path d="M2 88 L38 14 L74 88 Z" fill={`url(#${k}a)`} />
      <path d="M27 37 L38 14 L49 37 L44 33 L39 43 L34 34 Z" fill={PAPER} />
      <path d="M38 14 L49 37 L44 33 L39 43 Z" fill={SHADE} />
      <path d="M2 88 Q25 79 50 84 Q76 78 98 88 Z" fill={GREEN} />
    </g>);
};
const wave: Draw = (c, t = 0) => {
  const k = key('wav', c);
  const w = (y: number, a: number, off: number) => `M2 ${y} ${Array.from({ length: 25 }, (_, i) => `L${2 + i * 4} ${(y + a * Math.sin(i * 0.62 + off)).toFixed(2)}`).join(' ')} L98 92 L2 92 Z`;
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#BDF0FF'], [1, '#3B9FE8']]} /><Lin id={`${k}b`} stops={[[0, '#5CC2F7'], [1, '#1C66C0']]} /><Lin id={`${k}c`} stops={[[0, '#2F86DE'], [1, '#143E8E']]} />
        <clipPath id={`${k}k`}><circle cx="50" cy="50" r="44" /></clipPath></defs>
      <g clipPath={`url(#${k}k)`}>
        <rect width="100" height="100" fill="#D6F1FF" /><circle cx="66" cy="30" r="11" fill={WARM} />
        <path d={w(48, 4, t / 22)} fill={`url(#${k}a)`} /><path d={w(60, 5, 2 + t / 17)} fill={`url(#${k}b)`} /><path d={w(74, 5, 4 + t / 13)} fill={`url(#${k}c)`} />
      </g>
      <circle cx="50" cy="50" r="44" fill="none" stroke={PAPER} strokeWidth="3" />
    </g>);
};
const mushroom: Draw = (c) => {
  const k = key('mus', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#FF8E83'], [1, '#C22B3F']]} /><Lin id={`${k}b`} x2={1} y2={0} stops={[[0, PAPER], [1, '#CFC1A8']]} /></defs>
      <Ground rx={30} />
      <path d="M41 52 Q43 76 36 92 Q50 97 64 92 Q57 76 59 52 Z" fill={`url(#${k}b)`} />
      <path d="M38 57 Q50 66 62 57 L61 63 Q50 70 39 63 Z" fill="#E9DFCB" />
      <path d="M8 54 Q12 12 50 10 Q88 12 92 54 Q50 66 8 54 Z" fill={`url(#${k}a)`} />
      <path d="M8 54 Q50 66 92 54 Q50 74 8 54 Z" fill="#F3E6D3" />
      {[[30, 34, 6.5], [52, 22, 5], [70, 38, 7], [48, 44, 5], [20, 48, 3.6], [84, 50, 3.2]].map(([x, y, r]) => <ellipse key={x} cx={x} cy={y} rx={r} ry={r * 0.82} fill={PAPER} opacity=".94" />)}
    </g>);
};

// ------------------------------------------------------------------ living things
const fish: Draw = (c, t = 0) => {
  const k = key('fis', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#FFD27A'], [0.6, '#FF9A3C'], [1, '#E0662A']]} /></defs>
      <path d="M70 50 L96 32 Q89 50 96 68 Z" fill="#E0662A" transform={`rotate(${Math.sin(t / 7) * 8} 70 50)`} />
      <path d="M42 30 Q56 14 70 34 Z" fill="#F08A35" /><path d="M46 70 Q54 82 64 67 Z" fill="#D95F24" />
      <path d="M6 50 Q22 24 52 28 Q70 32 78 50 Q70 68 52 72 Q22 76 6 50 Z" fill={`url(#${k}a)`} />
      <path d="M34 31 Q42 50 34 69 Q30 70 27 67 Q34 50 27 33 Z M56 29.5 Q63 50 56 70.5 L50 71.5 Q57 50 50 28.5 Z" fill={PAPER} opacity=".92" />
      <circle cx="19" cy="45" r="5" fill={PAPER} /><circle cx="18" cy="45" r="2.7" fill={INK} /><circle cx="17" cy="44" r=".9" fill={PAPER} />
      <path d="M7 53 Q13 57 18 55" stroke={INK} strokeWidth="1.4" fill="none" strokeLinecap="round" />
      <path d="M42 54 Q54 54 56 62 Q46 64 42 54 Z" fill="#E0662A" />
    </g>);
};
const bird: Draw = (c, t = 0) => {
  const k = key('bir', c);
  const flap = Math.sin(t / 6) * 14;
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#7FD3FF'], [1, '#2A74D0']]} /><Lin id={`${k}b`} stops={[[0, '#4FA6F0'], [1, '#174C9C']]} /></defs>
      <path d="M22 60 L2 74 L8 60 L1 52 L24 52 Z" fill={`url(#${k}b)`} />
      <path d="M18 58 Q30 38 56 38 Q62 24 76 26 Q88 28 88 42 Q86 70 54 74 Q30 74 18 58 Z" fill={`url(#${k}a)`} />
      <path d="M40 72 Q64 74 80 54 Q84 48 84 44 Q66 64 40 72 Z" fill="#FFF4DD" opacity=".95" />
      <path d="M86 36 L99 42 L86 46 Z" fill="#FFB13B" />
      <circle cx="78" cy="37" r="3.6" fill={PAPER} /><circle cx="78.6" cy="37" r="2.1" fill={INK} />
      <path d="M66 50 Q44 60 34 44 Q26 28 22 8 Q34 12 38 20 Q42 14 48 24 Q54 22 58 32 Q66 38 66 50 Z" fill={`url(#${k}b)`} transform={`rotate(${flap * 0.7} 60 50)`} />
      <path d="M52 74 V84 M60 73 V83 M48 85 H56 M56 84 H64" stroke="#E08A2A" strokeWidth="2.4" strokeLinecap="round" />
    </g>);
};
const butterfly: Draw = (c, t = 0) => {
  const k = key('but', c);
  const f = 0.86 + 0.14 * Math.cos(t / 5);
  const side = (
    <g>
      <path d="M50 46 Q58 8 86 12 Q98 18 92 36 Q84 54 50 52 Z" fill={`url(#${k}a)`} stroke={INK} strokeWidth="2" />
      <path d="M50 54 Q84 54 84 72 Q80 90 66 86 Q54 80 50 58 Z" fill={`url(#${k}b)`} stroke={INK} strokeWidth="2" />
      <circle cx="78" cy="26" r="6" fill={PAPER} opacity=".9" /><circle cx="78" cy="26" r="2.8" fill={INK} /><circle cx="70" cy="72" r="5" fill={WARM} />
      <path d="M52 48 Q66 36 84 20 M52 50 Q70 46 88 38" stroke={INK} strokeWidth="1.2" fill="none" opacity=".6" />
    </g>);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} y2={0} stops={[[0, '#FFB13B'], [1, '#FF5A6E']]} /><Lin id={`${k}b`} x2={1} stops={[[0, '#FF7D5C'], [1, '#B93FB5']]} /></defs>
      <g transform={`translate(50 0) scale(${f} 1) translate(-50 0)`}>{side}</g>
      <g transform={`translate(50 0) scale(${-f} 1) translate(-50 0)`}>{side}</g>
      <path d="M48.6 36 Q42 24 36 20 M51.4 36 Q58 24 64 20" stroke={INK} strokeWidth="1.7" fill="none" strokeLinecap="round" />
      <ellipse cx="50" cy="56" rx="3.6" ry="20" fill={INK} /><circle cx="50" cy="37" r="4.4" fill={INK} />
    </g>);
};
const people: Draw = (c) => {
  const k = key('peo', c);
  const one = (x: number, y: number, s: number, shirt: string, skin: string, hair: string) => (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-20 46 Q-20 18 0 18 Q20 18 20 46 Z" fill={shirt} /><path d="M-5 14 H5 V22 Q0 27 -5 22 Z" fill={dark(skin, 0.15)} />
      <circle cx="0" cy="4" r="12.5" fill={skin} /><path d="M-13 3 Q-14 -11 0 -11 Q14 -11 13 3 Q8 -3 -2 -3 Q-9 -3 -13 3 Z" fill={hair} />
    </g>);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.25)], [1, dark(c, 0.25)]]} /></defs>
      <Ground rx={44} y={91} />
      {one(24, 40, 1.05, '#3DBFA9', '#8D5A3C', '#2B1B14')}{one(76, 40, 1.05, '#8A6BF0', '#F0BE94', '#6A3E1F')}{one(50, 30, 1.3, `url(#${k}a)`, '#D69A6A', '#1F1A33')}
    </g>);
};

// ------------------------------------------------------------- body and medicine
const brain: Draw = (c) => {
  const k = key('bra', c);
  const half = (
    <g>
      <path d="M50 14 Q40 8 32 16 Q20 16 20 28 Q9 34 14 46 Q7 56 17 64 Q17 78 31 78 Q38 88 50 82 Z" fill={`url(#${k}a)`} />
      <path d="M46 22 Q36 20 34 28 M22 34 Q32 32 34 40 Q36 48 46 44 M18 52 Q28 50 32 58 M24 68 Q34 64 38 72 M46 58 Q38 60 40 66" stroke="#B23E6E" strokeWidth="2.4" fill="none" strokeLinecap="round" />
    </g>);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FFD3E2'], [0.55, '#FF8FB4'], [1, '#C94C82']]} /></defs>
      <path d="M44 80 L56 80 L55 95 Q50 98 46 95 Z" fill="#D9698F" />
      {half}<g transform="translate(100 0) scale(-1 1)">{half}</g>
      <path d="M50 14 V82" stroke="#A53563" strokeWidth="2.4" />
    </g>);
};
const heart: Draw = (c, t = 0) => {
  const k = key('hea', c);
  const b = 1 + 0.045 * Math.max(0, Math.sin(t / 5)) ** 3;
  return (
    <g transform={`translate(50 52) scale(${b}) translate(-50 -52)`}>
      <defs><Ball id={`${k}a`} stops={[[0, '#FF9BA8'], [0.45, '#F23D5E'], [1, '#9C1238']]} /></defs>
      <path d="M50 90 Q6 60 8 34 Q10 14 30 14 Q44 14 50 28 Q56 14 70 14 Q90 14 92 34 Q94 60 50 90 Z" fill={`url(#${k}a)`} />
      <path d="M18 36 Q18 24 30 22" stroke={PAPER} strokeWidth="4" fill="none" strokeLinecap="round" opacity=".8" />
      <path d="M12 54 H34 L40 42 L48 68 L55 48 L59 54 H88" stroke={PAPER} strokeWidth="2.8" fill="none" strokeLinejoin="round" strokeLinecap="round" opacity=".92" />
    </g>);
};
const pill: Draw = (c) => {
  const k = key('pil', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.5)], [0.5, c], [1, dark(c, 0.4)]]} /><Lin id={`${k}b`} stops={[[0, PAPER], [0.5, '#ECE8FA'], [1, STEEL]]} /></defs>
      <Ground rx={38} y={88} />
      <g transform="rotate(-38 46 48)">
        <path d="M46 34 H76 A15 15 0 0 1 76 64 H46 Z" fill={`url(#${k}b)`} /><path d="M46 34 H18 A15 15 0 0 0 18 64 H46 Z" fill={`url(#${k}a)`} />
        <path d="M18 40 H74" stroke={PAPER} strokeWidth="3" strokeLinecap="round" opacity=".75" /></g>
      <ellipse cx="72" cy="80" rx="18" ry="9" fill={STEEL} /><ellipse cx="72" cy="76" rx="18" ry="9" fill={PAPER} /><path d="M58 76 H86" stroke={STEEL} strokeWidth="1.6" />
    </g>);
};
const flask: Draw = (c, t = 0) => {
  const k = key('fla', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.35)], [1, dark(c, 0.15)]]} /><Lin id={`${k}g`} x2={1} y2={0} stops={[[0, 'rgba(255,255,255,.55)'], [0.4, 'rgba(255,255,255,.12)'], [1, 'rgba(255,255,255,.4)']]} /></defs>
      <Ground rx={36} />
      <path d="M40 12 V38 L14 82 Q10 92 22 92 H78 Q90 92 86 82 L60 38 V12 Z" fill="rgba(214,240,255,.28)" />
      <path d="M29 60 Q40 55 50 60 T71 60 L84 82 Q87 90 78 90 H22 Q13 90 16 82 Z" fill={`url(#${k}a)`} />
      {[[38, 78, 4], [58, 72, 3], [50, 84, 2.6], [66, 82, 3.6], [46, 68, 2.2]].map(([x, y, r], i) => <circle key={x} cx={x} cy={y - ((t * 0.18 + i * 5) % 14)} r={r} fill={PAPER} opacity=".6" />)}
      <path d="M40 12 V38 L14 82 Q10 92 22 92 H78 Q90 92 86 82 L60 38 V12 Z" fill={`url(#${k}g)`} stroke={PAPER} strokeWidth="2.6" strokeLinejoin="round" />
      <rect x="36" y="7" width="28" height="7" rx="3.5" fill={PAPER} /><path d="M45 20 V38 L34 57" stroke={PAPER} strokeWidth="2.6" fill="none" strokeLinecap="round" opacity=".8" />
    </g>);
};
const microscope: Draw = (c) => {
  const k = key('mic', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} y2={0} stops={[[0, STEEL_DARK], [0.35, PAPER], [1, STEEL]]} /><Lin id={`${k}b`} x2={1} stops={[[0, light(c, 0.3)], [1, dark(c, 0.3)]]} /></defs>
      <Ground rx={38} />
      <path d="M54 30 Q88 34 84 64 Q82 78 66 84 L58 84 L58 76 Q72 72 73 60 Q73 44 52 42 Z" fill={`url(#${k}b)`} />
      <rect x="20" y="84" width="62" height="9" rx="4" fill={INK} /><rect x="22" y="66" width="42" height="5.5" rx="2" fill={INK} /><rect x="30" y="63.6" width="22" height="2.6" rx="1" fill={GLASS} />
      <path d="M58 70 H66 V86 H58 Z" fill={STEEL_DARK} />
      <g transform="rotate(-18 46 36)"><rect x="39" y="3" width="13" height="12" rx="2" fill={INK} /><rect x="37" y="14" width="17" height="30" rx="3" fill={`url(#${k}a)`} /><rect x="36" y="30" width="19" height="6" fill={c} /><path d="M40 44 H51 L49.5 56 H41.5 Z" fill={STEEL_DARK} /></g>
      <circle cx="78" cy="62" r="7" fill={STEEL} /><circle cx="78" cy="62" r="3.4" fill={INK} />
    </g>);
};
const dna: Draw = (c, t = 0) => {
  const k = key('dna', c);
  const n = 25, X = (i: number, o: number) => 50 + 22 * Math.sin(i * 0.5 + o + t / 24);
  const pts = (o: number) => Array.from({ length: n }, (_, i) => `${X(i, o).toFixed(2)} ${(6 + i * 3.66).toFixed(2)}`).join(' L');
  const bars = ['#FF5485', '#FFD43B', '#3DDCC4', '#7FB7FF'];
  return (
    <g transform="rotate(18 50 50)">
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.4)], [1, c]]} /></defs>
      {Array.from({ length: 12 }, (_, j) => { const i = j * 2 + 1, y = 6 + i * 3.66, a = X(i, 0), b = X(i, Math.PI); return (
        <g key={j}><path d={`M${a} ${y} L${(a + b) / 2} ${y}`} stroke={bars[j % 4]} strokeWidth="3" /><path d={`M${(a + b) / 2} ${y} L${b} ${y}`} stroke={bars[(j + 2) % 4]} strokeWidth="3" /></g>); })}
      <path d={`M${pts(0)}`} stroke={`url(#${k}a)`} strokeWidth="5" fill="none" strokeLinejoin="round" strokeLinecap="round" />
      <path d={`M${pts(Math.PI)}`} stroke={PAPER} strokeWidth="5" fill="none" strokeLinejoin="round" strokeLinecap="round" />
    </g>);
};

// --------------------------------------------------------- machines and transport
const computer: Draw = (c, t = 0) => {
  const k = key('com', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, '#2C3F8F'], [1, '#141B45']]} /><Lin id={`${k}b`} stops={[[0, PAPER], [1, STEEL]]} /></defs>
      <Ground rx={40} y={92} />
      <path d="M42 70 H58 L60 84 H40 Z" fill={STEEL} /><rect x="30" y="83" width="40" height="6" rx="3" fill={SHADE} />
      <rect x="6" y="12" width="88" height="60" rx="6" fill={`url(#${k}b)`} /><rect x="10.5" y="16.5" width="79" height="47" rx="2.5" fill={`url(#${k}a)`} />
      <rect x="16" y="22" width="30" height="24" rx="2" fill={light(c, 0.15)} /><rect x="16" y="22" width="30" height="5" rx="2" fill={PAPER} opacity=".85" />
      {[25, 31, 37].map((y, i) => <rect key={y} x="52" y={y} width={[30, 24, 28][i]} height="3" rx="1.5" fill={PAPER} opacity=".75" />)}
      <rect x="16" y="52" width="66" height="3" rx="1.5" fill={GREEN} opacity=".9" />
      <path d="M0 0 L0 13 L3.4 10 L6 15.4 L8.4 14.2 L5.8 9 L10 8.6 Z" fill={PAPER} stroke={INK} strokeWidth="1" transform={`translate(${54 + Math.sin(t / 26) * 8} ${42 + Math.cos(t / 30) * 3})`} />
      <circle cx="50" cy="67.8" r="1.6" fill={STEEL_DARK} />
    </g>);
};
const phone: Draw = (c, t = 0) => {
  const k = key('pho', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, light(c, 0.35)], [1, dark(c, 0.25)]]} /></defs>
      {[0, 1, 2].map((i) => <path key={i} d={`M${76 + i * 7} ${26 - i * 5} Q${84 + i * 9} 40 ${76 + i * 7} ${54 + i * 5}`} stroke={PAPER} strokeWidth="3" fill="none" strokeLinecap="round" opacity={0.25 + 0.75 * Math.max(0, Math.sin(t / 9 - i))} />)}
      <rect x="26" y="5" width="46" height="90" rx="8" fill={INK} /><rect x="26" y="5" width="46" height="90" rx="8" fill="none" stroke={STEEL} strokeWidth="2" />
      <rect x="30" y="13" width="38" height="72" rx="3" fill={`url(#${k}a)`} /><rect x="42" y="8" width="14" height="2.4" rx="1.2" fill={STEEL_DARK} />
      <path d="M35 24 H56 Q59 24 59 27 V35 Q59 38 56 38 H43 L37 43 V38 Q35 38 35 35 Z" fill={PAPER} />
      <path d="M63 50 H47 Q44 50 44 53 V59 Q44 62 47 62 H56 L61 67 V62 Q63 61 63 59 Z" fill={GREEN} />
      <path d="M39 30 H54 M39 34 H49 M48 56 H59" stroke={INK} strokeWidth="1.6" strokeLinecap="round" opacity=".55" /><circle cx="49" cy="90" r="2.4" fill={STEEL} />
    </g>);
};
const train: Draw = (c, t = 0) => {
  const k = key('tra', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, PAPER], [0.55, '#EDEAFB'], [1, STEEL]]} /></defs>
      <clipPath id={`${k}c`}><rect width="100" height="100" /></clipPath>
      <g clipPath={`url(#${k}c)`}>{Array.from({ length: 9 }, (_, i) => <rect key={i} x={((i * 13 - t * 0.9) % 117 + 117) % 117 - 8} y="89" width="6" height="4" fill={BARK} />)}</g>
      <path d="M0 88 H100" stroke={STEEL} strokeWidth="2.6" />
      <path d="M4 30 H66 Q88 32 96 62 Q98 76 86 78 H4 Z" fill={`url(#${k}a)`} />
      <path d="M4 58 H95 Q98 70 92 75 L86 78 H4 Z" fill={c} /><path d="M4 58 H95 L96 62 H4 Z" fill={dark(c, 0.3)} />
      <path d="M68 35 Q82 38 88 53 H66 V35 Z" fill="#23346F" /><path d="M71 38 Q79 40 83 49" stroke={GLASS} strokeWidth="2" fill="none" opacity=".8" />
      {[10, 24, 38, 52].map((x) => <rect key={x} x={x} y="36" width="10" height="13" rx="2" fill="#23346F" />)}{[10, 24, 38, 52].map((x) => <path key={x} d={`M${x + 2} 46 L${x + 6} 38`} stroke={GLASS} strokeWidth="1.2" opacity=".7" />)}
      {[16, 32, 62, 78].map((x) => <g key={x}><circle cx={x} cy="81" r="6.6" fill={INK} /><circle cx={x} cy="81" r="3" fill={STEEL} /></g>)}
      <circle cx="91" cy="66" r="2.8" fill={WARM} />
    </g>);
};
const ship: Draw = (c, t = 0) => {
  const k = key('shi', c);
  const r = Math.sin(t / 24) * 2;
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.15)], [1, dark(c, 0.4)]]} /></defs>
      <g transform={`rotate(${r} 50 70)`}>
        <path d="M49 10 V62" stroke={BARK} strokeWidth="3.4" /><path d="M72 22 V62" stroke={BARK} strokeWidth="2.6" />
        <path d="M46 12 Q20 30 22 52 Q34 48 46 52 Z" fill={PAPER} /><path d="M52 14 Q72 22 70 48 Q60 46 52 50 Z" fill="#EDE7D8" /><path d="M74 26 Q90 34 88 52 Q80 50 74 53 Z" fill={PAPER} />
        <path d="M49 10 L60 6 L49 3 Z" fill="#F0386B" />
        <path d="M8 58 H94 Q92 78 78 84 H26 Q12 78 8 58 Z" fill={`url(#${k}a)`} /><path d="M8 58 H94 L93 63 H9.4 Z" fill={WARM} />
        {[26, 40, 54, 68, 80].map((x) => <circle key={x} cx={x} cy="71" r="2.6" fill={INK} />)}
      </g>
      <path d={`M0 84 ${[0, 1, 2, 3].map((i) => `q12.5 ${i % 2 ? 8 : -8} 25 0`).join(' ')} V96 H0 Z`} fill={WATER} transform={`translate(0 ${Math.sin(t / 16)})`} /><path d="M0 90 q12 5 25 0 t25 0 t25 0 t25 0 V98 H0 Z" fill="#2C7DD0" />
    </g>);
};
const plane: Draw = (c) => {
  const k = key('pla', c);
  return (
    <g transform="rotate(-18 50 50)">
      <defs><Lin id={`${k}a`} stops={[[0, PAPER], [0.6, '#E6E2F8'], [1, STEEL]]} /></defs>
      <path d="M38 46 L58 18 L66 18 L60 46 Z" fill={STEEL} />
      <path d="M4 22 L14 22 L26 42 L12 48 Z" fill={c} />
      <path d="M6 48 Q10 41 26 41 H78 Q97 44 98 52 Q94 60 76 60 H30 Q10 58 6 48 Z" fill={`url(#${k}a)`} />
      <path d="M84 45 Q92 47 95 51 H82 Z" fill="#23346F" />{Array.from({ length: 9 }, (_, i) => <circle key={i} cx={34 + i * 5} cy="48.5" r="1.5" fill="#3E67C9" />)}
      <path d="M8 53 H90" stroke={c} strokeWidth="2.4" /><path d="M36 56 L26 90 L36 90 L64 56 Z" fill={SHADE} /><path d="M36 90 L64 56 L58 56 L31 90 Z" fill={STEEL} />
      <rect x="40" y="68" width="14" height="7" rx="3.5" fill={STEEL_DARK} /><path d="M10 50 L2 60 L10 60 L20 52 Z" fill={STEEL} />
    </g>);
};
const factory: Draw = (c, t = 0) => {
  const k = key('fac', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.15)], [1, dark(c, 0.3)]]} /></defs>
      <Ground rx={46} y={91} />
      {[0, 1, 2].map((i) => { const u = ((t * 0.5 + i * 14) % 42) / 42; return <circle key={i} cx={72 + u * 16} cy={22 - u * 20} r={4 + u * 7} fill={PAPER} opacity={0.6 * (1 - u)} />; })}
      <path d="M66 24 H78 L80 88 H64 Z" fill="#C9536B" /><path d="M65.6 32 H78.4 L78.6 38 H65.4 Z" fill={PAPER} />
      <path d="M6 90 V50 L24 36 V50 L42 36 V50 L60 36 V50 H94 V90 Z" fill={`url(#${k}a)`} />
      {[12, 30, 48].map((x) => <rect key={x} x={x} y="58" width="11" height="10" rx="1" fill="#BFE6FF" />)}{[66, 80].map((x) => <rect key={x} x={x} y="58" width="9" height="10" rx="1" fill={WARM} />)}
      <rect x="36" y="74" width="18" height="16" fill={INK} /><path d="M36 78 H54 M36 82 H54 M36 86 H54" stroke={STEEL} strokeWidth="1" /><rect x="3" y="88.5" width="94" height="3" rx="1" fill={STEEL} />
    </g>);
};
const bolt: Draw = (c, t = 0) => {
  const k = key('bol', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#FFF6B8'], [0.5, '#FFD43B'], [1, '#F08A24']]} /><radialGradient id={`${k}g`}><stop offset="0" stopColor={WARM} stopOpacity=".5" /><stop offset="1" stopColor={WARM} stopOpacity="0" /></radialGradient></defs>
      <circle cx="50" cy="50" r={44 + Math.sin(t / 6) * 4} fill={`url(#${k}g)`} />
      <path d="M58 4 L20 56 H44 L36 96 L80 40 H54 Z" fill="#B9600F" transform="translate(2.4 2.4)" /><path d="M58 4 L20 56 H44 L36 96 L80 40 H54 Z" fill={`url(#${k}a)`} strokeLinejoin="round" stroke={`url(#${k}a)`} strokeWidth="2" />
      <path d="M53 18 L32 48" stroke={PAPER} strokeWidth="2.6" strokeLinecap="round" opacity=".85" />
    </g>);
};

// ---------------------------------------------------------- culture and knowledge
const temple: Draw = (c) => {
  const k = key('tem', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, '#FFF8E8'], [1, '#D8C6A0']]} /><Lin id={`${k}b`} x2={1} y2={0} stops={[[0, '#E9DBBC'], [0.35, '#FFFBF0'], [1, '#B9A47A']]} /></defs>
      <Ground rx={46} y={92} />
      <path d="M6 34 L50 8 L94 34 Z" fill={`url(#${k}a)`} /><path d="M20 31 L50 14 L80 31 Z" fill="#CDB88C" /><circle cx="50" cy="25" r="4" fill={c} />
      <rect x="6" y="34" width="88" height="7" fill="#EADCBD" /><rect x="10" y="42" width="80" height="38" fill="#7A6748" />
      {[13, 29, 45, 61, 77].map((x) => <g key={x}><rect x={x} y="44" width="10" height="35" fill={`url(#${k}b)`} /><path d={`M${x + 3} 45 V78 M${x + 5.2} 45 V78 M${x + 7.4} 45 V78`} stroke="#B9A47A" strokeWidth=".7" /><rect x={x - 1.6} y="41" width="13.2" height="4" rx="1" fill="#FFF6E0" /><rect x={x - 1.6} y="77.5" width="13.2" height="3.6" rx="1" fill="#E3D2AB" /></g>)}
      <rect x="6" y="80.5" width="88" height="4.6" fill="#F3E7CB" /><rect x="2" y="85" width="96" height="5.6" fill="#D8C6A0" />
    </g>);
};
const crown: Draw = (c) => {
  const k = key('cro', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, '#FFF0B0'], [0.5, '#F6C343'], [1, '#B97A16']]} /></defs>
      <Ground rx={36} y={88} />
      <path d="M12 76 L6 30 L28 50 L50 16 L72 50 L94 30 L88 76 Z" fill={`url(#${k}a)`} strokeLinejoin="round" stroke="#C98A1B" strokeWidth="1.6" />
      <path d="M12 68 H88 L86.6 82 Q50 88 13.4 82 Z" fill="#E0A42C" /><path d="M12.6 70 Q50 76 87.4 70" stroke="#FFF0B0" strokeWidth="1.6" fill="none" />
      {[[6, 28], [50, 14], [94, 28]].map(([x, y]) => <circle key={x} cx={x} cy={y} r="5" fill="#F0386B" />)}<circle cx="50" cy="77" r="4.6" fill="#3E8EF0" /><circle cx="28" cy="76" r="3.6" fill={GREEN} /><circle cx="72" cy="76" r="3.6" fill={GREEN} />
      <path d="M20 60 L16 42" stroke={PAPER} strokeWidth="2.2" strokeLinecap="round" opacity=".7" />
    </g>);
};
const scroll: Draw = (c) => {
  const k = key('scr', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} y2={0} stops={[[0, '#F8E9C6'], [0.5, '#FFF8E4'], [1, '#E3CC97']]} /><Lin id={`${k}b`} stops={[[0, '#FFF3D4'], [0.5, '#E9D3A0'], [1, '#B59459']]} /></defs>
      <Ground rx={36} />
      <path d="M22 16 H78 V86 H22 Z" fill={`url(#${k}a)`} />
      {[30, 38, 46, 54, 62, 70].map((y, i) => <path key={y} d={`M30 ${y} H${[70, 66, 70, 62, 70, 52][i]}`} stroke="#8A6B3A" strokeWidth="2" strokeLinecap="round" opacity=".75" />)}
      <rect x="14" y="8" width="72" height="13" rx="6.5" fill={`url(#${k}b)`} /><rect x="14" y="80" width="72" height="13" rx="6.5" fill={`url(#${k}b)`} />
      {[14.5, 86.5].map((y) => <g key={y}><circle cx="13" cy={y} r="4" fill={BARK} /><circle cx="87" cy={y} r="4" fill={BARK} /></g>)}
      <circle cx="64" cy="71" r="6.6" fill={c} /><circle cx="64" cy="71" r="3.6" fill={dark(c, 0.3)} />
    </g>);
};
const speech: Draw = (c, t = 0) => {
  const k = key('spe', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} stops={[[0, light(c, 0.35)], [1, dark(c, 0.15)]]} /></defs>
      <path d="M12 10 H68 Q78 10 78 20 V46 Q78 56 68 56 H36 L20 70 V56 H12 Q4 56 4 46 V20 Q4 10 12 10 Z" fill={`url(#${k}a)`} />
      <path d="M44 40 H88 Q96 40 96 48 V70 Q96 78 88 78 H84 V90 L70 78 H44 Q36 78 36 70 V48 Q36 40 44 40 Z" fill={PAPER} stroke={INK} strokeWidth="1" strokeOpacity=".15" />
      <path d="M16 24 H64 M16 33 H50" stroke={PAPER} strokeWidth="4" strokeLinecap="round" opacity=".9" />
      {[54, 66, 78].map((x, i) => <circle key={x} cx={x} cy={59 - Math.max(0, Math.sin(t / 6 - i * 0.9)) * 4} r="4" fill={INK} />)}
    </g>);
};
const music: Draw = (c, t = 0) => {
  const k = key('not', c);
  return (
    <g transform={`rotate(${Math.sin(t / 14) * 3} 50 90)`}>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, light(c, 0.5)], [0.5, c], [1, dark(c, 0.35)]]} /></defs>
      <path d="M34 20 L84 8 V24 L34 36 Z" fill={`url(#${k}a)`} /><path d="M34 22 V78 M84 10 V68" stroke={`url(#${k}a)`} strokeWidth="6" />
      <path d="M31 20 H37 V78 H31 Z M81 9 H87 V68 H81 Z" fill={c} />
      <ellipse cx="23" cy="78" rx="15" ry="11" fill={`url(#${k}a)`} transform="rotate(-18 23 78)" /><ellipse cx="73" cy="68" rx="15" ry="11" fill={`url(#${k}a)`} transform="rotate(-18 73 68)" />
      <path d="M14 74 Q18 69 25 70 M64 64 Q68 59 75 60" stroke={PAPER} strokeWidth="2.4" fill="none" strokeLinecap="round" opacity=".8" />
    </g>);
};
const palette: Draw = (c) => {
  const k = key('pal', c);
  return (
    <g>
      <defs><Lin id={`${k}a`} x2={1} stops={[[0, '#E7B27C'], [1, '#A66F3C']]} /></defs>
      <Ground rx={38} y={91} />
      <path d="M50 14 C80 14 96 32 94 52 C92 66 78 62 70 64 C60 66 66 76 62 82 C58 90 42 90 30 84 C12 76 4 60 6 46 C8 28 26 14 50 14 Z" fill={`url(#${k}a)`} />
      <ellipse cx="46" cy="72" rx="7" ry="5.4" fill="#6A4322" />
      {[[26, 34, '#F0386B'], [46, 26, WARM], [66, 30, '#35C77B'], [80, 44, '#3E8EF0'], [20, 54, '#9674FF']].map(([x, y, f]) => <g key={String(x)}><ellipse cx={x as number} cy={y as number} rx="7" ry="6" fill={f as string} /><ellipse cx={(x as number) - 2} cy={(y as number) - 2} rx="2.2" ry="1.4" fill={PAPER} opacity=".7" /></g>)}
      <g transform="rotate(38 74 60)"><rect x="71" y="36" width="5" height="46" rx="2" fill={BARK} /><rect x="70" y="30" width="7" height="9" fill={STEEL} /><path d="M70 30 Q69 18 73.5 10 Q78 18 77 30 Z" fill={c} /></g>
    </g>);
};
const ruler: Draw = (c) => {
  const k = key('rul', c);
  return (
    <g transform="rotate(-32 50 50)">
      <defs><Lin id={`${k}a`} stops={[[0, '#FFE9A8'], [1, '#E9B84A']]} /></defs>
      <rect x="0" y="36" width="100" height="28" rx="3" fill="#9A6A16" transform="translate(1.4 2.4)" /><rect x="0" y="36" width="100" height="28" rx="3" fill={`url(#${k}a)`} />
      {Array.from({ length: 19 }, (_, i) => <path key={i} d={`M${5 + i * 5} 36 V${i % 2 ? 43 : i % 4 ? 46 : 50}`} stroke={INK} strokeWidth="1.4" />)}<circle cx="93" cy="56" r="3" fill={INK} opacity=".5" />
      <rect x="4" y="58" width="78" height="2.4" rx="1.2" fill={PAPER} opacity=".5" />
    </g>);
};
const ball: Draw = (c, t = 0) => {
  const k = key('bal', c);
  const pent = (x: number, y: number, r: number, rot: number) => Array.from({ length: 5 }, (_, i) => { const a = ((i * 72 + rot - 90) * Math.PI) / 180; return `${(x + r * Math.cos(a)).toFixed(1)} ${(y + r * Math.sin(a)).toFixed(1)}`; }).join(' L');
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, PAPER], [0.6, '#EDEAFB'], [1, '#8F88BF']]} /><clipPath id={`${k}c`}><circle cx="50" cy="48" r="40" /></clipPath></defs>
      <Ground rx={30} />
      <circle cx="50" cy="48" r="40" fill={`url(#${k}a)`} />
      <g clipPath={`url(#${k}c)`}><g transform={`rotate(${t * 0.5} 50 48)`}>
        <path d={`M${pent(50, 48, 13, 0)} Z`} fill={INK} />
        {[0, 72, 144, 216, 288].map((d) => { const a = ((d - 90) * Math.PI) / 180, x = 50 + 37 * Math.cos(a), y = 48 + 37 * Math.sin(a); return (
          <g key={d}><path d={`M${50 + 13 * Math.cos(a)} ${48 + 13 * Math.sin(a)} L${50 + 26 * Math.cos(a)} ${48 + 26 * Math.sin(a)}`} stroke={INK} strokeWidth="1.8" /><path d={`M${pent(x, y, 12, d + 180)} Z`} fill={INK} /></g>); })}
      </g></g>
    </g>);
};
const medal: Draw = (c) => {
  const k = key('med', c);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FFF3BF'], [0.5, '#F6C343'], [1, '#B97A16']]} /></defs>
      <path d="M26 4 H44 L56 44 H40 Z" fill="#3E8EF0" /><path d="M74 4 H56 L44 44 H60 Z" fill="#F0386B" /><path d="M35 4 H44 L56 44 H50 Z" fill="#2B62BD" opacity=".6" />
      <circle cx="50" cy="66" r="28" fill="#B97A16" /><circle cx="50" cy="64" r="28" fill={`url(#${k}a)`} /><circle cx="50" cy="64" r="21.5" fill="none" stroke="#C98A1B" strokeWidth="2" />
      <path d="M50 48 L54.6 58.6 L66 59.6 L57.4 67.2 L60 78.4 L50 72.4 L40 78.4 L42.6 67.2 L34 59.6 L45.4 58.6 Z" fill="#C98A1B" /><path d="M30 56 Q34 46 44 42" stroke={PAPER} strokeWidth="2.6" fill="none" strokeLinecap="round" opacity=".8" />
    </g>);
};

// --------------------------------------------------------------- food and farming
const wheat: Draw = (c, t = 0) => {
  const k = key('whe', c);
  const ear = (x: number, rot: number) => (
    <g transform={`rotate(${rot + Math.sin(t / 18 + x) * 2} ${x} 95)`}><path d={`M${x} 95 V40`} stroke="#9FAE3E" strokeWidth="2.6" />
      {Array.from({ length: 6 }, (_, i) => <g key={i}><ellipse cx={x - 4.4} cy={44 - i * 6} rx="3.1" ry="5.6" fill={`url(#${k}a)`} transform={`rotate(-28 ${x - 4.4} ${44 - i * 6})`} /><ellipse cx={x + 4.4} cy={44 - i * 6} rx="3.1" ry="5.6" fill={`url(#${k}a)`} transform={`rotate(28 ${x + 4.4} ${44 - i * 6})`} /></g>)}
      <ellipse cx={x} cy="7" rx="3" ry="6" fill={`url(#${k}a)`} /><path d={`M${x} 78 Q${x + 12} 70 ${x + 16} 56 Q${x + 4} 64 ${x} 84 Z`} fill="#B9C85A" /></g>);
  return (<g><defs><Lin id={`${k}a`} x2={1} stops={[[0, '#FFE89A'], [1, '#D9942B']]} /></defs><Ground rx={30} />{ear(50, -24)}{ear(50, 24)}{ear(50, 0)}</g>);
};
const apple: Draw = (c) => {
  const k = key('app', c);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FF9A8E'], [0.45, '#E8354A'], [1, '#8E1030']]} /></defs>
      <Ground rx={28} />
      <path d="M50 30 Q48 18 54 8" stroke={BARK} strokeWidth="4" fill="none" strokeLinecap="round" /><path d="M54 20 Q66 4 84 10 Q78 26 54 20 Z" fill={GREEN} /><path d="M56 19 Q68 12 80 11" stroke="#DFFFE4" strokeWidth="1.4" fill="none" />
      <path d="M50 30 Q34 20 20 30 Q8 42 14 64 Q22 92 38 93 Q46 93 50 90 Q54 93 62 93 Q78 92 86 64 Q92 42 80 30 Q66 20 50 30 Z" fill={`url(#${k}a)`} />
      <path d="M22 54 Q20 40 30 34" stroke={PAPER} strokeWidth="4.4" fill="none" strokeLinecap="round" opacity=".75" /><path d="M40 31 Q50 37 60 31" stroke="#8E1030" strokeWidth="2.4" fill="none" strokeLinecap="round" opacity=".6" />
    </g>);
};

// ------------------------------------------------------------------------- space
const planet: Draw = (c, t = 0) => {
  const k = key('pln', c);
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FFE9C4'], [0.5, '#E8A35C'], [1, '#7C3F2B']]} /><clipPath id={`${k}c`}><circle cx="50" cy="50" r="28" /></clipPath><Lin id={`${k}r`} x2={1} y2={0} stops={[[0, '#FFF1D2'], [0.5, '#C9A27A'], [1, '#FFF1D2']]} /></defs>
      {[[12, 16], [88, 22], [80, 86], [18, 80], [50, 6]].map(([x, y], i) => <circle key={x} cx={x} cy={y} r="1.5" fill={PAPER} opacity={0.4 + 0.6 * Math.abs(Math.sin(t / 14 + i))} />)}
      <g transform="rotate(-18 50 50)">
        <path d="M2 50 A48 13 0 0 1 98 50" stroke={`url(#${k}r)`} strokeWidth="5.6" fill="none" opacity=".75" />
        <circle cx="50" cy="50" r="28" fill={`url(#${k}a)`} /><g clipPath={`url(#${k}c)`} opacity=".4">{[34, 43, 55, 63].map((y, i) => <rect key={y} x="16" y={y} width="70" height={[4, 5, 3.4, 5][i]} fill={i % 2 ? '#FFE1AE' : '#9A5634'} />)}</g>
        <path d="M2 50 A48 13 0 0 0 98 50" stroke={`url(#${k}r)`} strokeWidth="5.6" fill="none" />
      </g>
    </g>);
};
const star: Draw = (c, t = 0) => {
  const k = key('sta', c);
  const p = Array.from({ length: 10 }, (_, i) => { const a = ((i * 36 - 90) * Math.PI) / 180, r = i % 2 ? 18 : 44; return `${(50 + r * Math.cos(a)).toFixed(1)} ${(52 + r * Math.sin(a)).toFixed(1)}`; }).join(' L');
  return (
    <g>
      <defs><Ball id={`${k}a`} stops={[[0, '#FFFBE0'], [0.5, '#FFD34D'], [1, '#F09A24']]} /><radialGradient id={`${k}g`}><stop offset="0" stopColor={WARM} stopOpacity=".55" /><stop offset="1" stopColor={WARM} stopOpacity="0" /></radialGradient></defs>
      <circle cx="50" cy="52" r={47 + Math.sin(t / 10) * 3} fill={`url(#${k}g)`} /><path d={`M${p} Z`} fill={`url(#${k}a)`} stroke={`url(#${k}a)`} strokeWidth="5" strokeLinejoin="round" />
      <path d="M44 34 L50 20" stroke={PAPER} strokeWidth="3" strokeLinecap="round" opacity=".8" />
    </g>);
};

// Microsoft Fluent Emoji (flat), MIT licence: made by backend/scripts/fluent_icons.py
const FLUENT: Record<string, Draw> = Object.fromEntries(Object.entries(emoji as Record<string, string>).map(
  ([name, body]) => [name, () => (
    <g><ellipse cx="50" cy="93" rx="30" ry="4" fill="#0B0722" opacity=".28" />
      <g transform="translate(8 5) scale(2.625)" dangerouslySetInnerHTML={{ __html: body }} /></g>)]));

export const ICON: Record<string, Draw> = {
  ...FLUENT,
  mall, bag, globe, lightbulb, atom, book, rocket, clock, coin, gear, leaf, magnifier, telescope,
  tree, rain, sun, mountain, wave, mushroom, fish, bird, butterfly, people, brain, heart, pill,
  flask, microscope, dna, computer, phone, train, ship, plane, factory, bolt, temple, crown,
  scroll, speech, music, palette, ruler, ball, medal, wheat, apple, planet, star,
};
