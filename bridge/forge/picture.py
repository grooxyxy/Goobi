"""Render the actual W3D triangles and UVs with Bob's CPU path tracer."""

from pathlib import Path
import json, numpy as np, tempfile, io, os, zipfile
from PIL import Image
from project import ga, require
from atlas import RECT, SIZE
from kits import f, palette
from engine import run

PRESETS = {
    "draft": (480, 300, 3, 45),
    "review": (880, 550, 6, 105),
    "final": (1680, 1050, 18, 490),
}


def scene(d, w, doc, temp):
    # Assign one temporary raw OBJ per material. Neither recipes nor clients provide paths.
    materials = {m["name"]: m for m in doc["materials"]}
    buckets = {i: [] for i in materials}
    for item in doc["meshes"]:
        data = ga.rows(w.read(item["entry"]))
        v = np.array([[float(x) for x in s.split()] for s in data["V"]])[:, [0, 2, 1]]
        v[:, 1] *= -1
        tri = np.array([[int(x) for x in s.split()[1:]] for s in data["F"]])
        ids = np.zeros(len(tri), dtype=int)
        for row in data.get("FPART", []):
            i, j = map(int, row.split())
            ids[i] = j
        uv = (
            np.array([[float(x) for x in s.split()] for s in data["UV"]]).reshape(
                -1, 3, 2
            )
            if "UV" in data
            else None
        )
        for j, name in enumerate(data["PARTS"]):
            buckets[name].append(
                (v, tri[ids == j], uv[ids == j] if uv is not None else None)
            )
    lines = []
    image = None
    for j, (key, chunks) in enumerate(buckets.items()):
        name = f"part{j}"
        m = materials[key]
        tex = "texture" in m
        if tex:
            if image is None:
                image = Image.open(io.BytesIO(w.read(m["texture"])))
                image.load()
            x, y, sx, sy = RECT[palette[key][4]]
            image.crop((x, y, x + sx, y + sy)).save(temp / (name + ".png"))
        with (temp / (name + ".obj")).open("w") as out:
            base = 1
            ui = 1
            for pts, tri, uv in chunks:
                vv, idx = np.unique(tri, return_inverse=True)
                fs = idx.reshape(-1, 3) + base
                base += len(vv)
                out.writelines("v %.9g %.9g %.9g\n" % tuple(p) for p in pts[vv])
                if tex:
                    t = (uv.reshape(-1, 2) * SIZE - [x, y]) / [sx, sy]
                    t[:, 1] = 1 - t[:, 1]
                    out.writelines("vt %.8f %.8f\n" % tuple(p) for p in t)
                    for a, b, c in fs:
                        out.write(f"f {a}/{ui} {b}/{ui + 1} {c}/{ui + 2}\n")
                        ui += 3
                else:
                    out.writelines("f %d %d %d\n" % tuple(p) for p in fs)
        c = tuple(m["diffuse"][:3])
        bright = max(m["emission"][:3])
        rough = m.get("roughness", 0.42)
        metal = m.get("metallic", 0)
        props = f"color={f(c)},roughness={round(rough, 4)},metallic={round(metal, 4)}"
        if tex:
            props += f',texture="{name}.png"'
        if bright:
            factor = {
                "light": 4.2,
                "led": 3.6,
                "rim": 3.9,
                "red": 2,
                "display": 0.18,
                "glass": 0.045,
                "window": 0.08,
            }.get(key, 0.16)
            props += f",emissive={f(c)},emission={factor}"
        lines.append(f'{name}=load("{name}.obj") | mat("{name}",{props})')
    return lines


def lighting(r, view, quality):
    lines = []
    w, h, spp, _ = PRESETS[quality]
    if view == "auto":
        view = "platform" if r["preset"] == "senja" else "iso"
    if view in ("platform", "rail", "side"):
        require(r["preset"] == "senja", "Station view for Senja only")
        pos, look, lens = {
            "platform": ((4.45, -6.52, 2.64), (1.61, 1.62, 2.78), 57),
            "rail": ((-0.68, -5.62, 1.48), (1.24, 1.26, 2.57), 59),
            "side": ((4.92, 1.23, 2.72), (2.16, 7.6, 2.51), 62),
        }[view]
        lines += [
            "world(color=(0.22,0.32,0.43),strength=0.24)",
            "camera(" + f(pos) + "," + f(look) + f",fov={lens})",
        ]
        for x, y, z, power, rgb in [
            (-1.1, -3.4, 5.26, 435, (0.72, 0.88, 1)),
            (-1.48, -3.42, 0.74, 61, (0.49, 0.69, 1)),
            (2.64, -1.59, 5.27, 495, (1, 0.82, 0.60)),
            (6.57, -2.3, 5.25, 295, (1, 0.92, 0.74)),
            (2.64, 4.7, 5.24, 630, (0.78, 0.92, 1)),
            (6.47, 5.55, 5.17, 345, (1, 0.92, 0.68)),
            (2.9, 11.6, 5.23, 676, (0.84, 0.95, 1)),
            (3, 19.6, 5.22, 530, (1, 0.82, 0.67)),
        ]:
            lines.append(
                'light("area",at='
                + f((x, y, z))
                + ",look="
                + f((x, y, 0.86))
                + ",color="
                + f(rgb)
                + f",power={power},size=(1.15,3.7))"
            )
        lines += [
            'light("area",at=(2.2,-5.1,3.72),look=(0,0,2.4),size=(3,1.1),power=245,color=(0.78,0.91,1))'
        ]
        lines += [
            f"render(size=({w},{h}),spp={spp},bounces=3,ground=false,denoise=true,tonemap=aces,exposure=-0.53,threads=2,bloom=0.055,seed=182)"
        ]
    else:
        require(view in ("iso", "front", "left", "right", "top"), "Unknown camera")
        lines += [
            f"render(size=({w},{h}),spp={spp},bounces=3,ground=false,denoise=true,view={view},threads=2,seed=182)"
        ]
    return lines


def draw(d, report, view, quality):
    require(quality in PRESETS, "Bad quality")
    lights = lighting(report, view, quality)
    file = d / (view + "-" + quality + ".png")
    if file.is_file():
        return file
    with tempfile.TemporaryDirectory(dir=d) as td:
        temp = Path(td)
        with zipfile.ZipFile(d / (report["project"] + ".w3d")) as z:
            lines = scene(d, z, json.loads(z.read("project.json")), temp)
        (temp / "scene.pipe").write_text("\n".join(lines + lights) + "\n")
        run(
            "bob",
            ["eval", "--scene", "--json", "--render", "shot.png", "scene.pipe"],
            temp,
            PRESETS[quality][-1],
        )
        with Image.open(temp / "shot.png") as im:
            im.load()
            require(
                im.size == PRESETS[quality][:2] and np.array(im.convert("L")).std() > 1,
                "Invalid or empty render",
            )
        os.replace(temp / "shot.png", file)
    return file
