// Render specimen PNGs of the built fonts in headless Chromium.
// usage: node preview.js [out.png]
const { chromium } = require('playwright');
const path = require('path');
const fonts = path.join(__dirname, 'fonts');
const out = process.argv[2] || path.join(__dirname, 'renders', 'specimen.png');
const html = `<!doctype html><meta charset=utf-8><style>
@font-face{font-family:Solid;src:url(file://${fonts}/Astigma-Solid.ttf)}
@font-face{font-family:Soft;src:url(file://${fonts}/Astigma-Soft.ttf)}
body{margin:0;padding:40px 48px;background:#f4f1ea;color:#111;width:1100px;font-family:sans-serif}
.l{font:13px/1 sans-serif;color:#777;margin:26px 0 8px;letter-spacing:.05em;text-transform:uppercase}
.s{font-family:Solid}.f{font-family:Soft}.r{font-family:'Liberation Sans'}
.big{font-size:64px;line-height:1.25}.mid{font-size:36px;line-height:1.35}
</style><body>
<div class=l>Original (Liberation Sans)</div>
<div class="r mid">The quick brown fox jumps over the lazy dog.</div>
<div class=l>Astigma Soft</div>
<div class="f mid">The quick brown fox jumps over the lazy dog.</div>
<div class=l>Astigma Solid</div>
<div class="s mid">The quick brown fox jumps over the lazy dog.</div>
<div class=l>Soft · paragraph</div>
<div class=f style="font-size:22px;line-height:1.5;width:900px">It was a bright cold day in April, and the clocks were striking thirteen. Nobody could tell which letters were which, only where the words began and ended.</div>
<div class=l>Soft · alphabet</div>
<div class="f big">abcdefghijklm<br>nopqrstuvwxyz<br>ABCDEFGHIJKLM<br>NOPQRSTUVWXYZ</div>
<div class=l>Solid · alphabet</div>
<div class="s big">abcdefghijklm nopqrstuvwxyz</div>
</body>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 1 });
  const fs = require('fs'); const tmp = path.join(__dirname, 'renders', '.preview.html');
  fs.writeFileSync(tmp, html); await p.goto('file://' + tmp);
  p.on('console', m => console.log(m.text()));
  await p.evaluate(() => document.fonts.ready);
  console.log(await p.evaluate(() => [...document.fonts].map(f => f.family + ':' + f.status).join(' ')));
  fs.unlinkSync(tmp);
  await p.screenshot({ path: out, fullPage: true });
  await b.close();
  console.log('wrote', out);
})();
