"""Parametric components in metres, z up. Placement is independent of the geometry cache."""

import re, math
from engine import require, check_source

# base sRGB, roughness, metal, light strength for display, atlas region
palette = {
    "silver": ("B4C3C6", 0.29, 0.73, 0, ""),
    "rail": ("657C89", 0.26, 0.86, 0, ""),
    "black": ("111D29", 0.44, 0.46, 0, ""),
    "tyre": ("223344", 0.62, 0.18, 0, ""),
    "shell": ("F2EFE4", 0.26, 0.32, 0, ""),
    "orange": ("FF5520", 0.24, 0.29, 0, ""),
    "teal": ("007E80", 0.29, 0.33, 0, ""),
    "glass": ("153A4B", 0.12, 0.57, 0.09, ""),
    "window": ("25536A", 0.19, 0.52, 0.08, "glass"),
    "light": ("FFF2D7", 0.21, 0.08, 0.98, ""),
    "led": ("FFD084", 0.2, 0.1, 1, ""),
    "red": ("F02C23", 0.3, 0.1, 0.63, ""),
    "floor": ("FFFFFF", 0.22, 0.11, 0, "floor"),
    "tile": ("FFFFFF", 0.35, 0.04, 0, "tile"),
    "cement": ("FFFFFF", 0.66, 0.04, 0, "cement"),
    "route": ("FFFFFF", 0.4, 0.05, 0.62, "route"),
    "exit": ("FFFFFF", 0.41, 0.08, 0.7, "exit"),
    "station": ("FFFFFF", 0.41, 0.05, 0.52, "station"),
    "number": ("FFFFFF", 0.43, 0.01, 0.5, "number"),
    "poster": ("FFFFFF", 0.4, 0.05, 0.55, "poster"),
    "board": ("FFFFFF", 0.44, 0.04, 0.7, "board"),
    "yellow": ("FFB72E", 0.58, 0.07, 0, ""),
    "wood": ("AB5A35", 0.42, 0.11, 0, ""),
    "stripe": ("FFFFFF", 0.5, 0, 0, "stripe"),
    "matte": ("435969", 0.65, 0.21, 0, ""),
    "gold": ("E4A334", 0.26, 0.59, 0, ""),
    "display": ("FFFFFF", 0.25, 0.1, 0.86, "display"),
    "wallart": ("FFFFFF", 0.4, 0.04, 0.14, "art"),
    "rim": ("8EFFFF", 0.25, 0.1, 0.84, ""),
}


def f(v):
    if isinstance(v, (list, tuple)):
        a, b = ("(", ")") if isinstance(v, tuple) else ("[", "]")
        return a + ",".join(map(f, v)) + b
    return str(round(v, 6))


class Kit:
    def __init__(self):
        self.lines = []
        self.paint = {}

    def part(self, name, expr, c):
        require(name not in self.paint, "Duplicate part " + name)
        self.paint[name] = c
        rgb = tuple(x / 255 for x in bytes.fromhex(palette[c][0]))
        self.lines.append(f"{name} = {expr} | color" + f(rgb))

    def b(self, name, dims, pos, c, r=0, rot=None):
        t = "box(" + ",".join(map(f, dims)) + ",at=" + f(pos) + ")"
        if r:
            t += f" | bevel(vertical,{r},segs=3)"
        if rot:
            t += " | rot" + f(rot)
        self.part(name, t, c)

    def cyl(self, name, r, h, at, c, axis="z", seg=16):
        self.part(name, f"cyl({r},{h},axis={axis},segs={seg},at={f(at)})", c)


kits = {}


def kit(**params):
    def dec(fn):
        kits[fn.__name__] = (fn, params)
        return fn

    return dec


@kit(count=(64, 2, 120), pitch=(0.6, 0.36, 1.0), gauge=(1.5, 1.0, 1.85))
def track(k, count, pitch, gauge):
    l = count * pitch
    side = [(x * gauge / 2, 0, 0.21) for x in (-1, 1)]
    k.b("base", (3.26, l, 0.14), (0, 0, -0.07), "tyre")
    k.b(
        "ties",
        (2.57, 0.26, 0.16),
        [(0, (i - (count - 1) / 2) * pitch, 0.08) for i in range(count)],
        "cement",
    )
    for name, w, z, h, m in [
        ("foot", 0.16, 0.177, 0.035, "rail"),
        ("web", 0.052, 0.24, 0.112, "rail"),
        ("crown", 0.094, 0.308, 0.045, "silver"),
    ]:
        k.b(name, (w, l, h), [(a, b, z) for a, b, _ in side], m)
    k.b(
        "clips",
        (0.072, 0.127, 0.058),
        [
            (s * gauge / 2 + u * 0.11, (i - (count - 1) / 2) * pitch, 0.185)
            for i in range(count)
            for s in (-1, 1)
            for u in (-1, 1)
        ],
        "silver",
    )


