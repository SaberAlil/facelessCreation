// 5WKnow thumbnails (master prompt §17): five responsive templates, 16:9 (3840x2160) and
// 9:16 (2160x3840). Logo upper-left, category badge upper-right, a 2-5 word headline in
// white + golden yellow, one programmatic hero illustration, bottom-right kept free for
// YouTube's duration overlay. Every value comes from the backend (thumbnails.py).
import { loadFont } from '@remotion/fonts';
import montserrat900 from '@fontsource/montserrat/files/montserrat-latin-900-normal.woff2';
import React from 'react';
import { AbsoluteFill, Img, staticFile, useVideoConfig } from 'remotion';
import { ACCENT, BRAND } from './scenes';
import { ICON } from './objects';
import { MapSvg } from './scenes2';
import type { Category } from './types';

loadFont({ family: 'Montserrat', url: montserrat900, weight: '900' });

export type Hero =
  | { kind: 'icon'; icon: string }
  | { kind: 'map'; highlights: string[]; focus?: string | null }
  | { kind: 'number'; value: string; label?: string }
  | { kind: 'monogram'; initials: string; name: string }
  | { kind: 'split'; left: { label: string; icon?: string }; right: { label: string; icon?: string } }
  | { kind: 'question' };

export type ThumbProps = {
  width: number; height: number; template: 1 | 2 | 3 | 4 | 5; category: Category;
  headline: string; highlight: string[]; logo?: string | null; hero: Hero;
};

const font = () => ({ fontFamily: BRAND.font, fontWeight: 900 } as const);

/** Lines the words need at ``size`` px in ``w`` px (Montserrat Black ≈ 0.7 em per letter). */
export function wrapLines(text: string, w: number, size: number) {
  let lines = 1, cur = 0;
  for (const word of text.split(' ')) {
    const ww = word.length * 0.7 * size, gap = cur ? 0.24 * size : 0;
    if (cur && cur + gap + ww > w) { lines += 1; cur = ww; } else cur += gap + ww;
  }
  return lines;
}

/** Largest size (≤ max) whose wrapped lines fit the w × h box; the backend checks the same
 * rule (thumbnails.fit_size), so overflow cannot pass QA. */
function fitSize(text: string, w: number, h: number, max: number) {
  const longest = Math.max(...text.split(' ').map((x) => x.length), 1);
  let size = Math.min(max, w / (longest * 0.7));
  while (size > 40 && wrapLines(text, w, size) * size * 1.05 > h) size *= 0.95;
  return Math.max(40, size);
}

