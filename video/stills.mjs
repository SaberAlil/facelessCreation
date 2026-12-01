// Render still frames of single scenes (scene-library tests and previews).
//
//   node stills.mjs --jobs jobs.json --public DIR
//
// jobs.json: [{ "plan": <ShortProps>, "frame": 40, "out": "/abs/path.png", "scale": 0.5 }]
// The project is bundled once; every still goes through the real Short composition.
import { bundle } from '@remotion/bundler';
import { renderStill, selectComposition } from '@remotion/renderer';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith('--') ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
const jobs = JSON.parse(readFileSync(args.jobs, 'utf8'));
const serveUrl = await bundle({ entryPoint: path.join(here, 'src', 'index.ts'), publicDir: path.resolve(args.public) });
let failed = 0;
for (const job of jobs) {
  try {
    const composition = await selectComposition({ serveUrl, id: job.composition ?? 'Short', inputProps: job.plan });
    await renderStill({
      composition, serveUrl, inputProps: job.plan, frame: job.frame, output: job.out,
      imageFormat: 'png', scale: job.scale ?? 1, chromiumOptions: { gl: 'swangle' },
    });
    console.log(`OK ${job.out}`);
  } catch (e) {
    failed += 1;
    console.log(`FAIL ${job.out} ${String(e).slice(0, 400)}`);
  }
}
process.exit(failed ? 1 : 0);
