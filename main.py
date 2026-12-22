#!/usr/bin/env python3
"""Corgi astronaut slurping ramen in zero gravity.

Pure-stdlib rasterizer: draws a rich, shaded 1024x1024 scene and writes
entry.png into MAKEFUN_OUTPUT_DIR (falling back to /output).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
px = bytearray(W * H * 3)
CLIP = None  # (cx, cy, r) circular clip or None
rng = random.Random(20261223)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def put(x, y, color, alpha=1.0):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    if CLIP is not None:
        dx = x - CLIP[0]
        dy = y - CLIP[1]
        if dx * dx + dy * dy > CLIP[2] * CLIP[2]:
            return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        px[i] = clamp(color[0])
        px[i + 1] = clamp(color[1])
        px[i + 2] = clamp(color[2])
    else:
        px[i] = clamp(px[i] * (1 - alpha) + color[0] * alpha)
        px[i + 1] = clamp(px[i + 1] * (1 - alpha) + color[1] * alpha)
        px[i + 2] = clamp(px[i + 2] * (1 - alpha) + color[2] * alpha)


def ellipse(cx, cy, rx, ry, top, bottom=None, angle=0.0, alpha=1.0):
    if bottom is None:
        bottom = top
    ca = math.cos(angle)
    sa = math.sin(angle)
    ext = int(math.hypot(rx, ry)) + 2
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx = x - cx
            dy = y - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d <= 1.0:
                t = (v + 1.0) / 2.0
                shade = 1.0 - 0.16 * max(0.0, u) - 0.10 * max(0.0, v)
                c = mix(top, bottom, t)
                put(x, y, (c[0] * shade, c[1] * shade, c[2] * shade), alpha)


def ring(cx, cy, r, width, color, alpha=1.0, a0=0.0, a1=math.tau):
    steps = max(24, int(r * abs(a1 - a0) * 1.4))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev is not None:
            thick_line(prev[0], prev[1], p[0], p[1], width, color, color, alpha)
        prev = p


def ellipse_ring(cx, cy, rx, ry, width, color, alpha=1.0, angle=0.0,
                 a0=0.0, a1=math.tau):
    ca = math.cos(angle)
    sa = math.sin(angle)
    steps = max(32, int((rx + ry) * abs(a1 - a0)))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ex = rx * math.cos(a)
        ey = ry * math.sin(a)
        p = (cx + ex * ca - ey * sa, cy + ex * sa + ey * ca)
        if prev is not None:
            thick_line(prev[0], prev[1], p[0], p[1], width, color, color, alpha)
        prev = p


def thick_line(x0, y0, x1, y1, width, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    r = width / 2.0
    minx = int(min(x0, x1) - r - 2)
    maxx = int(max(x0, x1) + r + 2)
    miny = int(min(y0, y1) - r - 2)
    maxy = int(max(y0, y1) + r + 2)
    dx = x1 - x0
    dy = y1 - y0
    length2 = dx * dx + dy * dy or 1.0
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            t = ((x - x0) * dx + (y - y0) * dy) / length2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            qx = x0 + t * dx
            qy = y0 + t * dy
            dist = math.hypot(x - qx, y - qy)
            if dist <= r:
                edge = dist / r
                shade = 1.0 - 0.28 * edge * edge
                c = mix(top, bottom, t)
                put(x, y, (c[0] * shade, c[1] * shade, c[2] * shade), alpha)


def polyline(points, width, top, bottom=None, alpha=1.0):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1], points[i + 1][0],
                   points[i + 1][1], width, top, bottom, alpha)


def polygon(points, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    ys = [p[1] for p in points]
    miny = int(min(ys))
    maxy = int(max(ys))
    n = len(points)
    for y in range(miny, maxy + 1):
        nodes = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        t = (y - miny) / max(1, maxy - miny)
        c = mix(top, bottom, t)
        for j in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[j]), int(nodes[j + 1]) + 1):
                put(x, y, c, alpha)


def sparkle(cx, cy, r, color, alpha=0.9):
    thick_line(cx - r, cy, cx + r, cy, 4, color, color, alpha)
    thick_line(cx, cy - r, cx, cy + r, 4, color, color, alpha)
    ellipse(cx, cy, 5, 5, color, color, alpha=alpha)


def background():
    top = (10, 16, 52)
    mid = (24, 34, 92)
    bot = (52, 30, 96)
    for y in range(H):
        for x in range(W):
            t = (y + x * 0.35) / (H * 1.35)
            c = mix(top, mid, min(1.0, t * 1.6)) if t < 0.55 else \
                mix(mid, bot, (t - 0.55) / 0.45)
            glow = max(0.0, 1.0 - math.hypot(x - 760, y - 330) / 620.0)
            put(x, y, (c[0] + glow * 26, c[1] + glow * 34, c[2] + glow * 30))
    # nebula washes
    for cx, cy, r, col in [(180, 180, 260, (90, 60, 170)),
                           (880, 850, 300, (30, 110, 150)),
                           (120, 880, 240, (150, 60, 130))]:
        for y in range(cy - r, cy + r, 2):
            for x in range(cx - r, cx + r, 2):
                d = math.hypot(x - cx, y - cy) / r
                if d < 1.0:
                    a = (1.0 - d) ** 2 * 0.20
                    put(x, y, col, a)
                    put(x + 1, y, col, a)
                    put(x, y + 1, col, a)
                    put(x + 1, y + 1, col, a)
    # stars, three depths
    for _ in range(900):
        x = rng.randrange(W)
        y = rng.randrange(H)
        s = rng.random()
        b = 90 + int(165 * s * s)
        col = (b, b, min(255, b + 25))
        put(x, y, col, 0.35 + 0.65 * s)
        if s > 0.93:
            put(x + 1, y, col, 0.8)
            put(x, y + 1, col, 0.8)
            put(x - 1, y, col, 0.5)
            put(x, y - 1, col, 0.5)


def window_and_earth():
    global CLIP
    cx, cy, r_out, r_in = 742, 348, 302, 262
    ellipse(cx + 14, cy + 20, r_out, r_out, (6, 8, 30), (6, 8, 30), alpha=0.55)
    ellipse(cx, cy, r_out, r_out, (196, 208, 224), (96, 112, 140))
    ellipse(cx, cy, r_in + 16, r_in + 16, (70, 84, 112), (44, 56, 84))
    CLIP = (cx, cy, r_in)
    ellipse(cx, cy, r_in, r_in, (8, 18, 58), (18, 42, 96))
    for _ in range(260):
        x = cx + rng.randrange(-r_in, r_in)
        y = cy + rng.randrange(-r_in, r_in)
        b = rng.randrange(120, 256)
        put(x, y, (b, b, 255), rng.uniform(0.4, 1.0))
    # Earth: big blue limb rising from the bottom of the window
    ex, ey, er = 770, 668, 372
    ellipse(ex, ey, er, er, (92, 196, 255), (18, 78, 190))
    ellipse(ex - 70, ey - 120, er * 0.82, er * 0.82, (150, 224, 255),
            (150, 224, 255), alpha=0.35)
    # continents
    for gx, gy, grx, gry, ang in [(640, 470, 96, 58, -0.5),
                                  (700, 540, 70, 96, 0.4),
                                  (880, 452, 110, 64, 0.25),
                                  (940, 560, 76, 52, -0.3),
                                  (590, 580, 54, 40, 0.2)]:
        ellipse(gx, gy, grx, gry, (92, 206, 128), (34, 140, 84), angle=ang)
        ellipse(gx - grx * 0.25, gy - gry * 0.3, grx * 0.55, gry * 0.5,
                (150, 226, 140), (90, 190, 110), angle=ang, alpha=0.8)
    # cloud swirls
    for gx, gy, grx, gry, ang in [(660, 430, 130, 26, -0.25),
                                  (830, 500, 150, 30, 0.15),
                                  (720, 600, 170, 34, -0.1),
                                  (930, 640, 120, 26, 0.2),
                                  (600, 520, 90, 20, 0.3)]:
        ellipse(gx, gy, grx, gry, (255, 255, 255), (214, 236, 255),
                angle=ang, alpha=0.88)
        ellipse(gx + 30, gy - 14, grx * 0.55, gry * 0.8, (255, 255, 255),
                (255, 255, 255), angle=ang, alpha=0.75)
    # atmosphere rim + terminator shade
    ring(ex, ey, er - 4, 14, (170, 235, 255), alpha=0.85,
         a0=math.radians(195), a1=math.radians(345))
    ellipse(ex + 190, ey + 60, er * 0.9, er * 0.9, (8, 24, 80),
            (8, 24, 80), alpha=0.28)
    # glass sheen
    ellipse(cx - 120, cy - 150, 150, 62, (255, 255, 255), (255, 255, 255),
            angle=-0.6, alpha=0.16)
    ellipse(cx - 150, cy - 110, 90, 34, (255, 255, 255), (255, 255, 255),
            angle=-0.6, alpha=0.20)
    CLIP = None
    ring(cx, cy, r_in + 4, 8, (226, 238, 252), alpha=0.9)
    ring(cx, cy, r_out - 6, 6, (240, 246, 255), alpha=0.55,
         a0=math.radians(150), a1=math.radians(300))
    # rivets
    for i in range(16):
        a = i * math.tau / 16 + 0.12
        rx = cx + (r_out - 22) * math.cos(a)
        ry = cy + (r_out - 22) * math.sin(a)
        ellipse(rx, ry, 11, 11, (232, 240, 252), (110, 128, 156))
        ellipse(rx - 3, ry - 3, 4, 4, (255, 255, 255), (255, 255, 255))


def corgi():
    # backpack with two tanks, behind the body on the left
    polygon([(196, 560), (300, 520), (330, 760), (220, 810)],
            (150, 168, 196), (84, 102, 134))
    ellipse(238, 640, 44, 118, (226, 236, 248), (140, 160, 190), angle=0.12)
    ellipse(296, 630, 40, 108, (208, 224, 242), (126, 148, 180), angle=0.12)
    ellipse(238, 540, 30, 26, (255, 150, 70), (220, 96, 40))
    ellipse(296, 536, 27, 24, (255, 190, 80), (226, 130, 44))
    thick_line(238, 560, 238, 720, 10, (255, 120, 60), (255, 120, 60), 0.7)

    # tail puff escaping the suit
    ellipse(238, 762, 58, 50, (255, 252, 246), (226, 214, 196))
    ellipse(214, 738, 34, 30, (255, 255, 255), (240, 232, 218))

    # legs kicking in zero gravity, orange boots
    thick_line(470, 760, 560, 852, 86, (250, 250, 252), (196, 206, 224))
    thick_line(392, 782, 420, 892, 82, (244, 246, 250), (188, 198, 218))
    ellipse(584, 866, 62, 40, (255, 138, 52), (216, 84, 30), angle=0.5)
    ellipse(428, 912, 60, 38, (255, 150, 64), (220, 92, 34), angle=-0.15)
    ellipse(566, 850, 30, 16, (255, 205, 150), (255, 205, 150), angle=0.5,
            alpha=0.8)

    # suit body, tilted as if drifting
    ellipse(428, 662, 198, 162, (252, 252, 254), (198, 208, 228), angle=-0.28)
    ellipse_ring(428, 662, 198, 162, 7, (150, 166, 192), alpha=0.8, angle=-0.28)
    # orange chest stripe + belly shading
    ellipse(452, 716, 150, 104, (255, 146, 58), (232, 96, 36), angle=-0.28,
            alpha=0.92)
    ellipse(446, 690, 142, 96, (252, 252, 254), (216, 224, 238), angle=-0.28)
    # chest control panel
    polygon([(448, 616), (548, 640), (532, 724), (432, 700)],
            (52, 70, 104), (30, 44, 76))
    for bx, by, col in [(472, 648, (255, 84, 84)), (508, 656, (90, 220, 140)),
                        (470, 682, (255, 204, 80)), (506, 690, (110, 200, 255))]:
        ellipse(bx, by, 15, 15, col, tuple(c * 0.62 for c in col))
        ellipse(bx - 4, by - 5, 5, 5, (255, 255, 255), (255, 255, 255),
                alpha=0.9)
    thick_line(452, 632, 534, 652, 8, (170, 235, 255), (170, 235, 255), 0.9)
    # mission patch: tiny planet
    ellipse(356, 610, 34, 34, (66, 150, 240), (30, 90, 190))
    ellipse_ring(356, 610, 52, 16, 7, (255, 204, 90), angle=-0.35)
    ellipse(344, 598, 12, 9, (120, 220, 150), (120, 220, 150))

    # left arm waving, right arm reaching for the cup
    thick_line(300, 640, 196, 548, 76, (250, 250, 252), (198, 208, 226))
    ellipse(184, 532, 46, 42, (255, 166, 84), (224, 112, 46), angle=-0.4)
    for fx, fy in [(150, 500), (178, 488), (206, 496)]:
        ellipse(fx, fy, 17, 24, (255, 176, 96), (230, 122, 54), angle=-0.3)
    ellipse(184, 540, 20, 16, (255, 214, 190), (255, 190, 160))
    thick_line(566, 650, 676, 612, 76, (252, 252, 254), (202, 212, 230))
    ellipse(640, 620, 30, 30, (255, 146, 58), (226, 96, 36))

    # ears first, tall corgi triangles
    polygon([(292, 372), (258, 168), (392, 268)], (244, 140, 62), (206, 98, 40))
    polygon([(300, 330), (282, 214), (362, 272)], (255, 190, 170),
            (244, 140, 140))
    polygon([(548, 360), (612, 170), (470, 262)], (244, 140, 62), (206, 98, 40))
    polygon([(540, 322), (578, 216), (492, 268)], (255, 190, 170),
            (244, 140, 140))

    # head
    ellipse(428, 436, 192, 168, (255, 176, 92), (232, 122, 52))
    ellipse(428, 436, 192, 168, (255, 196, 120), (255, 196, 120), alpha=0.0)
    # white blaze + muzzle
    ellipse(428, 356, 58, 104, (255, 250, 240), (248, 236, 220))
    ellipse(428, 516, 128, 88, (255, 252, 244), (240, 226, 206))
    ellipse(322, 500, 66, 58, (255, 244, 228), (246, 226, 202), alpha=0.9)
    ellipse(534, 500, 66, 58, (255, 244, 228), (246, 226, 202), alpha=0.9)
    # freckle speckles on the orange fur
    for _ in range(260):
        a = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.random())
        x = 428 + 182 * rr * math.cos(a)
        y = 436 + 158 * rr * math.sin(a)
        if math.hypot((x - 428) / 120, (y - 516) / 84) > 1.0:
            put(int(x), int(y), (214, 104, 44), 0.35)
    # rosy cheeks
    ellipse(308, 508, 40, 26, (255, 140, 140), (255, 140, 140), alpha=0.55)
    ellipse(550, 508, 40, 26, (255, 140, 140), (255, 140, 140), alpha=0.55)
    # happy eyes with big highlights
    for ex in (348, 508):
        ellipse(ex, 438, 27, 34, (52, 34, 30), (24, 16, 16))
        ellipse(ex - 8, 424, 10, 13, (255, 255, 255), (255, 255, 255))
        ellipse(ex + 9, 452, 6, 7, (255, 255, 255), (255, 255, 255), alpha=0.9)
    # raised brows
    polyline([(316, 388), (348, 372), (382, 386)], 11, (160, 84, 40))
    polyline([(476, 386), (510, 372), (542, 388)], 11, (160, 84, 40))
    # nose
    ellipse(428, 496, 34, 24, (66, 44, 48), (34, 24, 30))
    ellipse(416, 487, 11, 7, (255, 255, 255), (255, 255, 255), alpha=0.85)
    # open slurping mouth, tongue out
    ellipse(452, 552, 56, 40, (122, 36, 44), (84, 22, 34), angle=0.25)
    ellipse(466, 574, 34, 20, (255, 130, 150), (240, 96, 124), angle=0.25)
    polyline([(398, 528), (428, 544), (470, 536)], 9, (120, 70, 50))
    ellipse(420, 540, 16, 12, (255, 255, 255), (255, 255, 255))


def ramen():
    # escaping noodle loops, drawn under the cup rim but over the suit
    noodle = (255, 224, 140)
    noodle_dark = (240, 190, 92)
    strands = [
        [(700, 600), (640, 540), (576, 556), (528, 528), (486, 548)],
        [(716, 592), (664, 506), (596, 486), (540, 516), (492, 544)],
        [(688, 606), (612, 574), (556, 592), (510, 562), (480, 552)],
        [(728, 588), (700, 492), (632, 448), (566, 478), (516, 530)],
    ]
    for s in strands:
        smooth = []
        for i in range(len(s) - 1):
            for t in range(14):
                u = t / 14
                x = s[i][0] * (1 - u) + s[i + 1][0] * u
                y = s[i][1] * (1 - u) + s[i + 1][1] * u
                y += math.sin(u * math.pi) * -16
                smooth.append((x, y))
        smooth.append(s[-1])
        polyline(smooth, 13, noodle_dark)
        polyline([(x, y - 3) for x, y in smooth], 7, noodle)
    # one rebellious loop floating free above the cup
    loop = [(742 + 62 * math.cos(a), 452 + 44 * math.sin(a))
            for a in [i * math.tau / 40 for i in range(41)]]
    polyline(loop, 12, noodle_dark)
    polyline([(x, y - 3) for x, y in loop], 6, noodle)
    tail = [(742, 496), (724, 540), (716, 584)]
    polyline(tail, 12, noodle_dark)
    polyline([(x, y - 3) for x, y in tail], 6, noodle)

    # chopsticks held high over the cup, pinching a noodle bundle
    thick_line(648, 596, 892, 428, 15, (146, 92, 52), (110, 66, 38))
    thick_line(660, 622, 908, 478, 15, (176, 116, 66), (130, 82, 46))
    ellipse(668, 602, 46, 42, (255, 166, 84), (224, 112, 46), angle=0.3)
    for fx, fy in [(702, 578), (716, 606), (702, 634)]:
        ellipse(fx, fy, 16, 22, (255, 176, 96), (230, 122, 54), angle=0.5)
    bundle = [(884, 452), (856, 508), (872, 556), (844, 596)]
    polyline(bundle, 16, noodle_dark)
    polyline([(x - 3, y) for x, y in bundle], 8, noodle)

    # the cup, tilted, broth sloshing out in blobs
    polygon([(648, 612), (852, 588), (818, 782), (682, 800)],
            (238, 70, 62), (178, 36, 44))
    polygon([(648, 612), (852, 588), (844, 640), (656, 664)],
            (255, 244, 226), (244, 226, 200))
    ellipse(750, 600, 104, 34, (255, 214, 140), (244, 178, 96), angle=-0.06)
    for nx, ny, nr in [(700, 596, 30), (752, 588, 36), (800, 596, 28)]:
        ellipse(nx, ny, nr, 17, (255, 232, 164), (248, 200, 112))
    # label: white disc with a pink swirl
    ellipse(752, 716, 52, 52, (255, 250, 240), (240, 230, 212))
    swirl = [(752 + (34 - i * 0.75) * math.cos(i * 0.55),
              716 + (34 - i * 0.75) * math.sin(i * 0.55)) for i in range(34)]
    polyline(swirl, 10, (244, 110, 150))
    thick_line(676, 764, 826, 744, 12, (255, 204, 90), (255, 204, 90), 0.9)
    # broth droplets escaping upward
    for dx, dy, dr in [(664, 548, 15), (620, 500, 11), (856, 540, 13),
                       (884, 606, 10), (700, 452, 9), (586, 440, 8)]:
        ellipse(dx, dy, dr, dr, (255, 196, 110), (238, 156, 70))
        ellipse(dx - dr * 0.35, dy - dr * 0.35, dr * 0.35, dr * 0.35,
                (255, 255, 255), (255, 255, 255), alpha=0.9)
    # floating toppings: egg half, narutomaki, green onion rings
    ellipse(918, 742, 46, 36, (255, 252, 244), (238, 228, 210), angle=0.4)
    ellipse(918, 742, 22, 19, (255, 176, 52), (240, 138, 32), angle=0.4)
    ellipse(910, 734, 7, 6, (255, 255, 255), (255, 255, 255), alpha=0.9)
    ellipse(142, 150, 38, 38, (255, 250, 242), (240, 230, 214))
    swirl2 = [(142 + (26 - i * 0.6) * math.cos(i * 0.6),
               150 + (26 - i * 0.6) * math.sin(i * 0.6)) for i in range(30)]
    polyline(swirl2, 9, (244, 110, 150))
    for gx, gy in [(660, 404), (836, 386), (560, 614), (902, 700), (640, 700)]:
        ring(gx, gy, 13, 7, (96, 206, 110))
    # steam curls turning into a heart-ish swirl
    steam = [(716, 548), (692, 500), (720, 462), (700, 420)]
    polyline(steam, 10, (220, 240, 255), alpha=0.55)
    steam2 = [(788, 540), (812, 496), (786, 456), (806, 416)]
    polyline(steam2, 10, (220, 240, 255), alpha=0.45)


def helmet_and_finish():
    # glass bubble over the head, noodle strand poking through its port
    ring(428, 430, 238, 10, (178, 232, 255), alpha=0.75)
    ring(428, 430, 238, 4, (255, 255, 255), alpha=0.8,
         a0=math.radians(140), a1=math.radians(235))
    ellipse(300, 282, 86, 34, (255, 255, 255), (255, 255, 255), angle=-0.65,
            alpha=0.22)
    ellipse(268, 322, 44, 18, (255, 255, 255), (255, 255, 255), angle=-0.65,
            alpha=0.28)
    # neck ring where bubble meets suit
    ellipse_ring(428, 648, 150, 44, 20, (255, 146, 58), angle=-0.05,
                 a0=math.radians(15), a1=math.radians(165))
    ellipse(664, 528, 17, 17, (255, 176, 80), (226, 120, 44), alpha=0.9)
    ellipse(664, 528, 8, 8, (120, 84, 60), (84, 58, 44))
    # sparkles and a drifting spoon
    for sx, sy, sr in [(140, 300, 22), (920, 180, 18), (150, 700, 16),
                       (900, 880, 20), (560, 150, 15)]:
        sparkle(sx, sy, sr, (255, 240, 190))
    thick_line(120, 452, 196, 516, 12, (206, 218, 234), (150, 166, 190))
    ellipse(108, 442, 30, 22, (228, 238, 250), (160, 178, 204), angle=0.7)
    ellipse(104, 438, 18, 12, (190, 206, 228), (190, 206, 228), angle=0.7)
    # vignette
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - 512, y - 512) / 760.0
            if d > 0.72:
                a = min(0.42, (d - 0.72) * 0.85)
                put(x, y, (6, 8, 28), a)
    # fine deterministic grain for a printed, textured feel
    for y in range(H):
        for x in range(W):
            n = ((x * 374761393 + y * 668265263) >> 13) % 11
            delta = n - 5
            i = (y * W + x) * 3
            px[i] = clamp(px[i] + delta)
            px[i + 1] = clamp(px[i + 1] + delta)
            px[i + 2] = clamp(px[i + 2] + delta)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(px[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    background()
    window_and_earth()
    corgi()
    ramen()
    helmet_and_finish()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
