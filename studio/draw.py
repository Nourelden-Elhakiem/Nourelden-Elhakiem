"""Typesetting, drafting and compositing. The only raster inputs are Cycles renders."""

from base64 import b64encode
from functools import lru_cache
from html import escape
from io import BytesIO
from math import cos, radians, sin
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parent
DEST = ROOT.parent / "assets"
DEST.mkdir(exist_ok=True)
FONTS = [TTFont(ROOT / "type" / file) for file in ("DMSans_700Bold.ttf", "DMMono_400Regular.ttf")]
CYAN = "#68DFFF"
PALE = "#EDF5FE"
MUTED = "#9BB4CD"
CROSS = "#82A7C7"


def label(s, x, y, size, color=PALE, mono=False, tracking=0, align=0, limit=None):
    font = FONTS[mono]
    scal = size / font["head"].unitsPerEm
    glyphs = font.getGlyphSet()
    names = [font.getBestCmap()[ord(c)] for c in s]
    length = sum(glyphs[n].width * scal + tracking for n in names) - tracking
    if limit and length > limit:
        factor = limit / length
        scal *= factor
        length *= factor
        tracking *= factor
    x -= length * align
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
    for n in names:
        glyphs[n].draw(TransformPen(pen, (scal, 0, 0, -scal, x, y)))
        x += glyphs[n].width * scal + tracking
    return f'<path fill="{color}" d="{pen.getCommands()}"/>'


def mono(s, x, y, size=19, color=MUTED, tracking=2, align=0):
    return label(s, x, y, size, color, True, tracking, align)


