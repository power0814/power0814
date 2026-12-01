"""Astigma: an English typeface that shows letters the way an eye with
astigmatism *and* low acuity (myopic defocus) sees them.

Each glyph of a sharp source font is rasterised, convolved with an optical
point-spread function (PSF), and the resulting light-density map is traced
back into outlines:

  defocus (myopia)   -> the PSF is a disc (circle of confusion), not a dot
  astigmatism        -> one meridian is more out of focus than the other,
                        so the disc stretches into an ellipse along an axis
  astigmatic ghost   -> a fainter, shifted second image (monocular diplopia)

Glyphs keep the source advance widths but their blur spills past the side
bearings, so neighbours in a word fuse into one word-shaped blob, which is
what makes running text unreadable while each letter still keeps a rough
silhouette (x-height blob, ascender bump, descender tail).

Outputs (in ./fonts):
  Astigma-Solid.ttf  one threshold of the density map; works everywhere
  Astigma-Soft.ttf   COLRv0 colour font: the same glyphs plus stacked
                     translucent layers at several density levels, so the
                     blur has a soft falloff (browsers, macOS, Windows)
"""

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
from scipy.signal import fftconvolve
from skimage.measure import approximate_polygon, find_contours, points_in_poly

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.misc.timeTools import timestampNow
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
SRC_FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

UPM = 1000
S = 400                    # raster pixels per em
PAD = int(0.32 * S)        # room for the blur to spread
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

def make_psf(defocus, astig, axis_deg, ghost, ghost_shift, soften):
    """Point-spread function of a myopic + astigmatic eye, in raster pixels.

    defocus      radius of the circle of confusion (em)
    astig        extra blur along the astigmatic axis (em)
    axis_deg     direction of the stretched meridian, degrees from horizontal
    ghost        relative energy of the shifted ghost image (0..1)
    ghost_shift  ghost offset along the axis (em)
    soften       gaussian sigma that rounds off the edge of the disc (em)
    """
    a = (defocus + astig) * S          # semi-axis along the axis
    b = defocus * S                    # semi-axis across it
    g = ghost_shift * S
    r = int(math.ceil(a + abs(g) + 3 * soften * S)) + 2
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(float)
    y = -y                             # image rows grow downward
    th = math.radians(axis_deg)
    u = x * math.cos(th) + y * math.sin(th)     # along axis
    v = -x * math.sin(th) + y * math.cos(th)    # across axis

    def ellipse(du):
        return (((u - du) / a) ** 2 + (v / b) ** 2 <= 1.0).astype(float)

    psf = (1 - ghost) * ellipse(0.0) / ellipse(0.0).sum()
    if ghost > 0:
        e = ellipse(g)
        psf += ghost * e / e.sum()
    if soften > 0:
        psf = gaussian_filter(psf, soften * S)
    return psf / psf.sum()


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
        want_clockwise = depth % 2 == 0
        if clockwise != want_clockwise:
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


# --------------------------------------------------------------------------
# font assembly
# --------------------------------------------------------------------------

