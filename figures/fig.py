#!/usr/bin/env python3
"""Draws the blog's diagrams.

Run `figures/fig.py` to build every figure, or `figures/fig.py page_walk` for one.
See README.md in this folder.
"""

import html
import importlib
import itertools
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

WIDE, NARROW = 760, 350
SIZE, SMALL = 13, 12
CHAR = 0.6  # Advance width of a JetBrains Mono glyph, in ems.
PAD = 7

# The site palette, as variables from sass/style.scss.
FG, MUTED = "var(--fg)", "var(--muted)"
ACCENT, WARM, PANEL = "var(--accent)", "var(--warm)", "var(--panel)"

# What a box means: fill, stroke, stroke width, dash, label colour.
KINDS = {
    "plain": (PANEL, ACCENT, 1, None, FG),
    "on": ("#243339", ACCENT, 1.5, None, FG),
    "key": ("#3a2a20", WARM, 1.5, None, FG),
    "off": (PANEL, "#33494c", 1, "3 3", MUTED),
}


def width(s, size):
    return len(s) * size * CHAR


class Box:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.r, self.b = x + w, y + h
        self.cx, self.cy = x + w / 2, y + h / 2

    def overlaps(self, o, slack=0.5):
        return self.x < o.r - slack and o.x < self.r - slack and self.y < o.b - slack and o.y < self.b - slack


