#!/usr/bin/env python3
"""Generate a vector (SVG) recreation of the SHASHA Roller Meal 10kg bag.

All text is converted to outlines (paths) so the file is printer-ready and
does not depend on installed fonts. Units are millimetres: the 400 x 550 mm bag sits
on a 460 x 683 mm sheet with dimension lines and the Safpack info table.
Run:  python3 build_svg.py   -> writes shasha_roller_meal_10kg.svg
"""
import math
import numpy as np
import os

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.misc.transform import Transform
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.join(HERE, "fonts")

# ---------------------------------------------------------------- palette
# Every printed ink is a Pantone Solid Coated colour. Hex values are the on-screen
# simulations of those Pantones; the printer mixes to the Pantone number.
PANTONES = [  # (name, hex, used for)
    ("PAN 299 C", "#00A3DD", "top band, logo oval"),
    ("PAN 2756 C", "#332875", "main panel, small print, barcode"),
    ("PAN 1925 C", "#E00747", "SHASHA, 10kg"),
    ("PAN 298 C", "#51B5E0", "FOOD FOR CHAMPIONS"),
]
CYAN, NAVY, RED, SKY = (h for _, h, _ in PANTONES)
WHITE = "#FFFFFF"     # white = bag fabric showing through (no ink)
BAG = "#F5F4EF"       # woven polypropylene white (non-printing)

W, H = 400, 550       # bag size, mm
ART = (48, 90, 352, 525)  # printed artwork area x0, y0, x1, y1 (mm)


# ---------------------------------------------------------------- fonts
class Font:
    def __init__(self, path):
        self.f = TTFont(path)
        self.gs = self.f.getGlyphSet()
        self.cmap = self.f.getBestCmap()
        self.upm = self.f["head"].unitsPerEm
        self.hmtx = self.f["hmtx"]
        os2 = self.f["OS/2"]
        self.cap = getattr(os2, "sCapHeight", 0) or self._bbox_h("H")

    def _bbox_h(self, ch):
        from fontTools.pens.boundsPen import BoundsPen
        bp = BoundsPen(self.gs)
        self.gs[self.cmap[ord(ch)]].draw(bp)
        return bp.bounds[3]

    def gname(self, ch):
        return self.cmap.get(ord(ch), ".notdef")

    def adv(self, ch):
        return self.hmtx[self.gname(ch)][0]

    def width(self, text, tracking=0):
        return sum(self.adv(c) for c in text) + tracking * self.upm * (len(text) - 1)

    def glyph(self, ch, t):
        pen = SVGPathPen(self.gs)
        self.gs[self.gname(ch)].draw(TransformPen(pen, t))
        return pen.getCommands()