def build(args):
    src = TTFont(SRC_FONT)
    src_upm = src["head"].unitsPerEm
    src_cmap = src.getBestCmap()
    src_hmtx = src["hmtx"]
    pil_font = ImageFont.truetype(SRC_FONT, S)

    psf = make_psf(args.defocus, args.astig, args.axis, args.ghost,
                   args.ghost_shift, args.soften)

    n = args.soft_count
    soft_levels = [args.soft_lo + (args.soft_hi - args.soft_lo) * k / (n - 1)
                   for k in range(n)]
    # opacity reached once the k-th layer is drawn is proportional to the
    # light density there (blurred text looks grey, not black); each layer's
    # alpha is chosen so the stack composites to that curve
    targets = [min(args.soft_max, args.soft_gain * t) for t in soft_levels]
    alphas, prev = [], 0.0
    for o in targets:
        alphas.append(1 - (1 - o) / (1 - prev))
        prev = o

    order = [".notdef"]
    glyphs = {}
    metrics = {}
    cmap = {}
    color_layers = {}

    nd = TTGlyphPen(None)
    for (x0, y0, x1, y1) in [(50, 0, 450, 700), (100, 50, 400, 650)]:
        cw = (x0, y0) == (50, 0)
        box = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
        if not cw:
            box = box[::-1]
        nd.moveTo(box[0])
        for p in box[1:]:
            nd.lineTo(p)
        nd.closePath()
    glyphs[".notdef"] = nd.glyph()
    metrics[".notdef"] = (500, 50)

    density_maps = {}
    for ch in CHARS:
        name = glyph_name(ch)
        gid = src_cmap[ord(ch)]
        adv_src = src_hmtx[gid][0]
        adv = int(round(adv_src * UPM / src_upm * args.tracking))
        adv_px = adv * S / UPM
        order.append(name)
        cmap[ord(ch)] = name
        if ch == " ":
            glyphs[name] = TTGlyphPen(None).glyph()
            metrics[name] = (adv, 0)
            continue
        ink = render_glyph(pil_font, ch, adv_px)
        # glyph origin is shifted by (tracking-1)/2 so letters stay centred
        if args.tracking != 1.0:
            shift = int(round((adv - adv_src * UPM / src_upm) / 2 * S / UPM))
            ink = np.roll(ink, shift, axis=1)
        density = fftconvolve(ink, psf, mode="same")
        density_maps[ch] = density

        level = args.solid_level
        peak = density.max()
        if peak < level:                   # tiny marks (. , ') would vanish
            level = peak * 0.75
        contours = trace(density, level)
        glyphs[name] = contours_to_glyph(contours)
        metrics[name] = (adv, 0)

        layers = []
        for k, t in enumerate(soft_levels):
            lc = trace(density, t)
            if not lc:
                continue
            lname = f"{name}.blur{k}"
            glyphs[lname] = contours_to_glyph(lc)
            metrics[lname] = (adv, 0)
            layers.append((lname, k))
        color_layers[name] = layers

    order += [n for n in glyphs if ".blur" in n]

    # left side bearings from the actual glyf bounds
    def finish(fb, family, style):
        glyf = fb.font["glyf"]
        hm = {}
        for n in order:
            g = glyf[n]
            g.recalcBounds(glyf)
            lsb = getattr(g, "xMin", 0) if g.numberOfContours else 0
            hm[n] = (metrics[n][0], lsb)
        fb.setupHorizontalMetrics(hm)
        fb.setupHorizontalHeader(ascent=1100, descent=-400)
        fb.setupNameTable({
            "familyName": family,
            "styleName": style,
            "uniqueFontIdentifier": f"{family}-{style}",
            "fullName": f"{family} {style}",
            "psName": f"{family.replace(' ', '')}-{style}",
            "version": "Version 1.000",
            "copyright": "Outlines derived from Liberation Sans "
                         "(SIL Open Font License 1.1)",
            "licenseDescription": "SIL Open Font License 1.1",
            "description": "Letters as seen with myopic defocus plus "
                           "astigmatism: silhouettes, not shapes.",
        })
        fb.setupOS2(sTypoAscender=1100, sTypoDescender=-400, sTypoLineGap=0,
                    usWinAscent=1300, usWinDescent=500, sxHeight=520,
                    sCapHeight=720, achVendID="NONE", fsType=0)
        fb.setupPost()
        fb.setupHead(unitsPerEm=UPM, created=timestampNow(),
                     modified=timestampNow())

    out_dir = HERE / "fonts"
    out_dir.mkdir(exist_ok=True)

    # --- Solid: only the base glyphs ------------------------------------
    solid_order = [n for n in order if ".blur" not in n]
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(solid_order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf({n: glyphs[n] for n in solid_order})
    order_backup = order
    order = solid_order
    finish(fb, "Astigma", "Solid")
    order = order_backup
    p = out_dir / "Astigma-Solid.ttf"
    fb.save(p)
    print("wrote", p)

    # --- Soft: base glyphs + COLR layers --------------------------------
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    finish(fb, "Astigma", "Soft")
    r, g, b = (int(args.color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    palette = [(r, g, b, float(a)) for a in alphas]
    fb.font["CPAL"] = buildCPAL([palette])
    fb.font["COLR"] = buildCOLR({k: v for k, v in color_layers.items() if v},
                                version=0)
    p = out_dir / "Astigma-Soft.ttf"
    fb.save(p)
    print("wrote", p)

    for f in ("Astigma-Solid", "Astigma-Soft"):
        t = TTFont(out_dir / f"{f}.ttf")
        t.flavor = "woff2"
        t.save(out_dir / f"{f}.woff2")
        print("wrote", out_dir / f"{f}.woff2")

    return density_maps, psf


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--defocus", type=float, default=0.13,
                    help="circle-of-confusion radius, em (myopia)")
    ap.add_argument("--astig", type=float, default=0.15,
                    help="extra blur along the astigmatic axis, em")
    ap.add_argument("--axis", type=float, default=15.0,
                    help="astigmatic axis, degrees from horizontal")
    ap.add_argument("--ghost", type=float, default=0.4,
                    help="energy of the ghost image (0..1)")
    ap.add_argument("--ghost-shift", type=float, default=0.17,
                    help="ghost offset along the axis, em")
    ap.add_argument("--soften", type=float, default=0.02,
                    help="gaussian softening of the PSF edge, em")
    ap.add_argument("--solid-level", type=float, default=0.17,
                    help="density threshold for the solid outline")
    ap.add_argument("--soft-count", type=int, default=16,
                    help="number of translucent layers in the soft version")
    ap.add_argument("--soft-lo", type=float, default=0.025,
                    help="density of the faintest soft layer")
    ap.add_argument("--soft-hi", type=float, default=0.24,
                    help="density of the darkest soft layer")
    ap.add_argument("--soft-gain", type=float, default=3.6,
                    help="opacity per unit density in the soft version")
    ap.add_argument("--soft-max", type=float, default=0.86,
                    help="maximum opacity of the soft version")
    ap.add_argument("--color", default="#000000",
                    help="ink colour of the soft (colour-font) version")
    ap.add_argument("--tracking", type=float, default=1.0,
                    help="advance-width multiplier")
    build(ap.parse_args())


if __name__ == "__main__":
    main()
