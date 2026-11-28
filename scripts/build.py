"""Builds every SVG in assets/ (light + dark) for the profile README.

Run:  pip install fonttools brotli && python scripts/build.py

Each SVG embeds only the glyphs it uses (fonts are subset per file), so the
images look the same everywhere GitHub renders them and stay small.
Animations are CSS only and switch off under prefers-reduced-motion.
"""
from __future__ import annotations

import base64
import io
import random
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"
OUT = ROOT / "assets"

THEMES = {
    "light": dict(bg="#E8E9E3", card="#DFE0D8", fg="#0C0E12", mute="#5C6168",
                  rule="#C4C6BE", accent="#2234D4", warm="#D9480F", on="#E8E9E3"),
    "dark": dict(bg="#0C0E12", card="#13161C", fg="#E8E9E3", mute="#8A909A",
                 rule="#262A31", accent="#7E8BFF", warm="#FF8A4C", on="#0C0E12"),
}

# ---------------------------------------------------------------- fonts
_cache: dict[str, TTFont] = {}


def _load(key: str) -> TTFont:
    if key not in _cache:
        if key == "display":
            f = TTFont(FONTS / "archivo-variable.woff2")
            f = instancer.instantiateVariableFont(f, {"wdth": 125, "wght": 800})
        else:
            f = TTFont(FONTS / {
                "sans": "ibm-plex-sans-400.woff2",
                "sansm": "ibm-plex-sans-500.woff2",
                "mono": "ibm-plex-mono-500.woff2",
                "arabic": "reem-kufi-arabic-700.woff2",
            }[key])
        _cache[key] = f
    return _cache[key]


FAMILY = {"display": "KDisplay", "sans": "KSans", "sansm": "KSansM",
          "mono": "KMono", "arabic": "KArabic"}
FALLBACK = {"display": "'Arial Black',system-ui,sans-serif",
            "sans": "system-ui,-apple-system,'Segoe UI',sans-serif",
            "sansm": "system-ui,-apple-system,'Segoe UI',sans-serif",
            "mono": "ui-monospace,Menlo,Consolas,monospace",
            "arabic": "'Geeza Pro',Tahoma,sans-serif"}


def measure(text: str, font: str, size: float) -> float:
    f = _load(font)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = 0
    for ch in text:
        g = cmap.get(ord(ch))
        w += hmtx[g][0] if g else upm * 0.5
    return w * size / upm


def font_face(font: str, text: str) -> str:
    src = io.BytesIO()
    _load(font).save(src)
    src.seek(0)
    f = TTFont(src)
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.flavor = "woff2"
    opts.name_IDs = []
    s = subset.Subsetter(opts)
    s.populate(text=text + " ")
    s.subset(f)
    buf = io.BytesIO()
    f.flavor = "woff2"
    f.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return (f"@font-face{{font-family:{FAMILY[font]};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")


# ---------------------------------------------------------------- svg builder
class Svg:
    def __init__(self, w: int, h: int, t: dict, title: str):
        self.w, self.h, self.t, self.title = w, h, t, title
        self.parts: list[str] = []
        self.css: list[str] = []
        self.used: dict[str, str] = {}

    def add(self, s: str):
        self.parts.append(s)

    def text(self, x, y, s, font="sans", size=16, fill="fg", anchor="start",
             extra="", cls="", ls=0):
        self.used[font] = self.used.get(font, "") + s
        color = self.t.get(fill, fill)
        c = f' class="{cls}"' if cls else ""
        spacing = f' letter-spacing="{ls}"' if ls else ""
        self.add(f'<text x="{x}" y="{y}" font-family="{FAMILY[font]},{FALLBACK[font]}" '
                 f'font-size="{size}" fill="{color}" text-anchor="{anchor}"{spacing}{c} {extra}>'
                 f'{escape(s)}</text>')

    def chip(self, x, y, label, size=15, pad=12, h=34, stroke="rule", fill="card",
             color="fg", cls="", font="mono"):
        w = measure(label, font, size) + pad * 2
        c = f' class="{cls}"' if cls else ""
        self.add(f'<g{c}><rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="{h/2}" '
                 f'fill="{self.t.get(fill, fill)}" stroke="{self.t.get(stroke, stroke)}" stroke-width="1.5"/>')
        self.text(round(x + pad, 1), round(y + h / 2 + size * 0.36, 1), label, font, size, color)
        self.add("</g>")
        return w

    def render(self) -> str:
        faces = "".join(font_face(k, v) for k, v in self.used.items())
        base = ("@media (prefers-reduced-motion:reduce){*,*::before,*::after"
                "{animation:none!important;transition:none!important}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}">'
                f'<title>{escape(self.title)}</title><style>{faces}{"".join(self.css)}{base}</style>'
                f'<rect width="{self.w}" height="{self.h}" rx="22" fill="{self.t["bg"]}"/>'
                f'{"".join(self.parts)}</svg>')


