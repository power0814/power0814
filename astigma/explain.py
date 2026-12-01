"""Figure: how the patient's optics degrade a word, step by step."""
import copy
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import fftconvolve

import build

S = build.S
WORD = "lazy dog"
patient = json.loads((build.HERE / "patient.json").read_text())
font = ImageFont.truetype(build.SRC_FONT, S)

w = int(font.getlength(WORD)) + 2 * build.PAD
h = build.ASC_PX + build.DESC_PX + 2 * build.PAD
img = Image.new("L", (w, h), 0)
ImageDraw.Draw(img).text((build.PAD, build.PAD + build.ASC_PX), WORD,
                         font=font, fill=255, anchor="ls")
ink = np.asarray(img, float) / 255

sphere_only = copy.deepcopy(patient)
sphere_only["refraction"]["cylinder_D"] = 0.0
full = build.patient_optics(patient)
sph = build.patient_optics(sphere_only)
c = full["contrast"]
gh = build.ghost_params(patient, full)
rx = patient["refraction"]


def physical(d):
    return build.srgb_encode(1 - c * d)


def soft(d):
    return 1 - np.minimum(0.86, 3.8 * d)


steps = [
    ("1. sharp", None, lambda d: 1 - c * d),
    (f"2. sphere only {rx['sphere_D']:+.2f} D at "
     f"{patient['viewing']['distance_m']:.0f} m: defocus disc (physical contrast)",
     build.make_psf(sph), physical),
    (f"3. + cylinder {rx['cylinder_D']:+.2f} x {rx['axis_deg']}: "
     "disc stretched to an ellipse (physical contrast)",
     build.make_psf(full), physical),
    (f"4. + faint ghost {gh[0]:.0%}, {gh[1] * full['em_arcmin']:.0f}' up "
     "(stylised, not regular astigmatism)", build.make_psf(full, *gh), physical),
    ("5. same blur, contrast boosted for display (Soft)",
     build.make_psf(full, *gh), soft),
]
label_font = ImageFont.truetype(build.SRC_FONT, 44)
rows = []
for label, psf, tone in steps:
    dens = ink if psf is None else fftconvolve(ink, psf, mode="same")
    im = Image.fromarray(np.round(np.clip(tone(dens), 0, 1) * 255).astype(np.uint8))
    canvas = Image.new("L", (w + 420, h + 60), 255)
    canvas.paste(im, (0, 60))
    if psf is not None:
        p = psf / psf.max()
        side = psf.shape[0]
        pi = Image.fromarray((255 - p * 255).astype(np.uint8))
        scale = 300 / max(side, 1)
        pi = pi.resize((int(side * scale), int(side * scale)))
        canvas.paste(pi, (w + 60, 60 + (h - pi.height) // 2))
    ImageDraw.Draw(canvas).text((build.PAD, 6), label, font=label_font, fill=70)
    rows.append(canvas)

out = Image.new("L", (rows[0].width, sum(r.height for r in rows)), 255)
y = 0
for r in rows:
    out.paste(r, (0, y))
    y += r.height
out = out.resize((out.width // 3, out.height // 3), Image.LANCZOS)
out.save(build.HERE / "renders" / "optics.png")
print("wrote renders/optics.png")
