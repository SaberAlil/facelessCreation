// Render plan written by the Python backend (faceless_studio/remotion.py). Every number is
// computed there (and unit-tested); the components below only draw it.

export type Motion = {
  // zoom factor (1 = the picture just covers the frame) and focal point (0..1 = which part
  // of the overflow is shown) at the start and the end of the shot
  z0: number;
  z1: number;
  x0: number;
  x1: number;
  y0: number;
  y1: number;
};

export type Shot = { from: number; frames: number; motion: Motion; punch: boolean };

export type Transition = 'none' | 'fade' | 'slide' | 'zoom' | 'whip';

export type Scene = {
  id: string;
  kind: 'image' | 'video';
  src: string; // path inside the public dir
  width: number; // source pixels
  height: number;
  from: number; // first frame of the scene (narration timing)
  frames: number;
  transition: Transition; // how this scene enters (over the end of the previous one)
  videoFrames: number; // length of a video clip (loops when shorter); 0 for images
  shots: Shot[]; // relative to the scene start
};

export type CaptionWord = { text: string; from: number }; // absolute frame
export type Caption = { from: number; to: number; lines: CaptionWord[][] };

export type CaptionStyle = {
  fontSize: number;
  color: string;
  accent: string;
  outline: string;
  outlineWidth: number;
  bottom: number; // px from the bottom edge
  maxWidth: number; // px
  uppercase?: boolean;
};

export type Badge = { text: string; from: number; to: number }; // "#5", "FACT 1"

export type ShortProps = {
  width: number;
  height: number;
  fps: number;
  durationInFrames: number;
  transitionFrames: number;
  scenes: Scene[];
  captions: Caption[];
  captionStyle: CaptionStyle;
  badges?: Badge[];
};