# ---------------------------------------------------------------- pieces
def header(t):
    W, H = 1200, 470
    s = Svg(W, H, t, "Karim Samer, AI Systems Engineer. Computer and AI Engineering at Ain Shams University and UEL, Cairo.")
    a = t["accent"]
    s.css.append(
        "@keyframes wipe{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".wipe{transform-origin:0 0;animation:wipe 1.1s cubic-bezier(.7,0,.2,1) both}"
        "@keyframes draw{from{stroke-dashoffset:1080}to{stroke-dashoffset:0}}"
        ".line{stroke-dasharray:1080;animation:draw 1.6s .5s cubic-bezier(.6,0,.2,1) both}"
        "@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"
        ".rise{animation:rise .8s both}.d1{animation-delay:.35s}.d2{animation-delay:.6s}.d3{animation-delay:.9s}"
        "@keyframes travel{0%{transform:translateX(0);opacity:0}4%{opacity:1}92%{opacity:1}100%{transform:translateX(1080px);opacity:0}}"
        ".pkt{animation:travel 5s 2.1s linear infinite;opacity:0}"
        "@keyframes ping{0%,100%{r:7}50%{r:11}}"
        "@keyframes caret{50%{opacity:0}}.caret{animation:caret 1s steps(1) infinite}"
    )
    # top bar
    s.text(60, 64, "~/karimsamer100", "mono", 16, "mute", cls="rise")
    s.add(f'<rect class="caret" x="{60 + measure("~/karimsamer100", "mono", 16) + 4:.1f}" y="50" width="9" height="17" fill="{a}"/>')
    # name
    name = "KARIM SAMER"
    size = 132
    while measure(name, "display", size) > 1080:
        size -= 2
    s.add('<g class="wipe">')
    s.text(56, 222, name, "display", size, "fg", ls=-1)
    s.add("</g>")
    s.text(1140, 72, "كريم سامر", "arabic", 34, "accent", "end", cls="rise d1")
    # role
    s.text(60, 284, "AI Systems Engineer", "sansm", 36, "fg", cls="rise d1")
    role_w = measure("AI Systems Engineer", "sansm", 36)
    s.text(60 + role_w + 18, 284, "in the making: models, retrieval, and the backend that ships them.",
           "sans", 22, "mute", cls="rise d2")
    s.text(60, 322, "B.Sc. Computer & AI Engineering  ·  Ain Shams University × UEL  ·  Class of 2027  ·  Cairo, Egypt",
           "mono", 15, "mute", cls="rise d2")
    # pipeline
    y = 398
    s.add(f'<line class="line" x1="60" y1="{y}" x2="1140" y2="{y}" stroke="{a}" stroke-width="3" stroke-linecap="round"/>')
    stops = ["data", "features", "model", "retrieval", "api", "production"]
    for i, label in enumerate(stops):
        x = 60 + i * 1080 / (len(stops) - 1)
        delay = 2.1 + 5 * (x - 60) / 1080
        s.css.append(f".n{i}{{animation:ping 5s {delay - 0.25:.2f}s ease-in-out infinite}}")
        s.add(f'<circle class="n{i}" cx="{x:.1f}" cy="{y}" r="7" fill="{t["bg"]}" stroke="{a}" stroke-width="3"/>')
        anchor = "start" if i == 0 else "end" if i == len(stops) - 1 else "middle"
        s.text(round(x, 1), y + 38, label, "mono", 15, "mute", anchor, cls="rise d3")
    s.add(f'<circle class="pkt" cx="60" cy="{y}" r="6" fill="{a}"/>')
    return s