@kit(length=(38.4, 3.0, 53.0), width=(7.0, 3.0, 12.0))
def platform(k, length, width):
    a = width / 2
    k.b("deck", (width, length, 1.08), (a, 0, 0.54), "cement")
    k.b("skin", (width, length, 0.14), (a, 0, 1.15), "floor")
    k.b("edge", (0.18, length, 0.06), (0.09, 0, 1.21), "yellow")
    k.b("hazard", (0.012, length, 0.28), (-0.008, 0, 0.93), "stripe")
    k.b("line", (0.32, length, 0.024), (0.52, 0, 1.231), "yellow")
    k.b("safety", (0.055, length, 0.009), (0.87, 0, 1.224), "shell")
    k.b(
        "dots",
        (0.044, 0.1, 0.014),
        [
            (0.42 + 0.098 * j, -length / 2 + 0.10 + i * 0.22, 1.249)
            for j in range(3)
            for i in range(int(length / 0.22))
        ],
        "gold",
    )
    k.b("led", (0.048, length, 0.022), (0.211, 0, 1.23), "light")
    k.b("rim", (0.22, length, 0.12), (0.14, 0, 0.39), "black")


@kit(count=(7, 1, 14), pitch=(5.2, 1.4, 9.0))
def pillars(k, count, pitch):
    def ats(z, dx=0, dy=0):
        return [(dx, i * pitch + dy, z) for i in range(count)]

    k.b("core", (0.72, 0.8, 4.79), ats(2.395), "shell", 0.084)
    k.b("foot", (0.83, 0.91, 0.32), ats(0.16), "rail", 0.065)
    k.b("cap", (1.08, 1.11, 0.42), ats(4.55), "teal", 0.07)
    k.b("band", (0.736, 0.815, 1.59), ats(1.98), "teal", 0.063)
    k.b("number", (0.56, 0.027, 0.86), ats(2.03, 0, -0.419), "number")
    k.b("side", (0.023, 0.67, 0.87), ats(2.03, -0.378), "number")
    k.b("cuff", (0.756, 0.84, 0.08), ats(2.87), "yellow", 0.06)
    k.b("rail", (0.78, 0.86, 0.10), ats(0.39), "silver", 0.035)


@kit(count=(6, 1, 14), pitch=(5.2, 3.15, 9.0))
def bench(k, count, pitch):
    def pos(x, z):
        return [(x, pitch * i, z) for i in range(count)]

    k.b("seat", (0.59, 2.37, 0.08), pos(0, 0.46), "tyre", 0.04)
    k.b(
        "slats",
        (0.092, 2.36, 0.046),
        [(x * 0.111, i * pitch, 0.519) for x in range(-2, 3) for i in range(count)],
        "wood",
        0.009,
    )
    k.b(
        "legs",
        (0.48, 0.085, 0.44),
        [(0.02, y + i * pitch, 0.22) for i in range(count) for y in (-0.93, 0.93)],
        "rail",
        0.019,
    )
    k.b(
        "back",
        (0.078, 2.32, 0.143),
        [(0.267, i * pitch, z) for i in range(count) for z in (0.652, 0.821, 0.99)],
        "wood",
        0.018,
    )
    k.b(
        "post",
        (0.07, 0.086, 0.61),
        [(0.326, y + i * pitch, 0.728) for i in range(count) for y in (-0.92, 0.92)],
        "silver",
    )
    k.b(
        "arms",
        (0.55, 0.046, 0.048),
        [(0, i * pitch + y, 0.73) for i in range(count) for y in (-1.15, 0, 1.15)],
        "silver",
        0.015,
    )
    k.b(
        "posts",
        (0.05, 0.046, 0.23),
        [(-0.19, i * pitch + y, 0.626) for i in range(count) for y in (-1.15, 0, 1.15)],
        "silver",
    )


