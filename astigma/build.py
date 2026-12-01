"""Astigma: an English typeface showing letters the way one (fictional)
patient with compound myopic astigmatism sees a sign across a room.

Each glyph of a sharp source font is rasterised and convolved with the
patient's point-spread function (PSF); the resulting light-density map is
traced back into outlines.  The PSF comes from patient.json by geometric
optics:

  refraction        sphere S, cylinder C x axis A (minus-cyl, TABO).  The
                    meridian at A has error S, the one at A+90 has S+C.
  object distance   an object at d metres arrives with vergence 1/d; the
                    excess power of meridian i is  -R_i - 1/d + Acc,  and the
                    eye accommodates (0..Hofstetter minimum amplitude) only
                    if that brings the circle of least confusion closer.
  blur              the blur patch spans  pupil * |excess_i|  radians along
                    meridian i, so a defocused point becomes an ellipse:
                    the pupil, projected and scaled per meridian.
  pupil apodisation Stiles-Crawford effect: light entering at r mm from the
                    pupil centre counts 10^(-rho r^2), so the ellipse is
                    brighter in the middle than at its rim.
  diffraction       a Gaussian of sigma 0.42 lambda / pupil.
  ghost (stylised)  a faint shifted copy of the ellipse, from patient.json's
                    "ghost" entry.  Regular astigmatism does not double the
                    image; this stands in for the mild higher-order
                    aberrations most eyes also have.
  letter size       blur angles are divided by the angle 1 em subtends at
                    the viewing distance; the font is exact only for that
                    scene (a different size or distance blurs differently).

The PSF is drawn in the patient's own view: TABO angles are measured
counter-clockwise as the examiner faces the patient, so from the patient's
side an angle theta appears at 180 - theta.

Outputs (in ./fonts):
  Astigma-Physical.ttf  colour font; opacity reproduces the real luminance
                        loss (1 - contrast * density, sRGB-encoded over white)
  Astigma-Soft.ttf      colour font; same layers with contrast boosted so the
                        silhouettes read dark (a display choice, not optics)
  Astigma-Solid.ttf     single threshold of the density map, no colour tables
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from scipy.signal import fftconvolve
from skimage.measure import approximate_polygon, find_contours, points_in_poly

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.timeTools import timestampNow
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
SRC_FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

UPM = 1000
S = 400                    # raster pixels per em
PAD = int(0.42 * S)        # room for the blur to spread
ASC_PX = int(0.95 * S)     # frame: ascender height above baseline
DESC_PX = int(0.30 * S)    # frame: descender depth below baseline

CHARS = [chr(c) for c in range(0x20, 0x7F)]

GLYPH_NAMES = {
    " ": "space", "!": "exclam", '"': "quotedbl", "#": "numbersign",
    "$": "dollar", "%": "percent", "&": "ampersand", "'": "quotesingle",
    "(": "parenleft", ")": "parenright", "*": "asterisk", "+": "plus",
    ",": "comma", "-": "hyphen", ".": "period", "/": "slash",
    "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four",
    "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
    ":": "colon", ";": "semicolon", "<": "less", "=": "equal",
    ">": "greater", "?": "question", "@": "at", "[": "bracketleft",
    "\\": "backslash", "]": "bracketright", "^": "asciicircum",
    "_": "underscore", "`": "grave", "{": "braceleft", "|": "bar",
    "}": "braceright", "~": "asciitilde",
}


def glyph_name(ch):
    return GLYPH_NAMES.get(ch, ch)


# --------------------------------------------------------------------------
# optics
# --------------------------------------------------------------------------

def patient_optics(p):
    """Blur ellipse of the patient's eye, in em of the viewed letters."""
    rx = p["refraction"]
    R_a = rx["sphere_D"]                       # meridian at the axis
    R_b = rx["sphere_D"] + rx["cylinder_D"]    # meridian 90 deg away
    axis = rx["axis_deg"]
    pupil_m = p["pupil_mm"] / 1000
    v = p["viewing"]
    V = 1.0 / v["distance_m"]
    em_rad = (v["em_height_cm"] / 100) / v["distance_m"]

    amp = max(0.0, 15 - 0.25 * p["age"])       # Hofstetter minimum amplitude
    acc = min(max(V + (R_a + R_b) / 2, 0.0), amp)
    ex_a = -R_a - V + acc
    ex_b = -R_b - V + acc

    semi_a = pupil_m * abs(ex_a) / 2 / em_rad  # along meridian `axis`
    semi_b = pupil_m * abs(ex_b) / 2 / em_rad  # along meridian `axis + 90`
    if semi_a >= semi_b:
        long_semi, short_semi, long_tabo = semi_a, semi_b, axis
    else:
        long_semi, short_semi, long_tabo = semi_b, semi_a, axis + 90
    long_view = (180 - long_tabo) % 180        # as the patient sees it

    lam = p["optics"]["wavelength_nm"] * 1e-9
    diff_sigma = 0.42 * lam / pupil_m / em_rad

    return {
        "vergence_D": V,
        "accommodation_D": acc,
        "excess_D": (ex_a, ex_b),
        "em_arcmin": math.degrees(em_rad) * 60,
        "blur_arcmin": tuple(math.degrees(pupil_m * abs(e)) * 60
                             for e in (ex_a, ex_b)),
        "long_semi_em": long_semi,
        "short_semi_em": short_semi,
        "long_angle_view_deg": long_view,
        "diffraction_sigma_em": diff_sigma,
        "pupil_mm": p["pupil_mm"],
        "sce_rho": p["optics"]["stiles_crawford_rho_per_mm2"],
        "contrast": v["target_contrast"],
    }


