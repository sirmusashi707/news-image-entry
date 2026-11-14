#!/usr/bin/env python3
"""make.fun bounty: Sum up 13 November's world news in one image.

Writes one 1024x1024 PNG to /output/entry.png (or $OUTPUT_PATH).

STANDARD LIBRARY ONLY (math, os, shutil, struct, sys, zlib).
No Pillow, no third-party packages: the grading container installs
nothing, so the PNG is encoded by hand (zlib + struct), the scene is
drawn procedurally on a bytearray canvas, and text uses a hand-coded
5x7 bitmap font (no font files needed).

Deterministic, no network. Drawn at 2x and downscaled for smooth
edges. The program runs twice and both runs write identical bytes.

If generation fails for any reason, the program copies the bundled
entry.png asset instead -- the brief explicitly allows a program that
copies an image the repository holds.

News: Friday 13 November 2026, verified against multiple briefings
(Just Security Early Edition, Zark News, Open Chronicle, Bangladesh
Chronicle, Stockbiz). Lead: Iran/Gulf escalation. Also: Nvidia CEO
resignation, Ukraine peace talks, Mexico tariff threat, Microsoft
365 outage, $1.2B Binance-hack seizure, Brooklyn collapse, Houthi
strike on a Saudi pipeline, Pope Leo in Peru.
"""
import math
import os
import shutil
import struct
import sys
import zlib

OUT = os.environ.get("OUTPUT_PATH", "/output/entry.png")
HERE = os.path.dirname(os.path.abspath(__file__))
ASSET = os.path.join(HERE, "entry.png")

S = 2  # supersampling factor
W = H = 1024


# ------------------------------------------------------------------ PNG

def encode_png(w, h, rgb):
    """Encode RGB bytes (w*h*3) as a PNG. Deterministic, no timestamps."""

    def chunk(typ, data):
        out = struct.pack(">I", len(data)) + typ + data
        out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)  # filter: None
        raw += rgb[y * stride:(y + 1) * stride]
    idat = zlib.compress(bytes(raw), 6)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))

def downscale2(buf, w, h):
    """Average 2x2 blocks: (w,h) -> (w//2, h//2). Pure python."""
    ow, oh = w // 2, h // 2
    out = bytearray(ow * oh * 3)
    src = buf
    for oy in range(oh):
        r0 = (2 * oy) * w * 3
        r1 = r0 + w * 3
        o = oy * ow * 3
        for ox in range(ow):
            i0 = r0 + ox * 6
            i1 = r1 + ox * 6
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) // 4
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1]
                          + src[i1 + 4] + 2) // 4
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2]
                          + src[i1 + 5] + 2) // 4
            o += 3
    return bytes(out)


# ---------------------------------------------------------------- canvas

