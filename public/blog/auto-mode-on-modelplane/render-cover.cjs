// Usage: node public/blog/auto-mode-on-modelplane/render-cover.cjs "41%"
const fs = require('fs'), path = require('path'), sharp = require('sharp');
const d = __dirname, v = process.argv[2] || 'NN%';
const svg = fs.readFileSync(path.join(d, 'cover.svg.tmpl'), 'utf8').replaceAll('{{SAVINGS}}', v);
fs.writeFileSync(path.join(d, 'cover.svg'), svg);
// Render at 2x density, then downsample, so text stays sharp in 1200x630.
sharp(Buffer.from(svg), { density: 144 }).resize(1200, 630).png().toFile(path.join(d, 'cover.png'))
  .then(() => sharp(Buffer.from(svg), { density: 144 }).png().toFile(path.join(d, 'cover@2x.png')))
  .then(() => console.log('ok', v));