const Headline: React.FC<{ text: string; highlight: string[]; w: number; h: number; max: number;
  align?: 'left' | 'center'; accent: string }> = ({ text, highlight, w, h, max, align = 'left', accent }) => {
  const size = fitSize(text, w, h, max);
  const hl = new Set(highlight.map((x) => x.replace(/[^\w']/g, '').toUpperCase()));
  return (
    <div style={{ ...font(), width: w, fontSize: size, lineHeight: 1.02, letterSpacing: '-0.01em',
      textAlign: align, textTransform: 'uppercase', display: 'flex', flexWrap: 'wrap',
      justifyContent: align === 'center' ? 'center' : 'flex-start', columnGap: '0.24em',
      WebkitTextStroke: `${size * 0.05}px ${BRAND.navy}`, paintOrder: 'stroke fill',
      filter: `drop-shadow(0 ${size * 0.08}px ${size * 0.12}px rgba(0,0,0,.45))` }}>
      {text.split(' ').map((word, i) => (
        <span key={i} style={{ color: hl.has(word.replace(/[^\w']/g, '').toUpperCase()) ? accent : BRAND.white }}>
          {word}</span>))}
    </div>
  );
};

const HeroArt: React.FC<{ hero: Hero; size: number; accent: string }> = ({ hero, size, accent }) => {
  const ring = (child: React.ReactNode) => (
    <div style={{ width: size, height: size, borderRadius: '50%', display: 'grid', placeItems: 'center',
      background: `radial-gradient(circle, ${accent}55 0%, ${accent}11 60%, transparent 70%)` }}>{child}</div>);
  switch (hero.kind) {
    case 'icon':
      return ring(<svg width={size * 0.78} height={size * 0.78} viewBox="0 0 100 100"
        style={{ filter: `drop-shadow(0 ${size * 0.04}px ${size * 0.05}px rgba(0,0,0,.45))` }}>
        {(ICON[hero.icon] ?? ICON.lightbulb)(accent)}</svg>);
    case 'map':
      return <div style={{ borderRadius: size * 0.06, overflow: 'hidden' }}>
        <MapSvg w={size * 1.3} h={size * 0.8} highlights={hero.highlights} focus={hero.focus ?? undefined} t={200} accent={accent} /></div>;
    case 'number':
      return ring(<div style={{ textAlign: 'center' }}>
        <div style={{ ...font(), fontSize: size / Math.max(2.2, hero.value.length * 0.62), color: accent, lineHeight: 1,
          WebkitTextStroke: `${size * 0.01}px ${BRAND.navy}`, paintOrder: 'stroke fill' }}>{hero.value}</div>
        {hero.label ? <div style={{ ...font(), fontSize: size * 0.07, color: BRAND.white, maxWidth: size * 0.8 }}>{hero.label}</div> : null}
      </div>);
    case 'monogram':
      return ring(<div style={{ ...font(), width: size * 0.66, height: size * 0.66, borderRadius: '50%', background: accent,
        color: BRAND.navy, display: 'grid', placeItems: 'center', fontSize: size * 0.26,
        border: `${size * 0.03}px solid ${BRAND.white}` }}>{hero.initials}</div>);
    case 'question':
      return ring(<div style={{ ...font(), fontSize: size * 0.8, color: accent, lineHeight: 1,
        transform: 'rotate(10deg)', WebkitTextStroke: `${size * 0.012}px ${BRAND.navy}`, paintOrder: 'stroke fill' }}>?</div>);
    default:
      return null;
  }
};

const Split: React.FC<{ hero: Extract<Hero, { kind: 'split' }>; w: number; h: number; accent: string; vertical: boolean }> = (
  { hero, w, h, accent, vertical }) => {
  const side = (s: { label: string; icon?: string }, i: number) => (
    <div style={{ flex: 1, borderRadius: h * 0.06, background: i ? 'rgba(61,220,196,.18)' : 'rgba(255,255,255,.10)',
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: h * 0.03 }}>
      {s.icon ? <svg width={h * 0.32} height={h * 0.32} viewBox="0 0 100 100">{(ICON[s.icon] ?? ICON.lightbulb)(i ? BRAND.mint : accent)}</svg> : null}
      <div style={{ ...font(), color: BRAND.white, fontSize: fitSize(s.label, (vertical ? w : w / 2) * 0.8, h * 0.2, h * 0.09),
        textAlign: 'center', textTransform: 'uppercase' }}>{s.label}</div>
    </div>);
  return (
    <div style={{ width: w, height: h, display: 'flex', flexDirection: vertical ? 'column' : 'row', gap: h * 0.04, position: 'relative' }}>
      {side(hero.left, 0)}{side(hero.right, 1)}
      <div style={{ ...font(), position: 'absolute', left: '50%', top: '50%', transform: 'translate(-50%,-50%)',
        width: h * 0.2, height: h * 0.2, borderRadius: '50%', background: accent, color: BRAND.navy,
        display: 'grid', placeItems: 'center', fontSize: h * 0.08, border: `${h * 0.015}px solid ${BRAND.white}` }}>VS</div>
    </div>
  );
};

export const Thumbnail: React.FC<ThumbProps> = (p) => {
  const { width: W, height: H } = useVideoConfig();
  const v = H > W;
  const u = Math.min(W, H) / 1080; // 2 at 4K
  const accent = ACCENT[p.category] ?? BRAND.yellow;
  const pad = 70 * u;
  const top = 250 * u; // below the logo and badge row
  const bg = (
    <AbsoluteFill style={{ background: `radial-gradient(110% 90% at ${p.template === 2 ? '30%' : '70%'} 40%, ${BRAND.purple} 0%, ${BRAND.navy} 78%)` }}>
      {[[0.12, 0.8, 18], [0.86, 0.12, 12], [0.06, 0.3, 10], [0.55, 0.92, 9]].map(([x, y, r], i) => (
        <div key={i} style={{ position: 'absolute', left: x * W, top: y * H, width: r * 2 * u, height: r * 2 * u,
          borderRadius: '50%', background: [BRAND.yellow, BRAND.mint, BRAND.pink, BRAND.white][i], opacity: 0.45 }} />))}
    </AbsoluteFill>);
  // the hero never reaches the bottom-right corner (YouTube's duration overlay)
  const heroSize = v ? Math.min(W - 2 * pad, H * 0.3) : Math.min(H - top - 260 * u, W * 0.4);
  let body: React.ReactNode;
  if (p.template === 3) {
    body = (<>
      <AbsoluteFill style={{ display: 'grid', placeItems: 'center', opacity: 0.38 }}>
        <HeroArt hero={p.hero} size={Math.min(W, H) * 1.05} accent={accent} /></AbsoluteFill>
      <div style={{ position: 'absolute', left: 2 * pad, right: 2 * pad, top, bottom: 200 * u, display: 'grid', placeItems: 'center' }}>
        <Headline accent={accent} text={p.headline} highlight={p.highlight} w={W - 4 * pad} h={H - top - 200 * u} max={(v ? 260 : 230) * u} align="center" />
      </div></>);
  } else if (p.template === 4 && p.hero.kind === 'split') {
    body = (
      <div style={{ position: 'absolute', left: pad, top, right: pad, bottom: v ? 420 * u : 220 * u, display: 'flex',
        flexDirection: 'column', gap: 40 * u }}>
        <Headline accent={accent} text={p.headline} highlight={p.highlight} w={W - 2 * pad} h={(v ? 0.16 : 0.2) * H} max={(v ? 220 : 150) * u} align="center" />
        <div style={{ flex: 1, display: 'flex', justifyContent: 'center' }}>
          <Split hero={p.hero} w={W - 2 * pad} h={v ? H * 0.5 : H * 0.48} accent={accent} vertical={v} /></div>
      </div>);
  } else if (v) {
    const art = <HeroArt hero={p.template === 5 && p.hero.kind !== 'number' ? { kind: 'question' } : p.hero} size={heroSize} accent={accent} />;
    body = (
      <div style={{ position: 'absolute', left: pad, right: pad, top, bottom: 520 * u, display: 'flex',
        flexDirection: p.template === 2 ? 'column-reverse' : 'column', justifyContent: 'space-between', alignItems: 'center' }}>
        <Headline accent={accent} text={p.headline} highlight={p.highlight} w={W - 2 * pad} h={H - top - 520 * u - heroSize - 60 * u} max={250 * u} align="center" />
        {art}
      </div>);
  } else {
    const art = <HeroArt hero={p.template === 5 && p.hero.kind !== 'number' ? { kind: 'question' } : p.hero} size={heroSize} accent={accent} />;
    const textW = W * 0.5;
    body = (
      <div style={{ position: 'absolute', left: pad, right: pad, top, bottom: 200 * u, display: 'flex',
        flexDirection: p.template === 2 ? 'row-reverse' : 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Headline accent={accent} text={p.headline} highlight={p.highlight} w={textW} h={H - top - 200 * u} max={210 * u} />
        <div style={{ marginBottom: p.template === 2 ? 0 : 120 * u }}>{art}</div>
      </div>);
  }
  return (
    <AbsoluteFill style={{ backgroundColor: BRAND.navy }}>
      {bg}
      {body}
      {p.logo ? <Img src={staticFile(p.logo)} style={{ position: 'absolute', left: pad, top: 50 * u, height: 170 * u }} /> : null}
      <div style={{ ...font(), position: 'absolute', right: pad, top: 70 * u, background: accent, color: BRAND.navy,
        borderRadius: 999, padding: `${16 * u}px ${44 * u}px`, fontSize: 64 * u, letterSpacing: '0.06em',
        border: `${6 * u}px solid ${BRAND.white}` }}>{p.category}</div>
    </AbsoluteFill>
  );
};