ALFA = Font(os.path.join(FD, "AlfaSlabOne-Regular.ttf"))
ARVO = Font(os.path.join(FD, "Arvo-Bold.ttf"))
ARCH = Font(os.path.join(FD, "ArchivoBlack-Regular.ttf"))
ANTON = Font(os.path.join(FD, "Anton-Regular.ttf"))
MONO = Font("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
SANS = Font(os.path.join(FD, "LiberationSans-Regular.ttf"))     # Arial-metric, for the info sheet
STAMP = Font(os.path.join(FD, "LiberationMono-Bold.ttf"))       # typewriter face for the SAFPACK stamp


def text_d(font, text, x, y, cap, width=None, anchor="middle", tracking=0.0):
    """Path data for `text` with baseline y and cap height `cap` (mm).
    If width is given the text is stretched/condensed horizontally to fit."""
    s = cap / font.cap
    nat = font.width(text, tracking) * s
    sx = (width / nat) if width else 1.0
    tw = nat * sx
    x0 = {"middle": x - tw / 2, "start": x, "end": x - tw}[anchor]
    d, cx = [], 0.0
    for ch in text:
        t = Transform().translate(x0 + cx * s * sx, y).scale(s * sx, -s)
        d.append(font.glyph(ch, t))
        cx += font.adv(ch) + tracking * font.upm
    return " ".join(d)


def arc_text_d(font, text, cx, cy, r, cap, top=True, tracking=0.0):
    """Text on a circle. top=True: along the top of the circle (frown);
    top=False: along the bottom (smile). Baseline radius r."""
    s = cap / font.cap
    total = font.width(text, tracking) * s
    span = total / r
    ang = -span / 2
    d = []
    for ch in text:
        a = font.adv(ch) * s
        mid = ang + (a / 2) / r
        if top:
            px, py, rot = cx + r * math.sin(mid), cy - r * math.cos(mid), mid
        else:
            px, py, rot = cx + r * math.sin(mid), cy + r * math.cos(mid), -mid
        t = Transform().translate(px, py).rotate(rot).translate(-a / 2, 0).scale(s, -s)
        d.append(font.glyph(ch, t))
        ang += (a + tracking * font.upm * s) / r
    return " ".join(d)


def outlined(d, fill, stroke=WHITE, sw=2.0, extra=""):
    """Stroke copy underneath + fill copy on top (works in every editor)."""
    return (f'<path d="{d}" fill="{stroke}" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linejoin="round"{extra}/>\n'
            f'<path d="{d}" fill="{fill}"{extra}/>')


# ---------------------------------------------------------------- EAN-13
L = ["0001101", "0011001", "0010011", "0111101", "0100011",
     "0110001", "0101111", "0111011", "0110111", "0001011"]
G = ["0100111", "0110011", "0011011", "0100001", "0011101",
     "0111001", "0000101", "0010001", "0001001", "0010111"]
R = ["1110010", "1100110", "1101100", "1000010", "1011100",
     "1001110", "1010000", "1000100", "1001000", "1110100"]
PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean13(code):
    digits = [int(c) for c in code]
    chk = (10 - (sum(digits[0:12:2]) + 3 * sum(digits[1:12:2])) % 10) % 10
    assert chk == digits[12], f"bad check digit, expected {chk}"
    bits, guard = "101", [True] * 3
    for i, dgt in enumerate(digits[1:7]):
        p = PARITY[digits[0]][i]
        bits += (L if p == "L" else G)[dgt]
        guard += [False] * 7
    bits += "01010"
    guard += [True] * 5
    for dgt in digits[7:]:
        bits += R[dgt]
        guard += [False] * 7
    bits += "101"
    guard += [True] * 3
    return bits, guard


def barcode(x, y):
    code = "6514530027948"
    m = 0.66                    # module width (mm)
    bw, bh = 95 * m + 20 * m, 34
    out = [f'<g id="barcode">',
           f'<rect x="{x}" y="{y}" width="{bw:.2f}" height="{bh}" fill="{WHITE}" '
           f'stroke="{NAVY}" stroke-width="1.1"/>']
    bx, by = x + 12 * m, y + 3.2
    bits, guard = ean13(code)
    i = 0
    while i < len(bits):
        if bits[i] == "1":
            j = i
            while j < len(bits) and bits[j] == "1" and guard[j] == guard[i]:
                j += 1
            hgt = 25.5 if guard[i] else 22.5
            out.append(f'<rect x="{bx + i * m:.3f}" y="{by}" width="{(j - i) * m:.3f}" '
                       f'height="{hgt}" fill="{NAVY}"/>')
            i = j
        else:
            i += 1
    ty = by + 28.6
    dd = [text_d(MONO, code[0], bx - 4.0, ty, 4.2, anchor="middle")]
    for k, c in enumerate(code[1:7]):
        dd.append(text_d(MONO, c, bx + (3 + 7 * k + 3.5) * m, ty, 4.2))
    for k, c in enumerate(code[7:]):
        dd.append(text_d(MONO, c, bx + (50 + 7 * k + 3.5) * m, ty, 4.2))
    out.append(f'<path d="{" ".join(dd)}" fill="{NAVY}"/>')
    out.append("</g>")
    return "\n".join(out)


# ---------------------------------------------------------------- logo
# Central Premium Grain Milling Millers logo, redrawn from the close-up photo.
# Drawn in absolute bag coordinates for an oval centred at (200, 171);
# logo(cx, cy) shifts it anywhere.
DJB = Font("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def star(cx, cy, ro, ri, n=5, rot=-90):
    pts = []
    for k in range(n * 2):
        r = ro if k % 2 == 0 else ri
        a = math.radians(rot + k * 180 / n)
        pts.append(f"{cx + r * math.cos(a):.2f},{cy + r * math.sin(a):.2f}")
    return " ".join(pts)


def _spear(x, y, ang_deg):
    """Spear/arrow head on a stack of beads, attached to a frame corner."""
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    out = []
    for d, r in ((1.6, 1.45), (4.1, 1.25), (6.2, 0.95)):
        out.append(f'<circle cx="{x + ux * d:.2f}" cy="{y + uy * d:.2f}" r="{r}" fill="{WHITE}"/>')
    b0, b1, wmax = 7.2, 17.5, 1.9
    bx, by = x + ux * b0, y + uy * b0
    tx, ty = x + ux * b1, y + uy * b1
    m = b0 + (b1 - b0) * 0.42
    mx, my = x + ux * m, y + uy * m
    out.append(
        f'<path d="M{bx:.2f},{by:.2f} '
        f'Q{mx + px * wmax * 2:.2f},{my + py * wmax * 2:.2f} {tx:.2f},{ty:.2f} '
        f'Q{mx - px * wmax * 2:.2f},{my - py * wmax * 2:.2f} {bx:.2f},{by:.2f} Z" fill="{WHITE}"/>')
    # thin rib down the blade (cyan)
    out.append(f'<line x1="{bx + ux * 1.5:.2f}" y1="{by + uy * 1.5:.2f}" x2="{tx - ux * 2:.2f}" '
               f'y2="{ty - uy * 2:.2f}" stroke="{CYAN}" stroke-width="0.35"/>')
    return "".join(out)


def _wheat_ear(bx, by, tx, ty, n=6):
    ang = math.degrees(math.atan2(tx - bx, -(ty - by)))  # rotation from "up"
    L = math.hypot(tx - bx, ty - by)
    g = [f'<g transform="translate({bx} {by}) rotate({ang:.2f})" fill="{WHITE}">']
    for k in range(n):
        yy = -1.2 - k * (L - 2.4) / n
        s = 1.0 - k * 0.06
        for side in (-1, 1):
            g.append(f'<ellipse cx="{side * 1.15 * s:.2f}" cy="{yy:.2f}" rx="{0.85 * s:.2f}" '
                     f'ry="{1.55 * s:.2f}" transform="rotate({side * 30} {side * 1.15 * s:.2f} {yy:.2f})"/>')
    g.append(f'<ellipse cx="0" cy="{-L + 0.6:.2f}" rx="0.7" ry="1.5"/>')
    g.append(f'<line x1="0" y1="0" x2="0" y2="{-L + 1:.2f}" stroke="{WHITE}" stroke-width="0.45"/>')
    g.append('</g>')
    return "".join(g)


def _maize():
    # local coords: base at origin, tip at (0,-26); rotated to lean up-left
    g = [f'<g transform="translate(258 188) rotate(-37) scale(0.82)">']
    # outer husk streaks (left)
    g.append(f'<path d="M-1.2,1 C-10,-4 -13.5,-17 -12.5,-30 C-11,-18 -7.8,-8 0,-0.5 Z" fill="{WHITE}"/>')
    g.append(f'<path d="M-0.6,0.4 C-6.6,-5 -8.6,-15 -7.4,-27 C-5.8,-17 -4.4,-9 0.8,-1.6 Z" fill="{WHITE}"/>')
    # right husk with the notch at the base
    g.append(f'<path d="M0.8,0.6 C7.5,-0.8 9.6,-6 8.4,-12.5 C7.2,-8.5 5.4,-6.6 3.2,-6.2 '
             f'C5.2,-4.6 4.4,-2.4 0.8,-2.2 Z" fill="{WHITE}"/>')
    # stalk stub
    g.append(f'<path d="M-0.9,0 L0.9,0 L1.4,4.5 L-0.6,4.8 Z" fill="{WHITE}"/>')
    # kernels
    for row in range(12):
        yy = -3.2 - row * 1.95
        half = 4.1 * math.sqrt(max(0.0, 1 - ((yy + 13.5) / 13.2) ** 2))
        n = 4 if half > 3.4 else (3 if half > 2.2 else 2)
        for c in range(n):
            xx = -half + 1.0 + c * (2 * half - 2.0) / max(1, n - 1)
            g.append(f'<ellipse cx="{xx:.2f}" cy="{yy:.2f}" rx="0.72" ry="0.82" fill="{WHITE}"/>')
    g.append('</g>')
    return "".join(g)


def _scroll(cx, cy, w, h):
    """Symmetric flourish: centre bead with curling scrolls either side."""
    out = [f'<g fill="none" stroke="{WHITE}" stroke-width="0.5" stroke-linecap="round">']
    for s in (-1, 1):
        out.append(f'<path d="M{cx + s * 1.6:.2f},{cy:.2f} '
                   f'C{cx + s * w * 0.25:.2f},{cy - h * 0.9:.2f} {cx + s * w * 0.4:.2f},{cy + h * 0.9:.2f} '
                   f'{cx + s * w * 0.5:.2f},{cy:.2f}"/>')
        out.append(f'<circle cx="{cx + s * w * 0.5 - s * 0.7:.2f}" cy="{cy - 0.5:.2f}" r="0.6"/>')
    out.append('</g>')
    out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="1.3" ry="1.0" fill="none" stroke="{WHITE}" stroke-width="0.5"/>'
               f'<circle cx="{cx}" cy="{cy}" r="0.45" fill="{WHITE}"/>')
    return "".join(out)


def _crest(cx, cy):
    """Ornament sitting on the frame's top edge: o-(O)-o with end curls."""
    out = [f'<g stroke="{WHITE}" fill="none" stroke-width="0.55" stroke-linecap="round">',
           f'<line x1="{cx - 11}" y1="{cy}" x2="{cx + 11}" y2="{cy}"/>',
           f'<ellipse cx="{cx}" cy="{cy}" rx="1.6" ry="2.1" fill="{CYAN}"/>',
           f'<circle cx="{cx - 4.3}" cy="{cy}" r="1.0" fill="{CYAN}"/>',
           f'<circle cx="{cx + 4.3}" cy="{cy}" r="1.0" fill="{CYAN}"/>',
           f'<path d="M{cx - 11},{cy} q-1.2,-1.6 0.3,-1.9"/>',
           f'<path d="M{cx + 11},{cy} q1.2,-1.6 -0.3,-1.9"/>',
           '</g>',
           f'<circle cx="{cx}" cy="{cy}" r="0.5" fill="{WHITE}"/>']
    return "".join(out)


# ---- traced artwork (see trace_logo.py) ------------------------------------
import json as _json
import re as _re

TR = os.path.join(HERE, "trace")
POPPINS = Font(os.path.join(FD, "Poppins-Medium.ttf"))
ABRIL = Font(os.path.join(FD, "AbrilFatface-Regular.ttf"))


def _potrace_group(name, fill):
    svg = open(os.path.join(TR, name + ".svg")).read()
    tf = _re.search(r'<g transform="([^"]+)"', svg).group(1)
    d = " ".join(_re.findall(r'<path d="([^"]+)"', svg, _re.S)).replace("\n", " ")
    return f'<g transform="{tf}"><path d="{d}" fill="{fill}"/></g>'


# ---- lettering set into measured envelopes (photo px coordinates) ----------
TENOR = Font(os.path.join(FD, "TenorSans-Regular.ttf"))
from fontTools.pens.basePen import BasePen as _BasePen
from fontTools.pens.boundsPen import BoundsPen as _BoundsPen


class _WarpPen(_BasePen):
    """Draws glyph outlines through a point function, subdividing curves so the
    warp stays smooth; writes SVG path data."""

    def __init__(self, glyphset, fn):
        super().__init__(glyphset)
        self.fn, self.d, self.cur = fn, [], None

    def _p(self, pt):
        x, y = self.fn(*pt)
        return f"{x:.2f},{y:.2f}"

    def _moveTo(self, p):
        self.d.append("M" + self._p(p)); self.cur = p

    def _lineTo(self, p):
        # subdivide straight segments too: a straight line becomes curved under the warp
        x0, y0 = self.cur
        for i in range(1, 9):
            t = i / 8
            self.d.append("L" + self._p((x0 + (p[0] - x0) * t, y0 + (p[1] - y0) * t)))
        self.cur = p

    def _curveToOne(self, p1, p2, p3):
        x0, y0 = self.cur
        for i in range(1, 11):
            t = i / 10; u = 1 - t
            x = u**3 * x0 + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * y0 + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            self.d.append("L" + self._p((x, y)))
        self.cur = p3

    def _qCurveToOne(self, p1, p2):
        x0, y0 = self.cur
        for i in range(1, 11):
            t = i / 10; u = 1 - t
            x = u * u * x0 + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * y0 + 2 * u * t * p1[1] + t * t * p2[1]
            self.d.append("L" + self._p((x, y)))
        self.cur = p2

    def _closePath(self):
        self.d.append("Z")


def _ink(font, ch):
    bp = _BoundsPen(font.gs)
    font.gs[font.gname(ch)].draw(bp)
    return bp.bounds


def _poly(c, x):
    return sum(ci * x ** (len(c) - 1 - i) for i, ci in enumerate(c))


def envelope_text_d(font, text, x0, x1, top, bot, letter_x=None):
    """Set `text` between curves top(x) and bot(x) (y down), ink spanning x0..x1.
    letter_x: optional per-letter ink x-ranges (photo px) to match exact spacing."""
    cap = font.cap
    d = []
    if letter_x:
        spans = letter_x
    else:
        # natural layout, ink-to-ink scaled to x0..x1
        pen_x, raw = 0, []
        for ch in text:
            b = _ink(font, ch)
            raw.append((pen_x + b[0], pen_x + b[2]) if b else None)
            pen_x += font.adv(ch)
        lo = min(r[0] for r in raw if r); hi = max(r[1] for r in raw if r)
        sc = (x1 - x0) / (hi - lo)
        spans = [(x0 + (r[0] - lo) * sc, x0 + (r[1] - lo) * sc) if r else None for r in raw]
    for ch, sp in zip(text, spans):
        b = _ink(font, ch)
        if not b or not sp:
            continue
        gx0, gx1 = b[0], b[2]

        def fn(x, y, gx0=gx0, gx1=gx1, sp=sp):
            X = sp[0] + (x - gx0) / (gx1 - gx0) * (sp[1] - sp[0])
            t = y / cap
            tb, bb = _poly(top, X), _poly(bot, X)
            return X, bb - t * (bb - tb)
        pen = _WarpPen(font.gs, fn)
        font.gs[font.gname(ch)].draw(pen)
        d.append(" ".join(pen.d))
    return " ".join(d)


def boxed_letters_d(font, text, boxes):
    """Each glyph's ink box mapped onto its measured box (x0, top, x1, bottom)."""
    d = []
    for ch, bx in zip(text, boxes):
        b = _ink(font, ch)
        sx = (bx[2] - bx[0]) / (b[2] - b[0]); sy = (bx[3] - bx[1]) / (b[3] - b[1])
        t = Transform().translate(bx[0], bx[3]).scale(sx, -sy).translate(-b[0], -b[1])
        d.append(font.glyph(ch, t))
    return " ".join(d)


def logo(cx=200, cy=168, rx=74.0):
    """Central Premium Grain Milling Millers logo, traced from the reference photo.
    Artwork = potrace of the photo; lettering re-set at the measured positions."""
    L = _json.load(open(os.path.join(TR, "layout.json")))
    e = L["ellipse"]
    k = rx / e["a"]                         # photo px -> mm
    ry = e["b"] * k
    tx, ty = cx - e["cx"] * k, cy - e["cy"] * k

    def box(b):                             # px box -> mm (x0,y0,x1,y1)
        return [tx + b[0] * k, ty + b[1] * k, tx + b[2] * k, ty + b[3] * k]

    out = ['<g id="central-millers-logo">',
           f'<ellipse cx="{cx}" cy="{cy}" rx="{rx + 1.3:.2f}" ry="{ry + 1.3:.2f}" fill="{CYAN}" '
           f'stroke="{WHITE}" stroke-width="2.6"/>',
           f'<g id="logo-artwork" transform="translate({tx:.3f} {ty:.3f}) scale({k:.6f})">',
           _potrace_group("logo_art", WHITE), '</g>']

    def fit(font, text, b, fill, tracking=0.0, vscale=1.0):
        x0, y0, x1, y1 = box(b)
        if vscale != 1.0:
            m = (y1 - y0) * (1 - vscale) / 2
            y0, y1 = y0 + m, y1 - m
        return (f'<path d="{text_d(font, text, (x0 + x1) / 2, y1, y1 - y0, width=x1 - x0, tracking=tracking)}" '
                f'fill="{fill}"/>')

    for key, fn, sc in (("CREST", _crest, 0.85), ("SCROLL", _scroll, 0.95)):
        ox, oy = tx + L[key][0] * k, ty + L[key][1] * k
        g = fn(0, 0) if fn is _crest else fn(0, 0, 13, 2.4)
        out.append(f'<g transform="translate({ox:.2f} {oy:.2f}) scale({sc})">{g}</g>')
    G = L["glyphs"]
    lt = [f'<g id="logo-lettering" transform="translate({tx:.3f} {ty:.3f}) scale({k:.6f})">']
    cb = [[g["x0"], g["top"], g["x1"], g["bottom"]] for g in G["CENTRAL"]]
    lt.append(f'<path d="{boxed_letters_d(TENOR, "CENTRAL", cb)}" fill="{WHITE}" stroke="{WHITE}" '
              f'stroke-width="9" stroke-linejoin="round"/>')
    m = G["MILLERS"]
    lt.append(f'<path d="{envelope_text_d(TENOR, "MILLERS", 0, 0, m["top"], m["bot"], m["letters"])}" '
              f'fill="{WHITE}" stroke="{WHITE}" stroke-width="16" stroke-linejoin="round"/>')
    words = ["PREMIUM GRAIN", "MILLING"] if len(G["RIBBON"]) == 2 else \
            (["PREMIUM", "GRAIN", "MILLING"] if len(G["RIBBON"]) == 3 else ["PREMIUM GRAIN MILLING"])
    for wd, e_ in zip(words, G["RIBBON"]):
        lt.append(f'<path d="{envelope_text_d(ABRIL, wd, e_["x0"], e_["x1"], e_["top"], e_["bot"])}" '
                  f'fill="{CYAN}" stroke="{CYAN}" stroke-width="10" stroke-linejoin="round"/>')
    lt.append('</g>')
    out += lt
    out.append('</g>')
    return "\n".join(out)


def standalone_logo():
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="156mm" height="100mm" viewBox="122 118 156 100">'
            '<title>Central Premium Grain Milling Millers - logo (vector)</title>\n'
            + logo() + '\n</svg>')


