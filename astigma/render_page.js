// Render a text file as one book page in an Astigma font.
// usage: node render_page.js page.txt [Physical|Soft|Solid] [out.png] [footer]
// Lines are kept as written (no rewrapping).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const [src, style = 'Physical', outArg, footer = ''] = process.argv.slice(2);
if (!src) { console.error('usage: node render_page.js page.txt [style] [out.png] [footer]'); process.exit(1); }
const out = outArg || path.join(__dirname, 'renders', `page-${style.toLowerCase()}.png`);
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const text = esc(fs.readFileSync(src, 'utf8').replace(/\s+$/, ''));
const html = `<!doctype html><meta charset=utf-8><style>
@font-face{font-family:A;src:url(file://${path.join(__dirname, 'fonts', `Astigma-${style}.ttf`)})}
body{margin:0;background:#d8d2c4;display:flex;justify-content:center;padding:40px}
.page{background:#fbf8f1;padding:70px 64px 56px;box-shadow:0 2px 14px rgba(0,0,0,.18);font-family:A;color:#111}
pre{margin:0;font:inherit;font-size:15px;line-height:1.62;white-space:pre}
.f{font-size:13px;text-align:center;margin-top:30px}
</style><div class=page><pre>${text}</pre><div class=f>${esc(footer)}</div></div>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 900, height: 1000 }, deviceScaleFactor: 2 });
  const tmp = path.join(__dirname, 'renders', '.page.html');
  fs.writeFileSync(tmp, html);
  await p.goto('file://' + tmp);
  await p.evaluate(() => document.fonts.ready);
  const box = await p.$('body');
  await box.screenshot({ path: out });
  fs.unlinkSync(tmp);
  await b.close();
  console.log('wrote', out);
})();
