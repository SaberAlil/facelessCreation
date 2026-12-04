// 5WKnow animated scene library (scene types registered in backend scene_plan.py).
// Every component is responsive (9:16 Shorts and 16:9 long videos), keeps its text out of
// the caption zone, and only shows text it receives in props (verbatim from the approved
// script). Motion: springs and staggered reveals, no constant zoom, no flashing.
import React from 'react';
import { AbsoluteFill, Easing, Img, interpolate, spring, staticFile, useVideoConfig } from 'remotion';
import type { Category, Graphic, Outro } from './types';
import { ICON } from './objects';
import { MORE_SCENES } from './scenes2';

export const BRAND = {
  purple: '#4929DC', yellow: '#FFD43B', pink: '#FF5485', mint: '#3DDCC4',
  navy: '#1D163D', white: '#FFFFFF', lilac: '#9674FF',
  radius: 36, font: 'Montserrat, DejaVu Sans, sans-serif',
};

export const ACCENT: Record<Category, string> = {
  // same values as compliance.W_COLORS (caption colour)
  WHO: '#FF8FB1', WHAT: '#FFD43B', WHERE: '#4DE38F', WHEN: '#5CC8FF', WHY: '#FF9F43',
};

/** A movement that has ended leaves no transform behind: text with even an empty transform is
 * placed a pixel differently by different browser tabs, which shows as shaking. */
export const still = (done: boolean, css: string) => (done ? 'none' : css);

export const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** Content area: portrait keeps clear of the top bar and the captions (lower 40%). */
export function useBox() {
  const { width: W, height: H } = useVideoConfig();
  const portrait = H > W;
  return portrait
    // below the watermark (top 200 + ~145 px) and above the captions (bottom 420 px + 2
    // lines): the content ends at 60 % of the height
    ? { portrait, x: 80, y: 380, w: W - 160, h: H * 0.6 - 380, W, H, unit: W / 1080 }
    // 16:9: the bottom 300 px are kept for the subtitles
    : { portrait, x: 150, y: 110, w: W - 300, h: H - 410, W, H, unit: H / 1080 };
}

/** Font size that fits ``text`` in ``lines`` lines of ``maxWidth`` px (Montserrat ExtraBold
 * averages ~0.6 em per character), never above ``base``. */
export function fit(text: string, maxWidth: number, lines: number, base: number) {
  return Math.max(28, Math.min(base, (maxWidth * lines) / (Math.max(text.length, 1) * 0.6)));
}

const Backdrop: React.FC<{ t: number; accent: string }> = ({ t, accent }) => {
  const { W, H, unit } = useBox();
  const blobs = [
    { x: 0.15, y: 0.2, r: 260, c: accent, p: 0 }, { x: 0.85, y: 0.35, r: 200, c: BRAND.mint, p: 2 },
    { x: 0.3, y: 0.85, r: 320, c: BRAND.lilac, p: 4 },
  ];
  return (
    <AbsoluteFill style={{ background: `radial-gradient(120% 90% at 50% 30%, ${BRAND.purple} 0%, ${BRAND.navy} 75%)` }}>
      {blobs.map((b, i) => (
        <div key={i} style={{
          position: 'absolute', width: b.r * 2 * unit, height: b.r * 2 * unit, borderRadius: '50%',
          left: (b.x * W) - b.r * unit + Math.sin(t / 90 + b.p) * 30 * unit,
          top: (b.y * H) - b.r * unit + Math.cos(t / 110 + b.p) * 24 * unit,
          // a gradient fades like the blur it replaces and is far cheaper to draw
          background: `radial-gradient(circle, ${b.c} 0%, ${b.c}CC 38%, ${b.c}00 70%)`, opacity: 0.13,
        }} />
      ))}
      {/* slow drifting rings and dots: the background never stands still */}
      {Array.from({ length: 9 }, (_, i) => {
        const r = (10 + ((i * 37) % 26)) * unit, span = H + 4 * r;
        const y = H + 2 * r - ((t * (0.5 + (i % 4) * 0.22) * unit + (i * 0.137 + 0.05) * span * 1.9) % span);
        const x = ((i * 0.618) % 1) * W + Math.sin(t / 70 + i * 1.7) * 26 * unit;
        return <div key={`d${i}`} style={{ position: 'absolute', left: 0, top: 0, width: r * 2, height: r * 2, borderRadius: '50%',
          transform: `translate(${x - r}px, ${y - r}px)`, opacity: 0.16,
          ...(i % 3 ? { background: i % 2 ? accent : BRAND.lilac } : { border: `${3 * unit}px solid ${accent}` }) }} />;
      })}
    </AbsoluteFill>
  );
};

