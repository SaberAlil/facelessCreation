// 5WKnow scene library, part 2: the 19 data, map, comparison, diagram and card scenes.
// Props are validated by the backend (scene_plan.py REGISTRY); every scene is responsive
// (9:16 and 16:9) and labels approximations honestly ("Not to scale", "Simplified diagram").
// Maps: Natural Earth 1:110m (public domain) from world-atlas, Natural Earth I projection.
import { geoNaturalEarth1, geoPath } from 'd3-geo';
import React from 'react';
import { AbsoluteFill, Easing, Img, interpolate, spring, staticFile, useVideoConfig } from 'remotion';
import { feature } from 'topojson-client';
import world from 'world-atlas/countries-110m.json';
import { ICON } from './objects';
import { SceneryAnimation } from './scenery';
import { BRAND, Pill, Words, clamp01, fit, useBox } from './scenes';

type P<T> = { p: T; t: number; accent: string };
const ease = (u: number) => Easing.inOut(Easing.cubic)(clamp01(u));
// read lazily: this module and ./scenes import each other
const font = () => ({ fontFamily: BRAND.font, fontWeight: 800 } as const);

/** Title + optional note line under a chart or diagram. */
const Frame: React.FC<{ title?: string; note?: string; t: number; accent: string; children: React.ReactNode }> = (
  { title, note, t, accent, children }) => {
  const b = useBox();
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', gap: 24 * b.unit }}>
        {title ? <Words text={title} t={t} size={fit(title, b.w, 2, b.portrait ? 60 : 54) * b.unit} step={2} /> : null}
        <div style={{ flex: 1, position: 'relative' }}>{children}</div>
        {note ? <div style={{ ...font(), fontSize: 26 * b.unit, color: BRAND.white, opacity: 0.7 * clamp01((t - 20) / 10) }}>
          {note}</div> : null}
      </div>
      <div style={{ display: 'none', color: accent }} />
    </AbsoluteFill>
  );
};

const fmt = (v: number) => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-US') :
  String(Math.round(v * 100) / 100));

const Counter: React.FC<P<{ value: string; unit: string; label?: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  const target = parseFloat(p.value.replace(/,/g, ''));
  const dec = (p.value.split('.')[1] || '').length;
  const u = Easing.out(Easing.cubic)(clamp01(t / 36));
  const shown = p.value.includes(',') ? Math.round(target * u).toLocaleString('en-US') : (target * u).toFixed(dec);
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 20 * b.unit, textAlign: 'center' }}>
        <div style={{ ...font(), color: accent, lineHeight: 1, fontSize: fit(p.value, b.w * 0.9, 1, 240) * b.unit }}>{shown}</div>
        <div style={{ ...font(), color: BRAND.white, fontSize: 70 * b.unit, opacity: clamp01((t - 10) / 8) }}>{p.unit}</div>
        <div style={{ display: 'flex', gap: 10 * b.unit }}>
          {Array.from({ length: 12 }, (_, i) => (
            <div key={i} style={{ width: 14 * b.unit, height: 40 * b.unit, borderRadius: 4 * b.unit,
              background: i / 12 < u ? accent : 'rgba(255,255,255,.18)' }} />))}
        </div>
        {p.label ? <Words text={p.label} t={t} size={52 * b.unit} delay={18} step={2} center /> : null}
      </div>
    </AbsoluteFill>
  );
};

const Ranking: React.FC<P<{ metric: string; scope?: string; items: { rank: number; label: string; value?: string }[] }>> = (
  { p, t, accent }) => {
  const b = useBox();
  const items = [...p.items].sort((x, y) => x.rank - y.rank);
  const n = items.length;
  const row = Math.min(120 * b.unit, (b.h - 140 * b.unit) / n);
  return (
    <Frame title={p.metric} note={p.scope} t={t} accent={accent}>
      {items.map((it, i) => {
        const u = ease((t - 8 - (n - 1 - i) * 8) / 10); // lowest rank first, #1 last
        return (
          <div key={it.rank} style={{ position: 'absolute', top: i * row, left: 0, right: 0, height: row * 0.84,
            display: 'flex', alignItems: 'center', gap: 24 * b.unit, opacity: u,
            transform: u > 0.995 ? 'none' : `translateX(${Math.round((1 - u) * 80 * b.unit)}px)` }}>
            <div style={{ ...font(), width: row * 0.84, height: row * 0.84, borderRadius: 18 * b.unit, flex: 'none',
              background: it.rank === 1 ? accent : 'rgba(255,255,255,.16)', color: it.rank === 1 ? BRAND.navy : BRAND.white,
              display: 'grid', placeItems: 'center', fontSize: row * 0.42 }}>#{it.rank}</div>
            <div style={{ ...font(), color: BRAND.white, fontSize: fit(it.label, b.w - row * 2, 1, row * 0.4), flex: 1 }}>{it.label}</div>
            {it.value ? <div style={{ ...font(), color: accent, fontSize: row * 0.36 }}>{it.value}</div> : null}
          </div>
        );
      })}
    </Frame>
  );
};