def card_frame(s: Svg, idx: str, label: str, title: str, tag1: str, tag2: str):
    t = s.t
    s.add(f'<rect x="1.5" y="1.5" width="{s.w-3}" height="{s.h-3}" rx="21" fill="none" stroke="{t["rule"]}" stroke-width="1.5"/>')
    s.text(48, 70, idx, "mono", 16, "accent", ls=1)
    s.text(48 + measure(idx, "mono", 16) + 14, 70, label, "mono", 16, "mute", ls=1)
    size = 60
    while measure(title, "display", size) > 470:
        size -= 2
    s.text(46, 70 + 22 + size * 0.8, title, "display", size, "fg")
    s.text(48, 230, tag1, "sans", 21, "fg")
    s.text(48, 262, tag2, "sans", 21, "mute")


def drrepo(t):
    s = Svg(1200, 340, t, "DrRepo: repository auditing. A repo goes through Ruff, Bandit, Radon and pytest; the evidence becomes a score, a confidence and a fix plan.")
    card_frame(s, "01", "SOLO · FULL-STACK", "DrRepo", "Evidence-driven repo auditing.",
               "Score ≠ certainty. Fix plan ordered by your goal.")
    a = t["accent"]
    s.css.append("@keyframes flash{0%,18%,100%{fill:var(--c)}6%{fill:var(--h)}}"
                 "@keyframes fill{0%,10%{transform:scaleX(0)}45%,90%{transform:scaleX(var(--v))}100%{transform:scaleX(0)}}"
                 ".bar{transform-box:fill-box;transform-origin:0 0;animation:fill 6s ease-in-out infinite}")
    # repo box
    s.add(f'<rect x="590" y="140" width="96" height="62" rx="10" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>')
    s.text(638, 178, "repo/", "mono", 16, "fg", "middle")
    tools = ["ruff", "bandit", "radon", "pytest"]
    for i, name in enumerate(tools):
        y = 62 + i * 58
        s.add(f'<path d="M686 171 C 720 171, 720 {y+17}, 752 {y+17}" fill="none" stroke="{t["rule"]}" stroke-width="2"/>')
        s.add(f'<rect x="752" y="{y}" width="108" height="34" rx="17" stroke="{t["rule"]}" stroke-width="1.5" '
              f'style="--c:{t["card"]};--h:{a};animation:flash 6s {i*0.35:.2f}s infinite" fill="{t["card"]}"/>')
        s.text(806, y + 22, name, "mono", 15, "fg", "middle")
        s.add(f'<path d="M860 {y+17} C 890 {y+17}, 890 171, 916 171" fill="none" stroke="{t["rule"]}" stroke-width="2"/>')
    s.add(f'<rect x="916" y="146" width="96" height="50" rx="10" fill="{a}"/>')
    s.text(964, 177, "evidence", "mono", 15, "on", "middle")
    for i, (lab, v) in enumerate([("score", .78), ("confidence", .56)]):
        y = 92 + i * 64
        s.text(1036, y, lab, "mono", 14, "mute")
        s.add(f'<rect x="1036" y="{y+10}" width="118" height="10" rx="5" fill="{t["rule"]}"/>')
        s.add(f'<rect class="bar" style="--v:{v};animation-delay:{1.4+i*.3}s" x="1036" y="{y+10}" width="118" height="10" rx="5" fill="{a}"/>')
    s.text(1036, 246, "→ fix plan", "mono", 15, "fg")
    for i in range(3):
        s.add(f'<rect x="1036" y="{258+i*16}" width="{100-i*22}" height="6" rx="3" fill="{t["rule"]}"/>')
    s.add(f'<path d="M1012 171 H1024" stroke="{t["rule"]}" stroke-width="2"/>')
    return s


