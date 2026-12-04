// Moving landscapes for scenes set somewhere (forest, space, ocean, city, mountains, desert,
// farm): original drawings in layers that drift at different speeds. They illustrate the
// setting the narration names; the caption is the script's own words. Movement is transform
// only and every position comes from a fixed seed, so frames are reproducible.
import React from 'react';
import { AbsoluteFill } from 'remotion';
import { BRAND, Words, clamp01, fit, useBox } from './scenes';

const rnd = (i: number, k = 1) => { const v = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return v - Math.floor(v); };
const seq = (n: number) => Array.from({ length: n }, (_, i) => i);
type L = { W: number; H: number; t: number; u: number };
const Sky: React.FC<{ c: [string, string, string] }> = ({ c }) => (
  <AbsoluteFill style={{ background: `linear-gradient(180deg, ${c[0]} 0%, ${c[1]} 55%, ${c[2]} 100%)` }} />);
/** A hill/wave outline across the width: base height, amplitude and frequency. */
const ridge = (W: number, H: number, y: number, a: number, f: number, seed: number, sharp = false) => {
  const n = sharp ? 14 : 40;
  const pts = seq(n + 1).map((i) => {
    const v = sharp ? (i % 2 ? -1 : 0.35) * (0.5 + rnd(i, seed)) : Math.sin((i / n) * f + seed) + 0.4 * Math.sin((i / n) * f * 2.7 + seed * 2);
    return `${((i / n) * W * 1.2 - W * 0.1).toFixed(1)} ${(y + v * a).toFixed(1)}`;
  });
  return `M${pts.join(' L')} L${W * 1.1} ${H} L${-W * 0.1} ${H} Z`;
};
const Svg: React.FC<{ W: number; H: number; x?: number; y?: number; o?: number; children: React.ReactNode }> = ({ W, H, x = 0, y = 0, o = 1, children }) => (
  <svg width={W} height={H} style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', opacity: o,
    transform: `translate3d(${x}px, ${y}px, 0)`, willChange: 'transform' }}>{children}</svg>);