type Chart = { title: string; unit?: string; source_note: string };

const BarChart: React.FC<P<Chart & { items: { label: string; value: number }[] }>> = ({ p, t, accent }) => {
  const b = useBox();
  const max = Math.max(...p.items.map((x) => x.value), 1e-9);
  const n = p.items.length;
  return (
    <Frame title={p.title} note={`Source: ${p.source_note}`} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'flex-end', gap: 24 * b.unit }}>
        {p.items.map((x, i) => {
          const u = ease((t - 6 - i * 5) / 18);
          return (
            <div key={i} style={{ flex: 1, height: '100%', display: 'flex', flexDirection: 'column',
              justifyContent: 'flex-end', alignItems: 'center', gap: 10 * b.unit }}>
              <div style={{ ...font(), color: BRAND.white, fontSize: 34 * b.unit, opacity: u }}>{fmt(x.value * u)}{p.unit ? ` ${p.unit}` : ''}</div>
              <div style={{ width: '100%', height: `${(x.value / max) * 72 * u}%`, background: i % 2 ? BRAND.mint : accent,
                borderRadius: `${14 * b.unit}px ${14 * b.unit}px 0 0` }} />
              <div style={{ ...font(), color: BRAND.white, fontSize: fit(x.label, (b.w / n) - 20, 2, 30) * b.unit,
                textAlign: 'center', minHeight: 70 * b.unit }}>{x.label}</div>
            </div>
          );
        })}
      </div>
    </Frame>
  );
};

const LineChart: React.FC<P<Chart & { points: { label: string; value: number }[] }>> = ({ p, t, accent }) => {
  const b = useBox();
  const W = b.w, H = b.h - 260 * b.unit;
  const vals = p.points.map((x) => x.value);
  const lo = Math.min(...vals, 0), hi = Math.max(...vals, 1e-9);
  const xy = p.points.map((x, i) => [i * (W - 40) / (p.points.length - 1) + 20,
    H - 40 - ((x.value - lo) / (hi - lo || 1)) * (H - 80)]);
  const d = xy.map((q, i) => `${i ? 'L' : 'M'}${q[0]},${q[1]}`).join(' ');
  const len = xy.reduce((s, q, i) => (i ? s + Math.hypot(q[0] - xy[i - 1][0], q[1] - xy[i - 1][1]) : 0), 0);
  const u = ease((t - 6) / 40);
  return (
    <Frame title={p.title} note={`Source: ${p.source_note}`} t={t} accent={accent}>
      <svg width={W} height={H} style={{ overflow: 'visible' }}>
        <line x1={0} y1={H - 40} x2={W} y2={H - 40} stroke="rgba(255,255,255,.35)" strokeWidth={3} />
        <path d={d} fill="none" stroke={accent} strokeWidth={10 * b.unit} strokeLinecap="round" strokeLinejoin="round"
          strokeDasharray={len} strokeDashoffset={len * (1 - u)} />
        {xy.map((q, i) => (i / (xy.length - 1) <= u + 1e-6 ? (
          <g key={i}>
            <circle cx={q[0]} cy={q[1]} r={11 * b.unit} fill={BRAND.white} />
            <text x={q[0]} y={H} fill={BRAND.white} fontSize={26 * b.unit} textAnchor="middle" style={font()}>{p.points[i].label}</text>
          </g>) : null))}
        <text x={0} y={20} fill={BRAND.white} opacity={0.75} fontSize={26 * b.unit} style={font()}>{fmt(hi)}{p.unit ? ` ${p.unit}` : ''}</text>
      </svg>
    </Frame>
  );
};

const PieChart: React.FC<P<Chart & { slices: { label: string; value: number }[] }>> = ({ p, t, accent }) => {
  const b = useBox();
  const total = p.slices.reduce((s, x) => s + x.value, 0);
  const colors = [accent, BRAND.mint, BRAND.pink, BRAND.lilac, BRAND.white, BRAND.yellow];
  const R = Math.min(b.w, b.h) * (b.portrait ? 0.3 : 0.32);
  const u = ease((t - 4) / 30);
  let a0 = -Math.PI / 2;
  const arcs = p.slices.map((x, i) => {
    const a1 = a0 + (x.value / total) * Math.PI * 2 * u;
    const large = a1 - a0 > Math.PI ? 1 : 0;
    const path = `M0,0 L${R * Math.cos(a0)},${R * Math.sin(a0)} A${R},${R} 0 ${large} 1 ${R * Math.cos(a1)},${R * Math.sin(a1)} Z`;
    a0 = a1;
    return <path key={i} d={path} fill={colors[i % colors.length]} stroke={BRAND.navy} strokeWidth={4} />;
  });
  return (
    <Frame title={p.title} note={`Source: ${p.source_note}`} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: b.portrait ? 'column' : 'row',
        alignItems: 'center', justifyContent: 'center', gap: 50 * b.unit }}>
        <svg width={R * 2} height={R * 2} viewBox={`${-R} ${-R} ${R * 2} ${R * 2}`}>{arcs}</svg>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 * b.unit }}>
          {p.slices.map((x, i) => (
            <div key={i} style={{ ...font(), color: BRAND.white, fontSize: 34 * b.unit, display: 'flex', gap: 14 * b.unit,
              alignItems: 'center', opacity: clamp01((t - 14 - i * 4) / 8) }}>
              <span style={{ width: 28 * b.unit, height: 28 * b.unit, borderRadius: 8 * b.unit, background: colors[i % colors.length] }} />
              {x.label} · {p.unit === '%' ? `${fmt(x.value)}%` : `${Math.round((x.value / total) * 100)}%`}
            </div>))}
        </div>
      </div>
    </Frame>
  );
};

