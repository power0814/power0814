// Render specimen PNGs of the built fonts in headless Chromium.
// usage: node preview.js [out.png]
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const fonts = path.join(__dirname, 'fonts');
const out = process.argv[2] || path.join(__dirname, 'renders', 'specimen.png');

const pangram = 'The quick brown fox jumps over the lazy dog.';
const para = 'It was a bright cold day in April, and the clocks were striking ' +
  'thirteen. Nobody could tell which letters were which, only where the words ' +
  'began and ended.';
const styles = ['Physical', 'Soft', 'Solid'];
const face = s => `@font-face{font-family:${s};src:url(file://${fonts}/Astigma-${s}.ttf)}`;

const html = `<!doctype html><meta charset=utf-8><style>
${styles.map(face).join('\n')}
body{margin:0;padding:36px 48px 48px;background:#fff;color:#111;width:1100px;font-family:'Liberation Sans',sans-serif}
.l{font-size:13px;color:#777;margin:26px 0 8px;letter-spacing:.05em;text-transform:uppercase}
.l b{color:#333;font-weight:600}
.mid{font-size:36px;line-height:1.4}.p{font-size:22px;line-height:1.55;width:900px}
.big{font-size:60px;line-height:1.3}
</style><body>
<div class=l><b>Original</b> · Liberation Sans</div>
<div class=mid>${pangram}</div>
<div class=l><b>Physical</b> · 실제 대비 (6 m, 가상 환자 SIM-0001)</div>
<div class=mid style="font-family:Physical">${pangram}</div>
<div class=l><b>Soft</b> · 대비 강조</div>
<div class=mid style="font-family:Soft">${pangram}</div>
<div class=l><b>Solid</b> · 경계 한 단계</div>
<div class=mid style="font-family:Solid">${pangram}</div>
<div class=l><b>Physical</b> · paragraph</div>
<div class=p style="font-family:Physical">${para}</div>
<div class=l><b>Soft</b> · paragraph</div>
<div class=p style="font-family:Soft">${para}</div>
<div class=l><b>Physical</b> · alphabet</div>
<div class=big style="font-family:Physical">abcdefghijklm<br>nopqrstuvwxyz</div>
<div class=l><b>Soft</b> · alphabet</div>
<div class=big style="font-family:Soft">abcdefghijklm<br>NOPQRSTUVWXYZ</div>
</body>`;

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 1 });
  const tmp = path.join(__dirname, 'renders', '.preview.html');
  fs.writeFileSync(tmp, html);
  await p.goto('file://' + tmp);
  await p.evaluate(() => document.fonts.ready);
  console.log(await p.evaluate(() => [...document.fonts].map(f => f.family + ':' + f.status).join(' ')));
  fs.unlinkSync(tmp);
  await p.screenshot({ path: out, fullPage: true });
  await b.close();
  console.log('wrote', out);
})();