export const Pill: React.FC<{ text: string; color: string; t: number; size: number }> = ({ text, color, t, size }) => {
  const { fps } = useVideoConfig();
  const s = spring({ frame: t, fps, config: { damping: 20, stiffness: 200, overshootClamping: true } });
  return (
    <div style={{
      display: 'inline-block', padding: `${size * 0.35}px ${size * 0.9}px`, borderRadius: 999,
      background: color, color: BRAND.navy, fontFamily: BRAND.font, fontWeight: 800,
      fontSize: size, letterSpacing: '0.06em', transform: still(s > 0.995, `scale(${interpolate(s, [0, 1], [0.6, 1])})`),
      opacity: clamp01(s * 2), boxShadow: '0 10px 30px rgba(0,0,0,.25)',
    }}>{text}</div>
  );
};

/** Words appear one after another (fade + rise). */
export const Words: React.FC<{ text: string; t: number; size: number; color?: string; delay?: number; step?: number;
  center?: boolean }> = ({ text, t, size, color = BRAND.white, delay = 0, step = 3, center = false }) => (
  <div style={{ fontFamily: BRAND.font, fontWeight: 800, fontSize: Math.round(size), lineHeight: 1.12, color,
    display: 'flex', flexWrap: 'wrap', columnGap: '0.28em', textShadow: '0 6px 24px rgba(0,0,0,.35)',
    justifyContent: center ? 'center' : 'flex-start' }}>
    {text.split(' ').map((w, i) => {
      const u = clamp01((t - delay - i * step) / 8);
      const e = Easing.out(Easing.cubic)(u);
      return <span key={i} style={{ opacity: e, transform: still(e > 0.995, `translateY(${Math.round((1 - e) * size * 0.4)}px)`) }}>{w}</span>;
    })}
  </div>
);

/** Opening: the title fills the frame from the first frame and lands with a push; what the
 * topic looks like pops in around it; then the question takes its place underneath. */
/** The video's first photo behind the opening text: a real picture from the first frame,
 * slowly zooming out, darkened so the words stay readable, with its credit. */
