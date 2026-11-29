// Render one Faceless Studio video with Remotion (called by faceless_studio/remotion.py).
//
//   node render.mjs --plan plan.json --public DIR --out video.mp4 [--scale 0.5]
//                   [--crf 17] [--preset medium] [--concurrency 4]
//
// Output is the picture track only (no audio): the backend adds the normalised narration
// mix with FFmpeg and validates the result. Progress goes to stdout as "PROGRESS 0.42".
import { bundle } from '@remotion/bundler';
import { renderMedia, selectComposition } from '@remotion/renderer';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith('--') ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
for (const k of ['plan', 'public', 'out']) {
  if (!args[k]) {
    console.error(`missing --${k}`);
    process.exit(2);
  }
}
const inputProps = JSON.parse(readFileSync(args.plan, 'utf8'));
const crf = Number(args.crf ?? 17);
const scale = Number(args.scale ?? 1);
const concurrency = Number(args.concurrency ?? 4);

const serveUrl = await bundle({
  entryPoint: path.join(here, 'src', 'index.ts'),
  publicDir: path.resolve(args.public),
});
const composition = await selectComposition({ serveUrl, id: 'Short', inputProps });
let last = -1;
await renderMedia({
  composition,
  serveUrl,
  inputProps,
  codec: 'h264',
  crf,
  x264Preset: args.preset ?? 'medium',
  pixelFormat: 'yuv420p',
  colorSpace: 'bt709',
  imageFormat: 'jpeg',
  jpegQuality: 95,
  scale,
  muted: true,
  concurrency,
  outputLocation: path.resolve(args.out),
  overwrite: true,
  chromiumOptions: { gl: 'swangle' },
  onProgress: ({ progress }) => {
    const p = Math.floor(progress * 100);
    if (p !== last) {
      last = p;
      console.log(`PROGRESS ${progress.toFixed(2)}`);
    }
  },
});
console.log('DONE');
