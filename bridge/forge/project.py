"""Revisioned, transactionally assembled Goobi projects. Geometry caches are local only."""

from pathlib import Path
import json, time, math, hashlib, fcntl, contextlib, os, sys, shutil, tempfile, re, zipfile, io
import numpy as np
from engine import HERE, SHA, require, evaluate, parse_glb
from kits import palette, station, recipe
from atlas import atlas, project_uv

sys.path.insert(0, str(HERE.parent))
import goobi_asset as ga

VERSION = "0.6.1"


def directory(project):
    require(
        isinstance(project, str)
        and re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,30}", project),
        "Invalid project id",
    )
    home = Path(os.environ.get("GOOBI_WORK", Path.home() / "Goobi-Projects")).resolve()
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    d = home / project
    require(not d.is_symlink(), "Unsafe project path")
    return d


@contextlib.contextmanager
def locked(d):
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (d / ".lock").open("a+") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        yield


def head(d):
    return max(
        [0]
        + [
            int(p.name[1:])
            for p in d.glob("r[0-9]*")
            if p.name[1:].isdigit() and (p / "report.json").is_file()
        ]
    )


def revision_dir(project, rev=0):
    d = directory(project)
    require(type(rev) == int and rev >= 0, "Invalid revision")
    out = d / f"r{rev or head(d):04d}"
    require(out.is_dir() and not out.is_symlink(), "Project revision not found")
    return out


def read(d, name):
    return json.loads((d / name).read_text())


def save(d, name, data):
    (d / name).write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    )


def inspect_job(project, revision=0):
    return read(revision_dir(project, revision), "report.json")