@kit(length=(38.4, 5.0, 53.0))
def wall(k, length):
    k.b("wall", (0.24, length, 6.25), (0.12, 0, 3.125), "tile")
    k.b("base", (0.07, length, 1.54), (-0.04, 0, 0.77), "rail")
    k.b("belt", (0.045, length, 0.48), (-0.027, 0, 3.81), "teal")
    k.b("gold", (0.05, length, 0.055), (-0.03, 0, 3.51), "yellow")
    n = max(1, int(length / 6))
    pos = [(i - (n - 1) * 0.5) * length / n for i in range(n)]
    k.b("case", (0.12, 3.6, 1.55), [(-0.075, y, 2.64) for y in pos], "black")
    k.b("info", (0.018, 3.46, 1.43), [(-0.145, y, 2.64) for y in pos], "wallart")
    k.b("pipe", (0.11, length, 0.19), (-0.08, 0, 5.47), "rail")
    k.b("tube", (0.055, length, 0.087), (-0.23, 0, 5.34), "light")


@kit(length=(38.4, 5.0, 53.0))
def lamps(k, length):
    k.b("roof", (12, length, 0.3), (2.83, 0, 6.18), "black")
    k.b(
        "slats",
        (0.076, length, 0.15),
        [(i * 0.237 - 2.79, 0, 5.88) for i in range(48)],
        "matte",
    )
    k.b(
        "beams",
        (11.68, 0.22, 0.28),
        [(2.88, 4 * i - length / 2 + 0.53, 5.75) for i in range(int(length / 4) + 1)],
        "rail",
    )
    xs = (-1.88, 1.73, 2.26, 4.72, 7.68)
    k.b("channel", (0.31, length, 0.16), [(x, 0, 5.56) for x in xs], "tyre")
    n = int(length / 3)
    k.b(
        "lamps",
        (0.18, length / n - 0.13, 0.068),
        [(x, (i + 0.5) * length / n - length / 2, 5.45) for x in xs for i in range(n)],
        "light",
    )
    k.cyl(
        "conduit",
        0.071,
        length,
        [(x, 0, 5.49) for x in (-2.62, -2.38, 3.86, 4.08, 6.58, 6.82)],
        "silver",
        "y",
        12,
    )
    k.cyl("pipe", 0.075, length, (-2.12, 0, 5.49), "orange", "y")


@kit(length=(38.4, 5.0, 53.0), radius=(2.35, 2.12, 2.7))
def tunnel(k, length, radius):
    k.b("wall", (0.22, length, 6.3), (-2.93, 0, 3.1), "cement")
    k.b("skirt", (0.16, length, 1.24), (-2.76, 0, 0.62), "tyre")
    k.b("line", (0.067, length, 0.36), (-2.79, 0, 3.03), "orange")
    k.b(
        "louver",
        (0.04, length, 0.11),
        [(-2.77, 0, 3.67 + 0.204 * i) for i in range(7)],
        "rail",
    )
    k.cyl(
        "cables",
        0.055,
        length,
        [(-2.62, 0, z) for z in (0.83, 1.33, 1.52, 1.7, 5.03, 5.21)],
        "silver",
        "y",
        12,
    )
    k.b(
        "ribs",
        (0.22, 0.19, 5.93),
        [(-2.46, i * 3.2 - length / 2 + 0.2, 2.96) for i in range(int(length / 3.2))],
        "matte",
    )
    k.b(
        "light",
        (0.098, 0.09, 1.72),
        [(-2.30, i * 3.2 - length / 2 + 0.2, 3.51) for i in range(int(length / 3.2))],
        "light",
    )
    k.b("end", (12, 0.22, 6.4), (2.83, length / 2, 3.12), "cement")
    k.cyl("arch", radius, 0.15, (0, length / 2 - 0.18, 2.5), "rail", "y", 40)
    k.cyl("hole", radius - 0.16, 0.08, (0, length / 2 - 0.29, 2.5), "black", "y", 40)
    k.b("trackbed", (6.15, length, 0.32), (-0.54, 0, -0.226), "matte")


