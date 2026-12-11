#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A deterministic, stdlib-only program. It draws one 1024x1024 PNG:
the fridge door has just opened on the leftovers' secret poker night.
Every face at the table is caught mid-hand, staring straight out at
whoever opened the door. The milk carton stands guard at the back,
the cake slice is pretending it was never touched, and the clock on
the back wall says exactly 3:00.

No network, no randomness, no third-party packages: shapes are filled
scanline by scanline into an RGB buffer and encoded as PNG by hand,
so two runs produce byte-identical output.
"""

import math
import os
import struct
import zlib

W = H = 1024
INK = (24, 28, 48)          # outline colour used everywhere
CREAM = (255, 246, 224)


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[i:i + 3 * n] = bytes(col) * n
        else:
            a = alpha / 255.0
            b = 1.0 - a
            r, g, bl = col
            px = self.px
            for j in range(i, i + 3 * n, 3):
                px[j] = int(px[j] * b + r * a)
                px[j + 1] = int(px[j + 1] * b + g * a)
                px[j + 2] = int(px[j + 2] * b + bl * a)

    def rect(self, x0, y0, x1, y1, col, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, col, alpha)

    def rrect(self, x0, y0, x1, y1, rad, col, alpha=255):
        for y in range(int(y0), int(y1) + 1):
            dy = 0
            if y < y0 + rad:
                dy = (y0 + rad) - y
            elif y > y1 - rad:
                dy = y - (y1 - rad)
            inset = 0
            if dy:
                inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy))
            self.span(y, x0 + inset, x1 - inset, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if -1.0 <= t <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                self.span(y, cx - dx, cx + dx, col, alpha)

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], col, alpha)

    def line(self, x0, y0, x1, y1, width, col, alpha=255):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, col, alpha)

    def ring(self, cx, cy, rx, ry, width, col, alpha=255):
        self.ellipse(cx, cy, rx, ry, col, alpha)
        # caller paints the middle back in; kept simple on purpose


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def eyes(c, cx, cy, gap, r, look=0):
    """Two wide, caught-in-the-act eyes staring out of the fridge."""
    for s in (-1, 1):
        ex = cx + s * gap
        c.ellipse(ex, cy, r + 4, r + 6, INK)
        c.ellipse(ex, cy, r, r + 2, (255, 255, 255))
        c.ellipse(ex + look, cy + 2, r * 0.48, r * 0.55, INK)
        c.ellipse(ex + look - r * 0.18, cy - r * 0.22, r * 0.16, r * 0.16,
                  (255, 255, 255))


def mouth_o(c, cx, cy, r):
    c.ellipse(cx, cy, r + 3, r + 5, INK)
    c.ellipse(cx, cy, r, r + 2, (96, 34, 44))


def bang(c, cx, cy, s=1.0):
    """A little yellow exclamation mark: the door just opened."""
    c.poly([(cx - 9 * s, cy - 34 * s), (cx + 9 * s, cy - 34 * s),
            (cx + 5 * s, cy + 8 * s), (cx - 5 * s, cy + 8 * s)], INK)
    c.poly([(cx - 6 * s, cy - 31 * s), (cx + 6 * s, cy - 31 * s),
            (cx + 3 * s, cy + 5 * s), (cx - 3 * s, cy + 5 * s)],
           (255, 205, 55))
    c.ellipse(cx, cy + 22 * s, 8 * s, 8 * s, INK)
    c.ellipse(cx, cy + 22 * s, 5 * s, 5 * s, (255, 205, 55))


def card(c, cx, cy, ang, pip):
    """One playing card, tilted, with a single bold pip."""
    w, h = 34, 48
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h)):
        pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
    big = [(cx + (x - cx) * 1.14, cy + (y - cy) * 1.10) for x, y in pts]
    c.poly(big, INK)
    c.poly(pts, (252, 250, 244))
    c.ellipse(cx, cy, 13, 13, pip)
    c.ellipse(cx - 16, cy - 30, 6, 6, pip)
    c.ellipse(cx + 16, cy + 30, 6, 6, pip)


def chips(c, cx, cy, col, n=4):
    for i in range(n):
        y = cy - i * 11
        c.ellipse(cx, y, 30, 11, INK)
        c.ellipse(cx, y - 3, 30, 11, col)
        c.ellipse(cx, y - 3, 17, 6, lerp(col, (255, 255, 255), 0.35))


def jar(c, x, y, w, h, body, lid):
    c.rrect(x - 3, y - 3, x + w + 3, y + h + 3, 12, INK)
    c.rrect(x, y, x + w, y + h, 10, body)
    c.rrect(x - 2, y - 16, x + w + 2, y + 4, 6, INK)
    c.rrect(x + 2, y - 13, x + w - 2, y + 1, 5, lid)
    c.rect(x + 8, y + 12, x + 16, y + h - 14, (255, 255, 255), 70)


def draw():
    c = Canvas(W, H, (10, 14, 34))

    # ---- the dark kitchen around the fridge --------------------------
    for y in range(H):
        c.span(y, 0, W - 1, lerp((16, 20, 48), (5, 7, 22), y / H))
    # a sliver of moonlit window, far left
    c.rrect(18, 120, 92, 330, 8, (38, 48, 92))
    c.rrect(26, 128, 84, 322, 6, (24, 34, 76))
    c.ellipse(58, 176, 17, 17, (240, 238, 210))
    c.ellipse(68, 168, 15, 15, (24, 34, 76))
    for sx, sy in ((36, 240), (72, 272), (44, 300)):
        c.ellipse(sx, sy, 3, 3, (220, 228, 255))

    # ---- fridge body --------------------------------------------------
    c.rrect(104, 44, 928, 986, 42, INK)
    c.rrect(116, 56, 916, 974, 36, (168, 190, 208))
    c.rrect(140, 82, 892, 948, 26, INK)
    for y in range(92, 940):                      # cold interior gradient
        t = (y - 92) / 848
        c.span(y, 150, 882, lerp((64, 110, 138), (26, 52, 84), t))
    # side walls catching the light
    c.poly([(150, 92), (196, 128), (196, 904), (150, 940)], (96, 142, 168), 160)
    c.poly([(882, 92), (836, 128), (836, 904), (882, 940)], (52, 88, 118), 170)

    # ---- bulb glow ----------------------------------------------------
    for r, a in ((330, 26), (250, 34), (175, 46), (110, 60), (62, 80)):
        c.ellipse(516, 150, r, r * 0.72, (255, 224, 140), a)
    c.rrect(486, 96, 546, 116, 6, INK)
    c.ellipse(516, 140, 30, 34, INK)
    c.ellipse(516, 140, 24, 28, (255, 240, 180))
    c.ellipse(506, 128, 8, 11, (255, 255, 240))

    # ---- clock: exactly 3:00 -----------------------------------------
    c.ellipse(238, 196, 58, 58, INK)
    c.ellipse(238, 196, 50, 50, CREAM)
    for k in range(12):
        a = k * math.pi / 6
        c.ellipse(238 + 41 * math.sin(a), 196 - 41 * math.cos(a), 3, 3, INK)
    c.line(238, 196, 238, 160, 8, INK)            # minute hand up
    c.line(238, 196, 272, 196, 10, INK)           # hour hand on 3
    c.ellipse(238, 196, 7, 7, (214, 64, 64))

    # ---- top shelf, background jars ----------------------------------
    c.rect(196, 316, 836, 330, INK)
    c.rect(196, 316, 836, 324, (190, 222, 236))
    jar(c, 640, 224, 62, 92, (226, 92, 84), (250, 210, 90))     # jam
    jar(c, 722, 238, 54, 78, (120, 190, 96), (240, 240, 240))  # pickles jar
    jar(c, 320, 232, 56, 84, (250, 176, 72), (90, 140, 220))   # marmalade
    # a sleepy bottle, pretending to be asleep
    c.rrect(796, 206, 830, 316, 12, INK)
    c.rrect(800, 210, 826, 312, 10, (70, 150, 120))
    c.rrect(806, 182, 820, 212, 5, (214, 64, 64))
    c.line(804, 262, 812, 266, 4, INK)
    c.line(816, 262, 824, 266, 4, INK)

    # ---- the poker table ----------------------------------------------
    # table shadow on the shelf below
    c.ellipse(516, 828, 330, 44, (10, 24, 44), 150)
    # characters behind the table are drawn before the table top

    # MILK CARTON, standing guard at the back, tallest at the table
    mx, my = 516, 470
    c.poly([(mx - 78, my - 118), (mx, my - 178), (mx + 78, my - 118),
            (mx + 78, my + 128), (mx - 78, my + 128)], INK)
    c.poly([(mx - 68, my - 112), (mx, my - 164), (mx + 68, my - 112),
            (mx + 68, my + 120), (mx - 68, my + 120)], (250, 250, 246))
    c.poly([(mx - 68, my - 112), (mx, my - 164), (mx + 68, my - 112)],
           (90, 160, 235))
    c.rect(mx - 68, my - 6, mx + 68, my + 44, (90, 160, 235))
    c.ellipse(mx, my + 19, 26, 19, (250, 250, 246))
    c.ellipse(mx, my + 19, 12, 9, (90, 160, 235))
    eyes(c, mx, my - 62, 30, 15)
    # stern guard brows
    c.line(mx - 48, my - 92, mx - 16, my - 80, 9, INK)
    c.line(mx + 48, my - 92, mx + 16, my - 80, 9, INK)
    c.line(mx - 14, my - 28, mx + 14, my - 28, 7, INK)   # flat mouth
    bang(c, mx + 108, my - 150, 0.9)

    # PIZZA SLICE, left of the table, cheese still stretching
    px, py = 282, 560
    c.poly([(px - 96, py - 118), (px + 96, py - 118), (px, py + 150)], INK)
    c.poly([(px - 84, py - 108), (px + 84, py - 108), (px, py + 132)],
           (252, 196, 84))
    c.rrect(px - 100, py - 150, px + 100, py - 104, 22, INK)
    c.rrect(px - 92, py - 142, px + 92, py - 112, 18, (226, 158, 84))
    for dx, dy in ((-52, -78), (52, -80), (0, -84), (34, 30), (-36, 40)):
        c.ellipse(px + dx, py + dy, 17, 17, INK)
        c.ellipse(px + dx, py + dy, 13, 13, (206, 62, 56))
        c.ellipse(px + dx - 4, py + dy - 4, 4, 4, (240, 130, 110))
    eyes(c, px, py - 40, 30, 15)
    mouth_o(c, px, py + 18, 12)
    # a cheese string dangling from the crust, mid-snack
    c.line(px + 62, py - 104, px + 74, py - 58, 7, (252, 214, 110))
    c.ellipse(px + 75, py - 52, 8, 11, (252, 214, 110))
    bang(c, px - 116, py - 150, 0.85)

    # CAKE SLICE, right of the table, one bite already missing
    kx, ky = 752, 560
    c.poly([(kx - 92, ky + 128), (kx - 92, ky - 62), (kx + 92, ky - 118),
            (kx + 92, ky + 128)], INK)
    c.poly([(kx - 80, ky + 118), (kx - 80, ky - 54), (kx + 80, ky - 106),
            (kx + 80, ky + 118)], (255, 238, 226))
    c.poly([(kx - 80, ky + 30), (kx + 80, ky - 8), (kx + 80, ky + 34),
            (kx - 80, ky + 72)], (246, 150, 178))
    c.poly([(kx - 80, ky - 54), (kx + 80, ky - 106), (kx + 80, ky - 66),
            (kx - 80, ky - 16)], (255, 196, 214))
    # frosting drips down the cut face
    for dx, ln in ((-58, 34), (-22, 22), (16, 40), (52, 26)):
        top = ky - 80 - dx // 3
        c.rrect(kx + dx - 9, top, kx + dx + 9, top + ln, 9, (255, 196, 214))
    # the bite: cold-blue circles eaten out of the top corner, with
    # tooth scallops so it reads as a bite, not a shadow
    c.ellipse(kx + 90, ky - 98, 27, 27, (52, 96, 128))
    c.ellipse(kx + 62, ky - 118, 18, 18, (56, 100, 132))
    c.ellipse(kx + 96, ky - 70, 16, 16, (50, 94, 126))
    # crumbs on its chin: it was definitely not touched
    for dx, dy in ((-30, 104), (-6, 112), (22, 102)):
        c.ellipse(kx + dx, ky + dy, 5, 5, (226, 170, 120))
    # cherry on top, wearing it like a hat it hopes you won't notice
    c.line(kx - 6, ky - 96, kx + 14, ky - 140, 6, (70, 130, 70))
    c.ellipse(kx - 8, ky - 88, 24, 24, INK)
    c.ellipse(kx - 8, ky - 88, 19, 19, (214, 44, 64))
    c.ellipse(kx - 15, ky - 95, 6, 6, (255, 170, 180))
    eyes(c, kx - 4, ky + 8, 29, 14)
    mouth_o(c, kx - 4, ky + 92, 10)
    bang(c, kx + 118, ky - 168, 0.85)

    # table top over their lower halves
    c.ellipse(516, 712, 336, 104, INK)
    c.ellipse(516, 700, 336, 104, (122, 82, 52))
    c.ellipse(516, 694, 306, 90, INK)
    c.ellipse(516, 690, 298, 86, (34, 128, 92))
    c.ellipse(516, 684, 250, 66, (42, 146, 104))

    # cards and chips: the evidence
    card(c, 420, 676, -0.35, (214, 44, 64))
    card(c, 486, 700, 0.18, INK)
    card(c, 586, 688, -0.12, (214, 44, 64))
    card(c, 648, 662, 0.42, INK)
    card(c, 516, 648, 0.05, (214, 44, 64))
    chips(c, 330, 706, (214, 64, 64), 5)
    chips(c, 706, 712, (70, 120, 230), 4)
    chips(c, 612, 736, (250, 200, 70), 3)
    chips(c, 428, 742, (120, 200, 110), 3)
    # a suspicious little pile of peas they are betting with
    for dx, dy in ((0, 0), (26, 6), (-24, 8), (12, -12), (-12, -10)):
        c.ellipse(516 + dx, 742 + dy, 13, 13, INK)
        c.ellipse(516 + dx, 742 + dy, 10, 10, (110, 200, 84))

    # little hands frozen on their cards, caught mid-grab
    for hx, hy, col in ((392, 646, (252, 196, 84)), (656, 636, (255, 238, 226)),
                        (466, 622, (250, 250, 246))):
        c.ellipse(hx, hy, 16, 14, INK)
        c.ellipse(hx, hy, 11, 9, col)

    # PICKLE, front left, small but all-in
    gx, gy = 238, 806
    c.ellipse(gx, gy, 52, 96, INK)
    c.ellipse(gx, gy, 44, 88, (84, 168, 74))
    c.ellipse(gx - 14, gy - 6, 18, 72, (110, 196, 92))
    for dx, dy in ((-22, -52), (18, -30), (-16, 26), (20, 52), (0, 74)):
        c.ellipse(gx + dx, gy + dy, 6, 6, (60, 130, 54))
    eyes(c, gx, gy - 34, 20, 11)
    mouth_o(c, gx, gy + 16, 8)
    c.line(gx + 40, gy + 30, gx + 84, gy + 6, 14, INK)
    c.line(gx + 40, gy + 30, gx + 84, gy + 6, 8, (84, 168, 74))
    bang(c, gx - 72, gy - 104, 0.7)

    # EGG, front right, yolk face, has seen things
    ex, ey = 800, 812
    c.ellipse(ex, ey, 66, 84, INK)
    c.ellipse(ex, ey, 58, 76, (252, 250, 244))
    c.ellipse(ex, ey + 12, 38, 38, INK)
    c.ellipse(ex, ey + 12, 33, 33, (252, 176, 52))
    eyes(c, ex, ey + 2, 16, 9)
    mouth_o(c, ex, ey + 34, 7)
    bang(c, ex + 78, ey - 96, 0.7)

    # ---- crisper drawer with carrot witnesses -------------------------
    c.rrect(300, 858, 732, 936, 16, INK)
    c.rrect(310, 866, 722, 928, 12, (140, 196, 216), 120)
    for i, cx in enumerate((392, 516, 640)):
        c.poly([(cx - 26, 926), (cx + 26, 926), (cx, 838)], INK)
        c.poly([(cx - 19, 922), (cx + 19, 922), (cx, 848)], (244, 130, 52))
        c.line(cx, 848, cx - 16, 816, 9, (70, 170, 80))
        c.line(cx, 848, cx + 4, 810, 9, (84, 190, 92))
        c.line(cx, 848, cx + 20, 820, 9, (70, 170, 80))
        eyes(c, cx, 884, 11, 6)
    c.rrect(310, 866, 722, 928, 12, (170, 220, 240), 46)

    # table legs down to the shelf the game is secretly played on
    c.rect(300, 776, 322, 846, INK)
    c.rect(710, 776, 732, 846, INK)

    # the open door's edge and handle, swung toward the viewer on the
    # right, so the box reads as a fridge and not a window
    c.poly([(892, 82), (958, 150), (958, 900), (892, 948)], INK)
    c.poly([(892, 96), (946, 158), (946, 888), (892, 934)], (150, 176, 196))
    c.poly([(892, 140), (930, 188), (930, 330), (892, 330)], (196, 220, 234))
    c.poly([(892, 380), (930, 380), (930, 540), (892, 540)], (196, 220, 234))
    c.rrect(900, 258, 922, 318, 6, (240, 150, 90))
    c.rrect(900, 468, 922, 528, 6, (150, 210, 140))
    c.rrect(928, 560, 944, 700, 8, INK)
    c.rrect(932, 566, 940, 694, 5, (220, 234, 244))
    # hinges on the left frame
    for hy in (210, 520, 820):
        c.rrect(116, hy, 142, hy + 44, 6, INK)
        c.rrect(121, hy + 5, 137, hy + 39, 4, (120, 142, 162))

    # ---- cold mist spilling out ---------------------------------------
    for cx, cy, rx, a in ((300, 958, 190, 52), (560, 972, 240, 44),
                          (800, 956, 170, 52), (516, 940, 300, 30)):
        c.ellipse(cx, cy, rx, 30, (210, 236, 250), a)

    # frost sparkles on the interior walls
    for sx, sy in ((206, 420), (838, 452), (222, 640), (824, 640),
                   (196, 790), (848, 300), (356, 150), (700, 168)):
        c.line(sx - 9, sy, sx + 9, sy, 4, (220, 242, 255), 170)
        c.line(sx, sy - 9, sx, sy + 9, 4, (220, 242, 255), 170)

    # vignette: the kitchen stays dark, the fridge is the stage
    for i in range(46):
        a = int(120 * (1 - i / 46))
        c.rect(0, i, W - 1, i, (4, 6, 18), a)
        c.rect(0, H - 1 - i, W - 1, H - 1 - i, (4, 6, 18), a)
        c.rect(i, 0, i, H - 1, (4, 6, 18), a)
        c.rect(W - 1 - i, 0, W - 1 - i, H - 1, (4, 6, 18), a)
    return c


def png_bytes(c):
    raw = bytearray()
    stride = c.w * 3
    for y in range(c.h):
        raw.append(0)
        raw += c.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
    data = png_bytes(draw())
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