# ---------------------------------------------------------------- badges & icons
POPPINS_B = Font(os.path.join(FD, "Poppins-Bold.ttf"))


def proudly_zimbabwean(cx, cy, r=13):
    """Proudly Zimbabwean badge, one-colour white version of the supplied colour logo
    (see trace_badge.py). White ring with the lettering knocked out, star + bird traced;
    the navy panel shows through the letters and the disc."""
    B = _json.load(open(os.path.join(TR, "pz.json")))
    k = r / B["R"]
    bx, by, R, rd = B["cx"], B["cy"], B["R"], B["r_disc"]
    # ring as two circles; letters and dots added as further contours -> knocked out (evenodd)
    def circ(rad):
        return (f"M{bx - rad:.2f},{by:.2f} a{rad:.2f},{rad:.2f} 0 1,0 {2 * rad:.2f},0 "
                f"a{rad:.2f},{rad:.2f} 0 1,0 {-2 * rad:.2f},0 Z")
    d = [circ(R), circ(B.get("ring_in", rd / R) * R)]
    text = "PROUDLY.ZIMBABWEAN."
    # letters sorted clockwise from the top start with the U of PROUDLY: rotate to start at P
    L = B["letters"]
    start = min(range(len(L)), key=lambda i: abs(L[i]["angle"] - 302))
    L = L[start:] + L[:start]
    base = float(np.median([l["r_in"] for l in L if l["area"] > 800]))
    top = float(np.median([l["r_out"] for l in L if l["area"] > 800]))
    s = (top - base) / POPPINS_B.cap
    for ch, l in zip(text, L):
        th = math.radians(l["angle"])
        if ch == ".":
            rm = (l["r_in"] + l["r_out"]) / 2
            dr = (l["r_out"] - l["r_in"]) / 2 + 1
            px, py = bx + rm * math.sin(th), by - rm * math.cos(th)
            d.append(f"M{px - dr:.2f},{py:.2f} a{dr:.2f},{dr:.2f} 0 1,0 {2 * dr:.2f},0 "
                     f"a{dr:.2f},{dr:.2f} 0 1,0 {-2 * dr:.2f},0 Z")
            continue
        a = POPPINS_B.adv(ch) * s
        t = (Transform().translate(bx + base * math.sin(th), by - base * math.cos(th))
             .rotate(th).translate(-a / 2, 0).scale(s, -s))
        d.append(POPPINS_B.glyph(ch, t))
    # line-art centre traced from the bag photo, scaled onto this ring
    C = B["centre_src"]
    k2 = R / C["R"]
    centre = (f'<g transform="translate({bx - C["cx"] * k2:.3f} {by - C["cy"] * k2:.3f}) scale({k2:.6f})">'
              + _potrace_group("pz_centre", WHITE) + '</g>')
    return (f'<g id="proudly-zimbabwean" transform="translate({cx - bx * k:.3f} {cy - by * k:.3f}) '
            f'scale({k:.6f})">'
            f'<path d="{" ".join(d)}" fill="{WHITE}" fill-rule="evenodd"/>' + centre + '</g>')