// ------------------------------------------------------------------ maps
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const COUNTRIES = (feature(world as any, (world as any).objects.countries) as any).features as any[];

export const MapSvg: React.FC<{ w: number; h: number; highlights: string[]; t: number; accent: string; focus?: string }> = (
  { w, h, highlights, t, accent, focus }) => {
  const proj = geoNaturalEarth1().fitSize([w, h], { type: 'Sphere' } as never);
  const path = geoPath(proj);
  let view = `0 0 ${w} ${h}`;
  if (focus) {
    const f = COUNTRIES.find((c) => c.properties.name === focus);
    if (f) {
      const [[x0, y0], [x1, y1]] = path.bounds(f);
      const pad = Math.max(x1 - x0, y1 - y0) * 0.6 + 20;
      const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
      const s = Math.max((x1 - x0 + pad * 2) / w, (y1 - y0 + pad * 2) / h);
      const z = ease((t - 6) / 30);
      const vw = w * interpolate(z, [0, 1], [1, s]), vh = h * interpolate(z, [0, 1], [1, s]);
      const vx = interpolate(z, [0, 1], [0, cx - vw / 2]), vy = interpolate(z, [0, 1], [0, cy - vh / 2]);
      view = `${vx} ${vy} ${vw} ${vh}`;
    }
  }
  const pulse = 0.75 + 0.25 * Math.sin(t / 6);
  return (
    <svg width={w} height={h} viewBox={view}>
      <path d={path({ type: 'Sphere' } as never) ?? ''} fill="rgba(255,255,255,.05)" stroke="rgba(255,255,255,.2)" />
      {COUNTRIES.map((c, i) => {
        const on = highlights.includes(c.properties.name);
        return <path key={i} d={path(c) ?? ''} fill={on ? accent : 'rgba(150,116,255,.35)'}
          opacity={on ? interpolate(clamp01((t - 8) / 10), [0, 1], [0.3, pulse]) : 1}
          stroke={BRAND.navy} strokeWidth={0.6} />;
      })}
    </svg>
  );
};

const WorldMap: React.FC<P<{ highlights: string[]; label?: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  return (
    <Frame note="Map: Natural Earth (public domain)" t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', gap: 20 * b.unit }}>
        <MapSvg w={b.w} h={b.h * 0.62} highlights={p.highlights} t={t} accent={accent} />
        <div style={{ ...font(), color: accent, fontSize: 40 * b.unit }}>{p.highlights.join(' · ')}</div>
        {p.label ? <Words text={p.label} t={t} size={fit(p.label, b.w, 2, 44) * b.unit} delay={14} step={2} /> : null}
      </div>
    </Frame>
  );
};

const MapZoom: React.FC<P<{ country: string; label?: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  return (
    <Frame note="Map: Natural Earth (public domain)" t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', gap: 20 * b.unit }}>
        <MapSvg w={b.w} h={b.h * 0.62} highlights={[p.country]} focus={p.country} t={t} accent={accent} />
        <div style={{ ...font(), color: accent, fontSize: 52 * b.unit, opacity: clamp01((t - 24) / 8) }}>{p.country}</div>
        {p.label ? <Words text={p.label} t={t} size={fit(p.label, b.w, 2, 42) * b.unit} delay={28} step={2} /> : null}
      </div>
    </Frame>
  );
};

// ------------------------------------------------------------ comparisons
type Cmp = { a: { label: string; value: number }; b: { label: string; value: number }; unit: string; to_scale?: boolean };