def make_psf(o, ghost=0.0, ghost_shift=0.0, ghost_angle=None):
    """PSF on the raster grid (pixels), normalised to sum 1.

    ghost / ghost_shift add a shifted copy of the ellipse.  This is NOT part
    of the regular-astigmatism model above; it is an optional stand-in for
    the doubling that irregular astigmatism or higher-order aberrations
    (keratoconus, coma, early cataract) produce.  ghost_shift is in em,
    ghost_angle in degrees in the patient's view (default: along the long
    blur axis).
    """
    a = max(o["long_semi_em"] * S, 0.5)
    b = max(o["short_semi_em"] * S, 0.5)
    g = ghost_shift * S
    sig = o["diffraction_sigma_em"] * S
    r = int(math.ceil(a + abs(g) + 4 * sig)) + 2
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
    y = -y                                     # image rows grow downward
    th = math.radians(o["long_angle_view_deg"])
    u = x * math.cos(th) + y * math.sin(th)
    w = -x * math.sin(th) + y * math.cos(th)
    rmax = o["pupil_mm"] / 2

    ga = math.radians((ghost_angle if ghost_angle is not None
                       else o["long_angle_view_deg"]) - o["long_angle_view_deg"])
    gu, gw = g * math.cos(ga), g * math.sin(ga)

    def ellipse(du, dw=0.0):
        q = np.sqrt(((u - du) / a) ** 2 + ((w - dw) / b) ** 2)  # 0..1 = pupil
        sce = 10 ** (-o["sce_rho"] * (q * rmax) ** 2)
        return np.where(q <= 1.0, sce, 0.0)

    e0 = ellipse(0.0)
    psf = (1 - ghost) * e0 / e0.sum()
    if ghost > 0:
        e1 = ellipse(gu, gw)
        psf += ghost * e1 / e1.sum()
    if sig > 0.3:
        psf = gaussian_filter(psf, sig)
    return psf / psf.sum()


def ghost_params(patient, o, args=None):
    """(energy, shift in em, angle in patient view) of the stylised ghost,
    from patient.json, overridden by --ghost / --ghost-shift / --ghost-angle."""
    g = dict(patient.get("ghost", {}))
    if args is not None:
        for key, val in (("energy", args.ghost),
                         ("shift_arcmin", args.ghost_shift),
                         ("angle_view_deg", args.ghost_angle)):
            if val is not None:
                g[key] = val
    energy = g.get("energy", 0.0)
    shift = g.get("shift_arcmin", 0.0) / o["em_arcmin"]
    angle = g.get("angle_view_deg", o["long_angle_view_deg"])
    return energy, shift, angle


def srgb_encode(lin):
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= 0.0031308, 12.92 * lin,
                    1.055 * lin ** (1 / 2.4) - 0.055)


# --------------------------------------------------------------------------
# raster -> outlines
# --------------------------------------------------------------------------

def render_glyph(font, ch, adv_px):
    w = int(math.ceil(adv_px)) + 2 * PAD
    h = ASC_PX + DESC_PX + 2 * PAD
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).text((PAD, PAD + ASC_PX), ch, font=font, fill=255,
                             anchor="ls")
    return np.asarray(img, dtype=float) / 255.0


def px_to_units(row, col):
    x = (col - PAD) * UPM / S
    y = (PAD + ASC_PX - row) * UPM / S
    return x, y


def signed_area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)


def trace(density, level, min_area_units=150.0, tol_px=1.2):
    """Contours of `density >= level`, as closed point lists in font units
    (y-up), oriented for TrueType: outer clockwise, holes counter-clockwise."""
    padded = np.pad(density, 1)
    contours = []
    for c in find_contours(padded, level):
        c = c - 1.0
        c = approximate_polygon(c, tolerance=tol_px)
        if len(c) > 1 and np.allclose(c[0], c[-1]):
            c = c[:-1]
        if len(c) < 4:
            continue
        pts = np.array([px_to_units(r, q) for r, q in c])
        if abs(signed_area(pts)) < min_area_units:
            continue
        contours.append(pts)
    out = []
    for i, pts in enumerate(contours):
        depth = sum(
            1 for j, other in enumerate(contours)
            if j != i and points_in_poly(pts[:1], other)[0]
        )
        clockwise = signed_area(pts) < 0
        if clockwise != (depth % 2 == 0):
            pts = pts[::-1]
        out.append(pts)
    return out