def key(x):
    return hashlib.sha256(
        json.dumps(x, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def color_mat(p, asset):
    if asset in palette:
        hx, rough, metal, glow, region = palette[asset]
        rgb = [n / 255 for n in bytes.fromhex(hx)]
        em = [x * glow for x in rgb]
        name = asset
    else:
        rgb = p["rgb"] if not asset else [n / 255 for n in bytes.fromhex(asset[1:])]
        metal = p["metal"]
        rough = p["rough"]
        em = p["emit"]
        region = ""
        name = "M" + key([rgb, metal, rough, em])[:12]
    spec = (0.14 + 0.45 * metal) * (1 - 0.34 * rough)
    mat = dict(
        name=name,
        diffuse=rgb + [1],
        ambient=rgb + [1],
        specular=[spec] * 3 + [1],
        emission=em + [1],
        brightness=round(12 + (1 - rough) * 96),
        roughness=rough,
        metallic=metal,
        flags=dict(
            texture=bool(region),
            filtered=True,
            repeat=False,
            depthWrite=True,
            depth=True,
            light=True,
            culling=True,
            transparent=False,
            vertexColor=False,
            uv8bit=False,
        ),
        interpolation=0,
    )
    if region:
        mat["texture"] = "textures/Senja.png"
    return mat, region


def prepare(src, model):
    shapes = parse_glb(model.read_bytes())
    mats = {}
    p = []
    n = []
    uv = []
    faces = []
    slots = []
    offset = 0
    place = src["at"]
    a = math.radians(src["yaw"])
    c = math.cos(a)
    s = math.sin(a)
    rot = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    require(
        set(src["paint"]) <= {k["name"] for k in shapes},
        "Unknown paint slot: " + src["id"],
    )
    for sub in shapes:
        m, region = color_mat(sub, src["paint"].get(sub["name"]))
        mats[m["name"]] = m
        v = sub["v"]
        f = sub["f"]
        xyz = v @ rot.T * src["scale"] + [place[0], place[2], -place[1]]
        require(np.abs(xyz).max() <= 1000, "Position out of range")
        p.append(xyz)
        n.append(np.rint(sub["n"] @ rot.T).astype(int))
        faces.append(f + offset)
        offset += len(v)
        uv.append(project_uv(v, f, region) if region else np.zeros((len(f), 3, 2)))
        slots.extend([list(mats).index(m["name"])] * len(f))
    v = np.vstack(p)
    faces = np.vstack(faces)
    norm = np.vstack(n).reshape(-1, 3)
    uv = np.vstack(uv).reshape(-1, 2)
    lines = [
        "W3DMESH 1",
        "requires V F",
        "name " + src["id"],
        f"points {len(v)}",
        f"corners {len(norm)}",
        f"faces {len(faces)}",
        "smooth 1",
    ]
    textured = any("texture" in m for m in mats.values())
    if textured:
        # Without this the native reader leaves uvActive at -1 (constant UV).
        lines.append("activeuv 0")

    def block(k, domain, vals):
        vals = list(vals)
        lines.append(f"{k} {len(vals)} {domain}")
        lines.extend(" " + row for row in vals)
        lines.append("END")

    block("V", "point", ("%.9g %.9g %.9g" % tuple(pt) for pt in v))
    block("F", "face", ("3 %d %d %d" % tuple(row) for row in faces))
    block("FPART", "face", (f"{i} {slot}" for i, slot in enumerate(slots) if slot))
    block("NRM", "corner", ("%d %d %d" % tuple(row) for row in norm))
    if textured:
        block("UV", "corner name=UVMap", ("%.8g %.8g" % tuple(row) for row in uv))
    block("PARTS", "global", list(mats))
    block("PARTMAT", "global", (f"{i} {name}" for i, name in enumerate(mats)))
    return (
        ("\n".join(lines) + "\n").encode(),
        mats,
        [v.min(0).tolist(), v.max(0).tolist()],
    )


def framing(box, preset):
    center = np.mean(box, axis=0)
    r = max(0.02, float(np.linalg.norm(np.subtract(*box))))
    if preset == "senja":
        # X, Y track depth, Z height in the UI. Positive camera yaw looks to the left.
        return [1.61, -1.62, 2.78, 8.62234, 51, 19.23359, 0.93035]
    return [center[0], center[2], center[1], r * 1.64, 42, 33, -19]


def document(name, meshes, mats, box, preset):
    x, y, z, dist, fov, ry, rx = framing(box, preset)
    # The native legacy reader passes (rotY, rotX) to FromEulerYXZ(pitch, yaw).
    layout = """Layout {
  ViewportColumn {
    Viewport3D {
      posX: %f
      posY: %f
      posZ: %f
      orbitDistance: %f
      fov: %f
      rotY: %f
      rotX: %f
      rotZ: 0
      view: Rendered
      showOverlays: false
      showFloor: false
      show3DCursor: false
      ShowUi: true
    }
    ViewportRow {
      Outliner
      Properties
      Split: 0.42
    }
    Split: 0.68
  }
}""" % (x, y, z, dist, fov, rx, ry)

    def obj(t, n, pos=(0, 0, 0), **kw):
        return dict(type=t, name=n, pos=pos, scale=[1] * 3, rot=[0] * 3, **kw)

    children = [obj("mesh", m["name"], mesh=m["name"]) for m in meshes]
    root = obj("collection", name, children=children)
    scene = [root]
    if preset == "senja":
        positions = [
            [1.4, 4.84, 3.45],
            [5.9, 4.9, -0.72],
            [2.46, 5.04, -7.9],
            [2, 5, -18.6],
        ]
    else:
        radius = max(0.04, float(np.linalg.norm(np.subtract(*box))))
        positions = [
            (np.mean(box, axis=0) + radius * np.array(p)).tolist()
            for p in [(0.45, 0.75, 0.55), (-0.58, 0.31, 0.56), (0.45, 0.52, -0.62)]
        ]
    for j, pos in enumerate(positions):
        scene.append(
            obj(
                "light",
                "Studio" + str(j),
                pos,
                color=[
                    [1, 0.91, 0.79],
                    [0.62, 0.86, 1],
                    [0.86, 0.97, 1],
                    [1, 0.73, 0.5],
                ][j],
                intensity=[0.82, 0.61, 0.57, 0.38][j],
                ambient=[0.39, 0.39, 0.42] if j == 0 else [0, 0, 0],
            )
        )
    return dict(
        version=4,
        container={"format": 2, "generator": "Goobi"},
        fps=30,
        playing=False,
        fullscreen=True,
        meshes=meshes,
        materials=list(mats.values()),
        scene={"objects": scene},
        session={"frame": 1, "active": name, "selection": [name]},
        layout=layout,
    )


def export_scene(name, d, report, keys=None):
    rows = report["components"]
    ids = list(rows) if keys is None else keys
    mats = {}
    meshes = []
    for i in ids:
        mats.update(rows[i]["materials"])
        meshes.append(dict(name=i, entry="meshes/" + i + ".w3dm"))
    require(1 <= len(mats) <= 32, "Reduce distinct materials (limit 32)")
    doc = document(name, meshes, mats, report["bbox"], report["preset"])
    archive = io.BytesIO()
    with zipfile.ZipFile(
        archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2
    ) as z:
        z.writestr(
            "mimetype",
            "application/vnd.whisk3d.project+zip",
            compress_type=zipfile.ZIP_STORED,
        )
        z.writestr("project.json", json.dumps(doc))
        if any("texture" in m for m in mats.values()):
            z.writestr("textures/Senja.png", atlas(), compress_type=zipfile.ZIP_STORED)
        for m in meshes:
            z.write(d / (m["name"] + ".w3dm"), m["entry"])
    return archive.getvalue(), len(mats)


def package(project, revision=0, keys=None, lights=False):
    d = revision_dir(project, revision)
    if keys is None:
        if lights:
            return ga.pack(d / (project + ".w3d"), True)
        return (d / (project + ".gba1")).read_bytes()
    data, _ = export_scene(project, d, read(d, "report.json"), keys)
    return ga.pack(io.BytesIO(data), False)


def merge_changes(current, changes, remove):
    require(
        isinstance(changes, list) and len(changes) <= 24 and isinstance(remove, list),
        "Invalid batch",
    )
    for name in remove:
        require(name in current, "Unknown removal")
        del current[name]
    seen = set()
    for delta in changes:
        require(
            isinstance(delta, dict) and isinstance(delta.get("id"), str),
            "Components need an id",
        )
        i = delta["id"]
        require(i not in seen and i not in remove, "Duplicate change")
        seen.add(i)
        prev = current.get(i, {})
        if ("kit" in delta and prev.get("kit") != delta["kit"]) or "pipe" in delta:
            prev = {}
        v = {**prev, **delta}
        for k in ["params", "paint"]:
            if k in delta:
                require(isinstance(delta[k], dict), "Invalid " + k)
                v[k] = {**prev.get(k, {}), **delta[k]}
        current[i] = v
    require(
        1 <= len(current) <= 24 and len({i.lower() for i in current}) == len(current),
        "Use 1 to 24 distinct component ids",
    )
    return current


def build(project, changes, base=0, *, preset="", remove=None, restore=0):
    t = time.monotonic()
    d = directory(project)
    require(
        type(base) == int
        and type(restore) == int
        and 0 <= restore <= base
        and preset in ("", "senja"),
        "Bad revision/preset",
    )
    with locked(d):
        latest = head(d)
        require(latest == base, "Revision conflict. Inspect latest first.")
        require(
            not (preset and latest) and not (restore and (changes or remove or preset)),
            "Use preset on creation only; restore separately",
        )
        last = (
            read(revision_dir(project, latest), "report.json")
            if latest
            else {"components": {}}
        )
        if latest:
            src = read(revision_dir(project, restore or latest), "recipe.json")
            current = src["parts"]
            preset = src["preset"]
        else:
            current = {i["id"]: i for i in station()} if preset == "senja" else {}
        specs = merge_changes(current, changes, remove or [])
        cfg = [recipe(s) for s in specs.values()]
        cache = d / "cache"
        cache.mkdir(exist_ok=True)
        built = 0
        changed = []
        rows = {}
        points = tris = 0
        target = d / f"r{latest + 1:04d}"
        with tempfile.TemporaryDirectory(dir=d) as work:
            stage = Path(work) / "commit"
            stage.mkdir()
            save(
                stage, "recipe.json", dict(parts=specs, preset=preset, version=VERSION)
            )
            for part in cfg:
                i = part["id"]
                tag = key(
                    [
                        VERSION,
                        SHA[part["engine"]],
                        part["engine"],
                        part["pipe"],
                        part["step"],
                    ]
                )
                slot = cache / tag
                if not slot.exists():
                    path = Path(work) / tag
                    try:
                        metadata = evaluate(
                            part["engine"], part["pipe"], path, part["step"]
                        )
                    except ValueError as e:
                        raise ValueError(i + ": " + str(e)) from None
                    save(path, "meta.json", metadata)
                    path.rename(slot)
                    built += 1
                stats = read(slot, "meta.json")
                points += stats["points"]
                tris += stats["triangles"]
                require(
                    points <= 60000 and tris <= 100000,
                    "Goobi batch too large: split into projects",
                )
                for typ in ("glb", "step", "pipe"):
                    src = slot / ("part.pipe" if typ == "pipe" else "model." + typ)
                    if src.is_file():
                        shutil.copyfile(src, stage / (i + "." + typ))
                previous = last["components"].get(i, {})
                digest = key(part)
                if previous.get("digest") == digest:
                    shutil.copyfile(
                        revision_dir(project, latest) / (i + ".w3dm"),
                        stage / (i + ".w3dm"),
                    )
                    rows[i] = previous
                    continue
                changed.append(i)
                mesh, mats, bounds = prepare(part, slot / "model.glb")
                (stage / (i + ".w3dm")).write_bytes(mesh)
                rows[i] = {
                    **stats,
                    "bbox": bounds,
                    "digest": digest,
                    "geometry": tag,
                    "materials": mats,
                }
            bbox = [
                np.min([a["bbox"][0] for a in rows.values()], 0).tolist(),
                np.max([a["bbox"][1] for a in rows.values()], 0).tolist(),
            ]
            report = dict(
                project=project,
                revision=latest + 1,
                components=rows,
                meshes=len(rows),
                changed=changed,
                removed=sorted(set(last["components"]) - set(rows)),
                built=built,
                bbox=bbox,
                points=points,
                triangles=tris,
                preset=preset,
            )
            w3d, num = export_scene(project, stage, report)
            payload = ga.pack(io.BytesIO(w3d))
            (stage / (project + ".w3d")).write_bytes(w3d)
            (stage / (project + ".gba1")).write_bytes(payload)
            report.update(
                materials=num,
                bytes=len(payload),
                sha256=hashlib.sha256(payload).hexdigest(),
                duration_ms=round((time.monotonic() - t) * 1000, 1),
                folder=str(target),
            )
            save(stage, "report.json", report)
            stage.rename(target)
        return report


def preview(project, revision=0, view="auto", quality="draft"):
    from picture import draw

    d = revision_dir(project, revision)
    return draw(d, read(d, "report.json"), view, quality)
