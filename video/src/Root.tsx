import React from 'react';
import { Composition } from 'remotion';
import { Short } from './Short';
import { Thumbnail, type ThumbProps } from './Thumbnail';
import type { ShortProps } from './types';

const empty: ShortProps = {
  width: 1080,
  height: 1920,
  fps: 30,
  durationInFrames: 30,
  transitionFrames: 10,
  scenes: [],
  captions: [],
  captionStyle: {
    fontSize: 90, color: '#ffffff', accent: '#ffd700', outline: '#000000',
    outlineWidth: 6, bottom: 330, maxWidth: 940, uppercase: false,
  },
};

export const Root: React.FC = () => (
  <>
  <Composition
    id="Short"
    component={Short}
    defaultProps={empty}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={30}
    // size and length come from the render plan
    calculateMetadata={({ props }) => ({
      width: props.width,
      height: props.height,
      fps: props.fps,
      durationInFrames: props.durationInFrames,
    })}
  />
  {/* 5WKnow thumbnails: a single still frame, size from the props */}
  <Composition
    id="Thumbnail"
    component={Thumbnail}
    defaultProps={{ width: 3840, height: 2160, template: 1, category: 'WHO', headline: 'A question',
      highlight: [], logo: null, hero: { kind: 'question' } } as ThumbProps}
    width={3840}
    height={2160}
    fps={30}
    durationInFrames={1}
    calculateMetadata={({ props }) => ({ width: props.width, height: props.height })}
  />
  </>
);
