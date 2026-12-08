/* eslint-disable @typescript-eslint/no-require-imports */
// Usage: node public/blog/auto-mode-on-modelplane/render-cover.cjs SAVING LINE TASKS
// SAVING: the SWE-bench pilot's subagent saving against Opus; LINE: the red line under it; TASKS: the pilot's
// task count. e.g. render-cover.cjs 28% 'Interactive work stays on Opus until a cheap model is fast enough.' 60
const fs = require('fs'), path = require('path'), sharp = require('sharp');
const d = __dirname, [b = 'NN%', t = 'MM%', bn = 'N'] = process.argv.slice(2), v = b;
const svg = fs.readFileSync(path.join(d, 'cover.svg.tmpl'), 'utf8').replaceAll('{{BENCH}}', b).replaceAll('{{RANDOM}}', t).replaceAll('{{BENCH_N}}', bn);
fs.writeFileSync(path.join(d, 'cover.svg'), svg);
// Render at 2x density, then downsample, so text stays sharp in 1200x630.
sharp(Buffer.from(svg), { density: 144 }).resize(1200, 630).png().toFile(path.join(d, 'cover.png'))
  .then(() => sharp(Buffer.from(svg), { density: 144 }).png().toFile(path.join(d, 'cover@2x.png')))
  .then(() => console.log('ok', v));
