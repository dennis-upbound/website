/* eslint-disable @typescript-eslint/no-require-imports */
// Usage: node public/blog/auto-mode-on-modelplane/render-cover.cjs BENCH RANDOM BENCH_N
// BENCH and RANDOM are the best decision model's and random routing's saving vs always strong
// at a regression rate under 10%, from bench/auto-mode/results. e.g. render-cover.cjs 31% 12% 1,598
const fs = require('fs'), path = require('path'), sharp = require('sharp');
const d = __dirname, [b = 'NN%', t = 'MM%', bn = 'N'] = process.argv.slice(2), v = b;
const svg = fs.readFileSync(path.join(d, 'cover.svg.tmpl'), 'utf8').replaceAll('{{BENCH}}', b).replaceAll('{{RANDOM}}', t).replaceAll('{{BENCH_N}}', bn);
fs.writeFileSync(path.join(d, 'cover.svg'), svg);
// Render at 2x density, then downsample, so text stays sharp in 1200x630.
sharp(Buffer.from(svg), { density: 144 }).resize(1200, 630).png().toFile(path.join(d, 'cover.png'))
  .then(() => sharp(Buffer.from(svg), { density: 144 }).png().toFile(path.join(d, 'cover@2x.png')))
  .then(() => console.log('ok', v));
