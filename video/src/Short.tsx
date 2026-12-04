import { loadFont } from '@remotion/fonts';
import montserrat800 from '@fontsource/montserrat/files/montserrat-latin-800-normal.woff2';
import montserratExt800 from '@fontsource/montserrat/files/montserrat-latin-ext-800-normal.woff2';
import React from 'react';
import {
  AbsoluteFill, Easing, Img, interpolate, Loop, OffthreadVideo, Sequence, spring,
  staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';
import { BrandOutro, GraphicScene } from './scenes';
import type { Badge, Caption, CaptionStyle, Category, Scene, ShortProps, Transition, Watermark } from './types';

// Montserrat ExtraBold (SIL Open Font License), bundled: no network at render time
loadFont({ family: 'Montserrat', url: montserrat800, weight: '800' });
loadFont({ family: 'Montserrat', url: montserratExt800, weight: '800' });

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const ease = Easing.inOut(Easing.cubic);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

/** One picture with its slow zoom/pan (Ken Burns), cut into shots. */
const Picture: React.FC<{ scene: Scene; t: number; category: Category }> = ({ scene, t, category }) => {
  const { width: W, height: H } = useVideoConfig();
  if (scene.kind === 'graphic' && scene.graphic) return <GraphicScene g={scene.graphic} t={t} category={category} />;
  const inside = Math.min(Math.max(t, 0), scene.frames - 1);
  const shot = [...scene.shots].reverse().find((s) => s.from <= inside) ?? scene.shots[0];
  // Linear progress, continued past the shot's ends so the motion never stops during
  // a transition (constant speed reads as smooth camera movement).
  const p = (t - shot.from) / Math.max(shot.frames - 1, 1);
  const m = shot.motion;
  // A new shot of the same picture (close-up) lands with a quick push
  const since = t - shot.from;
  const punch = shot.punch && since >= 0 ? 1 + 0.07 * (1 - Easing.out(Easing.cubic)(clamp01(since / 7))) : 1;
  const z = lerp(m.z0, m.z1, p) * punch;
  const fx = clamp01(lerp(m.x0, m.x1, p));
  const fy = clamp01(lerp(m.y0, m.y1, p));

  if (scene.kind === 'video') {
    const video = (
      <OffthreadVideo src={staticFile(scene.src)} muted
        style={{ width: W, height: H, objectFit: 'cover', transform: `scale(${z})` }} />
    );
    return scene.videoFrames > 0 && scene.videoFrames < scene.frames + 40
      ? <Loop durationInFrames={scene.videoFrames}>{video}</Loop> : video;
  }
  const s = Math.max(W / scene.width, H / scene.height); // cover
  const bw = scene.width * s;
  const bh = scene.height * s;
  const left = -(bw * z - W) * fx;
  const top = -(bh * z - H) * fy;
  return (
    <Img src={staticFile(scene.src)}
      style={{
        position: 'absolute', left: 0, top: 0, width: bw, height: bh, maxWidth: 'none',
        transformOrigin: '0 0', transform: `translate(${left}px, ${top}px) scale(${z})`,
        willChange: 'transform',
      }} />
  );
};

/** Styles for a scene entering (u: 0→1) and the previous scene leaving under it. */
function enter(tr: Transition, u: number, W: number): React.CSSProperties {
  const e = ease(u);
  switch (tr) {
    case 'fade': return { opacity: e };
    case 'zoom': return { opacity: clamp01(e * 1.6), transform: `scale(${1.18 - 0.18 * e})` };
    case 'slide': return { transform: `translateX(${(1 - e) * W}px)`, boxShadow: '-30px 0 60px rgba(0,0,0,.5)' };
    case 'circle': return { clipPath: `circle(${e * 76}% at 50% 45%)` };
    case 'rise': return { transform: `translateY(${(1 - e) * 100}%)`, boxShadow: '0 -30px 60px rgba(0,0,0,.45)' };
    case 'whip': {
      const w = Easing.inOut(Easing.exp)(u);
      return { transform: `translateX(${(1 - w) * W}px)`, filter: `blur(${(1 - w) * w * 4 * 22}px)` };
    }
    default: return {};
  }
}

function leave(tr: Transition, u: number, W: number): React.CSSProperties {
  const e = ease(u);
  switch (tr) {
    case 'slide': return { transform: `translateX(${-0.3 * e * W}px)`, filter: `brightness(${1 - 0.35 * e})` };
    case 'whip': {
      const w = Easing.inOut(Easing.exp)(u);
      return { transform: `translateX(${-w * W}px)`, filter: `blur(${(1 - w) * w * 4 * 22}px)` };
    }
    case 'zoom': return { transform: `scale(${1 + 0.12 * e})` };
    case 'circle': return { transform: `scale(${1 - 0.06 * e})`, filter: `brightness(${1 - 0.3 * e})` };
    case 'rise': return { transform: `translateY(${-18 * e}%)`, filter: `brightness(${1 - 0.35 * e})` };
    default: return {};
  }
}

const SceneLayer: React.FC<{ scene: Scene; next?: Scene; T: number; start: number; category: Category }> = (
  { scene, next, T, start, category }) => {
  const frame = useCurrentFrame(); // relative to the Sequence
  const { width: W } = useVideoConfig();
  const abs = frame + start;
  const t = abs - scene.from;
  let style: React.CSSProperties = {};
  if (scene.from > 0 && scene.transition !== 'none' && t < T / 2) {
    style = enter(scene.transition, clamp01((t + T / 2) / T), W);
  } else if (next && next.transition !== 'none') {
    const u = (abs - (next.from - T / 2)) / T;
    if (u > 0) style = leave(next.transition, clamp01(u), W);
  }
  return (
    <AbsoluteFill style={{ overflow: 'hidden', ...style }}>
      <Picture scene={scene} t={t} category={category} />
    </AbsoluteFill>
  );
};

/** Shorts captions: 1–3 words, the spoken word highlighted, quick pop-in. */
const CaptionView: React.FC<{ c: Caption; st: CaptionStyle }> = ({ c, st }) => {
  const frame = useCurrentFrame() + c.from;
  const { fps, width, height } = useVideoConfig();
  // long videos: the line only fades in and the spoken word only changes colour; Shorts pop in
  // once, without overshoot. A settled line has no transform, so it stands perfectly still.
  const calm = width > height;
  const pop = calm ? clamp01((frame - c.from + 1) / 5)
    : spring({ frame: frame - c.from, fps, config: { damping: 18, stiffness: 260, mass: 0.6, overshootClamping: true } });
  const all = c.lines.flat();
  let active = 0;
  all.forEach((w, i) => { if (w.from <= frame) active = i; });
  let k = -1;
  return (
    <AbsoluteFill style={{ justifyContent: 'flex-end', alignItems: 'center' }}>
      <div style={{
        marginBottom: st.bottom, maxWidth: st.maxWidth, textAlign: 'center',
        transform: calm || pop > 0.995 ? 'none' : `scale(${interpolate(pop, [0, 1], [0.86, 1])})`,
        opacity: calm ? pop : clamp01(pop * 3),
        fontFamily: 'Montserrat, DejaVu Sans, sans-serif', fontWeight: 800,
        fontSize: st.fontSize, lineHeight: 1.12, color: st.color, letterSpacing: '-0.01em',
        WebkitTextStroke: `${st.outlineWidth * 2}px ${st.outline}`, paintOrder: 'stroke fill',
        textShadow: '0 8px 24px rgba(0,0,0,.45)',
        textTransform: st.uppercase ? 'uppercase' : 'none',
      }}>
        {c.lines.map((line, li) => (
          <div key={li} style={{ display: 'flex', justifyContent: 'center', flexWrap: 'wrap', columnGap: '0.32em' }}>
            {line.map((w, wi) => {
              k += 1;
              const on = k === active;
              const grow = on && !calm ? spring({ frame: frame - w.from, fps,
                config: { damping: 18, stiffness: 300, mass: 0.5, overshootClamping: true } }) : 0;
              return (
                <span key={wi} style={{
                  display: 'inline-block',
                  color: on ? st.accent : st.color,
                  transform: grow > 0 ? `scale(${1 + 0.05 * grow})` : 'none',
                }}>{w.text}</span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/** Item badge for ranked / facts videos: "#5" or "FACT 1", pops in when the item starts. */
const BadgeView: React.FC<{ b: Badge; st: CaptionStyle }> = ({ b, st }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 11, stiffness: 240, mass: 0.6 } });
  const big = b.text.startsWith('#');
  return (
    <AbsoluteFill style={{ alignItems: 'center', justifyContent: 'flex-start' }}>
      <div style={{
        marginTop: 230, padding: big ? '6px 46px' : '14px 40px', borderRadius: 28,
        background: st.accent, color: '#111111', fontFamily: 'Montserrat, DejaVu Sans, sans-serif',
        fontWeight: 800, fontSize: big ? 150 : 84, lineHeight: 1.05, letterSpacing: '0.02em',
        boxShadow: '0 14px 40px rgba(0,0,0,.45)',
        transform: `scale(${interpolate(pop, [0, 1], [0.4, 1])}) rotate(${interpolate(pop, [0, 1], [-8, -3])}deg)`,
        opacity: clamp01(pop * 2.5),
      }}>{b.text}</div>
    </AbsoluteFill>
  );
};

/** Channel logo, fixed in a top corner for the whole video. */
const WatermarkView: React.FC<{ wm: Watermark }> = ({ wm }) => (
  <AbsoluteFill style={{ pointerEvents: 'none' }}>
    <Img src={staticFile(wm.src)} style={{
      position: 'absolute', top: wm.top, width: wm.width, height: 'auto', opacity: wm.opacity,
      ...(wm.corner === 'top-right' ? { right: wm.margin } : { left: wm.margin }),
    }} />
  </AbsoluteFill>
);

const OutroLayer: React.FC<{ o: NonNullable<ShortProps['outro']>; category: Category }> = ({ o, category }) => {
  const frame = useCurrentFrame();
  return <BrandOutro o={o} t={frame} category={category} />;
};

export const Short: React.FC<ShortProps> = (props) => {
  const { scenes, captions, captionStyle, transitionFrames: T, durationInFrames } = props;
  const frame = useCurrentFrame();
  const fadeOut = interpolate(frame, [durationInFrames - 10, durationInFrames - 1], [1, 0],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  // the opening hook shows the spoken words already: no captions under it
  const g0 = scenes[0]?.graphic;
  const hookEnd = g0?.type === 'QuestionReveal' && g0.props.hook && scenes[1] ? scenes[1].from : 0;
  return (
    <AbsoluteFill style={{ backgroundColor: 'black', textRendering: 'geometricPrecision' }}>
      <AbsoluteFill style={{ opacity: fadeOut }}>
        {scenes.map((sc, i) => {
          const next = scenes[i + 1];
          const start = i === 0 ? 0 : Math.max(0, sc.from - Math.ceil(T / 2));
          const end = next ? Math.min(durationInFrames, next.from + Math.ceil(T / 2)) : durationInFrames;
          return (
            <Sequence key={sc.id} from={start} durationInFrames={Math.max(1, end - start)} layout="none">
              <SceneLayer scene={sc} next={next} T={T} start={start} category={props.category ?? 'WHY'} />
            </Sequence>
          );
        })}
        {props.watermark ? <WatermarkView wm={props.watermark} /> : null}
        {props.outro ? (
          <Sequence from={props.outro.start ?? Math.max(0, durationInFrames - 75)} layout="none">
            <OutroLayer o={props.outro} category={props.category ?? 'WHY'} />
          </Sequence>
        ) : null}
      </AbsoluteFill>
      {(props.badges ?? []).map((b, i) => (
        <Sequence key={`b${i}`} from={b.from} durationInFrames={Math.max(1, b.to - b.from)} layout="none">
          <BadgeView b={b} st={captionStyle} />
        </Sequence>
      ))}
      {captions.map((c, i) => c.from < hookEnd ? null : (
        <Sequence key={i} from={c.from} durationInFrames={Math.max(1, c.to - c.from)} layout="none">
          <CaptionView c={c} st={captionStyle} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
