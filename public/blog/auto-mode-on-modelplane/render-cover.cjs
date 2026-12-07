/* eslint-disable @typescript-eslint/no-require-imports */
// Usage: node public/blog/auto-mode-on-modelplane/render-cover.cjs BENCH TASKS BENCH_N TASKS_N
// BENCH and TASKS are the savings vs always Opus at one nine (regression rate under 10%).
// e.g. render-cover.cjs 31% 24% 2,348 50
const fs = require('fs'), path = require('path'), sharp = require('sharp');
const d = __dirname, [b = 'NN%', t = 'MM%', bn = '469', tn = 'N'] = process.argv.slice(2), v = b;
const svg = fs.readFileSync(path.join(d, 'cover.svg.tmpl'), 'utf8').replaceAll('{{BENCH}}', b).replaceAll('{{TASKS}}', t).replaceAll('{{BENCH_N}}', bn).replaceAll('{{TASKS_N}}', tn);
fs.writeFileSync(path.join(d, 'cover.svg'), svg);
// Render at 2x density, then downsample, so text stays sharp in 1200x630.
sharp(Buffer.from(svg), { density: 144 }).resize(1200, 630).png().toFile(path.join(d, 'cover.png'))
  .then(() => sharp(Buffer.from(svg), { density: 144 }).png().toFile(path.join(d, 'cover@2x.png')))
  .then(() => console.log('ok', v));