def distrag(t):
    s = Svg(1200, 340, t, "Distributed RAG: a master scheduler routes requests to three RAG worker nodes with heartbeats; round-robin, least-connections and load-aware routing compared.")
    card_frame(s, "02", "TEAM · DISTRIBUTED SYSTEMS", "Distributed RAG", "Master–worker RAG under 1,000 concurrent requests.",
               "Load-aware routing vs round-robin vs least-conn.")
    a = t["accent"]
    s.css.append("@keyframes go{0%{offset-distance:0%;opacity:0}8%{opacity:1}88%{opacity:1}100%{offset-distance:100%;opacity:0}}"
                 ".p{animation:go 2.4s linear infinite;opacity:0}"
                 "@keyframes beat{0%,70%,100%{opacity:.25}80%{opacity:1}}.hb{animation:beat 1.6s infinite}")
    s.add(f'<rect x="745" y="135" width="120" height="70" rx="12" fill="{a}"/>')
    s.text(805, 167, "master", "mono", 16, "on", "middle")
    s.text(805, 189, "scheduler", "mono", 13, "on", "middle")
    # clients
    for i in range(5):
        y = 100 + i * 35
        s.add(f'<circle cx="600" cy="{y}" r="5" fill="{t["mute"]}"/>')
        d = f"M606 {y} C 680 {y}, 680 170, 745 170"
        s.add(f'<path d="{d}" fill="none" stroke="{t["rule"]}" stroke-width="1.5"/>')
        s.add(f'<circle class="p" r="4" fill="{t["fg"]}" style="offset-path:path(\'{d}\');animation-delay:{i*0.45:.2f}s"/>')
    ys = [78, 170, 262]
    for i, y in enumerate(ys):
        d = f"M865 170 C 920 170, 920 {y}, 980 {y}"
        s.add(f'<path d="{d}" fill="none" stroke="{t["rule"]}" stroke-width="2"/>')
        for k in range(2):
            s.add(f'<circle class="p" r="5" fill="{a}" style="offset-path:path(\'{d}\');animation-delay:{0.8*i+1.2*k:.2f}s"/>')
        s.add(f'<rect x="980" y="{y-30}" width="176" height="60" rx="12" fill="{t["card"]}" stroke="{t["rule"]}" stroke-width="1.5"/>')
        s.text(996, y - 4, f"worker {i+1}", "mono", 15, "fg")
        s.text(996, y + 18, "rag · ollama", "mono", 12, "mute")
        s.add(f'<polyline class="hb" style="animation-delay:{i*0.5}s" points="1098,{y} 1110,{y} 1116,{y-12} 1124,{y+12} 1130,{y} 1142,{y}" '
              f'fill="none" stroke="{a}" stroke-width="2" stroke-linejoin="round"/>')
    s.text(600, 318, "heartbeats · retries · task recovery", "mono", 13, "mute")
    return s


