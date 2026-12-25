"""Local procedural maps and original wayfinding graphics, no external images."""

from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import io, numpy as np

SIZE = 2048
# x,y,width,height, incl. a small gutter
RECT = {
    "floor": (0, 0, 1024, 768),
    "tile": (1024, 0, 768, 640),
    "cement": (1792, 0, 256, 640),
    "exit": (0, 768, 1536, 280),
    "number": (1536, 640, 512, 534),
    "board": (0, 1048, 512, 960),
    "poster": (512, 1048, 512, 960),
    "art": (1024, 1174, 1024, 413),
    "station": (1024, 1587, 1024, 215),
    "display": (1024, 1802, 736, 136),
    "route": (1760, 1802, 288, 136),
    "stripe": (1024, 1938, 1024, 110),
    "glass": (1024, 640, 512, 128),
}


def font(sz, bold=True):
    try:
        return ImageFont.truetype(
            "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", sz
        )
    except OSError:
        return ImageFont.load_default(size=sz)


@lru_cache(maxsize=1)
def atlas():
    im = Image.new("RGB", (SIZE, SIZE), "#142632")
    rng = np.random.default_rng(16)
    navy = "#0B1E2D"
    aqua = "#079793"
    white = "#FFF6DD"
    orange = "#FF5C28"
    gold = "#FFBE37"
    for key, (x, y, w, h) in RECT.items():
        p = Image.new("RGB", (w, h), navy)
        d = ImageDraw.Draw(p)

        def txt(pt, s, sz, fill=white, anchor="lm", bold=True):
            d.text(pt, s, fill, font=font(sz, bold), anchor=anchor)

        def rect(l, t, r, b, c):
            d.rectangle((l, t, r, b), fill=c)

        def circ(cx, cy, r, c):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)

        if key in ("floor", "tile", "cement"):
            base = np.array(
                {
                    "floor": [157, 166, 164],
                    "tile": [213, 222, 211],
                    "cement": [100, 115, 121],
                }[key]
            )
            noise = rng.normal(0, 7, (h, w, 1))
            fine = rng.random((h, w, 1))
            arr = (
                base + noise + np.where(fine < 0.01, -32, np.where(fine > 0.99, 34, 0))
            )
            if key != "cement":
                sx, sy = (48, 16) if key == "floor" else (27, 21)
                for j in range(0, h, sy):
                    for i in range(0, w, sx):
                        arr[j : j + sy, i : i + sx] += rng.uniform(-9, 10)
                arr[::sy, :, :] *= 0.72
                arr[:, ::sx, :] *= 0.73
                arr[1::sy, :, :] *= 1.065
            else:
                arr[::151] *= 0.63
                arr[:, ::125] *= 0.59
            p = Image.fromarray(arr.clip(0, 255).astype("uint8"))
        elif key == "exit":
            rect(0, 0, 855, h, navy)
            rect(860, 0, w, h, gold)
            circ(141, 136, 94, orange)
            txt((141, 133), "01", 88, white, "mm")
            txt((282, 109), "Senja", 128)
            txt(
                (291, 218), "M E T R O   •   L I N T A S   S E L A T A N", 21, "#95DAD7"
            )
            txt((925, 111), "Keluar", 99, navy)
            txt((932, 213), "EXIT     /     A · B", 34, navy)
            d.line([(1371, 191), (1485, 77)], fill=navy, width=27)
            d.line([(1368, 71), (1491, 71), (1491, 193)], fill=navy, width=27)
        elif key == "number":
            rect(0, 0, w, h, "#055F67")
            txt((w / 2, 90), "PERON", 62, white, "mm")
            txt((w / 2, 266), "01", 240, white, "mm")
            rect(67, 396, w - 67, 410, orange)
            txt((w / 2, 469), "S E N J A", 53, white, "mm")
        elif key == "station":
            rect(0, 0, w, h, navy)
            circ(114, 107, 85, orange)
            txt((114, 107), "01", 79, white, "mm")
            txt((237, 99), "Senja", 126)
            txt((772, 91), "S E L A T A N", 29, gold)
        elif key == "board":
            rect(0, 0, w, h, "#FAF7EB")
            rect(0, 0, w, 143, navy)
            txt((29, 59), "Peta Jalur", 68)
            txt((32, 115), "NETWORK MAP    /    01", 21, "#99DDDC")
            for j, pts in enumerate(
                [
                    [(63, 771), (63, 536), (330, 268), (330, 165)],
                    [(191, 870), (191, 636), (410, 417), (410, 203)],
                    [(285, 876), (285, 767), (92, 574), (92, 210)],
                    [(15, 335), (240, 335), (448, 542), (448, 838)],
                ]
            ):
                d.line(pts, fill=(orange, aqua, "#314475", "#DD9635")[j], width=16)
                for a, b in zip(pts, pts[1:]):
                    for u in (0.14, 0.52, 0.86):
                        i = a[0] + u * (b[0] - a[0])
                        v = a[1] + u * (b[1] - a[1])
                        circ(i, v, 11, navy)
                        circ(i, v, 6, white)
            circ(236, 361, 26, navy)
            circ(236, 361, 15, white)
            rect(269, 338, 429, 388, navy)
            txt((284, 363), "Senja", 33)
            rect(0, 888, w, h, orange)
            txt((27, 925), "KOTA    /    METRO", 36)
        elif key in ("poster", "art"):
            rect(0, 0, w, h, "#F58953")
            circ(w * 0.68, h * 0.51, h * 0.278, "#FFDA75")
            for j, c in enumerate(["#D74434", "#076972", "#113546"]):
                d.polygon(
                    [
                        (0, h),
                        *(
                            (
                                i * w / 13,
                                h
                                * (0.66 + 0.127 * j + 0.076 * np.sin(i * 0.78 + j * 2)),
                            )
                            for i in range(14)
                        ),
                        (w, h),
                    ],
                    fill=c,
                )
            txt((w * 0.06, h * 0.16), "SENJA", int(w * 0.17), navy)
            txt((w * 0.065, h * 0.35), "S A T U   K O T A", int(w * 0.042), navy)
            txt((w * 0.06, h * 0.895), "METRO    /    01", int(w * 0.036), white)
        elif key == "display":
            txt((30, 65), "M1   KOTA RAYA", 76, "#FFD070")
            for i in range(0, w, 6):
                d.line((i, 0, i, h), fill=navy)
            for i in range(0, h, 6):
                d.line((0, i, w, i), fill=navy)
        elif key == "route":
            rect(0, 0, w, h, orange)
            txt((w / 2, h * 0.48), "M  /  01", 55, white, "mm")
        elif key == "stripe":
            for i in range(-84, w, 80):
                d.polygon([(i, h), (i + 40, h), (i + 113, 0), (i + 73, 0)], fill=gold)
        elif key == "glass":
            for j in range(h):
                d.line((0, j, w, j), fill=(19 + j // 10, 44 + j // 5, 63 + j // 5))
            rect(0, 18, w, 22, "#78A8AC")
            rect(0, 26, w, 27, "#69959F")
            rect(0, 82, w, 85, "#274554")
            for i in range(12, w, 72):
                rect(i, 32, i + 3, 84, "#526E75")
                rect(i + 8, 53, i + 56, 78, "#344F59")
                rect(i + 16, 72, i + 43, 74, "#BF9869")
        im.paste(p, (x, y))
    out = io.BytesIO()
    im.save(out, format="PNG", compress_level=3)
    return out.getvalue()


def project_uv(v, faces, key):
    # GLB and the editor use Y-up; the near side of the train faces +Z.
    xyz = v[faces].astype(float)
    cross = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    axis = np.abs(cross).argmax(axis=1)
    uv = np.zeros((len(faces), 3, 2))
    x, y, w, h = RECT[key]
    for a, (u, b) in enumerate([(2, 1), (0, 2), (0, 1)]):
        sel = axis == a
        if not sel.any():
            continue
        t = xyz[sel][:, :, [u, b]]
        lo = t.min((0, 1))
        hi = t.max((0, 1))
        if key == "art":
            lo = t.min(1, keepdims=True)
            hi = t.max(1, keepdims=True)
        t = (t - lo) / np.maximum(hi - lo, 1.0e-6)
        t[:, :, 1] = 1 - t[:, :, 1]
        if a == 0:
            t[cross[sel, 0] > 0, :, 0] = 1 - t[cross[sel, 0] > 0, :, 0]
        if a == 2:
            t[cross[sel, 2] < 0, :, 0] = 1 - t[cross[sel, 2] < 0, :, 0]
        uv[sel] = (t * [w - 6, h - 6] + [x + 3, y + 3]) / SIZE
    return uv