const SizeComparison: React.FC<P<Cmp>> = ({ p, t, accent }) => {
  const bx = useBox();
  const big = Math.max(p.a.value, p.b.value);
  // portrait stacks both circles and their labels: leave room for them and the note
  const R = Math.min(bx.w * (bx.portrait ? 0.42 : 0.22), bx.h * (bx.portrait ? 0.2 : 0.3));
  const r = (v: number) => (p.to_scale === false ? R * (v === big ? 1 : 0.55) : R * Math.sqrt(v / big));
  const items = [p.a, p.b];
  return (
    <Frame note={p.to_scale === false ? 'Not to scale' : `Circle areas to scale (${p.unit})`} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: bx.portrait ? 'column' : 'row',
        alignItems: 'center', justifyContent: 'space-evenly' }}>
        {items.map((x, i) => {
          const u = spring({ frame: t - 6 - i * 10, fps: 30, config: { damping: 13 } });
          return (
            <div key={i} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 * bx.unit }}>
              <div style={{ width: r(x.value) * 2 * u, height: r(x.value) * 2 * u, borderRadius: '50%',
                background: i ? BRAND.mint : accent, boxShadow: '0 20px 50px rgba(0,0,0,.35)' }} />
              <div style={{ ...font(), color: BRAND.white, fontSize: 38 * bx.unit, textAlign: 'center' }}>{x.label}</div>
              <div style={{ ...font(), color: i ? BRAND.mint : accent, fontSize: 34 * bx.unit }}>{fmt(x.value)} {p.unit}</div>
            </div>);
        })}
      </div>
    </Frame>
  );
};

const DistanceComparison: React.FC<P<Cmp>> = ({ p, t, accent }) => {
  const b = useBox();
  const big = Math.max(p.a.value, p.b.value);
  return (
    <Frame note={p.to_scale === false ? 'Not to scale' : `Bar lengths to scale (${p.unit})`} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 60 * b.unit }}>
        {[p.a, p.b].map((x, i) => {
          const u = ease((t - 6 - i * 10) / 24);
          const frac = p.to_scale === false ? (x.value === big ? 1 : 0.5) : x.value / big;
          return (
            <div key={i}>
              <div style={{ ...font(), color: BRAND.white, fontSize: 40 * b.unit, marginBottom: 12 * b.unit }}>
                {x.label} <span style={{ color: i ? BRAND.mint : accent }}>{fmt(x.value)} {p.unit}</span></div>
              <div style={{ height: 40 * b.unit, width: `${frac * 100 * u}%`, background: i ? BRAND.mint : accent,
                borderRadius: 20 * b.unit }} />
            </div>);
        })}
      </div>
    </Frame>
  );
};

const SplitScreen: React.FC<P<{ left: { title?: string; text: string }; right: { title?: string; text: string } }>> = (
  { p, t, accent }) => {
  const b = useBox();
  const wipe = ease((t - 2) / 14);
  const side = (s: { title?: string; text: string }, i: number) => (
    <div style={{ flex: 1, padding: 40 * b.unit, borderRadius: BRAND.radius * b.unit,
      background: i ? 'rgba(61,220,196,.16)' : 'rgba(255,255,255,.08)', display: 'flex', flexDirection: 'column',
      justifyContent: 'center', gap: 20 * b.unit, opacity: clamp01((t - 4 - i * 10) / 8) }}>
      {s.title ? <div><Pill text={s.title} color={i ? BRAND.mint : accent} t={t - i * 10} size={30 * b.unit} /></div> : null}
      <Words text={s.text} t={t} delay={6 + i * 10} step={2} size={fit(s.text, (b.portrait ? b.w : b.w / 2) - 80 * b.unit, 4, 54) * b.unit} />
    </div>);
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: b.portrait ? 'column' : 'row', gap: 30 * b.unit }}>
        {side(p.left, 0)}
        <div style={{ background: accent, borderRadius: 6 * b.unit, ...(b.portrait ? { height: 8 * b.unit, width: `${wipe * 100}%` }
          : { width: 8 * b.unit, height: `${wipe * 100}%` }) }} />
        {side(p.right, 1)}
      </div>
    </AbsoluteFill>
  );
};

const MythVsFact: React.FC<P<{ myth: string; fact: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  const strike = ease((t - 22) / 12);
  const card = (label: string, text: string, color: string, delay: number, crossed: boolean) => (
    <div style={{ background: crossed ? 'rgba(255,255,255,.08)' : BRAND.white, borderRadius: BRAND.radius * b.unit,
      padding: `${36 * b.unit}px ${44 * b.unit}px`, position: 'relative', opacity: clamp01((t - delay) / 8),
      transform: t - delay >= 10 ? 'none' : `translateY(${Math.round((1 - clamp01((t - delay) / 10)) * 50 * b.unit)}px)` }}>
      <Pill text={label} color={color} t={t - delay} size={30 * b.unit} />
      <div style={{ ...font(), marginTop: 18 * b.unit, color: crossed ? BRAND.white : BRAND.navy,
        fontSize: fit(text, b.w - 100 * b.unit, 3, 52) * b.unit, lineHeight: 1.15 }}>{text}</div>
      {crossed ? <div style={{ position: 'absolute', left: 30 * b.unit, top: '58%', height: 8 * b.unit,
        width: `${strike * 88}%`, background: BRAND.pink, borderRadius: 4 * b.unit }} /> : null}
    </div>);
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', justifyContent: 'center', gap: 36 * b.unit }}>
        {card('MYTH', p.myth, BRAND.pink, 0, true)}
        {card('FACT', p.fact, accent === BRAND.pink ? BRAND.mint : accent, 30, false)}
      </div>
    </AbsoluteFill>
  );
};

