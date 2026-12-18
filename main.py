#!/usr/bin/env python3
"""Trophy Loaf: a tiny robot baker hoists its lopsided sourdough.

Round-2 entry for make.fun "One Image: A Friendly Robot Trying to Bake
Bread". The program draws one square 1024x1024 PNG with nothing but the
Python standard library (its own tiny rasteriser + PNG writer), so it
runs identically in any sandbox with no network and no packages.

Three original candidate concepts drafted for this round:
  1. TROPHY LOAF (chosen): the tiny robot stands on tiptoe atop a stack
     of exactly 3 cookbooks, hoisting a loaf wider than its whole body
     overhead like a championship trophy. The loaf's right side droops
     like it is melting, one oven mitt dangles off the tray, flour is
     everywhere, and the robot gazes up in pure pride. One glance tells
     the whole story: tiny baker, huge imperfect loaf, total triumph.
  2. HUG LOAF (rejected): robot hugging a loaf bigger than itself, cheek
     pressed to the crust. Sweet, but the loaf hides the robot's body
     and arms, so "proudly holding" reads weakly at thumbnail size.
  3. LEANING TOWER (rejected): loaf presented on a tray, leaning like a
     famous tower while the robot steadies it with one finger. Funny,
     but the tray-at-waist staging is the most common composition in
     this field and the lean alone is a weaker comic beat than the
     tiptoe trophy hoist on the cookbook stack.

Chosen because it is the most specific (3 numbered cookbooks, one
dangling mitt, one tiptoe foot), the freshest staging (overhead trophy
hoist instead of waist-level tray), and the clearest silhouette: giant
drooping loaf on top, tiny proud robot underneath, books below.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
CREAM = (255, 240, 214)
PEACH = (255, 214, 165)
WALL_TOP = (255, 232, 196)
WALL_BOT = (255, 205, 150)
ARCH = (168, 220, 205)
ARCH_DEEP = (110, 190, 175)
SUN = (255, 214, 110)
INK = (38, 52, 58)
TEAL = (45, 145, 140)
TEAL_DARK = (28, 105, 104)
MINT = (126, 211, 198)
MINT_LIGHT = (178, 232, 220)
FACE = (255, 248, 232)
CORAL = (244, 110, 92)
CORAL_DARK = (214, 80, 66)
PINK = (255, 166, 150)
CRUST = (176, 92, 30)
CRUST_DARK = (140, 66, 22)
LOAF = (233, 155, 63)
LOAF_LIGHT = (247, 186, 96)
SCORE = (255, 230, 184)
FLOUR = (255, 252, 244)
WOOD = (176, 116, 70)
WOOD_DARK = (146, 90, 52)
MUSTARD = (240, 183, 66)
WHITE = (255, 255, 255)


class Canvas:
    """A minimal RGB rasteriser with anti-aliased signed-distance shapes."""

    def __init__(self, width=W, height=H):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def blend(self, x, y, color, alpha):
        if alpha <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if alpha > 1.0:
            alpha = 1.0
        i = (y * self.w + x) * 3
        inv = 1.0 - alpha
        self.px[i] = int(color[0] * alpha + self.px[i] * inv)
        self.px[i + 1] = int(color[1] * alpha + self.px[i + 1] * inv)
        self.px[i + 2] = int(color[2] * alpha + self.px[i + 2] * inv)

    def gradient(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            row = bytes((r, g, b)) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def _scan(self, x0, y0, x1, y1, sdf, color, alpha=1.0):
        x0 = max(0, int(math.floor(x0)))
        y0 = max(0, int(math.floor(y0)))
        x1 = min(self.w - 1, int(math.ceil(x1)))
        y1 = min(self.h - 1, int(math.ceil(y1)))
        px, width = self.px, self.w
        cr, cg, cb = color
        for y in range(y0, y1 + 1):
            base = y * width * 3
            for x in range(x0, x1 + 1):
                d = sdf(x + 0.5, y + 0.5)
                if d >= 0.5:
                    continue
                i = base + x * 3
                if alpha >= 1.0 and d <= -0.5:
                    px[i], px[i + 1], px[i + 2] = cr, cg, cb
                else:
                    a = alpha * min(1.0, 0.5 - d)
                    inv = 1.0 - a
                    px[i] = int(cr * a + px[i] * inv)
                    px[i + 1] = int(cg * a + px[i + 1] * inv)
                    px[i + 2] = int(cb * a + px[i + 2] * inv)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        reach = max(rx, ry) + 2

        def sdf(x, y):
            dx, dy = x - cx, y - cy
            lx = dx * cos_r + dy * sin_r
            ly = -dx * sin_r + dy * cos_r
            q = math.sqrt((lx / rx) ** 2 + (ly / ry) ** 2)
            return (q - 1.0) * min(rx, ry)

        self._scan(cx - reach, cy - reach, cx + reach, cy + reach,
                   sdf, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rrect(self, cx, cy, w, h, r, color, alpha=1.0, rot=0.0):
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        reach = math.hypot(w, h) / 2 + 2
        hw, hh = w / 2 - r, h / 2 - r

        def sdf(x, y):
            dx, dy = x - cx, y - cy
            lx = abs(dx * cos_r + dy * sin_r) - hw
            ly = abs(-dx * sin_r + dy * cos_r) - hh
            ax, ay = max(lx, 0.0), max(ly, 0.0)
            return math.hypot(ax, ay) + min(max(lx, ly), 0.0) - r

        self._scan(cx - reach, cy - reach, cx + reach, cy + reach,
                   sdf, color, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=1.0):
        r = width / 2
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy or 1.0

        def sdf(x, y):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length_sq))
            return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) - r

        self._scan(min(x1, x2) - r - 2, min(y1, y2) - r - 2,
                   max(x1, x2) + r + 2, max(y1, y2) + r + 2, sdf, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            self.capsule(x1, y1, x2, y2, width, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0 = max(0, int(math.floor(min(xs))))
        x1 = min(self.w - 1, int(math.ceil(max(xs))))
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(points)
        edges = [(points[i], points[(i + 1) % n]) for i in range(n)]
        for y in range(y0, y1 + 1):
            # Four sub-rows give smooth edges; spans fill in one pass.
            coverage = {}
            for sub in (0.125, 0.375, 0.625, 0.875):
                py = y + sub
                crosses = []
                for (xi, yi), (xj, yj) in edges:
                    if (yi > py) != (yj > py):
                        crosses.append(xi + (py - yi) * (xj - xi) / (yj - yi))
                crosses.sort()
                for left, right in zip(crosses[::2], crosses[1::2]):
                    start = max(x0, int(math.floor(left)))
                    end = min(x1, int(math.ceil(right)))
                    for x in range(start, end + 1):
                        overlap = min(right, x + 1) - max(left, x)
                        if overlap > 0:
                            coverage[x] = coverage.get(x, 0.0) + overlap / 4.0
            for x, cover in coverage.items():
                self.blend(x, y, color, alpha * min(1.0, cover))

    def arc(self, cx, cy, rx, ry, start, end, width, color, alpha=1.0):
        steps = max(8, int(abs(end - start) * max(rx, ry) / 6))
        points = [
            (cx + rx * math.cos(start + (end - start) * i / steps),
             cy + ry * math.sin(start + (end - start) * i / steps))
            for i in range(steps + 1)
        ]
        self.polyline(points, width, color, alpha)

    def heart(self, cx, cy, size, color, alpha=1.0):
        points = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t)
                 - 2 * math.cos(3 * t) - math.cos(4 * t))
            points.append((cx + x * size / 16, cy - y * size / 16))
        self.polygon(points, color, alpha)

    def sparkle(self, cx, cy, size, color, alpha=1.0):
        points = []
        for i in range(8):
            angle = math.pi * i / 4
            r = size if i % 2 == 0 else size * 0.32
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        self.polygon(points, color, alpha)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw.extend(self.px[y * stride:(y + 1) * stride])

        def chunk(kind, data):
            body = kind + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h,
                                            8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


# ------------------------------------------------------------------ helpers
def arch_points(cx, top, width, bottom):
    """Points for a rounded-top arch window."""
    r = width / 2
    points = [(cx - r, bottom), (cx - r, top + r)]
    for i in range(1, 33):
        angle = math.pi - math.pi * i / 32
        points.append((cx + r * math.cos(angle), top + r - r * math.sin(angle)))
    points.append((cx + r, bottom))
    return points


def digit(cv, cx, cy, size, value, color):
    """Tiny stroke digits, used for the cookbook spine numbers."""
    w, h = size * 0.55, size
    x0, x1 = cx - w / 2, cx + w / 2
    y0, ym, y1 = cy - h / 2, cy, cy + h / 2
    segs = {
        "a": (x0, y0, x1, y0), "b": (x1, y0, x1, ym), "c": (x1, ym, x1, y1),
        "d": (x0, y1, x1, y1), "e": (x0, ym, x0, y1), "f": (x0, y0, x0, ym),
        "g": (x0, ym, x1, ym),
    }
    table = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd",
             "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
             "8": "abcdefg", "9": "abfgcd"}
    for name in table[str(value)]:
        x1s, y1s, x2s, y2s = segs[name]
        cv.capsule(x1s, y1s, x2s, y2s, max(3.0, size * 0.14), color)


def number(cv, cx, cy, size, text, color):
    step = size * 0.72
    start = cx - step * (len(text) - 1) / 2
    for i, ch in enumerate(text):
        digit(cv, start + i * step, cy, size, ch, color)


def flour_patch(cv, cx, cy, scale, alpha=0.92):
    """An irregular white flour splotch made of overlapping blobs."""
    blobs = [(0, 0, 1.0), (-0.8, 0.25, 0.62), (0.85, 0.2, 0.7),
             (-0.35, -0.45, 0.55), (0.45, -0.4, 0.5), (0.1, 0.5, 0.6)]
    for dx, dy, s in blobs:
        cv.ellipse(cx + dx * scale, cy + dy * scale,
                   scale * s, scale * s * 0.72, FLOUR, alpha)


def smooth_blob(cv, points, color, alpha=1.0, rounds=3):
    """Fill a hand-plotted outline after Chaikin corner-cutting."""
    pts = points
    for _ in range(rounds):
        nxt = []
        for i, (x1, y1) in enumerate(pts):
            x2, y2 = pts[(i + 1) % len(pts)]
            nxt.append((x1 * 0.75 + x2 * 0.25, y1 * 0.75 + y2 * 0.25))
            nxt.append((x1 * 0.25 + x2 * 0.75, y1 * 0.25 + y2 * 0.75))
        pts = nxt
    cv.polygon(pts, color, alpha)


def steam_curl(cv, cx, cy, scale, color):
    points = []
    for i in range(25):
        t = i / 24
        points.append((cx + math.sin(t * math.pi * 2.2) * scale * 0.35,
                       cy - t * scale * 2.2))
    cv.polyline(points, scale * 0.34, color, 0.55)


# ------------------------------------------------------------------- scene
def draw_background(cv):
    cv.gradient(WALL_TOP, WALL_BOT)
    # Big soft arch window behind the hero, like a bakery sunrise.
    cv.polygon(arch_points(512, 58, 700, 940), ARCH)
    cv.polygon(arch_points(512, 86, 644, 940), (196, 233, 216))
    cv.circle(512, 330, 215, SUN, 0.5)
    cv.circle(512, 330, 160, SUN, 0.45)
    # Window mullions, kept faint so they never fight the silhouette.
    cv.capsule(512, 92, 512, 940, 10, ARCH_DEEP, 0.35)
    cv.capsule(196, 470, 828, 470, 10, ARCH_DEEP, 0.3)
    # Two tiny shelves with jars at the edges: kitchen, but uncluttered.
    for side_x, flip in ((96, 1), (928, -1)):
        cv.rrect(side_x, 300, 150, 16, 8, WOOD)
        cv.rrect(side_x - 34 * flip, 252, 52, 82, 12, TEAL)
        cv.rrect(side_x - 34 * flip, 214, 56, 16, 7, TEAL_DARK)
        cv.ellipse(side_x - 34 * flip, 258, 17, 24, MINT_LIGHT, 0.8)
        cv.rrect(side_x + 38 * flip, 262, 44, 62, 11, CORAL)
        cv.rrect(side_x + 38 * flip, 234, 48, 14, 7, CORAL_DARK)
        cv.ellipse(side_x + 38 * flip, 266, 13, 18, PINK, 0.85)
    # Rolling pin on the left wall, wooden spoon on the right.
    cv.capsule(52, 520, 124, 520, 34, WOOD)
    cv.capsule(30, 520, 56, 520, 13, WOOD_DARK)
    cv.capsule(120, 520, 146, 520, 13, WOOD_DARK)
    cv.capsule(64, 510, 112, 510, 6, PEACH, 0.8)
    cv.capsule(936, 430, 936, 520, 11, WOOD_DARK)
    cv.ellipse(936, 556, 27, 40, WOOD)
    cv.ellipse(936, 552, 17, 29, WOOD_DARK, 0.55)
    # Counter the cookbook stack stands on.
    cv.rrect(512, 978, 1100, 110, 26, WOOD)
    cv.rrect(512, 936, 1100, 26, 12, WOOD_DARK)
    for x in range(70, 1000, 150):
        cv.capsule(x, 962, x + 84, 962, 5, WOOD_DARK, 0.35)


def draw_books(cv):
    """Exactly 3 cookbooks; the robot needs all of them to reach."""
    cv.ellipse(512, 946, 300, 26, INK, 0.18)
    books = [
        (512, 912, 430, 56, CORAL, CORAL_DARK, "101"),
        (498, 858, 386, 54, TEAL, TEAL_DARK, "7"),
        (524, 806, 338, 52, MUSTARD, (196, 140, 34), "3"),
    ]
    for cx, cy, w, h, cover, spine, label in books:
        cv.rrect(cx, cy, w, h, 12, cover)
        cv.rrect(cx + w / 2 - 44, cy, 76, h - 14, 7, CREAM)
        for i in range(3):
            cv.capsule(cx + w / 2 - 74, cy - 12 + i * 12,
                       cx + w / 2 - 16, cy - 12 + i * 12, 4, PEACH)
        cv.rrect(cx - w / 2 + 26, cy, 20, h - 10, 8, spine)
        number(cv, cx - w / 2 + 92, cy + 7, 28, label, WHITE)
        cv.heart(cx + w / 2 - 128, cy - 2, 15, WHITE, 0.9)
    flour_patch(cv, 420, 778, 30, 0.85)
    flour_patch(cv, 640, 780, 22, 0.8)


def draw_loaf(cv):
    """The hero: a huge sourdough, tall on the left, drooping on the right."""
    outline = [
        (248, 318), (214, 252), (232, 172), (300, 108), (402, 76),
        (508, 82), (596, 112), (664, 158), (738, 218), (798, 292),
        (794, 366), (742, 398), (692, 350), (640, 322), (560, 334),
        (420, 336),
        (322, 332),
    ]
    smooth_blob(cv, outline, CRUST_DARK)
    inner = [(512 + (x - 512) * 0.965, 214 + (y - 214) * 0.95 - 5)
             for x, y in outline]
    smooth_blob(cv, inner, CRUST)
    top = [(500 + (x - 500) * 0.92, 206 + (y - 206) * 0.88 - 8)
           for x, y in outline]
    smooth_blob(cv, top, LOAF)
    cv.ellipse(388, 150, 142, 66, LOAF_LIGHT, 0.8, rot=-0.12)
    cv.ellipse(600, 192, 92, 44, LOAF_LIGHT, 0.55, rot=0.18)
    # A crease where the heavy right lobe folds over and sags.
    cv.arc(648, 238, 58, 74, math.pi * 0.55, math.pi * 1.25, 10,
           CRUST_DARK, 0.45)
    cv.arc(660, 240, 52, 68, math.pi * 0.6, math.pi * 1.2, 6,
           LOAF_LIGHT, 0.7)
    # Three proud scoring slashes across the tall dome.
    for i, (sx, sy) in enumerate(((302, 176), (398, 138), (494, 146))):
        cv.arc(sx, sy + 48, 56, 50, math.pi * 1.16, math.pi * 1.74,
               18 - i * 2, SCORE)
        cv.arc(sx, sy + 48, 56, 50, math.pi * 1.23, math.pi * 1.67,
               7, WHITE, 0.85)
    # One small slash on the drooping lobe, sliding downhill with it.
    cv.arc(700, 272, 44, 38, math.pi * 1.12, math.pi * 1.64, 13, SCORE)
    # Flour dusting baked onto the crust.
    flour_patch(cv, 330, 112, 32, 0.75)
    flour_patch(cv, 548, 112, 24, 0.65)
    flour_patch(cv, 722, 232, 18, 0.55)
    # Toasted speckles.
    for x, y, r in ((272, 252, 9), (360, 284, 7), (478, 276, 8),
                    (584, 292, 7), (742, 318, 6), (436, 96, 6)):
        cv.ellipse(x, y, r, r * 0.7, CRUST_DARK, 0.5)
    # Tray the loaf is hoisted on, narrower than the loaf itself.
    cv.ellipse(512, 344, 272, 30, TEAL_DARK)
    cv.ellipse(512, 337, 272, 28, TEAL)
    cv.ellipse(512, 333, 232, 20, MINT_LIGHT, 0.75)
    cv.ellipse(512, 348, 112, 11, TEAL_DARK, 0.8)


def draw_robot(cv):
    # Legs: left foot planted, right foot on tiptoe, wobbling with effort.
    cv.capsule(462, 716, 452, 776, 34, TEAL_DARK)
    cv.capsule(562, 716, 592, 762, 34, TEAL_DARK)
    cv.ellipse(446, 784, 44, 19, CORAL)
    cv.ellipse(446, 778, 44, 15, CORAL_DARK, 0.35)
    cv.ellipse(606, 772, 40, 17, CORAL, rot=0.55)
    # Wobble arcs by the tiptoe.
    cv.arc(650, 748, 34, 30, -0.7, 0.9, 6, TEAL_DARK, 0.55)
    cv.arc(664, 744, 52, 46, -0.6, 0.8, 6, TEAL_DARK, 0.35)
    # Arms stretched straight up in a V, holding the tray overhead.
    cv.capsule(408, 596, 276, 380, 40, TEAL_DARK)
    cv.capsule(616, 596, 748, 380, 40, TEAL_DARK)
    cv.capsule(408, 596, 276, 380, 26, MINT)
    cv.capsule(616, 596, 748, 380, 26, MINT)
    # Shoulder joints.
    cv.circle(408, 596, 34, TEAL)
    cv.circle(616, 596, 34, TEAL)
    cv.circle(408, 596, 15, MINT_LIGHT)
    cv.circle(616, 596, 15, MINT_LIGHT)
    # Body: a round mint tin with a cream belly panel.
    cv.rrect(512, 648, 268, 196, 78, TEAL_DARK)
    cv.rrect(512, 642, 252, 184, 72, MINT)
    # Apron: bib, shoulder straps, skirt, coral pocket, wheat sprig.
    cv.capsule(466, 562, 480, 612, 13, WHITE)
    cv.capsule(558, 562, 544, 612, 13, WHITE)
    cv.rrect(512, 618, 118, 64, 20, WHITE, 0.97)
    cv.rrect(512, 684, 176, 92, 30, WHITE, 0.97)
    cv.capsule(436, 648, 588, 648, 11, CORAL)
    cv.rrect(512, 692, 84, 50, 14, CORAL)
    cv.rrect(512, 674, 84, 14, 7, CORAL_DARK)
    cv.capsule(512, 712, 512, 680, 6, MUSTARD)
    for dy in (0, 11, 22):
        cv.ellipse(499, 688 + dy, 12, 6, MUSTARD, rot=-0.7)
        cv.ellipse(525, 688 + dy, 12, 6, MUSTARD, rot=0.7)
    # Flour handprint slapped on the teal body: evidence of hard work.
    cv.ellipse(414, 656, 16, 19, FLOUR, 0.95)
    for dx, dy in ((-19, -15), (-7, -23), (7, -23), (19, -13)):
        cv.capsule(414 + dx * 0.5, 645, 414 + dx, 645 + dy + 8, 10, FLOUR, 0.95)
    flour_patch(cv, 596, 640, 20, 0.8)
    # Neck and head.
    cv.rrect(512, 552, 64, 34, 12, TEAL_DARK)
    # Ear dials.
    cv.circle(352, 468, 34, CORAL)
    cv.circle(672, 468, 34, CORAL)
    cv.circle(352, 468, 18, MUSTARD)
    cv.circle(672, 468, 18, MUSTARD)
    cv.circle(352, 468, 7, CORAL_DARK)
    cv.circle(672, 468, 7, CORAL_DARK)
    # Head shell and face screen.
    cv.rrect(512, 462, 322, 244, 96, TEAL_DARK)
    cv.rrect(512, 456, 306, 232, 90, MINT)
    cv.rrect(512, 470, 262, 190, 76, FACE)
    # Rosy cheeks.
    cv.ellipse(414, 512, 34, 20, PINK, 0.9)
    cv.ellipse(610, 512, 34, 20, PINK, 0.9)
    # Huge glossy eyes gazing UP at the loaf in adoration.
    for ex in (456, 568):
        cv.ellipse(ex, 464, 38, 47, WHITE)
        cv.ellipse(ex, 452, 34, 42, INK)
        cv.circle(ex - 12, 430, 13, WHITE)
        cv.circle(ex + 13, 464, 6, WHITE, 0.9)
        cv.ellipse(ex, 502, 26, 9, WHITE, 0.9)
    # Raised, delighted eyebrows.
    cv.arc(456, 412, 40, 26, math.pi * 1.15, math.pi * 1.85, 9, INK)
    cv.arc(568, 412, 40, 26, math.pi * 1.15, math.pi * 1.85, 9, INK)
    # Small open smile of pure pride, tongue peeking out.
    cv.ellipse(512, 526, 34, 26, INK)
    cv.rrect(512, 508, 76, 22, 10, FACE)
    cv.ellipse(512, 540, 20, 12, PINK)
    cv.arc(512, 512, 36, 28, math.pi * 0.12, math.pi * 0.88, 8, INK)
    # Tiny nose rivet.
    cv.circle(512, 496, 7, CORAL)
    # Flour all over the head, plus one heroic smear across the forehead.
    flour_patch(cv, 416, 384, 22, 0.95)
    cv.capsule(452, 402, 548, 390, 13, FLOUR, 0.8)
    cv.ellipse(398, 486, 16, 11, FLOUR, 0.9, rot=0.5)
    # Tiny chef hat perched at a jaunty angle on the right of the head,
    # squashed sideways by the tray it is holding up.
    cv.ellipse(656, 392, 52, 34, WHITE, rot=-0.4)
    cv.circle(626, 372, 30, WHITE)
    cv.circle(666, 362, 33, WHITE)
    cv.circle(696, 384, 26, WHITE)
    cv.rrect(660, 404, 94, 27, 12, CREAM, rot=-0.4)
    cv.capsule(626, 418, 694, 394, 7, PEACH, 0.9)
    flour_patch(cv, 662, 366, 14, 0.9)
    # Antenna with a cherry-red bobble poking out on the left.
    cv.capsule(392, 392, 344, 348, 10, TEAL_DARK)
    cv.circle(340, 342, 17, CORAL)
    cv.circle(334, 336, 6, WHITE, 0.9)
    # Hands gripping the tray rim, fingers curled over the edge.
    for hx in (272, 752):
        cv.circle(hx, 362, 30, TEAL)
        cv.circle(hx, 358, 21, MINT)
        for dx in (-18, 0, 18):
            cv.capsule(hx + dx, 348, hx + dx, 324, 13, MINT)
            cv.circle(hx + dx, 322, 8, MINT_LIGHT)
    flour_patch(cv, 272, 368, 16, 0.9)
    flour_patch(cv, 752, 368, 16, 0.9)


def draw_finish(cv):
    # One oven mitt dangling off the tray by its loop: the mishap.
    cv.arc(806, 372, 20, 26, math.pi, math.pi * 2, 7, CORAL_DARK)
    cv.rrect(806, 436, 74, 104, 34, CORAL, rot=0.22)
    cv.ellipse(766, 452, 24, 34, CORAL, rot=0.7)
    cv.rrect(798, 398, 78, 24, 11, CREAM, rot=0.22)
    cv.heart(808, 448, 17, WHITE, 0.92)
    cv.arc(862, 420, 30, 40, -0.8, 0.7, 6, CORAL_DARK, 0.5)
    # Steam curls and a little heart rising off the warm loaf.
    steam_curl(cv, 330, 92, 26, WHITE)
    steam_curl(cv, 512, 66, 30, WHITE)
    steam_curl(cv, 660, 104, 22, WHITE)
    cv.heart(512, 44, 20, CORAL, 0.95)
    # Flour puffs drifting around the tray and shoulders.
    for x, y, s, a in ((196, 330, 26, 0.8), (838, 300, 22, 0.75),
                       (250, 470, 18, 0.6), (786, 520, 20, 0.6),
                       (330, 640, 16, 0.55), (700, 660, 15, 0.55)):
        flour_patch(cv, x, y, s, a)
    # Falling flour specks.
    for x, y, r in ((238, 210, 6), (806, 170, 7), (176, 560, 5),
                    (858, 620, 6), (292, 742, 5), (742, 756, 5),
                    (150, 380, 5), (886, 430, 5)):
        cv.circle(x, y, r, FLOUR, 0.85)
    # Celebration sparkles framing the trophy moment.
    for x, y, s, color in ((168, 128, 26, MUSTARD), (868, 108, 30, MUSTARD),
                           (120, 660, 20, CORAL), (908, 700, 22, CORAL),
                           (214, 806, 17, TEAL), (824, 822, 17, TEAL)):
        cv.sparkle(x, y, s, color, 0.95)


def main():
    cv = Canvas()
    draw_background(cv)
    draw_books(cv)
    draw_loaf(cv)
    draw_robot(cv)
    draw_finish(cv)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = cv.save_png(path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