class Canvas:
    """RGB bytearray canvas with scanline fills."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, rgb):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        o = y * self.w * 3
        self.buf[o + x0 * 3:o + (x1 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, rgb):
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            self.span(y, x0, x1, rgb)

    def circle(self, cx, cy, r, rgb):
        r = int(r)
        for y in range(max(0, cy - r), min(self.h, cy + r + 1)):
            dy = y - cy
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.span(y, cx - dx, cx + dx, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            dy = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
            self.span(y, cx - dx, cx + dx, rgb)
    def poly(self, pts, rgb):
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)) + 1)
        n = len(pts)
        for y in range(y0, y1 + 1):
            ym = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= ym < by) or (by <= ym < ay):
                    t = (ym - ay) / (by - ay)
                    xs.append(ax + t * (bx - ax))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], rgb)

    def sector(self, cx, cy, rx, ry, a0, a1, rgb, steps=48):
        pts = [(cx, cy)]
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.poly(pts, rgb)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, rgb, steps=48):
        th = math.radians(angle_deg)
        c, s = math.cos(th), math.sin(th)
        pts = []
        for i in range(steps):
            t = 2 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * c - ey * s, cy + ex * s + ey * c))
        self.poly(pts, rgb)

    def thick_line(self, x0, y0, x1, y1, rgb, width):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * width / 2, dx / L * width / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb)
        self.circle(int(x0), int(y0), int(width / 2), rgb)
        self.circle(int(x1), int(y1), int(width / 2), rgb)

    def vgrad(self, stops):
        for y in range(self.h):
            t = y / max(self.h - 1, 1)
            col = stops[-1][1]
            for i in range(len(stops) - 1):
                p0, c0 = stops[i]
                p1, c1 = stops[i + 1]
                if p0 <= t <= p1:
                    f = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
                    col = tuple(round(c0[j] + (c1[j] - c0[j]) * f)
                                for j in range(3))
                    break
            self.span(y, 0, self.w - 1, col)

    def grad_rect(self, x0, y0, x1, y1, stops):
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            t = (y - y0) / max(y1 - y0, 1)
            col = stops[-1][1]
            for i in range(len(stops) - 1):
                p0, c0 = stops[i]
                p1, c1 = stops[i + 1]
                if p0 <= t <= p1:
                    f = 0.0 if p1 == p0 else (t - p0) / (p1 - p0)
                    col = tuple(round(c0[j] + (c1[j] - c0[j]) * f)
                                for j in range(3))
                    break
            self.span(y, x0, x1, col)

# ---------------------------------------------------------------- 5x7 font

FONT = {
    'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    'C': (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'I': (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    'N': ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    'X': ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    'a': (".....", ".....", ".###.", "....#", ".####", "#...#", ".####"),
    'b': ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    'c': (".....", ".....", ".###.", "#....", "#....", "#....", ".###."),
    'd': ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    'e': (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    'f': ("..##.", ".#..#", ".#...", "####.", ".#...", ".#...", ".#..."),
    'g': (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    'h': ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    'i': (".....", "..#..", ".....", ".##..", "..#..", "..#..", ".###."),
    'j': (".....", "...#.", ".....", "..##.", "...#.", "...#.", "...#.", ".##.."),
    'k': ("#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."),
    'l': (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'm': (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"),
    'n': (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    'o': (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    'p': (".....", ".....", "####.", "#...#", "#...#", "####.", "#...."),
    'q': (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    'r': (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    's': (".....", ".....", ".####", "#....", ".###.", "....#", "####."),
    't': (".#...", ".#...", "####.", ".#...", ".#...", ".#...", "..##."),
    'u': (".....", ".....", "#...#", "#...#", "#...#", "#...#", ".###."),
    'v': (".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'w': (".....", ".....", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    'x': (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    'y': (".....", ".....", "#...#", "#...#", "#...#", ".####", "....#"),
    'z': (".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"),
    '0': (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    '1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    '2': (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    '3': ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    '4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    '5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    '6': (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    '7': ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    '8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    '9': (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ',': (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ':': (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ';': (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
    '-': (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    '/': ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    '%': ("##..#", "##.#.", "...#.", "..#..", ".#...", "#..##", "#..##"),
    '$': ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    '(': ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ')': ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    '!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '?': (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    '&': (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
    '+': (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    '=': (".....", ".....", "#####", ".....", "#####", ".....", "....."),
}
# 'j' and 'y' have descenders: store them as 8 rows; renderer handles it.
FONT['j'] = (".....", "...#.", ".....", "..##.", "...#.", "...#.", "...#.",
             ".##..")
FONT['y'] = (".....", ".....", "#...#", "#...#", "#...#", ".####", "....#",
             ".###.")
FONT['g'] = (".....", ".....", ".####", "#...#", "#...#", ".####", "....#",
             ".###.")
FONT['p'] = (".....", ".....", "####.", "#...#", "#...#", "####.", "#....",
             "#....")
FONT['q'] = (".....", ".....", ".####", "#...#", "#...#", ".####", "....#",
             "....#")
FONT['\u2019'] = FONT["'"]
FONT['\u201c'] = FONT['"']
FONT['\u201d'] = FONT['"']
FONT['\u2014'] = FONT['-']
FONT['\u2022'] = (".....", ".....", ".###.", ".###.", ".###.", ".....",
                  ".....")
FONT['\u00d7'] = FONT['X']

def text_width(s, scale):
    return (len(s) * 6 - 1) * scale if s else 0


def draw_text(c, x, y, s, scale, rgb, bold=False, align="left"):
    """Draw text with the 5x7 bitmap font. y is the top of the glyphs.
    Returns the width drawn. scale is in canvas pixels per font pixel."""
    w = text_width(s, scale)
    if align == "center":
        x = x - w // 2
    elif align == "right":
        x = x - w
    dx = 2 if (bold and scale >= 4) else 0
    for ch in s:
        g = FONT.get(ch, FONT[' '])
        rows = len(g)
        for r in range(rows):
            row = g[r]
            for k in range(5):
                if row[k] == '#':
                    c.rect(x + k * scale, y + r * scale,
                           x + (k + 1) * scale - 1, y + (r + 1) * scale - 1,
                           rgb)
                    if dx:
                        c.rect(x + k * scale + dx, y + r * scale,
                               x + (k + 1) * scale - 1 + dx,
                               y + (r + 1) * scale - 1, rgb)
        x += 6 * scale
    return w


def wrap(text, scale, max_w):
    lines, cur = [], ""
    for word in text.split(" "):
        t = (cur + " " + word).strip()
        if text_width(t, scale) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- build

def panel(c, x0, y0, x1, y1, accent):
    c.rect(x0, y0, x1, y1, (216, 210, 196))          # border
    c.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, (255, 255, 255))
    c.rect(x0 + 2, y0 + 2, x1 - 2, y0 + 2 + 16, accent)  # accent bar


def tanker_scene(c, x0, y0, x1, y1):
    """Mini illustration: tanker on a strait at dusk, explosion, radar."""
    c.grad_rect(x0, y0, x1, y1, [
        (0.0, (24, 48, 92)), (0.55, (90, 70, 110)), (0.75, (255, 140, 80)),
        (1.0, (255, 170, 100))])
    sea_y = y0 + (y1 - y0) * 0.62
    c.rect(x0, int(sea_y), x1, y1, (16, 42, 78))
    for wy in (int(sea_y) + 26, int(sea_y) + 62, int(sea_y) + 98):
        c.rect(x0 + 14, wy, x1 - 14, wy + 5, (40, 90, 140))
    # radar island, left
    ix0, ix1 = x0 + 16, x0 + 92
    c.poly([(ix0, y1), (ix0 + 8, int(sea_y) + 30), (ix1 - 8, int(sea_y) + 30),
            (ix1, y1)], (20, 30, 46))
    c.thick_line((ix0 + ix1) // 2, int(sea_y) + 30, (ix0 + ix1) // 2,
                 int(sea_y) - 34, (220, 220, 220), 6)
    c.sector((ix0 + ix1) // 2, int(sea_y) - 34, 34, 30, 180, 360,
             (235, 235, 235))
    # tanker, centre-right
    hx0, hx1 = x0 + 118, x1 - 18
    hy = int(sea_y) + 8
    c.poly([(hx0, hy), (hx1, hy), (hx1 - 16, hy + 52), (hx0 + 16, hy + 52)],
           (12, 14, 20))
    c.rect(hx0 + 18, hy - 34, hx0 + 76, hy, (178, 44, 34))
    c.rect(hx0 + 84, hy - 34, hx0 + 142, hy, (36, 90, 160))
    c.rect(hx0 + 150, hy - 34, hx0 + 208, hy, (214, 120, 30))
    c.rect(hx1 - 52, hy - 66, hx1 - 16, hy, (226, 226, 226))
    c.rect(hx1 - 48, hy - 60, hx1 - 20, hy - 44, (30, 60, 100))
    # explosion starburst above the tanker
    ex, ey = (hx0 + hx1) // 2 - 10, hy - 96
    for (rr, col) in ((86, (255, 140, 0)), (58, (255, 200, 40)),
                      (30, (255, 240, 140))):
        pts = []
        for i in range(16):
            ang = i * math.pi / 8
            r = rr if i % 2 == 0 else rr * 0.45
            pts.append((ex + r * math.cos(ang), ey + r * math.sin(ang)))
        c.poly(pts, col)
    # smoke puffs
    for (sx, sy, sr) in [(ex - 66, ey - 66, 26), (ex - 30, ey - 96, 32),
                          (ex + 18, ey - 84, 24)]:
        c.circle(sx, sy, sr, (70, 70, 78))

def build():
    W2, H2 = W * S, H * S
    c = Canvas(W2, H2)
    NAVY = (18, 38, 63)
    GOLD = (201, 162, 39)
    PAPER = (247, 243, 234)
    INK = (24, 24, 22)
    GREY = (107, 101, 88)
    RED = (178, 44, 34)
    c.rect(0, 0, W2 - 1, H2 - 1, PAPER)

    # ---- masthead
    c.rect(0, 0, W2 - 1, 300, NAVY)
    # globe mark
    c.circle(116, 156, 68, (255, 255, 255))
    c.circle(116, 156, 58, NAVY)
    c.rect(58, 150, 174, 162, (255, 255, 255))
    c.ellipse(116, 156, 26, 58, (255, 255, 255))
    c.ellipse(116, 156, 18, 58, NAVY)
    draw_text(c, 220, 100, "THE WORLD", 14, (255, 255, 255), bold=True)
    draw_text(c, 1970, 66, "FRIDAY", 8, GOLD, bold=True, align="right")
    draw_text(c, 1970, 150, "13 NOVEMBER 2026", 9, GOLD, bold=True,
              align="right")
    c.rect(0, 300, W2 - 1, 312, GOLD)

    # ---- lead story
    panel(c, 48, 340, 2000, 1040, RED)
    draw_text(c, 96, 384, "LEAD STORY  —  MIDDLE EAST", 6, RED, bold=True)
    hx = 96
    hy = 450
    for line in wrap("IRAN HITS U.S. RADAR, TANKERS BURN IN HORMUZ", 10, 1184):
        draw_text(c, hx, hy, line, 10, INK, bold=True)
        hy += 100
    by = hy + 24
    for line in wrap("Tehran says it destroyed a U.S. radar in Bahrain and "
                     "that four tankers were hit by blasts in the Strait of "
                     "Hormuz. Trump: \u201cWe don\u2019t need a deal with "
                     "Iran.\u201d", 5, 1184):
        draw_text(c, hx, by, line, 5, (52, 52, 48))
        by += 44
    tanker_scene(c, 1320, 380, 1952, 1000)

    # ---- middle row: three stories
    panels = [
        (48, 664, (118, 185, 0), "TECHNOLOGY",
         "NVIDIA CHIEF RESIGNS",
         "Jensen Huang quits as CEO and leaves the board; CFO Colette "
         "Kress takes over. Trump: \u201ca terrible thing.\u201d",
         "chip"),
        (692, 1308, (0, 87, 183), "WAR & DIPLOMACY",
         "EUROPE WINS A SEAT AT PEACE TALKS",
         "Kushner and Witkoff brief Zelenskyy after meeting Putin. Work "
         "begins on the largest prisoner swap.",
         "flag"),
        (1336, 1952, (192, 57, 43), "TRADE",
         "U.S. THREATENS TO DOUBLE MEXICO TARIFFS",
         "Trump warns of doubled duties unless migrant caravans heading "
         "north are stopped.",
         "bars"),
    ]
    for (px0, px1, accent, kicker, head, body, icon) in panels:
        panel(c, px0, 1068, px1, 1588, accent)
        draw_text(c, px0 + 48, 1124, kicker, 4, accent, bold=True)
        hy = 1180
        for line in wrap(head, 6, px1 - px0 - 96):
            draw_text(c, px0 + 48, hy, line, 6, INK, bold=True)
            hy += 56
        by = hy + 16
        for line in wrap(body, 4, px1 - px0 - 96):
            draw_text(c, px0 + 48, by, line, 4, (52, 52, 48))
            by += 38
        ix, iy = px1 - 96, 1116
        if icon == "chip":
            c.rect(ix, iy, ix + 72, iy + 72, (26, 26, 26))
            draw_text(c, ix + 36, iy + 18, "N", 8, (118, 185, 0),
                      bold=True, align="center")
        elif icon == "flag":
            c.rect(ix, iy, ix + 72, iy + 36, (0, 87, 183))
            c.rect(ix, iy + 36, ix + 72, iy + 72, (255, 215, 0))
        else:
            for i, bh in enumerate((24, 44, 66)):
                c.rect(ix + i * 26, iy + 72 - bh, ix + i * 26 + 18, iy + 72,
                       (192, 57, 43))

    # ---- ticker band
    c.rect(0, 1616, W2 - 1, 1816, NAVY)
    draw_text(c, 96, 1640, "IN BRIEF", 4, GOLD, bold=True)
    draw_text(c, 96, 1692,
              "MICROSOFT 365 OUTAGE: 130,000 REPORTS  \u2022  DOJ TO SEIZE "
              "$1.2BN IN BINANCE HACK", 4, (255, 255, 255))
    draw_text(c, 96, 1744,
              "BROOKLYN COLLAPSE: 8 DEAD  \u2022  HOUTHIS HIT SAUDI "
              "PIPELINE  \u2022  POPE LEO IN PERU", 4, (255, 255, 255))

    # ---- footer
    c.rect(48, 1844, 2000, 1848, (180, 174, 158))
    draw_text(c, 1024, 1890,
              "Compiled from global wires  \u2022  Friday, 13 November 2026",
              4, GREY, align="center")

    small = downscale2(c.buf, W2, H2)
    return encode_png(W, H, small)


def fallback():
    if os.path.exists(ASSET):
        os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
        shutil.copyfile(ASSET, OUT)
        return 0
    raise SystemExit("generation failed and no bundled entry.png found")


def main():
    try:
        png = build()
    except Exception:
        if os.environ.get("MAKEFUN_DEBUG"):
            raise
        return fallback()
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(png)
    return 0


if __name__ == "__main__":
    sys.exit(main())