class Fig:
    def __init__(self, narrow):
        self.narrow = narrow
        self.w = NARROW if narrow else WIDE
        self.back, self.front = [], []
        self.texts, self.boxes, self.lines = [], [], []
        self.bottom = 0
        self.errors = []

    def text(self, x, y, s, color=FG, size=SIZE, anchor="start", bold=False, inside=None):
        """Draws one line of text with its middle at `y`."""
        w = width(s, size)
        left = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
        t = Box(left, y - size / 2, w, size)
        if inside and (t.x < inside.x + 3 or t.r > inside.r - 3):
            self.errors.append(f"'{s}' needs {w + 6:.0f}px, its box has {inside.w:.0f}px")
        if t.x < 0 or t.r > self.w:
            self.errors.append(f"'{s}' runs off the canvas")
        self.texts.append((s, t))
        self.bottom = max(self.bottom, t.b)
        weight = ' font-weight="600"' if bold else ""
        self.front.append(
            f'<text x="{x:g}" y="{y + size * 0.35:.1f}" fill="{color}" font-size="{size}"'
            f' text-anchor="{anchor}"{weight}>{html.escape(s)}</text>'
        )

    def box(self, x, y, w, h, label="", sub="", kind="plain", right="", align="middle"):
        """Draws a box. `sub` goes under the label, `right` at the right edge."""
        b = Box(x, y, w, h)
        if b.r > self.w or b.x < 0:
            self.errors.append(f"box '{label}' runs off the canvas")
        fill, stroke, sw, dash, color = KINDS[kind]
        dash = f' stroke-dasharray="{dash}"' if dash else ""
        self.back.append(
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="2" fill="{fill}"'
            f' stroke="{stroke}" stroke-width="{sw}"{dash}/>'
        )
        tx = b.cx if align == "middle" else b.x + PAD
        if label:
            self.text(tx, b.cy - (8 if sub else 0), label, color, anchor=align, inside=b)
        if sub:
            self.text(tx, b.cy + 9, sub, MUTED, SMALL, align, inside=b)
        if right:
            self.text(b.r - PAD, b.cy, right, MUTED, SMALL, "end", inside=b)
        self.boxes.append(b)
        self.bottom = max(self.bottom, b.b)
        return b

    def arrow(self, a, b, label="", at=None):
        """Connects two boxes from edge to edge.

        The line is straight when the boxes share a row or a column. Otherwise it
        bends halfway across the gap. `at` picks the x or y of a straight line.
        """
        if a.r <= b.x or b.r <= a.x:
            ax, bx = (a.r, b.x) if a.r <= b.x else (a.x, b.r)
            if at is not None or a.cy == b.cy:
                y = a.cy if at is None else at
                pts = [(ax, y), (bx, y)]
            else:
                mid = (ax + bx) / 2
                pts = [(ax, a.cy), (mid, a.cy), (mid, b.cy), (bx, b.cy)]
        else:
            ay, by = (a.b, b.y) if a.b <= b.y else (a.y, b.b)
            if at is None:
                at = (max(a.x, b.x) + min(a.r, b.r)) / 2
            pts = [(at, ay), (at, by)]
        self.path(pts, ends=(a, b))
        if label:
            (x0, y0), (x1, y1) = pts[0], pts[-1]
            if x0 == x1:
                self.text(x0 + 9, (y0 + y1) / 2, label, MUTED, SMALL)
            else:
                self.text((x0 + x1) / 2, pts[-1][1] - 11, label, MUTED, SMALL, "middle")

    def path(self, pts, ends=(), head=True, color=ACCENT):
        if head:
            (x0, y0), (x1, y1) = pts[-2:]
            length = math.dist(pts[-2], pts[-1])
            if length < 12:
                self.errors.append(f"arrow at {x1:g},{y1:g} has {length:.0f}px, needs 12")
                length = max(length, 1)
            ux, uy = (x1 - x0) / length, (y1 - y0) / length
            tip, base = (x1 - ux * 1.5, y1 - uy * 1.5), (x1 - ux * 9, y1 - uy * 9)
            wing = [(base[0] - uy * 4 * s, base[1] + ux * 4 * s) for s in (1, -1)]
            corners = " ".join(f"{x:.1f},{y:.1f}" for x, y in (tip, *wing))
            self.back.append(f'<polygon points="{corners}" fill="{color}"/>')
            drawn = [*pts[:-1], base]
        else:
            drawn = pts
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in drawn)
        self.back.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="1.5"/>')
        for (x0, y0), (x1, y1) in itertools.pairwise(pts):
            line = Box(min(x0, x1) - 1, min(y0, y1) - 1, abs(x1 - x0) + 2, abs(y1 - y0) + 2)
            self.lines.append((line, ends))
        self.bottom = max(self.bottom, *(y for _, y in pts))

    def bracket(self, x, y0, y1, out=6):
        """Draws a square bracket whose spine is at `x`."""
        self.path([(x - out, y0), (x, y0), (x, y1), (x - out, y1)], head=False)

    def frame(self, x, y, w, h):
        """Draws a dashed outline around a group. Other shapes may cross it."""
        self.back.insert(
            0,
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="4" fill="none"'
            f' stroke="{ACCENT}" stroke-dasharray="4 4" stroke-opacity="0.7"/>',
        )
        self.bottom = max(self.bottom, y + h)

    def legend(self, x, y, items):
        """Draws one swatch and a label per (kind, label), wrapping to the canvas."""
        cx = x
        for kind, label in items:
            need = 24 + width(label, SMALL)
            if cx > x and cx + need > self.w:
                cx, y = x, y + 22
            self.box(cx, y - 6, 16, 12, kind=kind)
            self.text(cx + 24, y, label, MUTED, SMALL)
            cx += need + 22

    def check(self):
        out = list(self.errors)
        for i, (s, t) in enumerate(self.texts):
            for other, o in self.texts[i + 1 :]:
                if t.overlaps(o):
                    out.append(f"'{s}' overlaps '{other}'")
            for line, _ in self.lines:
                if t.overlaps(line):
                    out.append(f"a line crosses '{s}'")
            for b in self.boxes:
                within = t.x >= b.x and t.r <= b.r and t.y >= b.y and t.b <= b.b
                if t.overlaps(b) and not within:
                    out.append(f"'{s}' crosses the edge of a box")
        for line, ends in self.lines:
            for b in self.boxes:
                if b not in ends and line.overlaps(b, 2):
                    out.append(f"a line crosses the box at {b.x:g},{b.y:g}")
        return out

    def svg(self, cls, alt):
        h = math.ceil(self.bottom + 6)
        shapes = "".join(self.back + self.front)
        return (
            f'<svg class="{cls}" viewBox="0 0 {self.w} {h}" role="img"'
            f' aria-label="{html.escape(alt)}">{shapes}</svg>'
        )


def build(name):
    mod = importlib.import_module(name)
    svgs, bad = [], []
    for cls in ("fig-wide", "fig-narrow"):
        f = Fig(cls == "fig-narrow")
        mod.draw(f)
        bad += [f"{name}, {cls}: {e}" for e in f.check()]
        svgs.append(f.svg(cls, mod.ALT))
    if not bad:
        out = ROOT / "templates/shortcodes" / f"{name}.html"
        caption = f"<figcaption>{mod.CAPTION}</figcaption>"
        out.write_text("\n".join(['<figure class="fig">', *svgs, caption, "</figure>\n"]))
    return bad


def main():
    sys.path.insert(0, str(HERE))
    sys.dont_write_bytecode = True
    names = sys.argv[1:] or sorted(p.stem for p in HERE.glob("*.py") if p.stem != "fig")
    bad = [e for name in names for e in build(name)]
    print("\n".join(bad) or f"built {', '.join(names)}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