@kit(count=(4, 1, 12), pitch=(7.8, 4.7, 14.0))
def wayfinding(k, count, pitch):
    def ats(x, y, z):
        return [(x, y + i * pitch, z) for i in range(count)]

    k.b("case", (4.35, 0.19, 0.89), ats(0, 0, 0), "black", 0.05)
    k.b("front", (4.22, 0.019, 0.776), ats(0, -0.103, 0), "exit")
    k.b("back", (4.22, 0.013, 0.776), ats(0, 0.102, 0), "exit")
    k.b("lip", (4.15, 0.15, 0.034), ats(0, 0, -0.458), "light")
    k.cyl(
        "rod",
        0.028,
        1.08,
        [(s * 1.63, i * pitch, 0.94) for i in range(count) for s in (-1, 1)],
        "silver",
    )


@kit()
def mapboard(k):
    k.b("body", (1.55, 0.22, 2.78), (0, 0, 1.39), "black", 0.062)
    k.b("map", (1.446, 0.026, 2.56), (0, -0.119, 1.415), "board")
    k.b("back", (1.446, 0.026, 2.56), (0, 0.119, 1.415), "poster")
    k.b("base", (1.68, 0.48, 0.14), (0, 0, 0.07), "rail", 0.052)
    k.b("top", (1.48, 0.195, 0.042), (0, 0, 2.79), "light")


@kit(steps=(17, 3, 34), width=(1.6, 1.0, 4.0))
def stairs(k, steps, width):
    k.b(
        "steps",
        (width, 0.298, 0.171),
        [(0, i * 0.3, 0.17 * i + 0.085) for i in range(steps)],
        "cement",
    )
    k.b(
        "trim",
        (width, 0.044, 0.014),
        [(0, i * 0.3 - 0.125, 0.17 * i + 0.174) for i in range(steps)],
        "yellow",
    )
    for s, x in [("l", -width / 2), ("r", width / 2)]:
        k.cyl(
            "posts" + s,
            0.023,
            1.02,
            [(x, i * 0.3, 0.17 * i + 0.61) for i in range(0, steps, 3)],
            "silver",
        )
        k.part(
            "bar" + s,
            "tube(["
            + f((x, 0, 1.12))
            + ","
            + f((x, steps * 0.3, 1.12 + steps * 0.17))
            + "],r=0.036)",
            "silver",
        )


@kit(steps=(17, 4, 34), width=(1.27, 0.85, 2.4))
def escalator(k, steps, width):
    stairs(k, steps, width)
    for s, x in [("a", -width * 0.5), ("b", width * 0.5)]:
        k.b(
            "panel" + s,
            (0.11, 0.297, 1.39),
            [(x, i * 0.3, 0.17 * i + 0.406) for i in range(steps)],
            "glass",
        )
        k.part(
            "belt" + s,
            "tube(["
            + f((x, 0, 1.17))
            + ","
            + f((x, steps * 0.3, 1.17 + steps * 0.17))
            + "],r=0.06)",
            "black",
        )
        k.b("end" + s, (0.22, 0.62, 1.09), (x, -0.28, 0.544), "silver", 0.09)


@kit(width=(1.32, 1.0, 1.9), height=(2.08, 1.8, 2.35))
def door(k, width, height):
    k.b("frame", (0.09, width + 0.1, height + 0.07), (0, 0, height / 2), "black")
    k.b(
        "wings",
        (0.078, width * 0.5 - 0.022, height),
        [(0.045, s * width * 0.25, height * 0.5) for s in (-1, 1)],
        "orange",
        0.015,
    )
    k.b(
        "glass",
        (0.023, width * 0.34, height * 0.44),
        [(0.088, s * width * 0.25, height * 0.642) for s in (-1, 1)],
        "glass",
    )
    k.b("line", (0.014, width, 0.08), (0.096, 0, 0.655), "yellow")


@kit(count=(6, 1, 12), pitch=(1.85, 1.55, 3.0))
def window(k, count, pitch):
    k.b(
        "frame",
        (0.1, 1.54, 1.06),
        [(0, i * pitch, 0) for i in range(count)],
        "black",
        0.035,
    )
    k.b(
        "glass",
        (0.071, 1.432, 0.947),
        [(0.042, i * pitch, 0) for i in range(count)],
        "window",
    )


