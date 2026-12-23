import math
import os
import struct
import zlib

W = 1024
H = 1024
px = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(x, y, color, alpha=1.0):
    if x < 0 or y < 0 or x >= W or y >= H or alpha <= 0:
        return
    i = (y * W + x) * 3
    a = min(1.0, alpha)
    px[i] = clamp(px[i] * (1 - a) + color[0] * a)
    px[i + 1] = clamp(px[i + 1] * (1 - a) + color[1] * a)
    px[i + 2] = clamp(px[i + 2] * (1 - a) + color[2] * a)


def disc(cx, cy, r, color, alpha=1.0):
    x0, x1 = int(cx - r - 1), int(cx + r + 2)
    y0, y1 = int(cy - r - 1), int(cy + r + 2)
    for y in range(y0, y1):
        for x in range(x0, x1):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                blend(x, y, color, alpha * min(1.0, r - d + 1))


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    reach = max(rx, ry) + 2
    for y in range(int(cy - reach), int(cy + reach + 1)):
        for x in range(int(cx - reach), int(cx + reach + 1)):
            dx, dy = x - cx, y - cy
            u = dx * cr + dy * sr
            v = -dx * sr + dy * cr
            q = (u / rx) ** 2 + (v / ry) ** 2
            if q <= 1.0:
                blend(x, y, color, alpha * min(1.0, (1 - q) * 8 + 0.35))


def ring(cx, cy, r, width, color, alpha=1.0, a0=0.0, a1=6.2832):
    reach = r + width
    for y in range(int(cy - reach), int(cy + reach + 1)):
        for x in range(int(cx - reach), int(cx + reach + 1)):
            d = math.hypot(x - cx, y - cy)
            if abs(d - r) <= width / 2:
                ang = math.atan2(y - cy, x - cx)
                if a0 >= 0 and ang < 0:
                    ang += 6.2832
                if a0 <= ang <= a1:
                    blend(x, y, color, alpha)


def thick_line(x0, y0, x1, y1, width, color, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
    for s in range(steps + 1):
        t = s / steps
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2, color, alpha)


def curve(points, width, color, alpha=1.0):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1], width, color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        hits = []
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            for x in range(int(hits[i]), int(hits[i + 1]) + 1):
                blend(x, y, color, alpha)


def rng(seed):
    state = seed & 0xFFFFFFFF
    while True:
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        yield state / 4294967296.0