def contours_to_glyph(contours):
    pen = TTGlyphPen(None)
    for pts in contours:
        # every traced vertex becomes an off-curve point: TrueType implies an
        # on-curve point halfway between each pair, so the outline is a smooth
        # quadratic B-spline through the polygon, i.e. a soft blob.
        offs = [(int(round(x)), int(round(y))) for x, y in pts]
        pen.qCurveTo(*offs, None)
        pen.closePath()
    return pen.glyph()


def layer_alphas(opacities):
    """Per-layer alpha so that stacked layers composite to `opacities`."""
    alphas, prev = [], 0.0
    for o in opacities:
        o = max(o, prev)
        alphas.append(1 - (1 - o) / (1 - prev) if prev < 1 else 0.0)
        prev = o
    return alphas


# --------------------------------------------------------------------------
# font assembly
# --------------------------------------------------------------------------

def build(args):
    patient = json.loads(Path(args.patient).read_text())
    o = patient_optics(patient)
    print(f"patient {patient['id']}: {patient['refraction']['sphere_D']:+.2f}"
          f" {patient['refraction']['cylinder_D']:+.2f}"
          f" x {patient['refraction']['axis_deg']}, pupil {o['pupil_mm']} mm")
    print(f"  1 em = {o['em_arcmin']:.1f} arcmin at "
          f"{patient['viewing']['distance_m']} m, accommodation "
          f"{o['accommodation_D']:.2f} D")
    print(f"  excess power {o['excess_D'][0]:+.3f} / {o['excess_D'][1]:+.3f} D"
          f" -> blur {o['blur_arcmin'][0]:.1f} / {o['blur_arcmin'][1]:.1f}"
          f" arcmin")
    print(f"  blur ellipse semi-axes {o['long_semi_em']:.3f} x "
          f"{o['short_semi_em']:.3f} em, long axis at "
          f"{o['long_angle_view_deg']:.0f} deg (patient view), diffraction "
          f"sigma {o['diffraction_sigma_em']:.4f} em")
    ge, gs, ga = ghost_params(patient, o, args)
    if ge:
        print(f"  + stylised ghost: energy {ge}, {gs * o['em_arcmin']:.1f}"
              f" arcmin ({gs:.3f} em) toward {ga:.0f} deg"
              " (not part of regular astigmatism)")

    psf = make_psf(o, ge, gs, ga)

    src = TTFont(SRC_FONT)
    src_upm = src["head"].unitsPerEm
    src_cmap = src.getBestCmap()
    src_hmtx = src["hmtx"]
    pil_font = ImageFont.truetype(SRC_FONT, S)

    advances, densities = {}, {}
    for ch in CHARS:
        adv = int(round(src_hmtx[src_cmap[ord(ch)]][0] * UPM / src_upm))
        advances[ch] = adv
        if ch != " ":
            ink = render_glyph(pil_font, ch, adv * S / UPM)
            densities[ch] = fftconvolve(ink, psf, mode="same")
    dmax = max(d.max() for d in densities.values())
    print(f"  peak light density over all glyphs: {dmax:.3f}")

    # layer levels: n steps between lo and the brightest-glyph peak
    def levels(lo, hi, n):
        t = np.linspace(lo, hi, n)
        mids = np.append((t[:-1] + t[1:]) / 2, t[-1] + (t[1] - t[0]) / 2)
        return t, mids

    soft_t, soft_mid = levels(args.soft_lo, args.soft_hi, args.soft_count)
    soft_alpha = layer_alphas(
        np.minimum(args.soft_max, args.soft_gain * soft_mid))

    phys_t, phys_mid = levels(args.phys_lo, dmax * 0.97, args.phys_count)
    c = o["contrast"]
    phys_alpha = layer_alphas(1 - srgb_encode(1 - c * np.minimum(phys_mid,
                                                                  dmax)))

    variants = {
        "Solid": None,
        "Soft": (soft_t, soft_alpha, "soft"),
        "Physical": (phys_t, phys_alpha, "phys"),
    }

    base_glyphs, metrics, cmap = {}, {}, {}
    nd = TTGlyphPen(None)
    for box, cw in [([(50, 0), (50, 700), (450, 700), (450, 0)], True),
                    ([(100, 50), (100, 650), (400, 650), (400, 50)], False)]:
        box = box if cw else box[::-1]
        nd.moveTo(box[0])
        for pt in box[1:]:
            nd.lineTo(pt)
        nd.closePath()
    base_glyphs[".notdef"] = nd.glyph()
    metrics[".notdef"] = 500

    for ch in CHARS:
        name = glyph_name(ch)
        cmap[ord(ch)] = name
        metrics[name] = advances[ch]
        if ch == " ":
            base_glyphs[name] = TTGlyphPen(None).glyph()
            continue
        d = densities[ch]
        level = args.solid_level
        if d.max() < level:                 # tiny marks would vanish
            level = d.max() * 0.75
        base_glyphs[name] = contours_to_glyph(trace(d, level))

    r, g, b = (int(args.color.lstrip("#")[i:i + 2], 16) / 255
               for i in (0, 2, 4))
    out_dir = HERE / "fonts"
    out_dir.mkdir(exist_ok=True)

    for style, spec in variants.items():
        glyphs = dict(base_glyphs)
        order = list(base_glyphs)
        adv = dict(metrics)
        colr = {}
        if spec:
            thresholds, alphas, tag = spec
            for ch in CHARS[1:]:
                name = glyph_name(ch)
                layers = []
                for k, t in enumerate(thresholds):
                    lc = trace(densities[ch], t)
                    if not lc:
                        continue
                    lname = f"{name}.{tag}{k}"
                    glyphs[lname] = contours_to_glyph(lc)
                    adv[lname] = metrics[name]
                    order.append(lname)
                    layers.append((lname, k))
                if layers:
                    colr[name] = layers

        fb = FontBuilder(UPM, isTTF=True)
        fb.setupGlyphOrder(order)
        fb.setupCharacterMap(cmap)
        fb.setupGlyf(glyphs)
        glyf = fb.font["glyf"]
        hm = {}
        for n in order:
            gl = glyf[n]
            gl.recalcBounds(glyf)
            hm[n] = (adv[n], gl.xMin if gl.numberOfContours else 0)
        fb.setupHorizontalMetrics(hm)
        fb.setupHorizontalHeader(ascent=1100, descent=-400)
        fb.setupNameTable({
            "familyName": "Astigma",
            "styleName": style,
            "uniqueFontIdentifier": f"Astigma-{style}",
            "fullName": f"Astigma {style}",
            "psName": f"Astigma-{style}",
            "version": "Version 2.000",
            "copyright": "Outlines derived from Liberation Sans "
                         "(SIL Open Font License 1.1)",
            "licenseDescription": "SIL Open Font License 1.1",
            "description": f"Letters as patient {patient['id']} sees them: "
                           "compound myopic astigmatism, distance viewing.",
        })
        fb.setupOS2(sTypoAscender=1100, sTypoDescender=-400, sTypoLineGap=0,
                    usWinAscent=1400, usWinDescent=600, sxHeight=520,
                    sCapHeight=720, achVendID="NONE", fsType=0)
        fb.setupPost()
        fb.setupHead(unitsPerEm=UPM, created=timestampNow(),
                     modified=timestampNow())
        if spec:
            fb.font["CPAL"] = buildCPAL([[(r, g, b, float(a))
                                          for a in spec[1]]])
            fb.font["COLR"] = buildCOLR(colr, version=0)
        path = out_dir / f"Astigma-{style}.ttf"
        fb.save(path)
        fb.font.flavor = "woff2"
        fb.font.save(out_dir / f"Astigma-{style}.woff2")
        print("wrote", path.name, "+ woff2,", len(order), "glyphs")

    return o, psf


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--patient", default=str(HERE / "patient.json"),
                    help="patient file: refraction, pupil, viewing scene")
    ap.add_argument("--ghost", type=float, default=None,
                    help="stylised doubling (irregular astigmatism / higher-"
                         "order aberrations), energy 0..1; overrides "
                         "patient.json, 0 turns it off")
    ap.add_argument("--ghost-shift", type=float, default=None,
                    help="ghost offset, arcmin")
    ap.add_argument("--ghost-angle", type=float, default=None,
                    help="ghost direction, degrees in the patient's view")
    ap.add_argument("--solid-level", type=float, default=0.15,
                    help="density threshold for the solid outline")
    ap.add_argument("--soft-count", type=int, default=16)
    ap.add_argument("--soft-lo", type=float, default=0.02)
    ap.add_argument("--soft-hi", type=float, default=0.22)
    ap.add_argument("--soft-gain", type=float, default=3.8,
                    help="opacity per unit density (contrast boost)")
    ap.add_argument("--soft-max", type=float, default=0.86)
    ap.add_argument("--phys-count", type=int, default=16)
    ap.add_argument("--phys-lo", type=float, default=0.02)
    ap.add_argument("--color", default="#000000",
                    help="ink colour of the colour-font versions")
    build(ap.parse_args())


if __name__ == "__main__":
    main()
