"""Figure: how each optical effect in build.py degrades a word."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import fftconvolve

import build

S = build.S
WORD = "lazy dog"
font = ImageFont.truetype(build.SRC_FONT, S)

w, h = int(font.getlength(WORD)) + 2 * build.PAD, build.ASC_PX + build.DESC_PX + 2 * build.PAD
img = Image.new("L", (w, h), 0)
ImageDraw.Draw(img).text((build.PAD, build.PAD + build.ASC_PX), WORD, font=font, fill=255, anchor="ls")
ink = np.asarray(img, float) / 255

d, a, ax, g, gs, so = 0.13, 0.15, 15.0, 0.4, 0.17, 0.02
steps = [
    ("1. sharp", None),
    ("2. myopia: defocus disc", build.make_psf(d, 0, ax, 0, 0, so)),
    ("3. + astigmatism: disc stretched along 15 deg", build.make_psf(d, a, ax, 0, 0, so)),
    ("4. + astigmatic ghost (double image)", build.make_psf(d, a, ax, g, gs, so)),
]
rows = []
label_font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 46)
for label, psf in steps:
    dens = ink if psf is None else fftconvolve(ink, psf, mode="same")
    tone = np.clip(dens * 3.6, 0, 0.86) if psf is not None else dens
    im = Image.fromarray((255 - tone * 230).astype(np.uint8))
    # PSF inset
    canvas = Image.new("L", (w + 420, h + 70), 255)
    canvas.paste(im, (0, 70))
    if psf is not None:
        p = psf / psf.max()
        pi = Image.fromarray((255 - p * 255).astype(np.uint8)).resize((300, 300))
        canvas.paste(pi, (w + 60, 70 + (h - 300) // 2))
    ImageDraw.Draw(canvas).text((build.PAD, 10), label, font=label_font, fill=90)
    rows.append(canvas)
out = Image.new("L", (rows[0].width, sum(r.height for r in rows)), 255)
y = 0
for r in rows:
    out.paste(r, (0, y)); y += r.height
out = out.resize((out.width // 3, out.height // 3), Image.LANCZOS)
out.save(build.HERE / "renders" / "optics.png")
print("wrote renders/optics.png")