def background():
    for y in range(H):
        t = y / H
        top = (7, 10, 38)
        mid = (24, 18, 74)
        bot = (8, 34, 66)
        if t < 0.55:
            k = t / 0.55
            c = tuple(top[i] + (mid[i] - top[i]) * k for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            c = tuple(mid[i] + (bot[i] - mid[i]) * k for i in range(3))
        for x in range(W):
            glow = 18 * math.exp(-(((x - 760) / 430) ** 2 + ((y - 210) / 360) ** 2))
            grain = ((x * 73856093) ^ (y * 19349663)) % 9 - 4
            i = (y * W + x) * 3
            px[i] = clamp(c[0] + glow + grain)
            px[i + 1] = clamp(c[1] + glow * 0.55 + grain)
            px[i + 2] = clamp(c[2] + glow * 1.25 + grain)
    r = rng(20261223)
    for _ in range(46):
        cx, cy = next(r) * W, next(r) * H * 0.82
        rad = 55 + next(r) * 150
        tint = [(88, 44, 150), (28, 96, 160), (150, 52, 110)][int(next(r) * 3) % 3]
        ellipse(cx, cy, rad, rad * 0.42, tint, 0.055, next(r) * 3.14)
    for _ in range(900):
        x, y = next(r) * W, next(r) * H
        s = 0.7 + next(r) * 2.3
        warm = next(r)
        col = (255, 238, 205) if warm > 0.72 else (205, 226, 255)
        disc(x, y, s, col, 0.35 + next(r) * 0.65)
        if s > 2.35:
            thick_line(x - 9, y, x + 9, y, 1.4, col, 0.35)
            thick_line(x, y - 9, x, y + 9, 1.4, col, 0.35)


def earth():
    disc(512, 1420, 560, (24, 92, 168), 1.0)
    ring(512, 1420, 560, 7, (120, 210, 255), 0.75, -2.35, -0.79)
    r = rng(777)
    for _ in range(70):
        ang = -2.25 + next(r) * 1.36
        rad = 500 + next(r) * 52
        x = 512 + math.cos(ang) * rad
        y = 1420 + math.sin(ang) * rad
        ellipse(x, y, 26 + next(r) * 74, 8 + next(r) * 17, (235, 248, 255), 0.28, ang + 1.57)
    for _ in range(26):
        ang = -2.2 + next(r) * 1.26
        rad = 505 + next(r) * 45
        x = 512 + math.cos(ang) * rad
        y = 1420 + math.sin(ang) * rad
        ellipse(x, y, 18 + next(r) * 42, 7 + next(r) * 13, (64, 170, 112), 0.5, ang + 1.57)


def planet(cx, cy, r, base, band):
    disc(cx, cy, r, base, 1.0)
    for k in range(-2, 3):
        ellipse(cx, cy + k * r * 0.31, r * 0.94, r * 0.13, band, 0.34)
    disc(cx - r * 0.34, cy - r * 0.36, r * 0.52, (255, 255, 255), 0.18)
    ellipse(cx, cy + r * 0.08, r * 1.55, r * 0.30, (238, 205, 150), 0.55, -0.16)
    ellipse(cx, cy + r * 0.08, r * 1.34, r * 0.22, (24, 18, 74), 0.0, -0.16)


def corgi():
    # backpack and suit body, drifting with a slight tilt
    ellipse(318, 650, 150, 205, (176, 188, 205), 1.0, 0.22)
    ellipse(302, 620, 118, 168, (226, 233, 242), 1.0, 0.22)
    ellipse(392, 704, 178, 218, (238, 243, 249), 1.0, -0.10)
    ellipse(392, 704, 178, 218, (120, 140, 170), 0.16, -0.10)
    ellipse(352, 650, 118, 150, (255, 255, 255), 0.75, -0.12)
    # chest pack, lights and mission patch
    polygon([(338, 612), (452, 600), (462, 716), (350, 730)], (205, 216, 230), 1.0)
    polygon([(352, 626), (440, 616), (446, 660), (358, 670)], (24, 42, 74), 1.0)
    for i, col in enumerate([(255, 92, 92), (255, 196, 64), (92, 230, 150)]):
        disc(378 + i * 30, 641 - i * 2, 9, col, 1.0)
    for i in range(4):
        thick_line(366, 686 + i * 11, 438, 678 + i * 11, 5, (120, 140, 165), 0.8)
    disc(486, 610, 34, (214, 48, 64), 1.0)
    disc(486, 610, 27, (250, 244, 230), 1.0)
    ellipse(486, 614, 17, 12, (232, 138, 52), 1.0)
    polygon([(472, 606), (478, 588), (486, 604)], (232, 138, 52), 1.0)
    polygon([(490, 604), (500, 588), (504, 608)], (232, 138, 52), 1.0)
    # legs and boots kicking in zero gravity
    thick_line(340, 858, 262, 962, 74, (232, 238, 246), 1.0)
    thick_line(452, 862, 548, 948, 74, (232, 238, 246), 1.0)
    ellipse(240, 978, 62, 34, (214, 64, 72), 1.0, -0.35)
    ellipse(574, 962, 64, 34, (214, 64, 72), 1.0, 0.30)
    ellipse(240, 968, 58, 15, (255, 255, 255), 0.55, -0.35)
    ellipse(574, 952, 60, 15, (255, 255, 255), 0.55, 0.30)
    # left arm waving, right arm reaching for the bowl
    thick_line(286, 664, 158, 540, 66, (238, 243, 249), 1.0)
    disc(142, 522, 43, (238, 243, 249), 1.0)
    for dx, dy in [(-34, -34), (-8, -48), (20, -40)]:
        thick_line(142, 522, 142 + dx, 522 + dy, 25, (238, 243, 249), 1.0)
        disc(142 + dx, 522 + dy, 16, (255, 250, 240), 1.0)
    thick_line(520, 668, 668, 590, 68, (238, 243, 249), 1.0)
    disc(690, 582, 42, (250, 250, 252), 1.0)
    # ears behind the helmet glass
    polygon([(318, 318), (286, 158), (408, 252)], (205, 112, 42), 1.0)
    polygon([(512, 300), (574, 150), (596, 322)], (205, 112, 42), 1.0)
    polygon([(330, 292), (314, 196), (386, 254)], (246, 176, 128), 1.0)
    polygon([(528, 284), (562, 194), (578, 300)], (246, 176, 128), 1.0)
    # corgi head: orange cap, white blaze and muzzle
    ellipse(446, 392, 168, 152, (232, 138, 52), 1.0, -0.05)
    ellipse(446, 452, 132, 104, (255, 246, 232), 1.0)
    polygon([(424, 262), (472, 262), (486, 430), (410, 430)], (255, 246, 232), 1.0)
    ellipse(352, 430, 58, 72, (242, 164, 82), 0.85, 0.25)
    ellipse(546, 424, 56, 70, (242, 164, 82), 0.85, -0.25)
    # happy closed eyes, brows, nose and slurping mouth
    curve([(330, 392), (356, 374), (384, 392)], 11, (52, 30, 24), 1.0)
    curve([(502, 386), (530, 368), (556, 386)], 11, (52, 30, 24), 1.0)
    ellipse(356, 338, 30, 10, (255, 246, 232), 0.9, -0.18)
    ellipse(532, 332, 30, 10, (255, 246, 232), 0.9, 0.18)
    ellipse(448, 462, 34, 25, (44, 28, 30), 1.0)
    ellipse(436, 452, 11, 7, (255, 255, 255), 0.75, -0.4)
    disc(448, 516, 27, (128, 44, 48), 1.0)
    ellipse(448, 530, 19, 12, (244, 128, 142), 1.0)
    ellipse(330, 478, 34, 18, (250, 150, 130), 0.55, 0.2)
    ellipse(566, 470, 34, 18, (250, 150, 130), 0.55, -0.2)
    # helmet ring and glass shine over everything on the head
    ring(446, 398, 216, 26, (226, 233, 242), 1.0)
    ring(446, 398, 202, 5, (150, 200, 235), 0.65)
    curve([(312, 316), (356, 256), (428, 224)], 13, (255, 255, 255), 0.30)
    curve([(586, 520), (622, 452), (624, 380)], 10, (190, 226, 255), 0.28)
    disc(292, 548, 17, (255, 196, 64), 1.0)
    disc(606, 536, 17, (255, 196, 64), 1.0)


def ramen():
    # chopsticks from the paw up to a lifted noodle bundle
    thick_line(690, 582, 858, 300, 13, (146, 92, 48), 1.0)
    thick_line(706, 606, 892, 330, 13, (176, 116, 62), 1.0)
    # bowl body with a red band and white pattern dots
    polygon([(636, 640), (958, 640), (902, 806), (846, 852), (742, 852), (690, 806)], (244, 246, 250), 1.0)
    polygon([(636, 640), (958, 640), (940, 700), (654, 700)], (206, 48, 60), 1.0)
    ellipse(797, 850, 58, 15, (206, 48, 60), 1.0)
    for i in range(7):
        disc(690 + i * 36, 672, 9, (255, 244, 220), 0.95)
    for i in range(5):
        ring(716 + i * 42, 764, 17, 5, (64, 110, 180), 0.75)
    # broth surface and toppings riding on it
    ellipse(797, 640, 164, 46, (238, 164, 64), 1.0)
    ellipse(797, 634, 146, 38, (250, 196, 96), 1.0)
    r = rng(4242)
    for _ in range(46):
        ang = next(r) * 6.283
        rad = math.sqrt(next(r))
        x = 797 + math.cos(ang) * rad * 132
        y = 634 + math.sin(ang) * rad * 31
        curve([(x - 16, y), (x, y - 7), (x + 16, y)], 5, (255, 224, 150), 0.9)
    ellipse(716, 626, 40, 24, (255, 252, 244), 1.0, -0.2)
    disc(716, 626, 15, (250, 176, 44), 1.0)
    disc(880, 630, 24, (255, 252, 244), 1.0)
    ring(880, 630, 13, 6, (240, 112, 150), 1.0)
    for x, y in [(762, 612), (812, 652), (848, 612), (742, 654)]:
        ring(x, y, 9, 5, (72, 178, 92), 1.0)
    # noodles escaping upward, then arcing across to the mouth
    for k in range(9):
        sway = (k - 4) * 13
        pts = []
        for s in range(15):
            t = s / 14
            x = 866 + sway * math.sin(t * 3.4 + k) + t * 18
            y = 626 - t * 318
            pts.append((x, y))
        curve(pts, 7, (255, 220, 140), 0.96)
    for k in range(6):
        off = (k - 2.5) * 9
        pts = []
        for s in range(25):
            t = s / 24
            x = 872 + (470 - 872) * t
            y = 322 + (512 - 322) * t - math.sin(t * 3.1416) * (118 + off)
            pts.append((x + off * math.sin(t * 9 + k), y + off * 0.4))
        curve(pts, 6.5, (255, 226, 150), 0.97)
    # broth droplets and green onions floating free
    drops = [(612, 360, 13), (664, 286, 9), (742, 238, 15), (930, 470, 11),
             (968, 560, 8), (586, 612, 10), (700, 150, 8), (902, 190, 12)]
    for x, y, rad in drops:
        disc(x, y, rad, (250, 196, 96), 0.92)
        disc(x - rad * 0.35, y - rad * 0.35, rad * 0.34, (255, 255, 255), 0.85)
    for x, y in [(640, 440), (806, 300), (946, 392), (560, 250), (978, 660)]:
        ring(x, y, 12, 6, (84, 196, 104), 0.95)
    # steam wisps drifting sideways, since nothing rises in orbit
    for cx, cy, scale in [(688, 548, 1.0), (952, 486, 0.8), (596, 214, 0.65)]:
        pts = []
        for s in range(26):
            t = s / 25
            x = cx + math.sin(t * 6.0) * 17 * scale
            y = cy - t * 118 * scale
            pts.append((x, y))
        curve(pts, 9, (235, 245, 255), 0.22)


def drifting_extras():
    # paw-print trail curving away from the boots, as if the corgi paddled here
    trail = [(196, 920, 1.0), (150, 842, 0.86), (128, 752, 0.72), (132, 662, 0.58)]
    for cx, cy, scale in trail:
        ellipse(cx, cy, 17 * scale, 13 * scale, (255, 224, 190), 0.5, -0.4)
        for dx, dy in [(-18, -16), (-6, -24), (8, -24), (19, -14)]:
            disc(cx + dx * scale, cy + dy * scale, 6.5 * scale, (255, 224, 190), 0.5)
    # a bone-shaped snack escaping the suit pocket, spinning slowly
    thick_line(548, 806, 606, 762, 17, (255, 244, 222), 1.0)
    for cx, cy in [(540, 796), (556, 818), (598, 750), (614, 774)]:
        disc(cx, cy, 15, (255, 244, 222), 1.0)
    ring(578, 784, 52, 3, (255, 244, 222), 0.35)
    # collar tag glinting below the helmet ring
    disc(446, 626, 15, (255, 196, 64), 1.0)
    disc(446, 626, 10, (255, 224, 130), 1.0)
    ellipse(446, 628, 6, 4.5, (206, 112, 42), 1.0)


def foreground():
    planet(118, 132, 54, (214, 128, 84), (244, 186, 130))
    disc(922, 118, 30, (196, 210, 228), 1.0)
    disc(910, 108, 8, (150, 168, 192), 0.8)
    disc(934, 130, 6, (150, 168, 192), 0.8)
    # a tiny satellite tumbling past with blinking lights
    polygon([(842, 856), (902, 838), (916, 878), (856, 896)], (210, 220, 234), 1.0)
    polygon([(760, 872), (842, 858), (848, 884), (766, 898)], (52, 96, 168), 1.0)
    polygon([(916, 846), (992, 828), (998, 854), (920, 872)], (52, 96, 168), 1.0)
    for i in range(3):
        thick_line(782 + i * 22, 868 - i * 2, 786 + i * 22, 892 - i * 2, 4, (150, 200, 245), 0.9)
        thick_line(936 + i * 22, 840 - i * 2, 940 + i * 22, 864 - i * 2, 4, (150, 200, 245), 0.9)
    disc(880, 866, 8, (255, 92, 92), 1.0)
    thick_line(880, 838, 880, 792, 5, (210, 220, 234), 1.0)
    disc(880, 786, 7, (255, 220, 120), 1.0)
    # soft vignette to seat the scene
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - 512, y - 512) / 724
            if d > 0.72:
                blend(x, y, (4, 6, 20), min(0.42, (d - 0.72) * 1.1))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(px[y * W * 3:(y + 1) * W * 3])

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    background()
    earth()
    corgi()
    ramen()
    drifting_extras()
    foreground()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