def rect(x, y, w, h, c, op=1, r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" opacity="{op}"/>'


def path(d, c=CROSS, w=1, op=1, dash="none", fill="none"):
    return f'<path d="{d}" stroke="{c}" stroke-width="{w}" opacity="{op}" fill="{fill}" stroke-dasharray="{dash}"/>'


def dot(x, y, r, c):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'


def circle(x, y, r, c, op=1, dash="none", w=1):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{c}" stroke-width="{w}" opacity="{op}" stroke-dasharray="{dash}"/>'


def group(s, x=0, y=0, scale=1, cls=""):
    return f'<g transform="translate({x} {y}) scale({scale})"><g class="{cls}">{s}</g></g>'


def cross(x, y, a=6, c=CROSS):
    return path(f"M{x - a} {y}h{a * 2}m{-a} {-a}v{a * 2}", c, 1.55, 0.8)


def ne(x, y, scale=1):
    return group(
        '<path fill="#f2f8fe" d="M0 68H14V23L52 68H68V0H54V46L16 0H0Z"/><path fill="#68dfff" d="M77 0H146L138 14H77ZM77 27H127L119 41H77ZM77 54H146L138 68H77Z"/>',
        x,
        y,
        scale,
    )


@lru_cache
def webp(part):
    buf = BytesIO()
    im = Image.open(ROOT / "renders" / f"{part}.png")
    im.thumbnail((1110, 900), Image.Resampling.LANCZOS)
    im.save(buf, format="WEBP", quality=91, method=6)
    return b64encode(buf.getvalue()).decode(), im.height / im.width


def layer(part, x, y, w):
    data, ratio = webp(part)
    h = round(w * ratio, 1)
    return f'<image x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" href="data:image/webp;base64,{data}"/>'


def dial(x, y, r, tone, alpha=0.46):
    s = circle(0, 0, r, tone, alpha / 2) + circle(0, 0, r - 17, tone, alpha * 0.65, "4 8")
    for i in range(120):
        angle = radians(i * 3)
        inner = r - (13 if i % 5 == 0 else 6)
        s += path(
            f"M{r * cos(angle):.1f} {r * sin(angle):.1f}L{inner * cos(angle):.1f} {inner * sin(angle):.1f}",
            tone,
            1.6 if i % 5 == 0 else 1,
            alpha,
        )
    return group(s, x, y)


def base(w, h, tone, cx, cy, rad, header=False):
    g = 48 if header else 40
    s = f'''<defs>
<radialGradient id="wash"><stop stop-color="{tone}" stop-opacity=".26"/><stop offset=".54" stop-color="{tone}" stop-opacity=".115"/><stop offset="1" stop-color="{tone}" stop-opacity="0"/></radialGradient>
<radialGradient id="halo"><stop stop-color="{tone}" stop-opacity=".64"/><stop offset="1" stop-color="{tone}" stop-opacity="0"/></radialGradient>
<linearGradient id="back" x2="1" y2=".2"><stop stop-color="#0A1422"/><stop offset=".62" stop-color="#112438"/><stop offset="1" stop-color="#0A1727"/></linearGradient>
<linearGradient id="face" x2=".13" y2="1"><stop stop-color="#FFFFFF"/><stop offset=".5" stop-color="#F1F7FF"/><stop offset="1" stop-color="#B3C7DA"/></linearGradient>
<linearGradient id="shade"><stop stop-color="#08121f" stop-opacity=".94"/><stop offset=".42" stop-color="#08121f" stop-opacity=".75"/><stop offset=".7" stop-color="#08121f" stop-opacity="0"/></linearGradient>
<pattern id="grid" patternUnits="userSpaceOnUse" width="{g}" height="{g}"><path d="M0 {g}V0H{g}" fill="none" stroke="#87bce8" stroke-width="1.25" opacity=".20"/><circle r="2" fill="#a0d1ef" opacity=".6"/></pattern>
<pattern id="dots" patternUnits="userSpaceOnUse" width="12" height="12"><circle cx="2" cy="2" r=".86" fill="#93c3ed" opacity=".21"/></pattern>
</defs>'''
    s += rect(0, 0, w, h, "url(#back)") + dot(cx, cy, rad, "url(#wash)")
    s += (
        rect(0, 0, w, h, "url(#grid)")
        + rect(0, 0, w, h, "url(#dots)")
        + rect(0, 0, w, h, "url(#shade)")
    )
    for x in (30, w - 30):
        for y in (30, h - 30):
            s += cross(x, y)
    return s


def doc(title, w, h, content):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img"><title>{escape(title)}</title>\n{content}</svg>\n'


MOTION = """
<style>
@keyframes lift{0%,18%,100%{transform:translateY(0)}42%,55%{transform:translateY(130px)}79%{transform:translateY(-7px)}}
@keyframes slide{0%,18%,100%{transform:translateY(0)}40%,56%{transform:translateY(-119px)}80%{transform:translateY(6px)}}
@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes breathe{0%,18%,78%,100%{opacity:.78}40%,58%{opacity:.08}}
@keyframes turn{0%,100%{transform:rotate(0)}50%{transform:rotate(37deg)}}
@keyframes fire{0%,100%{opacity:.45}50%{opacity:1}}
@keyframes signal{to{stroke-dashoffset:-144}}
@media (prefers-reduced-motion:no-preference){
.lid{animation:lift 9s cubic-bezier(.52,0,.26,1) infinite}
.frame{animation:slide 9s cubic-bezier(.52,0,.26,1) infinite}
.stack{animation:float 9s ease-in-out infinite}
.cal{animation:turn 9s ease-in-out infinite}
.light{animation:fire 3s ease-in-out infinite}
.rails{animation:breathe 9s ease-in-out infinite}
.current{animation:signal 3s linear infinite}
}
</style>
"""


def engine():
    s = dial(0, 0, 318, "#7DBCDF", 0.44)
    s += circle(0, 0, 273, "#7bb9e0", 0.23) + circle(0, 0, 236, "#7bb9e0", 0.22, "2 7")
    s += group(
        circle(0, 0, 305, CYAN, 0.54, "122 324 42 471", 2.5)
        + circle(0, 0, 327, CYAN, 0.56, "12 212", 3),
        cls="cal",
    )
    for dx in (-247, -154, 154, 247):
        s += path(f"M{dx} -270V270", CROSS, 1, 0.41, "7 7")
    for y in (-185, 0, 185):
        s += path(f"M-339 {y}h678", CROSS, 1, 0.35, "3 6")
    for x, y, d in [(-289, -233, 1), (265, -233, -1), (-289, 234, 1), (265, 234, -1)]:
        s += cross(x, y, 8, CYAN)
    for x, y, k in [(197, -278, "01"), (289, -25, "02"), (-300, 145, "03")]:
        s += mono(k, x, y, 17, "#B4D4EC", 1.4, 0.5)
        s += path(f"M{x - 14} {y + 8}h28", CYAN, 2, 0.88)
    # The lid, substrate and socket travel along their common vertical axis.
    assembly = group(layer("frame", 0, 176, 646), cls="frame")

    def rails(y):
        a = ""
        for x in [-206, 49, 234]:
            a += path(f"M{x} {y}v-175", CYAN, 1.25, 0.82, "5 6")
            a += group(path(f"M{x} {y}v-175", "#b2faff", 2, 0.97, "14 58"), cls="current")
        return group(a, cls="rails")

    assembly += rails(268)
    assembly += group('<ellipse cx="0" cy="64" rx="308" ry="116" fill="url(#halo)"/>', cls="light")
    assembly += layer("board", 0, 10, 652)
    assembly += group('<ellipse cx="10" cy="0" rx="171" ry="69" fill="url(#halo)"/>', cls="light")
    assembly += rails(92)
    assembly += group(
        '<ellipse cx="0" cy="-117" rx="299" ry="130" fill="url(#halo)"/>'
        + layer("lid", 0, -161, 650),
        cls="lid",
    )
    return s + group(assembly, cls="stack")


def hero(mobile):
    w, h = (800, 1110) if mobile else (1440, 734)
    x, y = (400, 747) if mobile else (1046, 365)
    art = MOTION + base(w, h, CYAN, x, y, 530, True)
    if mobile:
        art += ne(67, 68, 0.56) + mono("TITANIUM ENGINEERING", 174, 97, 22, "#B0C6DA", 3)
        art += label("Nourelden", 62, 222, 131, "url(#face)", tracking=-6, limit=678)
        art += label("Elhakiem", 62, 336, 131, "url(#face)", tracking=-6, limit=658)
        art += label("AI / ML Engineer", 69, 408, 48, CYAN, tracking=-1.2)
        art += group(engine(), x, y, 0.92)
    else:
        art += ne(77, 79, 0.602) + mono("TITANIUM ENGINEERING", 191, 106, 21, "#B8CDDF", 3.4)
        art += label("Nourelden", 68, 308, 134, "url(#face)", tracking=-6.7, limit=667)
        art += label("Elhakiem", 68, 428, 134, "url(#face)", tracking=-6.7, limit=667)
        art += label("AI / ML Engineer", 76, 514, 53, CYAN, tracking=-1.65)
        art += path("M79 606H630", CROSS, 1, 0.46) + rect(79, 604, 66, 4, CYAN)
        art += mono("RETRIEVAL   /   RANKING   /   PREDICTION", 79, 653, 20, "#c1d1e2", 1.35)
        art += group(engine(), x, y)
        for i in range(27):
            art += path(f"M1395 {209 + i * 12}h{18 if i % 5 == 0 else 8}", MUTED, 1.4, 0.82)
        art += mono("FIG. 01", 617, 106, 16, "#91ADC2", 1.6)
    return doc("Nourelden Elhakiem — AI / ML Engineer. Titanium Engineering.", w, h, art)


PROJECTS = [
    ("scada", "DOCUMENT RETRIEVAL", "Intelligent SCADA", "Assistant", CYAN, 494, 16),
    ("books", "RECOMMENDER SYSTEMS", "Book Recommendation", "Engine", "#ffbd77", 410, 1),
    ("loan", "CLASSIFICATION", "Loan Approval", "Prediction System", "#61E5C0", 514, 4),
    ("market", "RELATIONAL DATA", "Freelance", "Marketplace System", "#B8A9FF", 502, 6),
]


def project(i, mobile):
    part, kind, a, b, tone, width, dy = PROJECTS[i]
    w, h = (860, 317) if mobile else (1440, 334)
    x = w - (182 if mobile else 314)
    y = h * 0.5
    s = base(w, h, tone, x, y, 415)
    s += dial(x, y, 142 if mobile else 196, tone, 0.42)
    s += path(f"M{x - 336} {y}h672M{x} 0v{h}", tone, 1, 0.46, "5 7")
    size = width * (0.73 if mobile else 1)
    s += layer(part, x, y + dy, size)
    tx = 46 if mobile else 70
    s += rect(tx, 61, 47, 4, tone)
    s += mono(f"0{i + 1}  /  {kind}", tx + 68, 71, 20 if mobile else 22, tone, 1.5)
    fs = 52 if mobile else 79
    limit = 454 if mobile else 810
    if mobile and i == 3:
        a, b = "Freelance", "Marketplace"
    row = 1 if not mobile else min(1, limit / (max(len(a), len(b)) * fs * 0.491))
    if mobile and i == 1:
        a, b = "Book Recommender", "Engine"
        row = 1
    s += label(a, tx - 3, 164 if mobile else 173, fs * row, PALE, tracking=-fs * 0.038, limit=limit)
    s += label(
        b, tx - 3, 224 if mobile else 254, fs * row, "url(#face)", tracking=-fs * 0.038, limit=limit
    )
    if not mobile:
        s += path(f"M{w - 102} 98l37 -37m-34 0h34v34", tone, 4)
        s += path(f"M{w - 113} 264h50", tone, 1, 0.7)
        for n in range(5):
            s += path(f"M{w - 113 + n * 11} 252l8 -13", tone, 3, 0.72)
    else:
        s += path(f"M{tx} 269h105m-12 -12l12 12 -12 12", tone, 2.8)
    return doc(a + " " + b, w, h, s)


if __name__ == "__main__":
    for mobile in (False, True):
        suffix = "-mobile" if mobile else ""
        (DEST / f"identity{suffix}.svg").write_text(hero(mobile), encoding="utf-8")
        for i, (part, *_) in enumerate(PROJECTS):
            (ROOT / "renders" / f"{part}{suffix}.svg").write_text(
                project(i, mobile), encoding="utf-8"
            )
