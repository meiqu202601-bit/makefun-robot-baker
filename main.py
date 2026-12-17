import sys
import os
import math
import random
import struct
import zlib


W = H = 1024
S = 2
SW = SH = W * S


class Canvas:
    def __init__(self):
        self.rows = [bytearray(SW * 3) for _ in range(SH)]

    def composite(self, x, y, r, g, b, a):
        ix = int(x)
        iy = int(y)
        if ix < 0 or ix >= SW or iy < 0 or iy >= SH:
            return
        ia = a
        ia0 = 255 - ia
        row = self.rows[iy]
        p = ix * 3
        row[p] = (row[p] * ia0 + r * ia + 127) // 255
        row[p + 1] = (row[p + 1] * ia0 + g * ia + 127) // 255
        row[p + 2] = (row[p + 2] * ia0 + b * ia + 127) // 255

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx *= S
        cy *= S
        rx *= S
        ry *= S
        if rx <= 0 or ry <= 0:
            return
        x0 = max(0, int(cx - rx))
        x1 = min(SW - 1, int(cx + rx))
        y0 = max(0, int(cy - ry))
        y1 = min(SH - 1, int(cy + ry))
        r, g, b = color
        rx2 = rx * rx
        ry2 = ry * ry
        for y in range(y0, y1 + 1):
            dy = y - cy
            inside = ry2 - (dy * dy)
            if inside <= 0:
                continue
            span = rx * math.sqrt(max(0.0, inside / ry2))
            xa = max(0, int(cx - span))
            xb = min(SW - 1, int(cx + span))
            for x in range(xa, xb + 1):
                dx = x - cx
                if dx * dx / rx2 + dy * dy / ry2 <= 1.0:
                    row = self.rows[y]
                    p = x * 3
                    if alpha == 255:
                        row[p] = r
                        row[p + 1] = g
                        row[p + 2] = b
                    else:
                        ia0 = 255 - alpha
                        row[p] = (row[p] * ia0 + r * alpha + 127) // 255
                        row[p + 1] = (row[p + 1] * ia0 + g * alpha + 127) // 255
                        row[p + 2] = (row[p + 2] * ia0 + b * alpha + 127) // 255

    def polygon(self, points, color, alpha=255):
        if len(points) < 3:
            return
        pts = [(int(x * S), int(y * S)) for x, y in points]
        y0 = max(0, min(p[1] for p in pts))
        y1 = min(SH - 1, max(p[1] for p in pts))
        r, g, b = color
        for y in range(y0, y1 + 1):
            intersections = []
            n = len(pts)
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if y_a == y_b:
                    continue
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    intersections.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            if len(intersections) < 2:
                continue
            intersections.sort()
            for i in range(0, len(intersections), 2):
                if i + 1 >= len(intersections):
                    break
                xa = max(0, int(intersections[i]))
                xb = min(SW - 1, int(intersections[i + 1]))
                for x in range(xa, xb + 1):
                    row = self.rows[y]
                    p = x * 3
                    if alpha == 255:
                        row[p] = r
                        row[p + 1] = g
                        row[p + 2] = b
                    else:
                        ia0 = 255 - alpha
                        row[p] = (row[p] * ia0 + r * alpha + 127) // 255
                        row[p + 1] = (row[p + 1] * ia0 + g * alpha + 127) // 255
                        row[p + 2] = (row[p + 2] * ia0 + b * alpha + 127) // 255

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        self.polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, radius, color, alpha=255):
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        self.ellipse(x0 + r, y0 + r, r, r, color, alpha)
        self.ellipse(x1 - r, y0 + r, r, r, color, alpha)
        self.ellipse(x0 + r, y1 - r, r, r, color, alpha)
        self.ellipse(x1 - r, y1 - r, r, r, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        x0 *= S
        y0 *= S
        x1 *= S
        y1 *= S
        width *= S
        dx = x1 - x0
        dy = y1 - y0
        length = math.sqrt(dx * dx + dy * dy)
        if length == 0:
            self.ellipse(x0 / S, y0 / S, width / 2 / S, width / 2 / S, color, alpha)
            return
        nx = -dy / length
        ny = dx / length
        half = width / 2
        pts = [
            (x0 + nx * half, y0 + ny * half),
            (x1 + nx * half, y1 + ny * half),
            (x1 - nx * half, y1 - ny * half),
            (x0 - nx * half, y0 - ny * half),
        ]
        pts = [(px / S, py / S) for px, py in pts]
        self.polygon(pts, color, alpha)
        self.ellipse(x0 / S, y0 / S, half / S, half / S, color, alpha)
        self.ellipse(x1 / S, y1 / S, half / S, half / S, color, alpha)

    def radial(self, cx, cy, rx, ry, inner, outer, alpha=255):
        cx *= S
        cy *= S
        rx *= S
        ry *= S
        if rx <= 0 or ry <= 0:
            return
        x0 = max(0, int(cx - rx))
        x1 = min(SW - 1, int(cx + rx))
        y0 = max(0, int(cy - ry))
        y1 = min(SH - 1, int(cy + ry))
        rx2 = rx * rx
        ry2 = ry * ry
        ir, ig, ib = inner
        orr, org, orb = outer
        for y in range(y0, y1 + 1):
            dy = y - cy
            for x in range(x0, x1 + 1):
                dx = x - cx
                d = dx * dx / rx2 + dy * dy / ry2
                if d <= 1.0:
                    t = d
                    r = int(ir * (1 - t) + orr * t)
                    g = int(ig * (1 - t) + org * t)
                    b = int(ib * (1 - t) + orb * t)
                    pixel_alpha = int(alpha * (1.0 - d) ** 1.5)
                    row = self.rows[y]
                    p = x * 3
                    if pixel_alpha >= 255:
                        row[p] = r
                        row[p + 1] = g
                        row[p + 2] = b
                    elif pixel_alpha > 0:
                        ia0 = 255 - pixel_alpha
                        row[p] = (row[p] * ia0 + r * pixel_alpha + 127) // 255
                        row[p + 1] = (row[p + 1] * ia0 + g * pixel_alpha + 127) // 255
                        row[p + 2] = (row[p + 2] * ia0 + b * pixel_alpha + 127) // 255

    def vertical_gradient(self, y0, y1, top, bottom):
        y0 = max(0, int(y0 * S))
        y1 = min(SH - 1, int(y1 * S))
        for y in range(y0, y1 + 1):
            t = (y / S - y0 / S) / max(1.0, (y1 - y0) / S)
            r = int(top[0] * (1 - t) + bottom[0] * t)
            g = int(top[1] * (1 - t) + bottom[1] * t)
            b = int(top[2] * (1 - t) + bottom[2] * t)
            row = self.rows[y]
            row[:SW * 3] = bytes((r, g, b)) * SW


def mix(a, b, t):
    return int(a * (1 - t) + b * t)


def rotate(points, cx, cy, degrees):
    angle = math.radians(degrees)
    co = math.cos(angle)
    si = math.sin(angle)
    out = []
    for x, y in points:
        dx = x - cx
        dy = y - cy
        out.append((cx + dx * co - dy * si, cy + dx * si + dy * co))
    return out


def smooth_closed(points, steps=7):
    result = []
    count = len(points)
    for i in range(count):
        p0 = points[(i - 1) % count]
        p1 = points[i]
        p2 = points[(i + 1) % count]
        p3 = points[(i + 2) % count]
        for j in range(steps):
            t = j / float(steps)
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            result.append((x, y))
    return result


def draw_scene(c):
    rng = random.Random(73142)

    # Warm cream-to-peach wall
    c.vertical_gradient(0, 1024, (255, 244, 221), (248, 211, 179))

    # Upper-left window and sill
    c.radial(250, 170, 300, 320, (255, 248, 209), (255, 238, 210), 120)
    c.ellipse(238, 188, 132, 180, (245, 251, 226), 235)
    c.ellipse(238, 188, 112, 158, (205, 232, 224), 210)
    c.line(238, 20, 238, 350, 8, (249, 237, 210), 170)
    c.line(108, 188, 368, 188, 8, (249, 237, 210), 170)
    c.ellipse(238, 188, 95, 145, (184, 214, 208), 60)
    c.rounded_rect(105, 350, 372, 370, 10, (189, 143, 98), 220)
    c.ellipse(238, 355, 150, 18, (116, 79, 58), 40)

    # Soft light shaft
    c.polygon([(132, 300), (300, 0), (470, 0), (510, 760), (370, 760)], (255, 255, 226), 28)
    c.polygon([(205, 328), (330, 0), (412, 0), (420, 710), (330, 710)], (255, 255, 224), 22)

    # Minimal upper-right shelf and silhouettes
    c.rounded_rect(690, 155, 940, 168, 5, (155, 112, 78), 130)
    c.polygon([(748, 155), (757, 126), (810, 126), (820, 155)], (176, 113, 75), 155)
    c.ellipse(784, 126, 28, 8, (199, 130, 82), 170)
    c.line(784, 125, 784, 91, 4, (92, 130, 76), 190)
    for leaf in [(770, 111, 12, 6), (779, 99, 13, 6), (795, 109, 13, 6),
                 (800, 95, 10, 5), (787, 115, 10, 6)]:
        c.ellipse(*leaf, (109, 143, 88), 200)
    # Ladle and whisk silhouettes
    c.line(895, 34, 895, 116, 6, (132, 89, 62), 150)
    c.ellipse(895, 132, 19, 17, (132, 89, 62), 150)
    c.ellipse(895, 130, 11, 9, (211, 157, 111), 130)
    c.line(955, 25, 955, 132, 5, (132, 89, 62), 145)
    for dx in (-15, -7, 0, 7, 15):
        c.line(955, 119, 955 + dx, 153, 3, (132, 89, 62), 145)
    c.line(940, 153, 970, 153, 3, (132, 89, 62), 145)

    # Counter and warm wood floor band
    c.rect(0, 824, 1024, 1024, (174, 119, 75), 255)
    c.vertical_gradient(824, 1024, (188, 139, 94), (145, 96, 61))
    c.rect(0, 824, 1024, 842, (202, 169, 123), 255)
    c.line(0, 880, 1024, 880, 3, (126, 83, 56), 48)
    c.line(0, 942, 1024, 942, 3, (126, 83, 56), 40)
    for x in (130, 390, 650, 900):
        c.line(x, 842, x - 25, 1024, 2, (118, 78, 52), 28)

    # A soft flour mound and wooden scoop at the bottom-left.
    c.ellipse(160, 954, 116, 28, (246, 238, 215), 210)
    c.ellipse(163, 951, 85, 23, (255, 252, 236), 245)
    c.ellipse(144, 938, 54, 25, (250, 247, 230), 255)
    c.ellipse(128, 944, 36, 16, (255, 253, 240), 240)
    c.ellipse(221, 946, 36, 15, (129, 87, 52), 235)
    c.ellipse(219, 944, 25, 9, (228, 213, 182), 255)
    c.line(246, 937, 286, 918, 10, (158, 111, 66), 245)
    c.ellipse(163, 961, 91, 14, (255, 250, 230), 230)

    # Flour footprints trailing into the scene
    for i, (x, y, ang) in enumerate([(276, 910, -15), (320, 885, -8),
                                       (360, 920, 8), (402, 888, 12),
                                       (438, 908, 5)]):
        p = c
        p.ellipse(x - 6, y - 12, 12, 20, (255, 249, 224), 200)
        for dx in (-7, 0, 7):
            p.ellipse(x + dx, y - 20, 4, 7, (255, 249, 224), 180)

    # Shadow pool under hero
    c.radial(510, 830, 330, 92, (92, 70, 56), (193, 151, 112), 145)
    c.ellipse(510, 830, 210, 48, (73, 62, 54), 62)

    # Tiny counter cat at right
    c.ellipse(913, 822, 45, 50, (77, 68, 63), 230)
    c.polygon([(880, 786), (879, 754), (900, 778)], (77, 68, 63), 235)
    c.polygon([(927, 778), (946, 750), (947, 794)], (77, 68, 63), 235)
    c.polygon([(881, 838), (944, 838), (955, 876), (870, 876)], (77, 68, 63), 230)
    c.ellipse(891, 858, 14, 11, (90, 78, 70), 255)
    c.ellipse(931, 858, 14, 11, (90, 78, 70), 255)
    c.ellipse(891, 790, 6, 8, (255, 235, 177), 255)
    c.ellipse(926, 790, 6, 8, (255, 235, 177), 255)
    c.ellipse(909, 806, 5, 4, (224, 153, 142), 220)
    c.line(909, 808, 897, 815, 2, (52, 48, 45), 190)
    c.line(909, 808, 921, 815, 2, (52, 48, 45), 190)
    c.line(944, 838, 965, 847, 9, (77, 68, 63), 225)
    c.line(965, 847, 984, 838, 9, (77, 68, 63), 225)
    c.line(984, 838, 990, 821, 9, (77, 68, 63), 225)
    c.line(990, 821, 980, 810, 9, (77, 68, 63), 225)
    c.line(945, 843, 959, 855, 5, (77, 68, 63), 230)

    # Legs and little slipping feet
    c.radial(442, 760, 48, 38, (152, 188, 181), (91, 140, 136), 230)
    c.radial(588, 760, 48, 38, (152, 188, 181), (91, 140, 136), 230)
    c.rounded_rect(411, 683, 463, 788, 21, (106, 153, 148), 255)
    c.rounded_rect(570, 683, 622, 788, 21, (106, 153, 148), 255)
    c.ellipse(400, 805, 67, 25, (99, 130, 126), 255)
    c.ellipse(618, 800, 62, 24, (99, 130, 126), 255)
    c.ellipse(400, 793, 48, 13, (189, 165, 111), 255)
    c.ellipse(618, 788, 46, 13, (189, 165, 111), 255)
    c.ellipse(638, 786, 12, 12, (245, 184, 75), 255)
    c.line(654, 769, 685, 748, 3, (255, 250, 225), 190)
    c.line(660, 792, 702, 785, 3, (255, 250, 225), 170)

    # Stubby arms bend upward under the loaf; brass elbows take the strain.
    c.ellipse(384, 655, 39, 39, (174, 139, 82), 255)
    c.ellipse(648, 655, 39, 39, (174, 139, 82), 255)
    c.line(380, 656, 351, 584, 53, (99, 158, 152), 255)
    c.ellipse(351, 584, 29, 29, (177, 139, 79), 255)
    c.ellipse(351, 584, 18, 18, (227, 183, 103), 255)
    c.line(351, 584, 320, 470, 51, (118, 174, 166), 255)
    c.line(648, 656, 688, 584, 53, (99, 158, 152), 255)
    c.ellipse(688, 584, 29, 29, (177, 139, 79), 255)
    c.ellipse(688, 584, 18, 18, (227, 183, 103), 255)
    c.line(688, 584, 715, 465, 51, (118, 174, 166), 255)
    # Warm brass cuffs at the wrists.
    c.ellipse(320, 470, 25, 19, (190, 149, 83), 255)
    c.ellipse(715, 465, 25, 19, (190, 149, 83), 255)
    # Tiny tremble marks beside each straining forearm.
    c.line(284, 466, 267, 457, 4, (255, 248, 224), 200)
    c.line(280, 483, 257, 481, 4, (255, 248, 224), 180)
    c.line(276, 500, 257, 508, 4, (255, 248, 224), 165)
    c.line(748, 461, 766, 451, 4, (255, 248, 224), 200)
    c.line(753, 478, 777, 475, 4, (255, 248, 224), 180)
    c.line(748, 495, 767, 504, 4, (255, 248, 224), 165)

    # Main round body
    c.radial(516, 685, 182, 183, (177, 215, 204), (92, 151, 147), 255)
    c.ellipse(516, 685, 160, 162, (138, 185, 178), 255)
    c.ellipse(455, 650, 73, 96, (170, 206, 196), 95)
    c.ellipse(596, 720, 88, 73, (80, 132, 132), 70)

    # Belly panel and controls
    c.ellipse(516, 704, 83, 64, (189, 216, 205), 170)
    c.ellipse(516, 704, 69, 51, (205, 224, 213), 105)
    c.ellipse(488, 694, 13, 13, (234, 181, 82), 255)
    c.ellipse(516, 694, 13, 13, (236, 190, 94), 255)
    c.ellipse(544, 694, 13, 13, (234, 181, 82), 255)
    c.ellipse(488, 694, 5, 5, (255, 227, 155), 255)
    c.ellipse(516, 694, 5, 5, (255, 227, 155), 255)
    c.ellipse(544, 694, 5, 5, (255, 227, 155), 255)
    c.ellipse(516, 737, 35, 8, (91, 144, 139), 220)

    # Flour handprints on belly
    c.ellipse(469, 725, 23, 12, (250, 246, 224), 85)
    c.ellipse(461, 716, 4, 8, (250, 246, 224), 80)
    c.ellipse(478, 714, 4, 9, (250, 246, 224), 80)
    c.ellipse(564, 745, 21, 11, (250, 246, 224), 80)
    c.ellipse(556, 736, 4, 8, (250, 246, 224), 75)
    c.ellipse(573, 736, 4, 8, (250, 246, 224), 75)

    # Neck and head
    c.rounded_rect(492, 565, 540, 620, 18, (173, 133, 77), 255)
    c.radial(516, 535, 157, 135, (188, 219, 208), (98, 157, 153), 255)
    c.ellipse(516, 535, 138, 116, (143, 190, 182), 255)
    c.ellipse(472, 507, 63, 76, (178, 211, 201), 100)

    # Face screen
    c.ellipse(516, 540, 103, 76, (239, 238, 211), 240)
    c.ellipse(516, 540, 92, 66, (248, 237, 209), 255)

    # Eye highlights and expressive upward gaze
    c.line(446, 493, 488, 503, 8, (69, 89, 84), 245)
    c.line(544, 503, 586, 492, 8, (69, 89, 84), 245)
    c.ellipse(474, 531, 25, 31, (61, 82, 83), 255)
    c.ellipse(558, 531, 25, 31, (61, 82, 83), 255)
    c.ellipse(478, 519, 8, 10, (255, 255, 238), 255)
    c.ellipse(562, 519, 8, 10, (255, 255, 238), 255)
    c.ellipse(469, 541, 4, 4, (140, 163, 158), 180)
    c.ellipse(553, 541, 4, 4, (140, 163, 158), 180)

    # Rosy cheek lights and smile
    c.radial(448, 572, 26, 18, (244, 157, 137), (235, 132, 124), 190)
    c.radial(584, 572, 26, 18, (244, 157, 137), (235, 132, 124), 190)
    c.ellipse(516, 584, 27, 19, (76, 65, 60), 255)
    c.ellipse(516, 578, 19, 8, (247, 171, 148), 255)

    # Flour patches on head and shoulders
    c.ellipse(455, 472, 31, 17, (255, 250, 230), 210)
    c.ellipse(487, 447, 24, 11, (255, 250, 230), 190)
    c.ellipse(580, 485, 28, 13, (255, 250, 230), 180)
    c.ellipse(608, 650, 24, 17, (255, 250, 230), 130)
    c.ellipse(420, 660, 22, 15, (255, 250, 230), 120)

    # Sweat drop flying off
    c.polygon([(632, 535), (649, 555), (638, 574), (621, 556)], (180, 226, 221), 220)
    c.ellipse(630, 541, 5, 10, (242, 255, 247), 180)
    c.polygon([(405, 515), (421, 533), (412, 547), (398, 532)], (180, 226, 221), 200)

    # Antenna
    c.radial(659, 428, 36, 36, (255, 235, 145), (252, 205, 107), 55)
    c.line(617, 452, 644, 432, 8, (166, 120, 70), 255)
    c.ellipse(652, 426, 20, 20, (218, 162, 72), 255)
    c.radial(652, 426, 16, 16, (255, 237, 139), (245, 170, 64), 255)
    c.ellipse(647, 420, 6, 6, (255, 253, 210), 240)

    # A broad round boule follows the requested blunt, heavy eight-point profile.
    loaf_angle = 0
    outline = [
        (175, 320), (205, 250), (250, 185), (315, 140), (385, 112),
        (445, 105), (520, 116), (600, 137), (690, 165), (755, 190),
        (810, 230), (842, 275), (855, 315), (853, 345), (840, 375),
        (820, 400), (800, 425), (730, 445), (640, 458), (520, 465),
        (420, 460), (330, 448), (255, 430), (210, 400), (185, 365)
    ]
    c.polygon(smooth_closed(outline), (119, 57, 34), 255)

    inner_outline = [
        (187, 319), (215, 254), (258, 194), (321, 151), (386, 126),
        (445, 119), (518, 129), (595, 149), (682, 177), (744, 201),
        (798, 239), (829, 280), (841, 316), (840, 343), (828, 370),
        (809, 393), (789, 415), (725, 433), (638, 446), (520, 453),
        (421, 448), (334, 437), (261, 420), (219, 392), (198, 362)
    ]
    c.polygon(smooth_closed(inner_outline), (195, 102, 45), 255)

    # Broad golden crown, brightest in the upper-left.
    dome = [
        (185, 315), (211, 250), (255, 192), (321, 151), (390, 126),
        (447, 119), (520, 130), (591, 151), (658, 174), (690, 165),
        (755, 190), (810, 230), (842, 275), (855, 315), (853, 345),
        (840, 375), (820, 400), (800, 418), (760, 428), (710, 437),
        (650, 443), (590, 447), (520, 450), (450, 447), (380, 440),
        (320, 430), (270, 415), (225, 392), (195, 365)
    ]
    c.polygon(smooth_closed(dome), (220, 137, 52), 255)
    c.radial(367, 216, 205, 145, (255, 217, 139), (219, 126, 48), 150)
    c.ellipse(357, 187, 123, 51, (255, 228, 163), 105)

    # Right third droops into a rounded, still-thick lobe.
    collapsed = [
        (650, 174), (690, 165), (755, 190), (810, 230), (842, 275),
        (855, 315), (853, 345), (840, 375), (820, 400), (800, 425),
        (730, 445), (715, 415), (704, 385), (690, 354), (677, 325),
        (671, 291), (679, 255), (670, 218)
    ]
    c.polygon(smooth_closed(collapsed), (153, 71, 37), 175)

    # Dark, curved base crust band tracks the bottom of the boule.
    band = [
        (184, 337), (218, 371), (260, 398), (310, 418), (365, 435),
        (420, 446), (470, 452), (520, 454), (575, 451), (630, 443),
        (685, 430), (730, 414), (770, 397), (805, 375), (835, 346),
        (836, 363), (817, 390), (791, 412), (757, 430), (715, 444),
        (665, 455), (610, 462), (550, 465), (490, 464), (430, 460),
        (370, 451), (315, 438), (267, 422), (225, 402), (195, 380)
    ]
    c.polygon(smooth_closed(band), (105, 48, 31), 230)

    # Three pale scoring slashes arc over the dome.
    score_curves = [
        [(266, 202), (283, 222), (289, 245), (282, 270), (265, 290)],
        [(355, 151), (374, 174), (382, 199), (375, 225), (357, 247)],
        [(455, 127), (475, 151), (483, 178), (476, 205), (457, 228)],
    ]
    for curve in score_curves:
        for a, b in zip(curve, curve[1:]):
            c.line(a[0], a[1], b[0], b[1], 13, (246, 207, 137), 235)
        for a, b in zip(curve, curve[1:]):
            c.line(a[0], a[1], b[0], b[1], 4, (255, 232, 178), 230)

    # Wrinkle arcs on the collapsed side.
    wrinkle_curves = [
        [(706, 267), (733, 282), (762, 286), (790, 279)],
        [(705, 302), (737, 318), (769, 322), (800, 313)],
        [(710, 338), (742, 354), (774, 357), (803, 348)],
    ]
    for curve in wrinkle_curves:
        for a, b in zip(curve, curve[1:]):
            c.line(a[0], a[1], b[0], b[1], 8, (101, 46, 29), 220)
        c.line(curve[0][0], curve[0][1] - 5, curve[-1][0], curve[-1][1] - 5,
               3, (225, 143, 67), 150)

    crown = [(205, 262), (235, 217), (285, 179), (345, 148),
             (405, 127), (455, 121), (505, 130)]
    for a, b in zip(crown, crown[1:]):
        c.line(a[0], a[1], b[0], b[1], 6, (255, 207, 121), 155)

    # Cast shadow on the robot below the suspended loaf.
    c.radial(518, 490, 230, 29, (68, 58, 52), (125, 93, 65), 68)

    # Distinct askew chef hat: shaded puffs above a tilted, edged band.
    hat_band = rotate([(354, 465), (442, 480), (438, 498), (350, 483)], 396, 481, -5)
    c.polygon([(x + 3, y + 4) for x, y in hat_band], (182, 170, 143), 115)
    c.polygon(hat_band, (246, 242, 222), 255)
    c.line(hat_band[0][0], hat_band[0][1], hat_band[1][0], hat_band[1][1],
           3, (255, 255, 242), 230)
    c.line(hat_band[3][0], hat_band[3][1], hat_band[2][0], hat_band[2][1],
           3, (207, 198, 171), 210)
    c.ellipse(373, 452, 25, 32, (224, 220, 201), 180)
    c.ellipse(399, 438, 32, 38, (226, 222, 203), 180)
    c.ellipse(423, 449, 25, 31, (216, 212, 195), 180)
    c.ellipse(373, 448, 22, 28, (250, 248, 231), 255)
    c.ellipse(399, 433, 29, 34, (255, 253, 239), 255)
    c.ellipse(423, 445, 22, 27, (246, 243, 224), 255)
    c.ellipse(392, 423, 16, 20, (255, 255, 245), 125)
    for x, y in [(370, 445), (394, 424), (414, 438), (382, 457)]:
        c.ellipse(x, y, 2.5, 2.5, (255, 255, 246), 220)

    # Flour dusting is concentrated on the dome's crown.
    for i in range(160):
        x = rng.uniform(205, 650)
        y = rng.uniform(110, 320)
        if ((x - 420) / 245) ** 2 + ((y - 225) / 125) ** 2 < 1.0:
            if rng.random() < 0.68:
                rr = rng.uniform(1.5, 4.5)
                c.ellipse(x, y, rr, rr * 0.7, (255, 247, 218), rng.randint(135, 225))

    # Palms support the loaf from below; only fingertips curl around its front edge.
    c.ellipse(320, 470, 32, 19, (111, 169, 162), 255)
    c.ellipse(715, 465, 32, 19, (111, 169, 162), 255)
    c.ellipse(317, 468, 20, 11, (164, 199, 183), 255)
    c.ellipse(712, 463, 20, 11, (164, 199, 183), 255)
    for x, y in [(296, 445), (311, 438), (326, 439), (341, 447),
                 (691, 441), (706, 434), (721, 435), (736, 443)]:
        c.ellipse(x, y, 9, 12, (129, 182, 170), 255)
        c.ellipse(x - 2, y - 4, 3, 3, (196, 218, 198), 220)
    c.ellipse(320, 483, 24, 8, (188, 148, 83), 255)
    c.ellipse(715, 478, 24, 8, (188, 148, 83), 255)
    c.line(308, 479, 331, 486, 4, (221, 185, 115), 255)
    c.line(703, 474, 726, 481, 4, (221, 185, 115), 255)

    # Flour speckles and falling crumbs
    for i in range(115):
        x = rng.uniform(250, 790)
        y = rng.uniform(390, 850)
        rr = rng.choice((1.5, 2.0, 2.5, 3.5, 5.0))
        c.ellipse(x, y, rr, rr, (255, 248, 222), rng.randint(100, 210))
    for i in range(18):
        x = rng.uniform(320, 735)
        y = rng.uniform(470, 610)
        c.ellipse(x, y, rng.uniform(2, 5), rng.uniform(1.5, 4), (236, 194, 126), rng.randint(150, 230))

    # A little flour puff and crumbs drift from the sagging end.
    c.radial(827, 455, 39, 26, (255, 250, 224), (248, 242, 216), 150)
    c.ellipse(802, 469, 20, 13, (255, 251, 231), 180)
    c.ellipse(850, 470, 17, 11, (255, 251, 231), 155)
    for x, y, rr in [(834, 490, 4), (853, 503, 3), (814, 497, 3), (867, 483, 2)]:
        c.ellipse(x, y, rr, rr * 0.7, (166, 94, 44), 220)

    # Crumbs near counter
    for x, y, rr in [(760, 760, 5), (735, 780, 3), (785, 790, 4),
                     (820, 750, 3), (330, 800, 4), (350, 816, 2)]:
        c.ellipse(x, y, rr, rr * 0.7, (172, 103, 51), 230)

    # Left foot skids sideways through a patch of flour.
    c.ellipse(344, 823, 76, 19, (255, 250, 229), 195)
    c.ellipse(321, 821, 27, 11, (255, 253, 239), 220)
    c.ellipse(378, 827, 31, 9, (255, 253, 239), 190)
    c.line(334, 793, 291, 782, 5, (255, 249, 224), 205)
    c.line(336, 806, 282, 803, 4, (255, 249, 224), 185)
    c.line(341, 818, 296, 828, 3, (255, 249, 224), 170)
    c.line(384, 811, 423, 798, 4, (255, 249, 224), 175)

    # Subtle floor and edge vignette is applied during downsample


def encode_png(path, pixel_rows):
    raw = bytearray()
    for row in pixel_rows:
        raw.append(0)
        raw.extend(row)
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), 9)
    png = signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    c = Canvas()
    draw_scene(c)

    # 2x box downsample, with gentle quantization and corner vignette.
    out_rows = []
    for y in range(H):
        row = bytearray(W * 3)
        sy = y * 2
        for x in range(W):
            sx = x * 2
            vals = []
            for yy in (sy, sy + 1):
                rr = c.rows[yy]
                for xx in (sx, sx + 1):
                    p = xx * 3
                    vals.extend((rr[p], rr[p + 1], rr[p + 2]))
            r = (vals[0] + vals[3] + vals[6] + vals[9]) // 4
            g = (vals[1] + vals[4] + vals[7] + vals[10]) // 4
            b = (vals[2] + vals[5] + vals[8] + vals[11]) // 4

            dx = (x - 512) / 620.0
            dy = (y - 500) / 620.0
            dist = min(1.0, max(0.0, dx * dx + dy * dy))
            vignette = 1.0 - 0.13 * dist
            r = int(r * vignette)
            g = int(g * vignette)
            b = int(b * vignette)

            # 6-bit quantization keeps the PNG compact while preserving warm shading.
            r = (r >> 2) << 2
            g = (g >> 2) << 2
            b = (b >> 2) << 2
            p = x * 3
            row[p] = r
            row[p + 1] = g
            row[p + 2] = b
        out_rows.append(row)

    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = "/output/entry.png"
        try:
            os.makedirs("/output", exist_ok=True)
        except OSError:
            path = "./entry.png"
        if not os.access(os.path.dirname(path), os.W_OK):
            path = "./entry.png"

    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        try:
            os.makedirs(parent, exist_ok=True)
        except OSError:
            pass

    size = encode_png(path, out_rows)
    print("wrote {} ({} bytes)".format(path, size))


if __name__ == "__main__":
    main()