@kit(count=(2, 1, 8), pitch=(6.6, 2.5, 9.0))
def bogie(k, count, pitch):
    yy = [i * pitch + y for i in range(count) for y in (-0.67, 0.67)]
    k.cyl("axles", 0.127, 1.99, [(0, y, 0.7245) for y in yy], "rail", "x", 12)
    for n, r, w, x, c in [
        ("wheels", 0.394, 0.156, 0.75, "tyre"),
        ("steel", 0.32, 0.07, 0.855, "rail"),
        ("bearing", 0.117, 0.076, 1.02, "silver"),
    ]:
        k.cyl(n, r, w, [(s * x, y, 0.7245) for y in yy for s in (-1, 1)], c, "x", 24)
    k.b(
        "spring",
        (0.13, 2.05, 0.163),
        [(s * 0.95, i * pitch, 0.73) for s in (-1, 1) for i in range(count)],
        "black",
    )
    k.b(
        "block",
        (2.11, 2.12, 0.21),
        [(0, i * pitch, 1.02) for i in range(count)],
        "matte",
        0.15,
    )


@kit(teeth=(24, 8, 64), module=(0.045, 0.007, 0.14), height=(0.15, 0.02, 0.45))
def gear(k, teeth, module, height):
    k.part(
        "pinion",
        f"gear({teeth},module={module},h={height},bore={round(module * teeth * 0.21, 6)})",
        "gold",
    )


@kit(windows=(6, 1, 16), pitch=(2.0, 1.6, 3.0), width=(1.32, 0.65, 1.56))
def panel(k, windows, pitch, width):
    k.part(
        "panel",
        f"box({windows * pitch},0.08,2.5) | cut(box({width},0.3,1.05),at="
        + f([((i - (windows - 1) / 2) * pitch, 0, 0.28) for i in range(windows)])
        + ")",
        "teal",
    )


@kit(length=(11.0, 9.0, 16.0), door_width=(1.4, 1.0, 1.65), cars=(1, 1, 4))
def wagon(k, length, door_width, cars):
    origin = [i * (length + 0.48) for i in range(cars)]
    mid = [y + length / 2 for y in origin]
    sides = (-1, 1)

    def line(x, z, yy=mid):
        return [(x, y, z) for y in yy]

    def pair(x, z, yy=mid):
        return [(s * x, y, z) for s in sides for y in yy]

    k.b("under", (2.61, length - 0.1, 0.44), line(0, 1.1), "tyre", 0.28)
    k.b("body", (2.91, length, 2.74), line(0, 2.619), "shell", 0.34)
    k.b("cap", (2.71, length - 0.075, 0.34), line(0, 3.965), "silver", 0.41)
    k.b("top", (2.34, length - 0.15, 0.211), line(0, 4.138), "shell", 0.411)
    k.b("hvac", (1.82, length * 0.46, 0.22), line(0, 4.265), "rail", 0.162)
    k.b("skirt", (2.94, length + 0.006, 0.38), line(0, 1.43), "teal", 0.34)
    k.b("belt", (0.035, length - 0.65, 0.21), pair(1.457, 1.86), "orange")
    k.b("pin", (0.038, length - 0.65, 0.061), pair(1.458, 2.04), "yellow")
    k.b("upper", (0.053, length - 0.66, 1.42), pair(1.445, 2.865), "black")
    k.b("strip", (0.04, length - 0.64, 0.116), pair(1.446, 3.755), "teal")
    k.b("narrow", (0.036, length - 0.68, 0.044), pair(1.46, 3.874), "orange")
    doors = [p + length * i for p in origin for i in (0.218, 0.782)]
    windows = [p + length * i for p in origin for i in (0.064, 0.402, 0.593, 0.936)]
    k.b(
        "win",
        (0.043, length * 0.144, 1.121),
        pair(1.475, 2.851, windows),
        "window",
        0.016,
    )
    k.b("sill", (0.046, length * 0.144, 0.04), pair(1.49, 2.275, windows), "silver")
    k.b(
        "df", (0.07, door_width + 0.125, 2.25), pair(1.484, 2.41, doors), "black", 0.027
    )
    wings = [p + s * door_width / 4 for p in doors for s in sides]
    k.b(
        "doors",
        (0.056, door_width / 2 - 0.026, 2.14),
        pair(1.516, 2.42, wings),
        "orange",
        0.021,
    )
    k.b("dg", (0.019, door_width * 0.33, 0.88), pair(1.544, 2.83, wings), "glass")
    k.b("dc", (0.011, door_width * 0.32, 0.034), pair(1.556, 2.45, wings), "silver")
    k.b("gate", (0.039, 0.285, 0.056), pair(1.493, 3.675, doors), "rim")
    k.b("slope", (0.091, door_width, 0.056), pair(1.475, 1.266, doors), "silver")
    if cars > 1:
        k.b(
            "connect",
            (2.365, 0.59, 2.524),
            line(0, 2.55, [p - 0.24 for p in origin[1:]]),
            "tyre",
            0.09,
        )
        k.b(
            "folds",
            (2.476, 0.048, 2.46),
            line(0, 2.61, [p - 0.43 + i * 0.086 for i in range(5) for p in origin[1:]]),
            "rail",
        )