const HookPhoto: React.FC<{ src: string; credit?: string; t: number }> = ({ src, credit, t }) => {
  const b = useBox();
  const z = 1.12 - 0.12 * Easing.out(Easing.quad)(clamp01(t / 150));
  return (
    <AbsoluteFill>
      <Img src={staticFile(src)} style={{ width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${z})` }} />
      <AbsoluteFill style={{ background: 'linear-gradient(180deg, rgba(10,8,40,.55) 0%, rgba(10,8,40,.35) 40%, rgba(10,8,40,.8) 100%)' }} />
      {credit ? <div style={{ position: 'absolute', left: b.x, right: b.x, bottom: 40 * b.unit, fontFamily: BRAND.font,
        fontWeight: 600, fontSize: 22 * b.unit, color: BRAND.white, opacity: 0.7 }}>{credit}</div> : null}
    </AbsoluteFill>
  );
};

type HookProps = { question: string; category: Category; hook: string; icons?: string[]; photo?: string; credit?: string };

const HookReveal: React.FC<{ p: HookProps; t: number }> = ({ p, t }) => {
  const b = useBox();
  const { fps } = useVideoConfig();
  const accent = ACCENT[p.category];
  const land = spring({ frame: t, fps, config: { damping: 22, stiffness: 170, overshootClamping: true } });
  const words = p.hook.split(' ');
  // the word people stop at: a figure, a word of contrast, else the longest new word
  const strong = /^(myth|wrong|never|lose|lost|free|without|didn't|isn't|wasn't|don't|not|only|nothing|purpose|accident|mistake|half|more|less|lie|lying|empty|fake|reason|almost|too|myths)$/i;
  const asked = p.question.toLowerCase();
  const key = words.map((w) => { const x = w.replace(/’/g, "'").replace(/[^A-Za-z']/g, '');
    return /\d/.test(w) ? 99 : strong.test(x) ? 50 : x.length - (asked.includes(x.toLowerCase()) ? 8 : 0); })
    .reduce((best, n, i, a) => (n > a[best] ? i : best), 0);
  // the question label waits 3 s: one line to read while people decide to stay
  const q = clamp01((t - 3 * fps) / 14);
  // over a photo the picture is the illustration: no drawings
  const icons = p.photo ? [] : (p.icons ?? []).filter((n) => ICON[n]).slice(0, 3);
  const side = (b.portrait ? 170 : 150) * b.unit;
  // the largest size whose lines fit between the drawings and the question
  const room = b.h - (icons.length ? side + 40 * b.unit : 0) - 150 * b.unit;
  const longest = Math.max(...words.map((w) => w.length));
  let size = (b.portrait ? 138 : 128) * b.unit;
  for (; size > 40 * b.unit; size -= 2 * b.unit) {
    const per = b.w / (size * 0.6);
    let lines = 1, used = 0;
    for (const w of words) { if (used && used + 1 + w.length > per) { lines += 1; used = w.length; } else used += (used ? 1 : 0) + w.length; }
    if (longest <= per && lines * size * 1.06 <= room) break;
  }
  return (
    <AbsoluteFill>
      {p.photo ? <HookPhoto src={p.photo} credit={p.credit} t={t} /> : null}
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', justifyContent: 'center', gap: 40 * b.unit }}>
        {icons.length ? (
          <div style={{ display: 'flex', gap: 40 * b.unit }}>
            {icons.map((n, i) => {
              const s = spring({ frame: t - 6 - i * 6, fps, config: { damping: 10, stiffness: 190 } });
              return (
                <svg key={n} width={side} height={side} viewBox="0 0 100 100" style={{ overflow: 'visible',
                  transform: `scale(${s}) translateY(${Math.sin(t / 22 + i) * 6}px) rotate(${Math.sin(t / 34 + i * 2) * 4}deg)` }}>
                  {ICON[n](accent, t)}</svg>);
            })}
          </div>) : null}
        <div style={{ display: 'flex', flexWrap: 'wrap', columnGap: '0.26em', fontFamily: BRAND.font, fontWeight: 800,
          fontSize: size, lineHeight: 1.06, color: BRAND.white, textShadow: '0 10px 34px rgba(0,0,0,.45)',
          transform: still(land > 0.995, `scale(${0.9 + 0.1 * land})`), transformOrigin: '0 50%' }}>
          {words.map((w, i) => {
            const e = Easing.out(Easing.cubic)(clamp01((t + 12 - i * 2) / 7)); // readable on the first frame
            return <span key={i} style={{ opacity: 0.35 + 0.65 * e, color: i === key ? accent : BRAND.white,
              transform: still(e > 0.995, `translateY(${Math.round((1 - e) * size * 0.25)}px)`) }}>{w}</span>;
          })}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 22 * b.unit, opacity: q, transform: still(q > 0.995, `translateY(${Math.round((1 - q) * 30 * b.unit)}px)`) }}>
          <Pill text={p.category} color={accent} t={t - 34} size={34 * b.unit} />
          <div style={{ fontFamily: BRAND.font, fontWeight: 800, color: BRAND.white, opacity: 0.92, lineHeight: 1.15,
            fontSize: fit(p.question, b.w - 230 * b.unit, b.portrait ? 3 : 2, b.portrait ? 46 : 44) * b.unit }}>{p.question}</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const QuestionReveal: React.FC<{ p: Omit<HookProps, 'hook'> & { hook?: string }; t: number }> = ({ p, t }) => {
  const b = useBox();
  const accent = ACCENT[p.category];
  if (p.hook) return <HookReveal p={{ ...p, hook: p.hook }} t={t} />;
  const size = fit(p.question, b.w, b.portrait ? 5 : 3, b.portrait ? 96 : 92);
  return (
    <AbsoluteFill>
      {p.photo ? <HookPhoto src={p.photo} credit={p.credit} t={t} /> : null}
      <div style={{ position: 'absolute', right: b.portrait ? -60 * b.unit : 80 * b.unit,
        top: b.portrait ? b.y + b.h * 0.35 : b.y, fontFamily: BRAND.font, fontWeight: 800,
        fontSize: (b.portrait ? 640 : 720) * b.unit, color: accent, opacity: 0.12,
        transform: `rotate(${12 + Math.sin(t / 40) * 3}deg)` }}>?</div>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h,
        display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 40 * b.unit }}>
        <div><Pill text={p.category} color={accent} t={t} size={44 * b.unit} /></div>
        <Words text={p.question} t={t} size={size * b.unit} delay={8} />
      </div>
    </AbsoluteFill>
  );
};

/** Text in motion: ``marker`` sweeps a highlighter over the key words (figures, names and
 * the longest word); ``lines`` slides the sentence in line by line. Text stays verbatim. */
const TextMotion: React.FC<{ p: { text: string; label?: string; style?: string }; t: number; accent: string }> = ({ p, t, accent }) => {
  const b = useBox();
  const words = p.text.split(' ');
  const size = fit(p.text, b.w - 60 * b.unit, b.portrait ? 6 : 3, b.portrait ? 86 : 80) * b.unit;
  const pill = p.label ? <div><Pill text={p.label} color={accent} t={t} size={34 * b.unit} /></div> : null;
  const text = { fontFamily: BRAND.font, fontWeight: 800, color: BRAND.white, fontSize: size } as const;
  const box = { position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
    flexDirection: 'column', justifyContent: 'center', gap: 30 * b.unit } as const;
  if (p.style === 'lines') {
    const per = Math.max(2, Math.ceil(words.length / (b.portrait ? 5 : 3)));
    const lines = Array.from({ length: Math.ceil(words.length / per) }, (_, i) => words.slice(i * per, (i + 1) * per).join(' '));
    const ls = Math.min(...lines.map((l) => fit(l, b.w - 60 * b.unit, 1, b.portrait ? 92 : 88))) * b.unit;
    return (
      <AbsoluteFill><div style={box}>{pill}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 * b.unit }}>
          {lines.map((l, i) => {
            const e = Easing.out(Easing.cubic)(clamp01((t - 5 - i * 9) / 14));
            return (
              <div key={i} style={{ overflow: 'hidden' }}>
                <div style={{ ...text, fontSize: ls, lineHeight: 1.2, whiteSpace: 'nowrap', opacity: e,
                  transform: still(e > 0.995, `translateX(${Math.round((1 - e) * (i % 2 ? 1 : -1) * 220 * b.unit)}px)`),
                  color: i === lines.length - 1 && lines.length > 1 ? accent : BRAND.white }}>{l}</div>
              </div>);
          })}
        </div></div></AbsoluteFill>
    );
  }
  const bare = (w: string) => w.replace(/[^A-Za-z0-9%]/g, '');
  const longest = words.reduce((a, w) => (bare(w).length > bare(a).length ? w : a), '');
  const key = (w: string, i: number) => /\d/.test(w) || w === longest || (i > 0 && /^[A-Z][a-z]{2,}/.test(w) && !/[.!?]$/.test(words[i - 1]));
  return (
    <AbsoluteFill><div style={box}>{pill}
      <div style={{ ...text, lineHeight: 1.22, display: 'flex', flexWrap: 'wrap', columnGap: '0.28em', rowGap: '0.1em' }}>
        {words.map((w, i) => {
          const e = Easing.out(Easing.cubic)(clamp01((t - 4 - i * 2) / 8));
          const m = key(w, i) ? Easing.inOut(Easing.cubic)(clamp01((t - 18 - i * 2) / 14)) : 0;
          return (
            <span key={i} style={{ position: 'relative', opacity: e, transform: still(e > 0.995, `translateY(${Math.round((1 - e) * size * 0.3)}px)`) }}>
              {key(w, i) ? <span style={{ position: 'absolute', left: '-0.1em', right: '-0.1em', top: '0.08em', bottom: '0.06em', background: accent,
                borderRadius: '0.12em', transform: `scaleX(${m}) skewX(-4deg)`, transformOrigin: 'left' }} /> : null}
              <span style={{ position: 'relative', color: m > 0.5 ? BRAND.navy : BRAND.white }}>{w}</span>
            </span>);
        })}
      </div></div></AbsoluteFill>
  );
};

const FactCard: React.FC<{ p: { text: string; label?: string; style?: string }; t: number; accent: string }> = ({ p, t, accent }) => {
  const b = useBox();
  const { fps } = useVideoConfig();
  const s = spring({ frame: t, fps, config: { damping: 22, stiffness: 120, overshootClamping: true } });
  const size = fit(p.text, b.w - 120 * b.unit, b.portrait ? 6 : 3, b.portrait ? 78 : 74);
  if (p.style === 'marker' || p.style === 'lines') return <TextMotion p={p} t={t} accent={accent} />;
  if (p.style === 'bold' || p.style === 'quote') {
    const sweep = Easing.inOut(Easing.cubic)(clamp01((t - 10) / 18));
    return (
      <AbsoluteFill>
        <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
          flexDirection: 'column', justifyContent: 'center', gap: 30 * b.unit,
          ...(p.style === 'quote' ? { borderLeft: `${14 * b.unit}px solid ${accent}`, paddingLeft: 50 * b.unit,
            background: 'rgba(255,255,255,.07)', borderRadius: BRAND.radius * b.unit } : {}) }}>
          {p.label ? <div><Pill text={p.label} color={accent} t={t} size={34 * b.unit} /></div> : null}
          <Words text={p.text} t={t} size={size * 1.08 * b.unit} delay={4} step={2} />
          {p.style === 'bold' ? <div style={{ height: 12 * b.unit, width: `${sweep * 45}%`, background: accent, borderRadius: 6 * b.unit }} /> : null}
        </div>
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h,
        display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 28 * b.unit }}>
        {p.label ? <div><Pill text={p.label} color={accent} t={t} size={36 * b.unit} /></div> : null}
        <div style={{
          background: BRAND.white, borderRadius: BRAND.radius * b.unit, padding: `${56 * b.unit}px ${60 * b.unit}px`,
          borderLeft: `${18 * b.unit}px solid ${accent}`, boxShadow: '0 24px 60px rgba(0,0,0,.35)',
          transform: still(s > 0.995, `translateY(${Math.round((1 - s) * 120 * b.unit)}px)`), opacity: clamp01(s * 1.5),
        }}>
          <Words text={p.text} t={t} size={size * b.unit} color={BRAND.navy} delay={6} step={2} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/** Animated count for plain numbers ("1,500", "42%", "3.5"); other values appear as is. */
function counted(value: string, progress: number) {
  const m = value.match(/^(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(%?)$/);
  if (!m) return value;
  const target = parseFloat(m[1].replace(/,/g, ''));
  const decimals = (m[1].split('.')[1] || '').length;
  const v = target * progress;
  const txt = m[1].includes(',') ? Math.round(v).toLocaleString('en-US') : v.toFixed(decimals);
  return txt + m[2];
}

const BigNumber: React.FC<{ p: { value: string; label?: string }; t: number; accent: string }> = ({ p, t, accent }) => {
  const b = useBox();
  const u = Easing.out(Easing.cubic)(clamp01(t / 30));
  const size = fit(p.value, b.w, 1, b.portrait ? 300 : 280);
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h,
        display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center',
        textAlign: 'center', gap: 24 * b.unit }}>
        <div style={{ fontFamily: BRAND.font, fontWeight: 800, fontSize: size * b.unit, color: accent,
          lineHeight: 1, textShadow: '0 12px 40px rgba(0,0,0,.35)', transform: still(u > 0.995, `scale(${0.8 + 0.2 * u})`) }}>
          {counted(p.value, u)}</div>
        {p.label ? <div style={{ maxWidth: b.w }}><Words text={p.label} t={t} size={(b.portrait ? 60 : 56) * b.unit} delay={18} step={2} center /></div> : null}
      </div>
    </AbsoluteFill>
  );
};

const Timeline: React.FC<{ p: { events: { year: string; label: string }[] }; t: number; accent: string }> = ({ p, t, accent }) => {
  const b = useBox();
  const n = p.events.length;
  const draw = Easing.inOut(Easing.cubic)(clamp01(t / 24));
  const item = (i: number) => clamp01((t - 10 - i * 10) / 10);
  if (b.portrait) {
    const gap = b.h / n;
    // each row holds the year and up to two label lines: shrink both to the row height
    const row = gap / b.unit;
    const yearSize = Math.min(64, row * 0.3);
    const labelMax = Math.max(22, Math.min(46, (row - yearSize * 1.1 - 14) / (2 * 1.15)));
    return (
      <AbsoluteFill>
        <div style={{ position: 'absolute', left: b.x + 30 * b.unit, top: b.y, width: 8 * b.unit,
          height: b.h * draw, background: accent, borderRadius: 4 * b.unit }} />
        {p.events.map((e, i) => (
          <div key={i} style={{ position: 'absolute', left: b.x, top: b.y + i * gap, width: b.w,
            display: 'flex', alignItems: 'flex-start', gap: 36 * b.unit, opacity: item(i),
            transform: still(item(i) > 0.995, `translateX(${Math.round((1 - item(i)) * 60 * b.unit)}px)`) }}>
            <div style={{ width: 68 * b.unit, height: 68 * b.unit, borderRadius: '50%', background: accent,
              border: `${8 * b.unit}px solid ${BRAND.white}`, flex: 'none' }} />
            <div style={{ fontFamily: BRAND.font, fontWeight: 800, color: BRAND.white }}>
              <div style={{ fontSize: yearSize * b.unit, color: accent, lineHeight: 1.1 }}>{e.year}</div>
              <div style={{ fontSize: fit(e.label, b.w - 140 * b.unit, 2, labelMax) * b.unit, lineHeight: 1.15 }}>{e.label}</div>
            </div>
          </div>
        ))}
      </AbsoluteFill>
    );
  }
  const gap = b.w / n;
  const lineY = b.y + b.h * 0.45;
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: lineY, height: 8 * b.unit, width: b.w * draw,
        background: accent, borderRadius: 4 * b.unit }} />
      {p.events.map((e, i) => (
        <div key={i} style={{ position: 'absolute', left: b.x + i * gap, top: lineY - 150 * b.unit, width: gap - 30 * b.unit,
          opacity: item(i), transform: still(item(i) > 0.995, `translateY(${Math.round((1 - item(i)) * 40 * b.unit)}px)`), fontFamily: BRAND.font,
          fontWeight: 800, color: BRAND.white }}>
          <div style={{ fontSize: 64 * b.unit, color: accent }}>{e.year}</div>
          <div style={{ width: 52 * b.unit, height: 52 * b.unit, borderRadius: '50%', background: accent,
            border: `${7 * b.unit}px solid ${BRAND.white}`, margin: `${22 * b.unit}px 0` }} />
          <div style={{ fontSize: fit(e.label, gap - 30 * b.unit, 3, 40) * b.unit, lineHeight: 1.15 }}>{e.label}</div>
        </div>
      ))}
    </AbsoluteFill>
  );
};

const AnswerReveal: React.FC<{ p: { answer: string; category: Category }; t: number }> = ({ p, t }) => {
  const b = useBox();
  const accent = ACCENT[p.category];
  const sweep = Easing.inOut(Easing.cubic)(clamp01((t - 14) / 20));
  const size = fit(p.answer, b.w, b.portrait ? 6 : 3, b.portrait ? 80 : 76);
  return (
    <AbsoluteFill>
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h,
        display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 34 * b.unit }}>
        <div><Pill text="THE ANSWER" color={accent} t={t} size={40 * b.unit} /></div>
        <Words text={p.answer} t={t} size={size * b.unit} delay={6} step={2} />
        <div style={{ height: 12 * b.unit, width: `${sweep * 60}%`, background: accent, borderRadius: 6 * b.unit }} />
      </div>
    </AbsoluteFill>
  );
};

/** One animated scene, ``t`` frames after its start. Unknown types render nothing but the
 * backdrop: the backend only plans registered types. */
export const GraphicScene: React.FC<{ g: Graphic; t: number; category: Category }> = ({ g, t, category }) => {
  const accent = ACCENT[category] ?? BRAND.yellow;
  const p = g.props as never;
  const tt = Math.max(0, t);
  return (
    <AbsoluteFill>
      <Backdrop t={t} accent={accent} />
      {g.type === 'QuestionReveal' ? <QuestionReveal p={p} t={tt} /> :
        g.type === 'FactCard' ? <FactCard p={p} t={tt} accent={accent} /> :
        g.type === 'BigNumber' ? <BigNumber p={p} t={tt} accent={accent} /> :
        g.type === 'Timeline' ? <Timeline p={p} t={tt} accent={accent} /> :
        g.type === 'AnswerReveal' ? <AnswerReveal p={p} t={tt} /> :
        MORE_SCENES[g.type] ? React.createElement(MORE_SCENES[g.type], { p, t: tt, accent }) : null}
    </AbsoluteFill>
  );
};

/** Branded end card over the last frames: logo and slogan, above the caption zone. */
export const BrandOutro: React.FC<{ o: Outro; t: number; category: Category }> = ({ o, t, category }) => {
  const b = useBox();
  const { fps } = useVideoConfig();
  const s = spring({ frame: t, fps, config: { damping: 13, stiffness: 160 } });
  const fade = clamp01(t / 8);
  return (
    <AbsoluteFill style={{ opacity: fade }}>
      <Backdrop t={t} accent={ACCENT[category] ?? BRAND.yellow} />
      <div style={{ position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h, display: 'flex',
        flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 36 * b.unit }}>
        {o.logo ? <Img src={staticFile(o.logo)} style={{ width: (b.portrait ? 420 : 360) * b.unit,
          transform: `scale(${0.6 + 0.4 * s}) rotate(${(1 - s) * -8}deg)` }} /> :
          <div style={{ fontFamily: BRAND.font, fontWeight: 800, fontSize: 120 * b.unit, color: BRAND.white }}>{o.brand}</div>}
        <div style={{ textAlign: 'center', maxWidth: o.follow && !b.portrait ? b.w * 0.78 : b.w }}>
          {o.follow ? (
            <>
              <Words text={o.follow} t={t} size={(b.portrait ? 76 : 68) * b.unit} delay={4} step={3} center
                color={ACCENT[category] ?? BRAND.yellow} />
              <div style={{ marginTop: 34 * b.unit, opacity: 0.85 * clamp01((t - 40) / 12) }}>
                <Words text={o.slogan} t={t} size={(b.portrait ? 40 : 38) * b.unit} delay={40} step={2} center /></div>
            </>) : <Words text={o.slogan} t={t} size={(b.portrait ? 64 : 60) * b.unit} delay={10} step={3} center />}
        </div>
      </div>
    </AbsoluteFill>
  );
};