const Forest: React.FC<L & { rain?: boolean }> = ({ W, H, t, u, rain }) => {
  const layer = (n: number, base: number, h: number, c: string, c2: string, seed: number) => seq(n).map((i) => {
    const x = (i / n) * Math.max(W, 1200 * u) * 1.3 - W * 0.1 + rnd(i, seed) * 60 * u, hh = h * (0.75 + rnd(i, seed + 1) * 0.5), r = hh * 0.3;
    const sway = Math.sin(t / 28 + i) * 1.2;
    return (
      <g key={i} transform={`rotate(${sway} ${x} ${base})`}>
        <rect x={x - r * 0.1} y={base - hh * 0.6} width={r * 0.2} height={hh * 0.62} fill={c2} />
        <ellipse cx={x} cy={base - hh * 0.72} rx={r} ry={r * 0.72} fill={c} /><ellipse cx={x - r * 0.55} cy={base - hh * 0.56} rx={r * 0.7} ry={r * 0.5} fill={c} /><ellipse cx={x + r * 0.55} cy={base - hh * 0.58} rx={r * 0.72} ry={r * 0.5} fill={c} />
      </g>);
  });
  return (
    <AbsoluteFill>
      <Sky c={rain ? ['#274B5A', '#3F7C74', '#1F4A3A'] : ['#78C9C4', '#4FA588', '#1D5440']} />
      {rain ? null : <div style={{ position: 'absolute', left: W * 0.68, top: H * 0.06, width: 260 * u, height: 260 * u, borderRadius: '50%', background: '#FFF3B8', opacity: 0.75, filter: `blur(${34 * u}px)` }} />}
      <Svg W={W} H={H} x={-t * 0.12 * u}>{layer(13, H * 0.8, Math.min(H * 0.42, 560 * u), '#3E8E74', '#2C6655', 3)}<path d={ridge(W, H, H * 0.79, 10 * u, 9, 1)} fill="#2E765E" /></Svg>
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, transparent 40%, rgba(220,255,240,.22) 70%, transparent 88%)', transform: `translateX(${Math.sin(t / 60) * 20 * u}px)` }} />
      <Svg W={W} H={H} x={-t * 0.3 * u}>{layer(9, H * 0.9, Math.min(H * 0.5, 640 * u), '#236B4F', '#1A4A38', 7)}<path d={ridge(W, H, H * 0.89, 14 * u, 8, 4)} fill="#185240" /></Svg>
      <Svg W={W} H={H} x={-t * 0.6 * u}>
        <path d={ridge(W, H, H * 0.95, 10 * u, 7, 2)} fill="#0D3A2C" />
        {seq(26).map((i) => { const x = (i / 26) * W * 1.4 - W * 0.05, h = (60 + rnd(i, 5) * 70) * u; return (
          <path key={i} d={`M${x} ${H * 0.96} Q${x - 30 * u} ${H * 0.96 - h * 0.7} ${x - 46 * u} ${H * 0.96 - h} M${x} ${H * 0.96} Q${x + 4 * u} ${H * 0.96 - h} ${x + 8 * u} ${H * 0.96 - h * 1.2} M${x} ${H * 0.96} Q${x + 30 * u} ${H * 0.96 - h * 0.7} ${x + 50 * u} ${H * 0.96 - h * 0.9}`} stroke="#14543E" strokeWidth={9 * u} fill="none" strokeLinecap="round" transform={`rotate(${Math.sin(t / 18 + i) * 2} ${x} ${H * 0.96})`} />); })}
      </Svg>
      {rain ? <Svg W={W} H={H}>{seq(70).map((i) => { const y = ((rnd(i, 2) * H + t * (20 + rnd(i, 3) * 10) * u) % (H * 1.1)) - H * 0.05, x = rnd(i, 1) * W * 1.1 - y * 0.06; return <path key={i} d={`M${x} ${y} l${-3 * u} ${34 * u}`} stroke="#D8F3FF" strokeWidth={2.4 * u} opacity={0.35} strokeLinecap="round" />; })}</Svg>
        : <Svg W={W} H={H}>{seq(14).map((i) => <circle key={i} cx={rnd(i, 1) * W + Math.sin(t / 30 + i) * 24 * u} cy={H * 0.35 + rnd(i, 2) * H * 0.5 - ((t * 0.5 + i * 30) % 120) * u} r={(2 + rnd(i, 3) * 3) * u} fill="#FFF6B0" opacity={0.3 + 0.5 * Math.abs(Math.sin(t / 20 + i))} />)}</Svg>}
    </AbsoluteFill>);
};