const ProcessFlow: React.FC<P<{ steps: string[] }>> = ({ p, t, accent }) => {
  const b = useBox();
  const n = p.steps.length;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: b.portrait ? 'column' : 'row', alignItems: 'center', justifyContent: 'center', gap: 18 * b.unit }}>
        {p.steps.map((s, i) => {
          const u = ease((t - 4 - i * 12) / 10);
          return (
            <React.Fragment key={i}>
              {i ? <div style={{ ...font(), color: accent, fontSize: 56 * b.unit, opacity: u,
                transform: b.portrait ? 'rotate(90deg)' : undefined }}>→</div> : null}
              <div style={{ flex: b.portrait ? 'none' : 1, width: b.portrait ? '100%' : undefined, opacity: u,
                transform: u > 0.995 ? 'none' : `scale(${0.85 + 0.15 * u})`, background: 'rgba(255,255,255,.1)', borderRadius: 28 * b.unit,
                border: `${4 * b.unit}px solid ${accent}`, padding: 26 * b.unit, display: 'flex', gap: 18 * b.unit, alignItems: 'center' }}>
                <div style={{ ...font(), color: BRAND.navy, background: accent, borderRadius: '50%', flex: 'none',
                  width: 60 * b.unit, height: 60 * b.unit, display: 'grid', placeItems: 'center', fontSize: 34 * b.unit }}>{i + 1}</div>
                <div style={{ ...font(), color: BRAND.white, fontSize: fit(s, b.portrait ? b.w - 140 * b.unit : b.w / n - 120 * b.unit,
                  b.portrait ? 2 : 4, 40) * b.unit }}>{s}</div>
              </div>
            </React.Fragment>);
        })}
      </div>
    </AbsoluteFill>
  );
};

const ScientificDiagram: React.FC<P<{ title: string; shape: string; parts: { label: string }[]; note?: string }>> = (
  { p, t, accent }) => {
  const b = useBox();
  const S = Math.min(b.w, b.h - 200 * b.unit) * 0.62;
  const c = S / 2;
  const spin = t * 1.2;
  const shape = p.shape === 'atom' ? (
    <g>{[0, 60, 120].map((r) => <ellipse key={r} cx={c} cy={c} rx={c * 0.9} ry={c * 0.32} fill="none"
      stroke={BRAND.lilac} strokeWidth={5} transform={`rotate(${r + spin * 0.2} ${c} ${c})`} />)}
      <circle cx={c} cy={c} r={c * 0.16} fill={accent} /></g>
  ) : p.shape === 'cell' ? (
    <g><ellipse cx={c} cy={c} rx={c * 0.92} ry={c * 0.7} fill="rgba(61,220,196,.25)" stroke={BRAND.mint} strokeWidth={6} />
      <circle cx={c * 1.1} cy={c * 0.95} r={c * 0.25} fill={accent} opacity={0.9} /></g>
  ) : p.shape === 'layers' ? (
    <g>{[0.95, 0.75, 0.52, 0.28].map((k, i) => <circle key={i} cx={c} cy={c} r={c * k}
      fill={[BRAND.lilac, BRAND.purple, accent, BRAND.pink][i]} opacity={0.85} />)}</g>
  ) : (
    <g><circle cx={c} cy={c} r={c * 0.8} fill="none" stroke={accent} strokeWidth={8} strokeDasharray="40 22"
      transform={`rotate(${spin} ${c} ${c})`} /></g>
  );
  const n = p.parts.length;
  return (
    <Frame title={p.title} note={p.note || 'Simplified diagram'} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: b.portrait ? 'column' : 'row',
        alignItems: 'center', justifyContent: 'center', gap: 40 * b.unit }}>
        <svg width={S} height={S} style={{ opacity: clamp01(t / 10) }}>{shape}</svg>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 * b.unit }}>
          {p.parts.map((x, i) => (
            <div key={i} style={{ ...font(), color: BRAND.white, fontSize: fit(x.label, b.portrait ? b.w : b.w * 0.4, 1, 40) * b.unit,
              opacity: clamp01((t - 10 - i * 8) / 8), display: 'flex', alignItems: 'center', gap: 14 * b.unit }}>
              <span style={{ width: 22 * b.unit, height: 22 * b.unit, borderRadius: '50%', background: [accent, BRAND.mint, BRAND.pink, BRAND.lilac, BRAND.white, BRAND.yellow][i % 6] }} />
              {x.label}</div>))}
          <div style={{ display: 'none' }}>{n}</div>
        </div>
      </div>
    </Frame>
  );
};

