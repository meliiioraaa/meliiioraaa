#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: "Three Worlds", matched to behance.net/meliora (paper, ink, and one colour per
world: BUILD blue, BRAND red, LEARN yellow; Instrument Serif, Geist, Geist Mono).

Every card is a standalone SVG shown through <img>, so it can only use what GitHub
allows there: inline CSS animations, SMIL and fonts embedded as data URIs (no JS,
no external requests). Fonts are subset WOFFs in fonts/ (SIL OFL).

Live numbers come from data/contributions.json (fetch_contributions.py). The
brand and blog numbers are set by hand below; they come from data/stats.json in
the behance.net/meliora repo.

Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.
"""
import base64
import datetime
import json
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "portrait-ascii.svg")

# ---- hand-set numbers (update from behance.net/meliora data/stats.json) --------
REEL_VIEWS = "12.7M"
BLOG_READERS = "27.5K"

# ---- brand tokens -----------------------------------------------------------
PAPER = "#ffffff"
PAPER_DEEP = "#eef0f2"
INK = "#a52835"
INK_SOFT = "#345979"
MUTED = "#52789c"
RULE = "#d8dee4"
TECH = "#b92e3b"
STUDIO = "#79716b"
LEARN = "#9b8b80"
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes twinkle{0%,100%{opacity:.12}50%{opacity:.85}}
.bulb{animation:twinkle 2.4s ease-in-out infinite}
@media(prefers-reduced-motion:reduce){.bulb{animation:none}}
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode(open(os.path.join(FONTS, fn), "rb").read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
BOTTOM = 12       # bottom padding per row, matching GAP
COL = W / 3       # each card in a row of three is exactly a third of the column


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its end state
        css += ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


# ---- 1 · hero -----------------------------------------------------------------
def hero():
    h = 350
    src = open(PORTRAIT).read()
    rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
    n = len(rows)
    portrait = []
    for i, (y, txt) in enumerate(rows):
        # rows "print" top to bottom like a slow terminal
        portrait.append(
            f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
            f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        )
    s = 0.41
    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{TECH}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1"/>
<defs><clipPath id="winter-clip"><rect width="{W}" height="{h}" rx="14"/></clipPath></defs>
<image x="0" y="0" width="{W}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#winter-clip)" href="data:image/png;base64,{base64.b64encode(open(os.path.join(ROOT, 'assets', 'postcard-header.png'), 'rb').read()).decode()}"/>

<defs><filter id="light-glow" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="3"/></filter></defs><path d="M0 3 Q55 15 110 3 Q165 15 220 3 Q275 15 330 3 Q385 15 440 3 Q495 15 550 3 Q605 15 660 3 Q715 15 770 3 Q825 15 880 3" fill="none" stroke="#a9b2bf" stroke-width=".8"/><g transform="translate(8 4.62) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.0s" cx="0" cy="3" rx="6" ry="8" fill="#b5d65b" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b5d65b"/></g><g transform="translate(47 8.87) rotate(22)"><ellipse class="bulb" style="animation-delay:0.43s" cx="0" cy="3" rx="6" ry="8" fill="#b875a5" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b875a5"/></g><g transform="translate(86 7.09) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.86s" cx="0" cy="3" rx="6" ry="8" fill="#7459ed" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#7459ed"/></g><g transform="translate(125 5.83) rotate(22)"><ellipse class="bulb" style="animation-delay:1.29s" cx="0" cy="3" rx="6" ry="8" fill="#70b8b2" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#70b8b2"/></g><g transform="translate(164 9.00) rotate(-22)"><ellipse class="bulb" style="animation-delay:1.72s" cx="0" cy="3" rx="6" ry="8" fill="#42b3b0" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#42b3b0"/></g><g transform="translate(203 6.14) rotate(22)"><ellipse class="bulb" style="animation-delay:0.0s" cx="0" cy="3" rx="6" ry="8" fill="#b5d65b" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b5d65b"/></g><g transform="translate(242 6.84) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.43s" cx="0" cy="3" rx="6" ry="8" fill="#b875a5" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b875a5"/></g><g transform="translate(281 8.93) rotate(22)"><ellipse class="bulb" style="animation-delay:0.86s" cx="0" cy="3" rx="6" ry="8" fill="#7459ed" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#7459ed"/></g><g transform="translate(320 4.98) rotate(-22)"><ellipse class="bulb" style="animation-delay:1.29s" cx="0" cy="3" rx="6" ry="8" fill="#70b8b2" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#70b8b2"/></g><g transform="translate(359 7.66) rotate(22)"><ellipse class="bulb" style="animation-delay:1.72s" cx="0" cy="3" rx="6" ry="8" fill="#42b3b0" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#42b3b0"/></g><g transform="translate(398 8.66) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.0s" cx="0" cy="3" rx="6" ry="8" fill="#b5d65b" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b5d65b"/></g><g transform="translate(437 3.64) rotate(22)"><ellipse class="bulb" style="animation-delay:0.43s" cx="0" cy="3" rx="6" ry="8" fill="#b875a5" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b875a5"/></g><g transform="translate(476 8.28) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.86s" cx="0" cy="3" rx="6" ry="8" fill="#7459ed" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#7459ed"/></g><g transform="translate(515 8.21) rotate(22)"><ellipse class="bulb" style="animation-delay:1.29s" cx="0" cy="3" rx="6" ry="8" fill="#70b8b2" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#70b8b2"/></g><g transform="translate(554 3.84) rotate(-22)"><ellipse class="bulb" style="animation-delay:1.72s" cx="0" cy="3" rx="6" ry="8" fill="#42b3b0" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#42b3b0"/></g><g transform="translate(593 8.71) rotate(22)"><ellipse class="bulb" style="animation-delay:0.0s" cx="0" cy="3" rx="6" ry="8" fill="#b5d65b" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b5d65b"/></g><g transform="translate(632 7.55) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.43s" cx="0" cy="3" rx="6" ry="8" fill="#b875a5" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b875a5"/></g><g transform="translate(671 5.16) rotate(22)"><ellipse class="bulb" style="animation-delay:0.86s" cx="0" cy="3" rx="6" ry="8" fill="#7459ed" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#7459ed"/></g><g transform="translate(710 8.95) rotate(-22)"><ellipse class="bulb" style="animation-delay:1.29s" cx="0" cy="3" rx="6" ry="8" fill="#70b8b2" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#70b8b2"/></g><g transform="translate(749 6.71) rotate(22)"><ellipse class="bulb" style="animation-delay:1.72s" cx="0" cy="3" rx="6" ry="8" fill="#42b3b0" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#42b3b0"/></g><g transform="translate(788 6.28) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.0s" cx="0" cy="3" rx="6" ry="8" fill="#b5d65b" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b5d65b"/></g><g transform="translate(827 8.99) rotate(22)"><ellipse class="bulb" style="animation-delay:0.43s" cx="0" cy="3" rx="6" ry="8" fill="#b875a5" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#b875a5"/></g><g transform="translate(866 5.67) rotate(-22)"><ellipse class="bulb" style="animation-delay:0.86s" cx="0" cy="3" rx="6" ry="8" fill="#7459ed" filter="url(#light-glow)"/><ellipse cx="0" cy="3" rx="2.8" ry="4" fill="#7459ed"/></g>
<g class="f" {d(0)}>
  <rect class="live" x="48" y="66" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="74" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">PRODUCT DESIGNER</text>
</g>
<text class="r" {d(0.15)} x="44" y="155" font-family="{SERIF}" font-size="74" letter-spacing="-2.5" fill="{INK}">Sofia</text>
<text class="r" {d(0.3)} x="44" y="229" font-family="{SERIF}" font-size="74" letter-spacing="-2.5" fill="url(#shine)">Kuzina</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 272, ["I design interfaces and understand", "how they work in code."], 23, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}
</g>
<g class="f" {d(0.8)}>
  <text x="48" y="328" font-family="{MONO}" font-size="13" fill="{INK}">behance.net/meliora</text>
  <text class="nu" x="186" y="328" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text>
</g>


"""
    write("hero.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                          "Sofia Kuzina. Product designer. I design interfaces and understand how they work in code."))


# ---- 2 · world tiles ----------------------------------------------------------
TILE_W, TILE_H = 880 / 3 - 8, 210  # 285.33: two 12px gaps across the row


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number counts up from 0 with SMIL <set> frames (works inside <img>), easing out."""
    m = re.match(r"([\d.]+)(.*)", num)
    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if os.environ.get("STATIC"):
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = num if i == frames else f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
                   f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>')
    return "".join(out)


def tile(name, label, color, on, num, word, blurb, delay, pos):
    lines = wrap(blurb, 34)
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{color}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{label}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="44" fill="{on}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    write(f"{name}.svg", svg(TILE_W, TILE_H, body, ["serif", "serif-i", "sans", "mono"],
                             f"{label}: {num} {word}. {blurb}", left=4 * pos, right=8 - 4 * pos))


# ---- 3 · activity (monthly bars) ------------------------------------------------
def activity(data):
    h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = max(1, best["total"])
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = TECH if is_best else ("#e1ddda" if partial else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{TECH}">{m["total"]:,}</text>'
            )
    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    streak_note = "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}"
    total_days = len(data["days"])
    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{data["active_days"]}<tspan fill="#79716b"> / {total_days}</tspan>', "days with a commit"),
        (f'{data["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="40" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{data["total_contributions"]:,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write("activity.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                              f'{data["total_contributions"]:,} contributions in the last year, {cs}-day streak'))


# ---- 4 · repo cards -----------------------------------------------------------
REPO_W, REPO_H = 880 / 3 - 8, 176
REPOS = [
    ("Portfolio", "Product design, interfaces and visual work on Behance.", "Design", TECH),
    ("Telegram", "Say hello. Let us talk about design and new ideas.", "Contact", STUDIO),
    ("LinkedIn", "My background: product design and full-stack development.", "Profile", LEARN),
]


def repo_card(i, name, desc, lang, color, stars):
    delay = 4.6 + i * 0.12
    meta = f"{lang}  ·  ★ {stars}" if stars else f"{lang}  ·  live"
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="18" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 72, wrap(desc, 34), 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    write(f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}",
                                  left=4 * i, right=8 - 4 * i))


def section_title(text, italic, theme):
    fg = "#e6edf3" if theme == "dark" else INK
    body = (
        f'<text class="r" {d(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">{escape(text)} '
        f'<tspan font-style="italic">{escape(italic)}</tspan></text>'
    )
    write(f"title-coding-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], f"{text} {italic}", bottom=0))


# ---- 5 · blue contribution graph -----------------------------------------------
BLUE = ["#e4f0ff", "#c2e0ff", "#8ac7fa", "#54a7ef", "#2c86dc", "#1467bf"]


def level_for(c):
    return 0 if c == 0 else 1 if c <= 100_000 else 2 if c <= 1_000_000 else 3 if c <= 5_000_000 else 4 if c <= 20_000_000 else 5


def heatmap(data):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{BLUE[level_for(c)]}">'
            f'<title>{day["date"]}: {c:,} Codex tokens (Europe/Istanbul)</title></rect>'
        )
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months
    )
    legend_x = right - len(BLUE) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(BLUE)
    )
    h = gy + 7 * step + 44
    body = f"""
<defs><linearGradient id="snow-paper" x2="0" y2="1"><stop stop-color="#cce3ff"/><stop offset="1" stop-color="#edf7ff"/></linearGradient></defs>
<rect width="{W}" height="{h}" rx="14" fill="url(#snow-paper)" stroke="#a8cced" stroke-width="1"/>
<g fill="#ffffff" opacity=".9"><circle cx="510" cy="26" r="3"/><circle cx="554" cy="50" r="2"/><circle cx="606" cy="19" r="2.5"/><circle cx="656" cy="37" r="2"/><circle cx="712" cy="21" r="3"/><circle cx="799" cy="32" r="2"/></g>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="#a52835">with Codex</tspan></text>
<text class="f" {d(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">CODEX TOKENS / {data['year']}</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(BLUE) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write("heatmap.svg", svg(W, h, body, ["serif", "serif-i", "mono"],
                             'Daily Codex token usage from local history; darker squares mean less usage; dates in Europe/Istanbul'))


def repo_stars():
    stars = {}
    try:
        import requests

        for name, *_ in REPOS:
            r = requests.get(f"https://api.github.com/repos/meliiioraaa/{name}", timeout=10)
            if r.ok:
                stars[name] = r.json().get("stargazers_count", 0)
    except Exception as e:  # offline: keep going without stars
        print(f"stars unavailable: {e}")
    return stars


def codex_usage():
    usage = json.load(open(os.path.join(ROOT, "data", "codex-usage.json")))
    body = f'<rect width="{W}" height="280" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1"/>'
    body += f'<text x="38" y="48" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">CODEX / TOKEN USAGE</text>'
    body += f'<text class="r" {d(.2)} x="36" y="119" font-family="{SERIF}" font-size="56" fill="{TECH}">{usage["total_tokens"]:,} <tspan font-style="italic">tokens</tspan></text>'
    for i, (key, label) in enumerate([("input_tokens", "INPUT"), ("output_tokens", "OUTPUT"), ("cached_input_tokens", "CACHED INPUT")]):
        x = 40 + i * 280
        body += f'<g class="r" {d(.4+i*.12)}><text x="{x}" y="168" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text><text x="{x}" y="205" font-family="{SERIF}" font-size="32" fill="{INK}">{usage[key]:,}</text></g>'
    body += f'<text x="40" y="251" font-family="{MONO}" font-size="11" fill="{MUTED}">LOCAL HISTORY / {usage["sessions"]} SESSIONS / UPDATED {usage["updated_at"]}</text>'
    write("codex-usage.svg", svg(W, 280, body, ["serif", "serif-i", "mono"], "Codex token usage from local session history"))



# Restrained profile system inspired by Linear's hierarchy and alignment principles.
def panel(height, body, title):
    display_font = base64.b64encode(open(os.path.join(FONTS, "BungeeShade-Regular.ttf"), "rb").read()).decode()
    css = font_face(["sans", "sans-b", "mono", "serif", "serif-i"]) + "@keyframes enter{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}.enter{animation:enter .35s ease-out both}@media(prefers-reduced-motion:reduce){.enter{animation:none}}"
    css += f"@font-face{{font-family:'Bungee Shade';src:url(data:font/ttf;base64,{display_font}) format('truetype');font-weight:400}}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{height+12}" viewBox="0 0 880 {height+12}" role="img" aria-label="{escape(title)}"><title>{escape(title)}</title><style>{css}</style><rect x=".5" y=".5" width="879" height="{height-1}" rx="12" fill="#fafafa" stroke="#e6e6e9"/>{body}</svg>'

def hero():
    image = base64.b64encode(open(os.path.join(ROOT,"assets","linear-portrait.png"),"rb").read()).decode()
    body = f'''<defs><clipPath id="portrait"><rect x="600" y="24" width="248" height="248" rx="10"/></clipPath></defs>
<image x="600" y="24" width="248" height="248" href="data:image/png;base64,{image}" clip-path="url(#portrait)"/>
<g class="enter" font-family="{SANS}">
<circle cx="36" cy="40" r="3" fill="#ff864d"/>
<text x="48" y="44" font-size="12" fill="#71717a">Product designer · Full-stack background</text>
<text x="30" y="104" font-family="'Bungee Shade'" font-size="49" fill="#3157db">SOFIA</text>
<text x="30" y="155" font-family="'Bungee Shade'" font-size="49" fill="#f0643b">KUZINA</text>
<text x="34" y="186" font-size="15" fill="#606069">Thoughtful interfaces. Built with understanding.</text>
<text x="34" y="207" font-size="12" fill="#71717a">Product design, personal tools and UI experiments.</text>
<path d="M34 218H556" stroke="#e6e6e9"/>
<text x="34" y="253" font-size="13" fill="#3157db">sofiakuzina.com ↗</text>
<text x="556" y="253" font-size="11" text-anchor="end" fill="#8a8a94">Sofia + Mei Mei</text></g>'''
    write("hero.svg",panel(296,body,"Sofia Kuzina — Product designer"))

def heatmap(data):
    days=data["days"]; first=datetime.date.fromisoformat(days[0]["date"]); lead=(first.weekday()+1)%7
    palette=["#e9edf7","#d4e0ff","#a8bfff","#7a98f4","#5477e7","#3157db"]
    peak=max(1,max(day["count"] for day in days)); cells=[]; months=[]; seen=set()
    for i,day in enumerate(days):
        col,row=divmod(i+lead,7); x=42+col*15; y=83+row*15
        count=day["count"]; level=0 if not count else min(5,1+int(4*(count/peak)**.5))
        cells.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{palette[level]}"><title>{day["date"]}: {count:,} Codex tokens · UTC+3</title></rect>')
        dt=datetime.date.fromisoformat(day["date"])
        if dt.month not in seen:
            seen.add(dt.month); months.append(f'<text x="{x}" y="66">{dt.strftime("%b")}</text>')
    body=f'<g font-family="{SANS}"><text x="32" y="33" font-size="15" font-weight="600" fill="#27272c">Codex activity</text><text x="848" y="33" text-anchor="end" font-size="12" fill="#85858f">{data["year"]} / Token usage</text><g font-size="10" fill="#85858f">'+''.join(months)+'</g>'+''.join(cells)
    body+='<path d="M32 204H848" stroke="#e6e6e9"/>'
    body+='<text x="32" y="230" font-size="11" fill="#85858f">Daily usage · Local history · Updated automatically</text>'
    body+='<text x="718" y="230" font-size="10" fill="#85858f">Less</text>'
    for i,color in enumerate(palette): body+=f'<rect x="{745+i*12}" y="221" width="9" height="9" rx="2" fill="{color}"/>'
    body+='<text x="848" y="230" text-anchor="end" font-size="10" fill="#85858f">More</text></g>'
    write("heatmap.svg",panel(248,body,"Daily Codex token usage"))

if __name__ == "__main__":
    hero()
    heatmap(json.load(open(os.path.join(ROOT,"data","codex-usage.json"))))