const Space: React.FC<L> = ({ W, H, t, u }) => {
  const shoot = (t % 110) / 26;
  return (
    <AbsoluteFill>
      <Sky c={['#070518', '#150E3D', '#2B1866']} />
      <div style={{ position: 'absolute', left: -W * 0.1, top: H * 0.1, width: W * 0.9, height: H * 0.5, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(255,84,133,.32), transparent)', transform: `translateX(${t * 0.15 * u}px)` }} />
      <div style={{ position: 'absolute', left: W * 0.4, top: H * 0.35, width: W * 0.8, height: H * 0.55, borderRadius: '50%', background: 'radial-gradient(closest-side, rgba(61,220,196,.24), transparent)', transform: `translateX(${-t * 0.12 * u}px)` }} />
      {[0, 1, 2].map((l) => <Svg key={l} W={W} H={H} x={-t * (0.08 + l * 0.14) * u}>{seq(60).map((i) => <circle key={i} cx={rnd(i, l + 1) * W * 1.25} cy={rnd(i, l + 5) * H} r={(0.9 + l * 0.9 + rnd(i, 9)) * u} fill={i % 7 ? '#FFFFFF' : '#FFE9A8'} opacity={0.35 + 0.65 * Math.abs(Math.sin(t / 22 + i * 1.7))} />)}</Svg>)}
      {shoot < 1 ? <Svg W={W} H={H} o={1 - shoot}><path d={`M${W * 0.25 + shoot * W * 0.4} ${H * 0.12 + shoot * H * 0.2} l${-170 * u} ${-64 * u}`} stroke="#FFFFFF" strokeWidth={4 * u} strokeLinecap="round" /></Svg> : null}
      <Svg W={W} H={H} x={-t * 0.4 * u} y={Math.sin(t / 60) * 8 * u}>
        <defs><radialGradient id="sc-pl" cx=".32" cy=".28" r=".85"><stop offset="0" stopColor="#FFE2B8" /><stop offset=".5" stopColor="#E08A4C" /><stop offset="1" stopColor="#4A1E3A" /></radialGradient>
          <radialGradient id="sc-mn" cx=".35" cy=".3" r=".85"><stop offset="0" stopColor="#F4F2FF" /><stop offset="1" stopColor="#57508A" /></radialGradient></defs>
        <g transform={`rotate(-16 ${W * 0.82} ${H * 0.78})`}><path d={`M${W * 0.82 - 330 * u} ${H * 0.78} a${330 * u} ${76 * u} 0 0 1 ${660 * u} 0`} stroke="#E9CFA6" strokeWidth={22 * u} fill="none" opacity=".6" />
          <circle cx={W * 0.82} cy={H * 0.78} r={200 * u} fill="url(#sc-pl)" /><path d={`M${W * 0.82 - 330 * u} ${H * 0.78} a${330 * u} ${76 * u} 0 0 0 ${660 * u} 0`} stroke="#F6E3C2" strokeWidth={22 * u} fill="none" opacity=".9" /></g>
        <circle cx={W * 0.14} cy={H * 0.8} r={70 * u} fill="url(#sc-mn)" /><circle cx={W * 0.14 - 20 * u} cy={H * 0.8 - 14 * u} r={14 * u} fill="#8C86BC" opacity=".5" /><circle cx={W * 0.14 + 22 * u} cy={H * 0.8 + 18 * u} r={10 * u} fill="#6A6499" opacity=".5" />
      </Svg>
    </AbsoluteFill>);
};

const Ocean: React.FC<L> = ({ W, H, t, u }) => (
  <AbsoluteFill>
    <Sky c={['#3FB5E8', '#1672C4', '#06265E']} />
    {seq(6).map((i) => <div key={i} style={{ position: 'absolute', left: W * (0.02 + i * 0.18), top: -H * 0.1, width: 130 * u, height: H * 1.1, background: 'linear-gradient(180deg, rgba(255,255,255,.26), transparent 80%)', transform: `skewX(${-14 + Math.sin(t / 50 + i) * 4}deg)`, filter: `blur(${14 * u}px)` }} />)}
    {seq(3).map((l) => <Svg key={l} W={W} H={H} o={0.5 + l * 0.25}>{seq(5).map((i) => {
      const sp = (0.9 + l * 0.7) * u, dir = (l + i) % 2 ? 1 : -1, span = W * 1.3, x0 = (rnd(i, l) * span + t * sp) % span, x = dir > 0 ? x0 - W * 0.15 : W * 1.15 - x0;
      const y = H * (0.18 + rnd(i, l + 4) * 0.62) + Math.sin(t / 20 + i * 2) * 10 * u, s = (0.5 + l * 0.35) * u, c = ['#FFB13B', '#FF7D8C', '#7FE9D0', '#FFE07A', '#B9A4FF'][(i + l) % 5];
      return (<g key={i} transform={`translate(${x} ${y}) scale(${s * dir} ${s})`}><path d="M-34 0 L-62 -20 Q-54 0 -62 20 Z" fill={c} transform={`rotate(${Math.sin(t / 4 + i) * 10} -34 0)`} /><path d="M46 0 Q22 -28 -16 -22 Q-36 -14 -42 0 Q-36 14 -16 22 Q22 28 46 0 Z" fill={c} /><path d="M6 -23 Q12 0 6 23 L-4 22 Q2 0 -4 -22 Z" fill="#fff" opacity=".7" /><circle cx="28" cy="-5" r="5" fill="#fff" /><circle cx="29" cy="-5" r="2.6" fill="#1D163D" /></g>); })}</Svg>)}
    <Svg W={W} H={H}><path d={ridge(W, H, H * 0.93, 22 * u, 10, 3)} fill="#0B2F63" />
      {seq(16).map((i) => { const x = (i / 16) * W * 1.1, h = (90 + rnd(i, 3) * 150) * u, c = ['#FF5485', '#FF9A5C', '#9674FF', '#3DDCC4'][i % 4]; return (
        <g key={i} transform={`rotate(${Math.sin(t / 24 + i) * 4} ${x} ${H})`}><path d={`M${x} ${H} C${x - 30 * u} ${H - h * 0.5} ${x + 30 * u} ${H - h * 0.7} ${x} ${H - h} M${x} ${H - h * 0.45} q${40 * u} ${-20 * u} ${44 * u} ${-h * 0.35} M${x} ${H - h * 0.3} q${-40 * u} ${-20 * u} ${-40 * u} ${-h * 0.3}`} stroke={c} strokeWidth={14 * u} fill="none" strokeLinecap="round" opacity=".85" /></g>); })}
      {seq(22).map((i) => { const y = H - ((t * (1.4 + rnd(i, 2)) * u + rnd(i, 5) * H) % H); return <circle key={i} cx={rnd(i, 1) * W + Math.sin(t / 12 + i) * 8 * u} cy={y} r={(3 + rnd(i, 4) * 8) * u} fill="none" stroke="#E6F8FF" strokeWidth={1.8 * u} opacity=".55" />; })}</Svg>
  </AbsoluteFill>);

const City: React.FC<L> = ({ W, H, t, u }) => {
  const row = (n: number, lo: number, hi: number, c: string, win: string, seed: number, w: number) => seq(n).map((i) => {
    const x = (i / n) * W * 1.35 - W * 0.05, bw = w * (0.7 + rnd(i, seed) * 0.5), h = H * (lo + rnd(i, seed + 2) * (hi - lo)), cols = Math.max(2, Math.floor(bw / (34 * u))), rows = Math.floor(h / (46 * u));
    return (<g key={i}><rect x={x} y={H - h} width={bw} height={h} fill={c} />{i % 3 === 0 ? <rect x={x + bw * 0.46} y={H - h - 50 * u} width={6 * u} height={50 * u} fill={c} /> : null}
      {win ? seq(cols * Math.min(rows, 14)).map((k) => { const on = rnd(k + i * 97, seed + 5) > 0.45 && Math.sin(t / 40 + rnd(k, i + 3) * 40) > -0.75; return <rect key={k} x={x + 10 * u + (k % cols) * ((bw - 14 * u) / cols)} y={H - h + 18 * u + Math.floor(k / cols) * 46 * u} width={14 * u} height={22 * u} rx={2 * u} fill={on ? win : 'rgba(255,255,255,.07)'} />; }) : null}</g>); });
  return (
    <AbsoluteFill>
      <Sky c={['#1B1550', '#6B3FA8', '#FF8A73']} />
      <div style={{ position: 'absolute', left: W * 0.62, top: H * 0.3, width: 220 * u, height: 220 * u, borderRadius: '50%', background: '#FFD9A0', opacity: 0.85 }} />
      <Svg W={W} H={H} x={-t * 0.1 * u}>{row(16, 0.24, 0.5, '#5A3E96', '', 4, 130 * u)}</Svg>
      <Svg W={W} H={H} x={-t * 0.28 * u}>{row(11, 0.2, 0.46, '#33266E', '#FFD980', 8, 170 * u)}</Svg>
      <Svg W={W} H={H} x={-t * 0.55 * u}>{row(8, 0.12, 0.3, '#1D163D', '#FFE9A8', 2, 220 * u)}</Svg>
      <Svg W={W} H={H}><rect x="0" y={H * 0.95} width={W} height={H * 0.05} fill="#120D2B" />
        {seq(8).map((i) => { const d = i % 2 ? 1 : -1, span = W * 1.2, x0 = (rnd(i, 3) * span + t * (5 + rnd(i, 1) * 4) * u) % span, x = d > 0 ? x0 - W * 0.1 : W * 1.1 - x0; return <g key={i}><rect x={x} y={H * (d > 0 ? 0.965 : 0.982)} width={46 * u} height={12 * u} rx={6 * u} fill={d > 0 ? '#FF5485' : '#FFF3C4'} /><rect x={x + (d > 0 ? -90 : 46) * u} y={H * (d > 0 ? 0.968 : 0.985)} width={90 * u} height={6 * u} fill={d > 0 ? '#FF5485' : '#FFF3C4'} opacity=".25" /></g>; })}</Svg>
    </AbsoluteFill>);
};

/** Peaks with a lit side, a shaded side and a snow cap. */
const peaks = (n: number, base: number, h: number, w: number, seed: number, lit: string, shade: string, W: number, u: number) =>
  seq(n).map((i) => {
    const x = (i / (n - 1)) * Math.max(W * 1.15, (n - 1) * 230 * u) - W * 0.05 + (rnd(i, seed) - 0.5) * 90 * u;
    const hh = h * (0.7 + rnd(i, seed + 1) * 0.45), ww = w * (0.8 + rnd(i, seed + 2) * 0.4), top = base - hh, c = 0.24;
    return (
      <g key={i}>
        <path d={`M${x - ww} ${base} L${x} ${top} L${x} ${base} Z`} fill={lit} /><path d={`M${x} ${top} L${x + ww} ${base} H${x} Z`} fill={shade} />
        <path d={`M${x} ${top} L${x - ww * c} ${top + hh * c} L${x - ww * 0.1} ${top + hh * 0.19} L${x} ${top + hh * 0.28} Z`} fill="#FFFFFF" />
        <path d={`M${x} ${top} L${x + ww * c} ${top + hh * c} L${x + ww * 0.11} ${top + hh * 0.2} L${x} ${top + hh * 0.28} Z`} fill="#D5DEF5" />
      </g>);
  });

const Mountains: React.FC<L> = ({ W, H, t, u }) => (
  <AbsoluteFill>
    <Sky c={['#4AA3E8', '#A9D8F5', '#F8E3C4']} />
    <div style={{ position: 'absolute', left: W * 0.14, top: H * 0.1, width: 170 * u, height: 170 * u, borderRadius: '50%', background: '#FFF6CF' }} />
    {seq(4).map((i) => <Svg key={i} W={W} H={H} x={((i * W * 0.36 + t * (0.5 + i * 0.12) * u) % (W * 1.4)) - W * 0.3} y={H * (0.06 + i * 0.07)} o={0.9}><g fill="#FFFFFF"><ellipse cx={90 * u} cy={60 * u} rx={90 * u} ry={28 * u} /><ellipse cx={70 * u} cy={42 * u} rx={44 * u} ry={34 * u} /><ellipse cx={120 * u} cy={44 * u} rx={40 * u} ry={28 * u} /></g></Svg>)}
    <Svg W={W} H={H} x={-t * 0.1 * u}>{peaks(9, H * 0.74, 300 * u, 330 * u, 4, '#9DB4DE', '#8AA2D2', W, u)}</Svg>
    <Svg W={W} H={H} x={-t * 0.22 * u}>{peaks(6, H * 0.84, 470 * u, 430 * u, 8, '#6679B8', '#4C5C9C', W, u)}</Svg>
    <Svg W={W} H={H} x={-t * 0.4 * u}><path d={ridge(W, H, H * 0.8, 34 * u, 8, 2)} fill="#3C8C62" />{seq(34).map((i) => { const x = (i / 34) * W * 1.3 - W * 0.05, y = H * (0.8 + rnd(i, 2) * 0.1), h = (70 + rnd(i, 3) * 60) * u; return <path key={i} d={`M${x} ${y - h} l${h * 0.28} ${h * 0.5} h${-h * 0.12} l${h * 0.2} ${h * 0.5} h${-h * 0.72} l${h * 0.2} ${-h * 0.5} h${-h * 0.12} Z`} fill={i % 2 ? '#1F6B4C' : '#2A7D59'} />; })}</Svg>
    <Svg W={W} H={H} x={-t * 0.65 * u}><path d={ridge(W, H, H * 0.92, 22 * u, 7, 5)} fill="#17503A" /></Svg>
    <Svg W={W} H={H}>{seq(5).map((i) => { const x = ((t * 2.2 * u + i * 90 * u) % (W * 1.3)) - W * 0.1, y = H * 0.24 + (i % 2 ? i : -i) * 16 * u + Math.sin(t / 20) * 10 * u, f = Math.sin(t / 4 + i) * 10 * u; return <path key={i} d={`M${x - 22 * u} ${y - f} Q${x - 8 * u} ${y - 8 * u} ${x} ${y} Q${x + 8 * u} ${y - 8 * u} ${x + 22 * u} ${y - f}`} stroke="#2A2156" strokeWidth={4 * u} fill="none" strokeLinecap="round" />; })}</Svg>
  </AbsoluteFill>);

const Desert: React.FC<L> = ({ W, H, t, u }) => (
  <AbsoluteFill>
    <Sky c={['#F5894F', '#FFC27A', '#FFE7B5']} />
    <div style={{ position: 'absolute', left: W * 0.6, top: H * 0.16, width: 230 * u, height: 230 * u, borderRadius: '50%', background: '#FFF3C9', boxShadow: `0 0 ${120 * u}px ${40 * u}px rgba(255,243,201,.5)` }} />
    <Svg W={W} H={H} x={-t * 0.1 * u}><path d={ridge(W, H, H * 0.62, 30 * u, 8, 2)} fill="#E9A261" /></Svg>
    <Svg W={W} H={H} x={-t * 0.24 * u}><path d={ridge(W, H, H * 0.72, 42 * u, 7, 4)} fill="#D98A48" />{[0.2, 0.62, 1.02].map((x, i) => { const X = W * x, Y = H * 0.76, s = (1 + i * 0.2) * u; return <g key={i} transform={`translate(${X} ${Y}) scale(${s})`} fill="#3E7D4F"><rect x="-13" y="-130" width="26" height="150" rx="13" /><path d="M-13 -50 H-34 Q-46 -50 -46 -62 V-92 Q-46 -100 -38 -100 Q-30 -100 -30 -92 V-70 H-13 Z M13 -66 H32 Q44 -66 44 -78 V-104 Q44 -112 36 -112 Q28 -112 28 -104 V-86 H13 Z" /></g>; })}</Svg>
    <Svg W={W} H={H} x={-t * 0.5 * u}><path d={ridge(W, H, H * 0.86, 40 * u, 6, 1)} fill="#BD6A32" /><path d={ridge(W, H, H * 0.94, 26 * u, 7, 6)} fill="#974C22" /></Svg>
    <Svg W={W} H={H}>{seq(30).map((i) => <circle key={i} cx={((rnd(i, 1) * W + t * (3 + rnd(i, 2) * 4) * u) % (W * 1.1)) - W * 0.05} cy={H * (0.6 + rnd(i, 3) * 0.38) + Math.sin(t / 15 + i) * 8 * u} r={(1.5 + rnd(i, 4) * 2) * u} fill="#FFE7B5" opacity=".6" />)}</Svg>
  </AbsoluteFill>);

const Farm: React.FC<L> = ({ W, H, t, u }) => (
  <AbsoluteFill>
    <Sky c={['#58B6F0', '#BEE6F7', '#FFF1C9']} />
    <div style={{ position: 'absolute', left: W * 0.74, top: H * 0.08, width: 180 * u, height: 180 * u, borderRadius: '50%', background: '#FFE27A' }} />
    {seq(3).map((i) => <Svg key={i} W={W} H={H} x={((i * W * 0.45 + t * 0.6 * u) % (W * 1.4)) - W * 0.3} y={H * (0.08 + i * 0.06)}><g fill="#FFFFFF" opacity=".92"><ellipse cx={90 * u} cy={60 * u} rx={90 * u} ry={26 * u} /><ellipse cx={80 * u} cy={42 * u} rx={46 * u} ry={32 * u} /></g></Svg>)}
    <Svg W={W} H={H} x={-t * 0.12 * u}><path d={ridge(W, H, H * 0.58, 34 * u, 6, 2)} fill="#8CC46B" /></Svg>
    <Svg W={W} H={H} x={-t * 0.24 * u}><path d={ridge(W, H, H * 0.67, 22 * u, 5, 5)} fill="#5FA84E" />
      <g transform={`translate(${W * 0.3} ${H * 0.66}) scale(${u})`}><path d="M-80 0 V-80 L0 -135 L80 -80 V0 Z" fill="#C8394B" /><path d="M-92 -74 L0 -142 L92 -74 L84 -64 L0 -126 L-84 -64 Z" fill="#FFFFFF" /><rect x="-30" y="-62" width="60" height="62" fill="#8E1F30" /><path d="M-30 -62 L30 0 M30 -62 L-30 0" stroke="#FFFFFF" strokeWidth="5" /><rect x="92" y="-150" width="50" height="150" fill="#D9DCE8" /><path d="M92 -150 Q117 -190 142 -150 Z" fill="#A9AFC6" /></g></Svg>
    <Svg W={W} H={H} x={-t * 0.45 * u}><path d={ridge(W, H, H * 0.77, 12 * u, 4, 1)} fill="#E3B23F" />
      {seq(5).map((r) => seq(46).map((i) => { const x = (i / 46) * W * 1.35 - W * 0.05 + (r % 2) * 16 * u, y = H * (0.82 + r * 0.045), h = (60 + r * 16) * u; return <g key={`${r}-${i}`} transform={`rotate(${Math.sin(t / 16 + i * 0.5 + r) * 5} ${x} ${y})`}><path d={`M${x} ${y} V${y - h}`} stroke={['#C9922B', '#D8A233', '#E5B23E', '#F0C04A', '#F7CC58'][r]} strokeWidth={5 * u} /><ellipse cx={x} cy={y - h} rx={8 * u} ry={20 * u} fill={['#D8A233', '#E5B23E', '#F0C04A', '#F7CC58', '#FFDA6E'][r]} /></g>; }))}</Svg>
  </AbsoluteFill>);

const SETTINGS: Record<string, React.FC<L & { rain?: boolean }>> = {
  forest: Forest, space: Space, ocean: Ocean, city: City, mountains: Mountains, desert: Desert, farm: Farm };

export const SceneryAnimation: React.FC<{ p: { setting: string; caption: string; rain?: boolean }; t: number; accent: string }> = ({ p, t, accent }) => {
  const b = useBox();
  const Place = SETTINGS[p.setting] ?? Space;
  const show = clamp01((t - 8) / 14);
  const size = fit(p.caption, b.w - (b.portrait ? 110 : 310) * b.unit, b.portrait ? 4 : 2, b.portrait ? 66 : 60) * b.unit;
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <AbsoluteFill style={{ transform: `scale(${1.02 + 0.05 * clamp01(t / 260)})`, willChange: 'transform' }}>
        <Place W={b.W} H={b.H} t={t} u={b.unit} rain={p.rain} /></AbsoluteFill>
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(18,12,46,.35) 0%, transparent 30%, transparent 60%, rgba(18,12,46,.55) 100%)' }} />
      <div style={{ position: 'absolute', left: b.x, width: b.portrait ? b.w : b.w - 200 * b.unit, top: b.y, height: b.h, display: 'flex', alignItems: b.portrait ? 'center' : 'flex-start' }}>
        <div style={{ opacity: show, transform: show > 0.995 ? 'none' : `translateY(${Math.round((1 - show) * 40 * b.unit)}px)`, background: 'rgba(29,22,61,.82)', borderRadius: BRAND.radius * b.unit,
          borderLeft: `${16 * b.unit}px solid ${accent}`, padding: `${34 * b.unit}px ${46 * b.unit}px`, maxWidth: b.w }}>
          <Words text={p.caption} t={t} delay={12} step={2} size={size} /></div>
      </div>
    </AbsoluteFill>
  );
};