const CrossSection: React.FC<P<{ title: string; layers: { label: string; thickness: number }[]; to_scale?: boolean }>> = (
  { p, t, accent }) => {
  const b = useBox();
  const total = p.layers.reduce((s, x) => s + x.thickness, 0);
  const colors = [BRAND.mint, accent, BRAND.lilac, BRAND.pink, BRAND.purple, BRAND.yellow, BRAND.white];
  return (
    <Frame title={p.title} note={p.to_scale ? 'Layer thickness to scale' : 'Not to scale'} t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', borderRadius: 24 * b.unit, overflow: 'hidden' }}>
        {p.layers.map((x, i) => {
          const u = ease((t - 4 - i * 6) / 12);
          const share = p.to_scale ? x.thickness / total : 1 / p.layers.length;
          return (
            <div key={i} style={{ flex: share, minHeight: 50 * b.unit, background: colors[i % colors.length], opacity: 0.25 + 0.75 * u,
              display: 'flex', alignItems: 'center', paddingLeft: 30 * b.unit, transform: u > 0.995 ? 'none' : `translateX(${Math.round((1 - u) * -60 * b.unit)}px)` }}>
              <span style={{ ...font(), color: BRAND.navy, fontSize: 38 * b.unit }}>{x.label}</span>
            </div>);
        })}
      </div>
    </Frame>
  );
};

const ObjectAnimation: React.FC<P<{ icon: string; caption: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  const s = spring({ frame: t, fps: 30, config: { damping: 10, stiffness: 120 } });
  const S = (b.portrait ? 420 : 380) * b.unit;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: b.portrait ? 'column' : 'row', alignItems: 'center', justifyContent: 'center', gap: 50 * b.unit }}>
        {/* pops in, then a slow push-in: an object standing on the ground must not rock */}
        <svg width={S} height={S} viewBox="0 0 100 100" style={{ flex: 'none', overflow: 'visible',
          transform: `scale(${s * (1 + 0.05 * clamp01(t / 150))})`, filter: `drop-shadow(0 ${12 * b.unit}px ${18 * b.unit}px rgba(0,0,0,.35))` }}>
          {(ICON[p.icon] ?? ICON.lightbulb)(accent, t)}</svg>
        <div style={{ maxWidth: b.portrait ? b.w : b.w * 0.55 }}>
          <Words text={p.caption} t={t} delay={10} step={2} size={fit(p.caption, b.portrait ? b.w : b.w * 0.55, 4, 60) * b.unit} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Two or three objects the narration names, one after another, each with its word. */
const ObjectRow: React.FC<P<{ items: { icon: string; label: string }[]; caption: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  const n = p.items.length;
  const S = Math.min((b.portrait ? 270 : 250) * b.unit, (b.w / n) * 0.8);
  const delay = 12;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 44 * b.unit }}>
        <div style={{ display: 'flex', justifyContent: 'center', gap: (b.portrait ? 24 : 80) * b.unit, width: b.w }}>
          {p.items.map((x, i) => {
            const s = spring({ frame: t - i * delay, fps: 30, config: { damping: 11, stiffness: 130 } });
            return (
              <div key={x.icon} style={{ width: S, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 * b.unit }}>
                <svg width={S} height={S} viewBox="0 0 100 100" style={{ overflow: 'visible',
                  transform: Math.abs(1 - s) < 0.005 ? 'none' : `translateY(${(1 - s) * 60 * b.unit}px) scale(${s})`, filter: `drop-shadow(0 ${10 * b.unit}px ${16 * b.unit}px rgba(0,0,0,.35))` }}>
                  {(ICON[x.icon] ?? ICON.lightbulb)(accent, t)}</svg>
                <div style={{ ...font(), color: BRAND.navy, background: accent, borderRadius: 999, whiteSpace: 'nowrap',
                  padding: `${8 * b.unit}px ${22 * b.unit}px`, fontSize: fit(x.label, S * 0.9, 1, 34) * b.unit,
                  opacity: clamp01((t - 10 - i * delay) / 8) }}>{x.label}</div>
              </div>);
          })}
        </div>
        <Words text={p.caption} t={t} delay={8 + n * delay} step={2} center
          size={fit(p.caption, b.w, b.portrait ? 4 : 2, b.portrait ? 60 : 56) * b.unit} />
      </div>
    </AbsoluteFill>
  );
};

const OrbitAnimation: React.FC<P<{ center: string; bodies: { label: string; period: number }[]; to_scale?: boolean }>> = (
  { p, t, accent }) => {
  const b = useBox();
  const S = Math.min(b.w, b.h - 120 * b.unit);
  const c = S / 2;
  const n = p.bodies.length;
  return (
    <Frame note="Not to scale (sizes and distances); speeds follow the relative periods" t={t} accent={accent}>
      <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center' }}>
        <svg width={S} height={S}>
          <circle cx={c} cy={c} r={S * 0.14} fill={accent} opacity={0.25} />
          <circle cx={c} cy={c} r={S * 0.09} fill={accent} />
          <text x={c} y={c + S * 0.08 + 40 * b.unit} fill={BRAND.white} fontSize={30 * b.unit} textAnchor="middle" style={font()}>{p.center}</text>
          {p.bodies.map((x, i) => {
            const r = S * (0.18 + (0.3 * (i + 1)) / n);
            const a = (t / 30) * (2 * Math.PI / Math.max(0.3, x.period * 4)) + i;
            return (
              <g key={i} opacity={clamp01((t - i * 6) / 10)}>
                <circle cx={c} cy={c} r={r} fill="none" stroke="rgba(255,255,255,.35)" strokeWidth={6 * b.unit}
                  strokeDasharray={`${14 * b.unit} ${10 * b.unit}`} />
                <circle cx={c + r * Math.cos(a)} cy={c + r * Math.sin(a)} r={30 * b.unit} fill={[BRAND.mint, BRAND.pink, BRAND.lilac, BRAND.white, BRAND.yellow][i % 5]} />
                <text x={c + r * Math.cos(a)} y={c + r * Math.sin(a) - 42 * b.unit} fill={BRAND.white} fontSize={36 * b.unit}
                  textAnchor="middle" style={font()}>{x.label}</text>
              </g>);
          })}
        </svg>
      </div>
    </Frame>
  );
};