def recycle_icon(cx, cy, label):
    r = 7.5
    out = [f'<g id="icon-{label.lower().replace(" ", "-")}">',
           f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{NAVY}"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{r - 1}" fill="none" stroke="{WHITE}" stroke-width="0.4"/>']
    if "RECYCLE" in label:
        # two chasing arrows
        out.append(f'<path d="M{cx - 4},{cy + 0.5} A4.2,4.2 0 0 1 {cx + 2.4},{cy - 3.5}" '
                   f'fill="none" stroke="{WHITE}" stroke-width="1.6"/>'
                   f'<polygon points="{cx + 1.6},{cy - 5.6} {cx + 4.6},{cy - 3.2} {cx + 1.2},{cy - 1.4}" fill="{WHITE}"/>'
                   f'<path d="M{cx + 4},{cy - 0.5} A4.2,4.2 0 0 1 {cx - 2.4},{cy + 3.5}" '
                   f'fill="none" stroke="{WHITE}" stroke-width="1.6"/>'
                   f'<polygon points="{cx - 1.6},{cy + 5.6} {cx - 4.6},{cy + 3.2} {cx - 1.2},{cy + 1.4}" fill="{WHITE}"/>')
    else:
        # person dropping litter into a bin
        out.append(f'<circle cx="{cx - 2.2}" cy="{cy - 4}" r="1.2" fill="{WHITE}"/>'
                   f'<path d="M{cx - 2.2},{cy - 2.6} L{cx - 2.6},{cy + 1.6} M{cx - 2.6},{cy + 1.6} L{cx - 4},{cy + 5} '
                   f'M{cx - 2.6},{cy + 1.6} L{cx - 1.2},{cy + 5} M{cx - 2.3},{cy - 1.6} L{cx + 0.8},{cy - 0.6}" '
                   f'stroke="{WHITE}" stroke-width="1.1" stroke-linecap="round" fill="none"/>'
                   f'<path d="M{cx + 0.8},{cy + 0.4} L{cx + 4.4},{cy + 0.4} L{cx + 3.8},{cy + 5} L{cx + 1.4},{cy + 5} Z" '
                   f'fill="{WHITE}"/>'
                   f'<rect x="{cx + 1.9}" y="{cy - 1.6}" width="0.9" height="0.9" fill="{WHITE}"/>')
    out.append(f'<path d="{text_d(ARCH, label, cx, cy + r + 5.2, 2.9)}" fill="{NAVY}"/>')
    out.append("</g>")
    return "\n".join(out)


# ---------------------------------------------------------------- info sheet
CX, CY, CW, CH = -20, -30, 460, 683     # sheet around the bag (mm)
DIM = "#2A7AB0"                         # dimension-line blue (non-printing)
TABLE_TOP = H + 15


def _label(text, x, y, vertical=False):
    """Dimension figure centred on (x, y) on a white knock-out."""
    size = 6.0                                       # 17 pt
    cap = size * SANS.cap / SANS.upm
    tw = SANS.width(text) * size / SANS.upm
    pad = 1.4
    d = text_d(SANS, text, 0, cap / 2, cap)
    rot = ' rotate(-90)' if vertical else ''
    return (f'<g transform="translate({x} {y}){rot}">'
            f'<rect x="{-tw / 2 - pad:.2f}" y="{-cap / 2 - pad - 0.6:.2f}" width="{tw + 2 * pad:.2f}" '
            f'height="{cap + 2 * pad + 1.2:.2f}" fill="{WHITE}"/>'
            f'<path d="{d}" fill="{DIM}"/></g>')


def _dim(a, b, at, vertical=False):
    """Dimension line from a to b (mm) at offset `at`, arrowheads, end ticks, figure."""
    L, hw, tk = 2.2, 0.9, 3.0
    n = round(b - a)
    assert abs((b - a) - n) < 1e-6, "dimensions must be whole millimetres"
    st = f'stroke="{DIM}" stroke-width="0.3"'
    if not vertical:
        o = [f'<line x1="{a}" y1="{at}" x2="{b}" y2="{at}" {st}/>',
             f'<line x1="{a}" y1="{at - tk}" x2="{a}" y2="{at + tk}" {st}/>',
             f'<line x1="{b}" y1="{at - tk}" x2="{b}" y2="{at + tk}" {st}/>',
             f'<path d="M{a},{at} l{L},{-hw} v{2 * hw} Z M{b},{at} l{-L},{-hw} v{2 * hw} Z" fill="{DIM}"/>',
             _label(f"{n} mm", (a + b) / 2, at)]
    else:
        o = [f'<line x1="{at}" y1="{a}" x2="{at}" y2="{b}" {st}/>',
             f'<line x1="{at - tk}" y1="{a}" x2="{at + tk}" y2="{a}" {st}/>',
             f'<line x1="{at - tk}" y1="{b}" x2="{at + tk}" y2="{b}" {st}/>',
             f'<path d="M{at},{a} l{-hw},{L} h{2 * hw} Z M{at},{b} l{-hw},{-L} h{2 * hw} Z" fill="{DIM}"/>',
             _label(f"{n} mm", at, (a + b) / 2, vertical=True)]
    return "\n".join(o)


def dimensions():
    x0, y0, x1, y1 = ART
    return "\n".join(['<g id="dimensions">',
                      _dim(0, W, -18),                 # bag width
                      _dim(x0, x1, y0 - 12),           # artwork width
                      _dim(0, H, W + 25, True),        # bag height
                      _dim(y0, y1, x1 + 10, True),     # artwork height
                      '</g>'])


def _t(text, x, y, size, fill="#000000", anchor="middle", font=None):
    """Sheet text: size = font size in mm, y = visual centre line."""
    font = font or SANS
    cap = size * font.cap / font.upm
    return f'<path d="{text_d(font, text, x, y + cap / 2, cap, anchor=anchor)}" fill="{fill}"/>'


def safpack_stamp(cx, cy):
    o = [f'<g id="safpack-stamp">',
         f'<circle cx="{cx}" cy="{cy}" r="12.9" fill="none" stroke="#000000" stroke-width="0.8"/>',
         f'<circle cx="{cx}" cy="{cy}" r="11.4" fill="none" stroke="#000000" stroke-width="0.3"/>',
         f'<g transform="translate({cx} {cy}) rotate(-18)">',
         '<rect x="-17" y="-4" width="34" height="8" fill="#000000"/>',
         _t("SAFPACK", 0, 0, 5.0, WHITE, font=STAMP),
         '</g></g>']
    return "\n".join(o)


def safpack_table(job="01", date="11/12/2026", file_name="SHASHA ROLLER MEAL 10KG - OPTION A",
                  prepared_by="ELYON KATIVU"):
    x0, y0, x1, y1 = ART
    cols = [0, 50, 110, 180, 320, 400]
    hts = [9, 9, 22, 9, 8, 8, 8]
    rows = [TABLE_TOP]
    for h in hts:
        rows.append(rows[-1] + h)
    T = rows
    cx = [(cols[i] + cols[i + 1]) / 2 for i in range(1, 5)]
    mid = lambda r: (T[r] + T[r + 1]) / 2
    o = ['<g id="safpack-info">']
    for r in (0, 3):                                         # black header bars
        o.append(f'<rect x="{cols[1]}" y="{T[r]}" width="{cols[5] - cols[1]}" height="{hts[r]}" fill="#000000"/>')
    for k, h in enumerate(["JOB No", "DATE", "FILE NAME", "PREPARED BY"]):
        o.append(_t(h, cx[k], mid(0), 4.2, WHITE))
    for k, v in enumerate([job, date, file_name, prepared_by]):
        o.append(_t(v, cx[k], mid(1), 4.2))
    o.append(_t("BAG SIZE", cx[0], T[2] + 7, 4.2))
    o.append(_t(f"{W}mm x {H}mm", cx[0], T[2] + 13.5, 3.0))
    o.append(_t("ARTWORK SIZE", cx[1], T[2] + 7, 4.2))
    o.append(_t(f"{x1 - x0}mm x {y1 - y0}mm", cx[1], T[2] + 13.5, 3.0))
    o.append(_t("PANTONE SHADES", cx[2], T[2] + 5.5, 3.2))
    sw_y = T[2] + 13.5
    step = (cols[4] - cols[3]) / len(PANTONES)
    for k, (name, hexv, _) in enumerate(PANTONES):
        sx = cols[3] + 5 + k * step
        o.append(f'<rect x="{sx:.2f}" y="{sw_y - 2:.2f}" width="4" height="4" fill="{hexv}"/>')
        o.append(_t(name, sx + 6.5, sw_y, 3.4, "#2E7D32", anchor="start"))
    o.append(_t("WHITE = BAG FABRIC (NO INK)", cx[2], T[2] + 19.2, 2.4, "#555555"))
    for k, h in enumerate(["CHANGES", "DATE", "DESCRIPTION", "CHANGES BY"]):
        o.append(_t(h, cx[k], mid(3), 4.2, WHITE))
    for i in range(3):
        o.append(_t(str(i + 1), cx[0], mid(4 + i), 4.2))
    # grid
    g = f'stroke="#000000" stroke-width="0.25"'
    for r in range(1, len(T) - 1):
        o.append(f'<line x1="{cols[1]}" y1="{T[r]}" x2="{cols[5]}" y2="{T[r]}" {g}/>')
    for c in cols[1:-1]:
        o.append(f'<line x1="{c}" y1="{T[0]}" x2="{c}" y2="{T[-1]}" {g}/>')
    o.append(f'<rect x="{cols[0]}" y="{T[0]}" width="{cols[5] - cols[0]}" height="{T[-1] - T[0]}" '
             f'fill="none" stroke="#000000" stroke-width="0.4"/>')
    o.append(safpack_stamp(cols[0] + 25, (T[0] + T[-1]) / 2))
    o.append('</g>')
    return "\n".join(o)


# ---------------------------------------------------------------- build
def build():
    px0, px1 = 48, 352           # printed panel
    band_top, band_bot, panel_bot = 90, 164, 440
    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{CW}mm" height="{CH}mm" '
             f'viewBox="{CX} {CY} {CW} {CH}">')
    s.append(f'<rect x="{CX}" y="{CY}" width="{CW}" height="{CH}" fill="{WHITE}" id="sheet"/>')
    s.append('<title>SHASHA Roller Meal 10kg - bag artwork (vector)</title>')
    s.append('<defs>'
             '<pattern id="weave" width="2.4" height="2.4" patternUnits="userSpaceOnUse">'
             f'<rect width="2.4" height="2.4" fill="{BAG}"/>'
             '<rect x="0" y="0" width="2.4" height="0.25" fill="#E6E4DC"/>'
             '<rect x="0" y="0" width="0.25" height="2.4" fill="#ECEAE3"/>'
             '</pattern></defs>')

    # bag substrate (woven texture on its own layer - hide for print plates)
    s.append('<g id="bag-substrate">')
    s.append(f'<rect width="{W}" height="{H}" fill="{BAG}"/>')
    s.append(f'<rect width="{W}" height="{H}" fill="url(#weave)" id="woven-texture"/>')
    s.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" fill="none" '
             f'stroke="#D8D5CB" stroke-width="1"/>')
    s.append('</g>')

    # die-cut handle
    s.append(f'<g id="die-cut-handle"><rect x="168" y="38" width="64" height="15" rx="7.5" '
             f'fill="#CFCBBF" stroke="#A9A496" stroke-width="0.6"/></g>')

    # panel
    s.append('<g id="front-panel">')
    s.append(f'<rect x="{px0}" y="{band_top}" width="{px1 - px0}" height="{band_bot - band_top}" fill="{CYAN}"/>')
    s.append(f'<rect x="{px0}" y="{band_bot}" width="{px1 - px0}" height="{panel_bot - band_bot}" fill="{NAVY}"/>')
    s.append(f'<rect x="{px0}" y="{band_bot - 1.4}" width="{px1 - px0}" height="2.8" fill="{WHITE}"/>')
    s.append(f'<rect x="{px0}" y="{band_top}" width="{px1 - px0}" height="{panel_bot - band_top}" '
             f'fill="none" stroke="{NAVY}" stroke-width="0.6"/>')
    s.append('</g>')

    s.append(logo())

    # main typography
    s.append('<g id="typography">')
    s.append(outlined(text_d(ALFA, "SHASHA", 200, 268, 44, width=166, tracking=0.02), RED, WHITE, 3.0))
    s.append(f'<path d="{text_d(ARVO, "ROLLER", 200, 315, 27, width=112, tracking=0.04)}" fill="{WHITE}"/>')
    s.append(f'<path d="{text_d(ARVO, "MEAL", 200, 350, 27, width=82, tracking=0.04)}" fill="{WHITE}"/>')
    s.append(outlined(text_d(ARCH, "FOOD FOR CHAMPIONS", 200, 372, 9.0, width=146, tracking=0.02),
                      SKY, WHITE, 1.6))
    s.append(outlined(text_d(ALFA, "10kg", 200, 422, 30, width=56), RED, WHITE, 2.4))
    s.append('</g>')

    s.append(proudly_zimbabwean(300, 416))

    # back-of-pack info under panel
    s.append(barcode(84, 452))
    s.append('<g id="manufacturer">')
    lines = ["PRODUCT OF:", "CENTRAL MILLERS (PVT) LTD", "4 SMITH STREET, KADOMA",
             "STAND 506, VAINONA TOWNSHIP, HARARE"]
    for k, ln in enumerate(lines):
        s.append(f'<path d="{text_d(ANTON, ln, 350, 458 + k * 5.6, 3.6, anchor="end", tracking=0.03)}" '
                 f'fill="{NAVY}"/>')
    s.append('</g>')

    s.append(recycle_icon(170, 512.3, "PLEASE RECYCLE"))   # label baseline = artwork bottom (525)
    s.append(recycle_icon(238, 512.3, "PLEASE DISPOSE"))

    # chain-stitched bottom seam
    st = ['<g id="bottom-seam">',
          f'<line x1="0" y1="516" x2="{W}" y2="516" stroke="#C9C5B9" stroke-width="0.4"/>']
    x = 2.0
    while x < W:
        st.append(f'<ellipse cx="{x:.1f}" cy="516" rx="1.6" ry="0.9" fill="{WHITE}" '
                  f'stroke="#B8B3A6" stroke-width="0.35"/>')
        x += 3.0
    st.append(f'<rect x="0" y="536" width="{W}" height="14" fill="#EDEBE4"/>')
    st.append('</g>')
    s.append("\n".join(st))

    s.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="none" stroke="#9E9E9E" '
             f'stroke-width="0.4" id="bag-outline"/>')
    s.append(dimensions())
    s.append(safpack_table())
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    out = os.path.join(HERE, "shasha_roller_meal_10kg.svg")
    with open(out, "w") as fh:
        fh.write(build())
    with open(os.path.join(HERE, "proudly_zimbabwean_white.svg"), "w") as fh:
        fh.write('<svg xmlns="http://www.w3.org/2000/svg" width="30mm" height="30mm" viewBox="-15 -15 30 30">'
                 '<title>Proudly Zimbabwean - one-colour white</title>' + proudly_zimbabwean(0, 0, 14) + '</svg>')
    with open(os.path.join(HERE, "central_millers_logo.svg"), "w") as fh:
        fh.write(standalone_logo())
    print("wrote", out, os.path.getsize(out), "bytes")