@kit()
def cabin(k):
    k.b("nose", (2.86, 0.73, 2.64), (0, -0.135, 2.608), "shell", 0.32)
    k.b("roof", (2.67, 0.825, 0.27), (0, -0.058, 3.934), "orange", 0.29)
    k.b("fin", (2.31, 0.648, 0.19), (0, -0.025, 4.109), "silver", 0.23)

    # Rounded, extruded front glass and its gasket, oriented perpendicular to the track.
    def front(name, w, h, rad, y, z, depth, col):
        pts = []
        for x0, y0, a in [
            (w / 2 - rad, h / 2 - rad, 0),
            (-w / 2 + rad, h / 2 - rad, 90),
            (-w / 2 + rad, -h / 2 + rad, 180),
            (w / 2 - rad, -h / 2 + rad, 270),
        ]:
            for i in range(6):
                t = math.radians(a + 18 * i)
                pts.append((x0 + rad * math.cos(t), y0 + rad * math.sin(t)))
        k.part(
            name,
            "extrude2d("
            + f(pts)
            + ",0,"
            + f(depth)
            + ") | rot(90,0,0) | move(0,"
            + f(y)
            + ","
            + f(z)
            + ")",
            col,
        )

    front("seal", 2.671, 1.689, 0.32, -0.421, 3.041, 0.126, "black")
    front("screen", 2.459, 1.24, 0.243, -0.53, 2.947, 0.047, "glass")
    k.b("display", (1.75, 0.019, 0.269), (0, -0.585, 3.684), "display")
    k.b("middle", (0.042, 0.022, 1.231), (0, -0.592, 2.94), "black")
    for s in (-1, 1):
        end = "L" if s == -1 else "R"
        k.part(
            "wiper" + end,
            "tube(["
            + f((s * 0.156, -0.613, 2.331))
            + ","
            + f((s * 0.72, -0.615, 2.661))
            + ","
            + f((s * 1.033, -0.615, 2.679))
            + "],r=0.021)",
            "black",
        )
    k.b("bumper", (2.886, 0.79, 0.503), (0, -0.169, 1.338), "teal", 0.29)
    k.b("face", (2.849, 0.766, 0.404), (0, -0.197, 1.881), "orange", 0.286)
    k.b("pin", (2.764, 0.737, 0.058), (0, -0.19, 2.118), "yellow", 0.238)
    k.b("chin", (2.485, 0.74, 0.22), (0, -0.125, 1.026), "tyre", 0.184)
    k.b("coupler", (0.521, 0.442, 0.267), (0, -0.608, 1.077), "rail", 0.095)
    k.b("couplerface", (0.35, 0.04, 0.163), (0, -0.835, 1.077), "black")
    k.b("crest", (0.7, 0.036, 0.312), (0, -0.6, 1.866), "route")
    for s in (-1, 1):
        t = "a" if s < 0 else "b"
        k.b(
            "lampbank" + t,
            (0.71, 0.185, 0.354),
            (s * 0.962, -0.529, 1.879),
            "black",
            0.09,
        )
        k.cyl(
            "bezel" + t,
            0.125,
            0.06,
            [(s * x, -0.639, 1.874) for x in (0.831, 1.101)],
            "silver",
            "y",
            24,
        )
        k.cyl(
            "head" + t,
            0.096,
            0.04,
            [(s * x, -0.683, 1.874) for x in (0.831, 1.101)],
            "light",
            "y",
            24,
        )
        k.b("glow" + t, (0.556, 0.026, 0.059), (s * 0.928, -0.581, 1.505), "rim", 0.01)
        k.cyl("marker" + t, 0.045, 0.032, (s * 1.025, -0.571, 3.709), "red", "y")
    k.b(
        "vent",
        (1.06, 0.034, 0.038),
        [(0, -0.58, z) for z in (1.256, 1.343, 1.43)],
        "black",
    )