const QuoteCard: React.FC<P<{ quote: string; attribution: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', justifyContent: 'center', gap: 26 * b.unit }}>
        <div style={{ ...font(), color: accent, fontSize: 220 * b.unit, lineHeight: 0.6, opacity: clamp01(t / 8) }}>“</div>
        <Words text={p.quote} t={t} delay={6} step={2} size={fit(p.quote, b.w, b.portrait ? 6 : 3, 64) * b.unit} />
        <div style={{ ...font(), color: accent, fontSize: 40 * b.unit, opacity: clamp01((t - 24) / 8) }}>— {p.attribution}</div>
      </div>
    </AbsoluteFill>
  );
};

const PortraitCard: React.FC<P<{ name: string; role?: string; years?: string }>> = ({ p, t, accent }) => {
  const b = useBox();
  const s = spring({ frame: t, fps: 30, config: { damping: 13 } });
  const initials = p.name.split(/\s+/).filter(Boolean).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  const D = (b.portrait ? 300 : 260) * b.unit;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: b.portrait ? 'column' : 'row', alignItems: 'center', justifyContent: 'center', gap: 50 * b.unit }}>
        <div style={{ ...font(), width: D, height: D, borderRadius: '50%', background: accent, color: BRAND.navy, flex: 'none',
          display: 'grid', placeItems: 'center', fontSize: D * 0.38, transform: `scale(${s})`,
          border: `${10 * b.unit}px solid ${BRAND.white}` }}>{initials}</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 * b.unit, textAlign: b.portrait ? 'center' : 'left' }}>
          <Words text={p.name} t={t} delay={8} size={fit(p.name, b.portrait ? b.w : b.w * 0.55, 2, 84) * b.unit} center={b.portrait} />
          {p.years ? <div style={{ ...font(), color: accent, fontSize: 44 * b.unit, opacity: clamp01((t - 16) / 8) }}>{p.years}</div> : null}
          {p.role ? <div style={{ ...font(), color: BRAND.white, opacity: 0.85 * clamp01((t - 20) / 8), fontSize: 38 * b.unit }}>{p.role}</div> : null}
        </div>
      </div>
    </AbsoluteFill>
  );
};

type Photo = { src: string; credit: string; caption?: string; layout?: 'card' | 'full' | 'print';
  width?: number; height?: number; highlight?: [number, number] | null };

/** A licensed photo: slow camera move, label, credit and an optional highlight circle.
 * ``full`` fills the frame; ``print`` shows the whole picture, never cropped or stretched.
 * Movement uses transforms only (sub-pixel), over the whole scene, so it never steps. */