def supportrag(t):
    s = Svg(1200, 340, t, "Customer Support RAG: a question is embedded, FAISS finds the five nearest past support cases, and an LLM writes a grounded answer.")
    card_frame(s, "03", "GENAI · DEPLOYED API", "Support RAG", "Answers grounded in ~123K real support cases.",
               "FAISS retrieval → LLM, behind a FastAPI service.")
    a = t["accent"]
    s.css.append("@keyframes q{0%,10%{opacity:0;r:0}20%,85%{opacity:1;r:7}100%{opacity:0;r:7}}"
                 ".q{animation:q 5s infinite}"
                 "@keyframes nn{0%,22%{opacity:0}32%,85%{opacity:1}100%{opacity:0}}.nn{animation:nn 5s infinite}"
                 "@keyframes ans{0%,45%{opacity:0;transform:translateX(-6px)}55%,88%{opacity:1;transform:none}100%{opacity:0}}.ans{animation:ans 5s infinite}")
    s.chip(588, 154, "question", 15)
    s.add(f'<path d="M690 171 H720" stroke="{t["rule"]}" stroke-width="2"/>')
    bx, by, bw, bh = 720, 58, 250, 226
    s.add(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="14" fill="{t["card"]}" stroke="{t["rule"]}" stroke-width="1.5"/>')
    s.text(bx + 14, by + 26, "faiss index", "mono", 13, "mute")
    rnd = random.Random(7)
    pts = [(bx + 20 + rnd.random() * (bw - 40), by + 42 + rnd.random() * (bh - 60)) for _ in range(70)]
    qx, qy = bx + 132, by + 128
    near = sorted(pts, key=lambda p: (p[0] - qx) ** 2 + (p[1] - qy) ** 2)[:5]
    for p in pts:
        s.add(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="3.2" fill="{t["mute"]}" opacity=".55"/>')
    s.add('<g class="nn">')
    for p in near:
        s.add(f'<line x1="{qx}" y1="{qy}" x2="{p[0]:.1f}" y2="{p[1]:.1f}" stroke="{a}" stroke-width="1.5"/>')
        s.add(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="5" fill="{a}"/>')
    s.add("</g>")
    s.add(f'<circle class="q" cx="{qx}" cy="{qy}" r="7" fill="{t["bg"]}" stroke="{a}" stroke-width="3"/>')
    s.text(bx + bw - 14, by + bh - 14, "top_k = 5", "mono", 13, "accent", "end", cls="nn")
    s.add(f'<path d="M970 171 H996" stroke="{t["rule"]}" stroke-width="2"/>')
    s.add(f'<rect x="996" y="141" width="70" height="60" rx="12" fill="{a}"/>')
    s.text(1031, 177, "LLM", "mono", 16, "on", "middle")
    s.add('<g class="ans">')
    s.add(f'<path d="M1066 171 H1084" stroke="{t["rule"]}" stroke-width="2"/>')
    s.add(f'<rect x="1084" y="128" width="72" height="86" rx="10" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>')
    for i, w in enumerate([48, 40, 50, 30]):
        s.add(f'<rect x="1096" y="{144+i*16}" width="{w}" height="6" rx="3" fill="{t["mute"]}"/>')
    s.add("</g>")
    return s


def sirengrid(t):
    s = Svg(1200, 340, t, "SirenGrid: emergency response for Cairo. An incident appears on a city grid and a unit is routed to it, then re-planned.")
    card_frame(s, "04", "HACKATHON TEAM · BACKEND", "SirenGrid", "Emergency response coordination for Cairo.",
               "My part: dispatch planning, routing and re-planning.")
    a, warm = t["accent"], t["warm"]
    x0, y0, cw, rows, cols = 600, 46, 62, 5, 9
    for r in range(rows + 1):
        s.add(f'<line x1="{x0}" y1="{y0+r*cw*0.8:.1f}" x2="{x0+cols*cw}" y2="{y0+r*cw*0.8:.1f}" stroke="{t["rule"]}" stroke-width="{3 if r==2 else 1.5}"/>')
    for c in range(cols + 1):
        s.add(f'<line x1="{x0+c*cw}" y1="{y0}" x2="{x0+c*cw}" y2="{y0+rows*cw*0.8:.1f}" stroke="{t["rule"]}" stroke-width="{3 if c==4 else 1.5}"/>')
    def P(c, r):
        return f"{x0+c*cw:.1f} {y0+r*cw*0.8:.1f}"
    route = f"M{P(0,4)} L{P(2,4)} L{P(2,2)} L{P(5,2)} L{P(5,1)} L{P(7,1)}"
    alt = f"M{P(0,4)} L{P(4,4)} L{P(4,3)} L{P(7,3)} L{P(7,1)}"
    s.css.append("@keyframes dash{from{stroke-dashoffset:var(--l)}to{stroke-dashoffset:0}}"
                 "@keyframes drive{0%{offset-distance:0%}70%,100%{offset-distance:100%}}"
                 "@keyframes alert{0%{r:6;opacity:1}100%{r:30;opacity:0}}"
                 ".ring{animation:alert 1.6s ease-out infinite}"
                 ".unit{animation:drive 6s ease-in-out infinite}")
    s.add(f'<path d="{alt}" fill="none" stroke="{t["mute"]}" stroke-width="2.5" stroke-dasharray="6 7" opacity=".7"/>')
    s.add(f'<path d="{route}" fill="none" stroke="{a}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    ix, iy = x0 + 7 * cw, y0 + 1 * cw * 0.8
    s.add(f'<circle class="ring" cx="{ix}" cy="{iy}" r="6" fill="none" stroke="{warm}" stroke-width="3"/>')
    s.add(f'<circle cx="{ix}" cy="{iy}" r="8" fill="{warm}"/>')
    s.add(f'<rect class="unit" x="-9" y="-6" width="18" height="12" rx="3" fill="{t["fg"]}" style="offset-path:path(\'{route}\')"/>')
    s.add(f'<circle cx="{x0}" cy="{y0+4*cw*0.8:.1f}" r="7" fill="{t["fg"]}"/>')
    s.text(x0, 318, "incident → plan → route → re-plan", "mono", 13, "mute")
    s.text(x0 + cols * cw, 318, "IMPACT ECU 2026", "mono", 13, "accent", "end")
    return s


DIGIT = [
    "..............",
    "....######....",
    "...########...",
    "..###....###..",
    "..........###.",
    "..........###.",
    ".......#####..",
    ".......#####..",
    "..........###.",
    "..........###.",
    "..###....###..",
    "...########...",
    "....######....",
    "..............",
]


def mnist(t):
    s = Svg(1200, 340, t, "MNIST from scratch: a handwritten 3 on a pixel grid goes through a softmax classifier written in NumPy; the bar for 3 wins.")
    card_frame(s, "05", "ML FROM SCRATCH", "MNIST, by hand", "KNN, softmax, Naive Bayes, PCA. NumPy only.",
               "89.21% on 10 classes with my own softmax.")
    a = t["accent"]
    cs, x0, y0 = 16, 600, 58
    s.css.append("@keyframes px{0%,5%{opacity:0}15%,90%{opacity:1}100%{opacity:0}}"
                 "@keyframes grow{0%,30%{transform:scaleY(0)}55%,90%{transform:scaleY(1)}100%{transform:scaleY(0)}}"
                 ".b{transform-box:fill-box;transform-origin:50% 100%;animation:grow 6s cubic-bezier(.5,0,.2,1) infinite}")
    s.add(f'<rect x="{x0-6}" y="{y0-6}" width="{14*cs+12}" height="{14*cs+12}" rx="8" fill="{t["card"]}" stroke="{t["rule"]}" stroke-width="1.5"/>')
    for r, row in enumerate(DIGIT):
        for c, ch in enumerate(row):
            if ch == "#":
                s.add(f'<rect x="{x0+c*cs+1}" y="{y0+r*cs+1}" width="{cs-2}" height="{cs-2}" rx="2" fill="{t["fg"]}" '
                      f'style="animation:px 6s {(r*14+c)*0.004:.3f}s infinite"/>')
    s.text(x0, 318, "28×28 → 784 → W·x + b → softmax", "mono", 13, "mute")
    s.add(f'<path d="M846 170 H880" stroke="{t["rule"]}" stroke-width="2"/>')
    s.add(f'<path d="M872 162 L882 170 L872 178" fill="none" stroke="{t["rule"]}" stroke-width="2"/>')
    probs = [.03, .02, .05, .82, .01, .12, .01, .06, .09, .04]
    bx, base, bw, gap, hmax = 900, 268, 18, 7, 190
    for i, p in enumerate(probs):
        x = bx + i * (bw + gap)
        h = max(6, p * hmax)
        col = a if i == 3 else t["mute"]
        s.add(f'<rect class="b" style="animation-delay:{0.04*i:.2f}s" x="{x}" y="{base-h:.1f}" width="{bw}" height="{h:.1f}" rx="3" fill="{col}" opacity="{1 if i==3 else .45}"/>')
        s.text(x + bw / 2, base + 22, str(i), "mono", 13, "accent" if i == 3 else "mute", "middle")
    return s


STACK = [
    ("applied ai", ["RAG", "LLM apps", "agents & tool calling", "embeddings", "FAISS", "ChromaDB", "Ollama"]),
    ("ml & data", ["scikit-learn", "XGBoost", "CatBoost", "pandas", "NumPy", "MLflow"]),
    ("backend & infra", ["FastAPI", "REST", "Docker", "Linux", "Git", "SQL"]),
    ("languages", ["Python", "C++", "Java", "C#", "R", "JavaScript"]),
]


def stack(t):
    W = 1200
    rh = 74
    H = 70 + rh * len(STACK) + 30
    s = Svg(W, H, t, "Tech stack. Applied AI: RAG, LLM apps, agents, embeddings, FAISS, ChromaDB, Ollama. ML and data: scikit-learn, XGBoost, CatBoost, pandas, NumPy, MLflow. Backend: FastAPI, REST, Docker, Linux, Git, SQL. Languages: Python, C++, Java, C#, R, JavaScript.")
    s.add(f'<rect x="1.5" y="1.5" width="{W-3}" height="{H-3}" rx="21" fill="none" stroke="{t["rule"]}" stroke-width="1.5"/>')
    s.text(48, 58, "$ stack --by-layer", "mono", 16, "accent")
    s.css.append("@keyframes in{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}")
    a = t["accent"]
    s.add(f'<line x1="246" y1="86" x2="246" y2="{H-40}" stroke="{a}" stroke-width="3" stroke-linecap="round"/>')
    for i, (label, items) in enumerate(STACK):
        y = 86 + i * rh
        s.text(48, y + 27, label, "mono", 16, "mute")
        s.add(f'<circle cx="246" cy="{y+21}" r="6" fill="{t["bg"]}" stroke="{a}" stroke-width="3"/>')
        x = 276
        for j, it in enumerate(items):
            s.add(f'<g style="animation:in .5s {0.15*i+0.05*j:.2f}s both">')
            hl = i == 0 and j < 3
            x += s.chip(x, y + 4, it, 17, 16, 36, stroke="accent" if hl else "rule",
                        fill="accent" if hl else "card", color="on" if hl else "fg", font="sansm") + 10
            s.add("</g>")
    return s


def button(t, label, w=None):
    size = 17
    w = w or int(measure(label, "mono", size) + 60)
    s = Svg(w, 56, t, label)
    s.add(f'<rect x="1.5" y="1.5" width="{w-3}" height="53" rx="26.5" fill="{t["card"]}" stroke="{t["fg"]}" stroke-width="1.5"/>')
    s.text(24, 34, label, "mono", size, "fg")
    ax = w - 30
    s.add(f'<path d="M{ax-6} 34 L{ax+4} 24 M{ax-3} 24 H{ax+4} V31" fill="none" stroke="{t["accent"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
    return s


def divider(t, label):
    s = Svg(1200, 64, t, label)
    s.parts = []  # transparent: no card background
    a = t["accent"]
    s.text(0, 40, label, "mono", 18, "accent", ls=2)
    lw = measure(label, "mono", 18) + label.count("") * 0 + len(label) * 2
    s.add(f'<line x1="{lw+20:.1f}" y1="34" x2="1200" y2="34" stroke="{t["rule"]}" stroke-width="1.5"/>')
    out = s.render().replace(f'<rect width="1200" height="64" rx="22" fill="{t["bg"]}"/>', "")
    return out


def main():
    pieces = {
        "header": header, "drrepo": drrepo, "distributed-rag": distrag,
        "support-rag": supportrag, "sirengrid": sirengrid, "mnist": mnist,
        "stack": stack,
        "btn-cv": lambda t: button(t, "CV", 120),
        "btn-linkedin": lambda t: button(t, "LinkedIn", 170),
        "btn-email": lambda t: button(t, "Email", 140),
        "btn-github": lambda t: button(t, "Repos", 140),
    }
    for theme, t in THEMES.items():
        d = OUT / theme
        d.mkdir(parents=True, exist_ok=True)
        for name, fn in pieces.items():
            (d / f"{name}.svg").write_text(fn(t).render(), encoding="utf-8")
        for name, label in [("sec-work", "SELECTED WORK"), ("sec-stack", "STACK"),
                            ("sec-path", "PATH SO FAR"), ("sec-now", "NOW")]:
            (d / f"{name}.svg").write_text(divider(t, label), encoding="utf-8")
    for p in sorted(OUT.rglob("*.svg")):
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size/1024:.1f} KB")


if __name__ == "__main__":
    main()