@kit()
def stop(k):
    k.b("wall", (6.5, 0.26, 6.3), (0, 0, 3.15), "tile")
    k.b("line", (6.4, 0.08, 1.3), (0, -0.16, 3.42), "teal")
    k.b("panel", (4.6, 0.026, 1.01), (0, -0.226, 3.42), "station")


def recipe(src):
    require(
        isinstance(src, dict)
        and set(src)
        <= set("id kit pipe params at yaw scale engine step paint".split()),
        "Unknown component fields",
    )
    ident = src.get("id")
    require(
        isinstance(ident, str) and re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,30}", ident),
        "Invalid component id",
    )
    name = src.get("kit")
    require(("kit" in src) ^ ("pipe" in src), "Use exactly one of kit / pipe")
    params = src.get("params", {})
    require(isinstance(params, dict), "Invalid params")
    k = Kit()
    if name:
        require(name in kits, "Unknown kit")
        fn, spec = kits[name]
        require(set(params) <= set(spec), "Unknown parameter for " + name)
        values = {}
        for key, (v, a, b) in spec.items():
            x = params.get(key, v)
            require(
                type(x) in (float, int)
                and (type(v) != int or type(x) == int)
                and a <= x <= b,
                "Range/type: " + key,
            )
            values[key] = x
        fn(k, **values)
        pipe = "\n".join(k.lines)
    else:
        lines = []
        for key, x in params.items():
            require(
                re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,30}", key)
                and type(x) in (int, float)
                and -10000 <= x <= 10000,
                "Bad Pipe parameter",
            )
            lines.append(key + "=" + f(x))
        require(isinstance(src.get("pipe"), str), "Missing Pipe")
        pipe = "\n".join(lines + [src["pipe"]])
    at = src.get("at", [0, 0, 0])
    yaw = src.get("yaw", 0)
    scale = src.get("scale", 1)
    require(
        isinstance(at, list)
        and len(at) == 3
        and all(type(v) in (int, float) and abs(v) <= 900 for v in at),
        "at: x,y,z metres",
    )
    require(
        type(yaw) in (int, float)
        and -3600 <= yaw <= 3600
        and type(scale) in (int, float)
        and 0.001 <= scale <= 100,
        "Bad yaw/scale",
    )
    paint = src.get("paint", {})
    require(
        isinstance(paint, dict)
        and all(
            isinstance(v, str) and (v in palette or re.fullmatch("#[a-fA-F0-9]{6}", v))
            for v in paint.values()
        ),
        "Invalid paint",
    )
    engine = src.get("engine", "sculta" if name in ("gear", "panel") else "bob")
    step = src.get("step", engine == "sculta")
    require(
        engine in ("bob", "sculta")
        and type(step) == bool
        and (not step or engine == "sculta"),
        "Invalid engine / STEP selection",
    )
    return dict(
        id=ident,
        pipe=check_source(pipe),
        engine=engine,
        step=step,
        at=at,
        yaw=yaw,
        scale=scale,
        paint={**k.paint, **paint},
    )


def station():
    parts = []

    def add(i, kit, x=0, y=0, z=0, **opts):
        parts.append(dict(id=i, kit=kit, at=[x, y, z], **opts))

    add("Rel", "track", 0, 9)
    add("Peron", "platform", 1.624, 9)
    add("Terowongan", "tunnel", 0, 9)
    add("Dinding", "wall", 8.596, 9)
    add("Atap", "lamps", 0, 9)
    add("Pilar", "pillars", 5.67, -2, params={"count": 5})
    add("Bangku", "bench", 5.6, 0.625, 1.22, params={"count": 4})
    add("Arah", "wayfinding", 3.96, -0.37, 4.375)
    add("Peta", "mapboard", 7.13, -1.72, 1.22)
    add("Tujuan", "stop", 5.29, 27.74)
    add("Tangga", "stairs", 6.45, 19.3, 1.22)
    add("Eskalator", "escalator", 4.77, 19.3, 1.22)
    add("Gerbong", "wagon", params={"cars": 2})
    add("Kabin", "cabin")
    add("BogieA", "bogie", 0, 2.2)
    add("BogieB", "bogie", 0, 13.68)
    return parts