const PhotoScene: React.FC<P<Photo>> = ({ p, t, accent }) => {
  const b = useBox();
  const { durationInFrames } = useVideoConfig(); // of this scene (inside its Sequence)
  const full = p.layout === 'full';
  const iw = p.width || 16, ih = p.height || 9;
  const gap = 50 * b.unit;
  // portrait prints keep room below for the label and credit (above the captions)
  const maxH = full ? b.H : b.portrait ? b.h - 190 * b.unit : b.h - 20 * b.unit;
  const maxW = full ? b.W : b.portrait ? b.w : b.w * 0.6;
  const k = full ? Math.max(b.W / iw, b.H / ih) : Math.min(maxW / iw, maxH / ih, 1.4 * b.unit);
  const w = iw * k, h = ih * k;
  const labelW = Math.min(b.w * 0.36, b.w - w - gap); // 16:9 print: centred with its label
  const fx = full ? (b.W - w) / 2 : b.portrait ? (b.W - w) / 2 : b.x + (b.w - w - gap - labelW) / 2;
  const fy = full ? (b.H - h) / 2 : b.y + (maxH - h) / 2;
  const [hx, hy] = p.highlight ?? [0.5, 0.45];
  const u = clamp01(t / Math.max(1, durationInFrames - 1));
  const z = 1 + (full ? (p.highlight ? 0.14 : 0.08) : 0.04) * u;
  // a full-frame photo drifts towards the highlight, always covering the frame
  const inside = (v: number, size: number, frame: number, at: number) => Math.min(-at, Math.max(frame - size - at, v));
  const dx = full ? inside(-(z - 1) * w * hx + (p.highlight ? (0.5 - hx) * w * 0.2 * u : 0), w * z, b.W, fx) : -(z - 1) * w * 0.5;
  const dy = full ? inside(-(z - 1) * h * hy + (p.highlight ? (0.5 - hy) * h * 0.2 * u : 0), h * z, b.H, fy) : -(z - 1) * h * 0.5;
  const show = ease(t / 14), text = ease((t - 12) / 14), ring = ease((t - 24) / 18);
  const R = (0.12 * Math.min(full ? b.W : w, full ? b.H : h));
  const len = 2 * Math.PI * R;
  const tag = (
    <div style={{ opacity: text, transform: text > 0.995 ? 'none' : `translateX(${Math.round((1 - text) * -30 * b.unit)}px)`, maxWidth: full ? b.w * 0.8 : undefined }}>
      {p.caption ? <div style={{ ...font(), display: 'inline-block', color: BRAND.white, background: 'rgba(29,22,61,.82)',
        borderLeft: `${8 * b.unit}px solid ${accent}`, padding: `${10 * b.unit}px ${22 * b.unit}px`,
        fontSize: fit(p.caption, full ? b.w * 0.7 : b.portrait ? b.w * 0.9 : labelW * 0.86, full ? 1 : b.portrait ? 2 : 5, 42) * b.unit,
        lineHeight: 1.18 }}>{p.caption}</div> : null}
      <div style={{ ...font(), color: BRAND.white, opacity: 0.85, fontSize: 22 * b.unit, marginTop: 10 * b.unit,
        textShadow: '0 2px 6px rgba(0,0,0,.9)' }}>{p.credit}</div>
    </div>);
  return (
    <AbsoluteFill style={{ overflow: 'hidden' }}>
      <div style={{ position: 'absolute', left: 0, top: 0, width: w, height: h, transformOrigin: '0 0', opacity: show,
        transform: `translate3d(${fx + dx}px, ${fy + dy}px, 0) scale(${z})`, willChange: 'transform',
        ...(full ? {} : { borderRadius: 10 * b.unit, overflow: 'hidden', boxShadow: '0 24px 70px rgba(0,0,0,.5)' }) }}>
        <Img src={staticFile(p.src)} style={{ width: w, height: h, maxWidth: 'none', display: 'block' }} />
        {p.highlight ? (
          <svg width={w} height={h} style={{ position: 'absolute', left: 0, top: 0 }}>
            <circle cx={hx * w} cy={hy * h} r={R} fill="none" stroke={accent} strokeWidth={8 * b.unit} strokeLinecap="round"
              strokeDasharray={len} strokeDashoffset={len * (1 - ring)} transform={`rotate(-90 ${hx * w} ${hy * h})`}
              style={{ filter: 'drop-shadow(0 2px 8px rgba(0,0,0,.7))' }} />
          </svg>) : null}
      </div>
      {full ? <AbsoluteFill style={{ opacity: show, background: 'linear-gradient(180deg, rgba(0,0,0,.18) 0%, transparent 25%, transparent 45%, rgba(0,0,0,.6) 100%)' }} /> : null}
      <div style={full ? { position: 'absolute', left: b.portrait ? b.x : b.x * 0.55, bottom: b.H - (b.y + b.h) }
        : b.portrait ? { position: 'absolute', left: b.x, top: fy + h + 30 * b.unit, width: b.w }
          : { position: 'absolute', left: fx + w + gap, width: labelW, top: b.y, bottom: b.H - (b.y + b.h),
              display: 'flex', alignItems: 'center' }}>{tag}</div>
    </AbsoluteFill>
  );
};

const ImageReveal: React.FC<P<Photo>> = ({ p, t, accent }) => {
  const b = useBox();
  const wipe = ease((t - 2) / 18);
  if (p.layout === 'full' || p.layout === 'print') return <PhotoScene p={p} t={t} accent={accent} />;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', gap: 18 * b.unit }}>
        <div style={{ flex: 1, borderRadius: BRAND.radius * b.unit, overflow: 'hidden', border: `${6 * b.unit}px solid ${accent}`,
          clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
          <Img src={staticFile(p.src)} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
        </div>
        {p.caption ? <Words text={p.caption} t={t} delay={14} step={2} size={fit(p.caption, b.w, 2, 46) * b.unit} /> : null}
        <div style={{ ...font(), color: BRAND.white, opacity: 0.75, fontSize: 24 * b.unit }}>{p.credit}</div>
      </div>
    </AbsoluteFill>
  );
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const MORE_SCENES: Record<string, React.FC<any>> = {
  Counter, Ranking, BarChart, LineChart, PieChart, WorldMap, MapZoom, SizeComparison,
  DistanceComparison, SplitScreen, MythVsFact, ProcessFlow, ScientificDiagram, CrossSection,
  ObjectAnimation, ObjectRow, SceneryAnimation, OrbitAnimation, QuoteCard, PortraitCard, ImageReveal,
};
