"""Strict local Pipe evaluation; no user paths, file imports or shell."""

import os, re, json, struct, subprocess, hashlib, math, time, functools
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
BIN = Path(os.environ.get("GOOBI_ENGINES", HERE / "engines")).resolve()
SHA = {
    "bob": "fa9dfb012445d6ab010b5dea0eb769cd670c84f156440b87eafbb2426641693a",
    "sculta": "eb3e92226120de0952993f12e5c521ebd7b3e0b9554820c9e433b0c1b4316a20",
}
FUN = set(
    "box cyl cone sphere icosphere torus pipe polygon plane extrude2d revolve tube arc_tube sweep rect2d circle2d regpoly2d slot2d fillet2d cut2d union2d add cut intersect mirror array pattern_linear radial pattern_radial move rot scale align on align_z0 bevel fillet shell offset subsurf smooth flat solidify gear thread text3d loft sheet bezier nurbs deform join inset bisect decimate smooth_add smooth_cut smooth_intersect mat color units sin cos tan sqrt asin acos atan atan2 radians degrees floor ceil abs min max sum pow round len range linspace zip clamp exp log int float rand".split()
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_source(src):
    require(
        isinstance(src, str) and 0 < len(src) <= 24576 and src.isascii(),
        "Pipe must be 1–24576 ASCII characters",
    )
    s = re.sub(r'"(?:[A-Za-z0-9 _-]{1,40}|#[A-Fa-f0-9]{6})"', "0", src)
    require(
        re.fullmatch(r"[A-Za-z0-9_,.()\[\]+=*/| \t\n\r<>!-]+", s) and ".." not in s,
        "Only numeric Pipe, names, presets and colors; no paths",
    )
    require(
        not re.search(
            r"\b(load|import|include|read|texture|rough_tex|bump_tex|normal_tex|clearcoat_tex|hdri|path|file|render|world|camera|export|save|write)\b",
            s,
            re.I,
        ),
        "External I/O and scene directives are disabled",
    )
    for fn in re.findall(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*\(", s):
        require(
            fn in FUN | {"for", "in", "if", "else"},
            "Unknown or disabled operation: " + fn,
        )
    return src


@functools.lru_cache(maxsize=2)
def binary(engine):
    require(engine in SHA, "Use bob or sculta")
    path = BIN / engine
    require(
        path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA[engine],
        f"Run setup_engines.py first: {engine}",
    )
    return str(path)


def run(engine, args, d, timeout=12):
    cmd = [
        "/usr/bin/prlimit",
        "--core=0",
        "--as=1258291200",
        "--fsize=33554432",
        "--cpu=" + str(max(8, timeout * 2)),
        "--",
        binary(engine),
        *args,
    ]
    t = time.monotonic()
    with (d / "stdout").open("wb") as o, (d / "stderr").open("wb") as e:
        try:
            p = subprocess.run(
                cmd,
                cwd=d,
                stdin=subprocess.DEVNULL,
                stdout=o,
                stderr=e,
                timeout=timeout,
                env={
                    "HOME": str(d),
                    "TMPDIR": str(d),
                    "PATH": "/usr/bin:/bin",
                    "RAYON_NUM_THREADS": "2",
                },
            )
        except subprocess.TimeoutExpired:
            raise ValueError(engine + " time limit exceeded") from None
    elapsed = round((time.monotonic() - t) * 1000, 2)
    if p.returncode:
        details = []
        for file in ("stderr", "stdout"):
            with (d / file).open("rb") as f:
                details.append(f.read(540).decode("utf8", "replace"))
        raise ValueError(f"{engine} {p.returncode}: " + (" ".join(details))[:720])
    return elapsed


def parse_glb(b):
    require(48 < len(b) <= 33554432, "Invalid GLB size")
    magic, v, size, n, t = struct.unpack_from("<4sIII4s", b)
    require(
        magic == b"glTF"
        and v == 2
        and size == len(b)
        and t == b"JSON"
        and n <= len(b) - 28,
        "Invalid GLB envelope",
    )
    g = json.loads(b[20 : 20 + n])
    sz, kind = struct.unpack_from("<I4s", b, 20 + n)
    buf = memoryview(b)[28 + n :]
    require(
        kind == b"BIN\x00"
        and len(buf) == sz
        and len(g["buffers"]) == 1
        and not g.get("images")
        and not g.get("skins")
        and not g.get("animations"),
        "Expected a static GLB",
    )

    def read(i, dims):
        a = g["accessors"][i]
        view = g["bufferViews"][a["bufferView"]]
        ct = a["componentType"]
        count = a["count"]
        require(
            a["type"] == {1: "SCALAR", 3: "VEC3"}[dims]
            and (ct == 5126 if dims == 3 else ct in (5121, 5123, 5125)),
            "Unexpected GLB type",
        )
        require(
            0 < count <= 300000
            and view["buffer"] == 0
            and not view.get("byteStride")
            and not a.get("sparse"),
            "Unexpected buffer view",
        )
        start = view.get("byteOffset", 0)
        off = a.get("byteOffset", 0)
        length = view["byteLength"]
        dt = np.dtype({5126: "<f4", 5121: "u1", 5123: "<u2", 5125: "<u4"}[ct])
        require(
            start >= 0
            and off >= 0
            and off + dt.itemsize * dims * count <= length
            and start + length <= sz,
            "GLB array beyond view",
        )
        return np.frombuffer(buf, dt, count=count * dims, offset=start + off).reshape(
            count, dims
        )

    parts = []
    total = 0
    for node in g["nodes"]:
        require(
            "mesh" in node
            and not set(node).intersection(
                ("matrix", "translation", "rotation", "scale", "children")
            ),
            "Apply transforms before export",
        )
        for pr in g["meshes"][node["mesh"]]["primitives"]:
            require(pr.get("mode", 4) == 4, "Triangle meshes only")
            at = pr["attributes"]
            v = read(at["POSITION"], 3)
            norm = read(at["NORMAL"], 3)
            i = read(pr["indices"], 1).reshape(-1, 3)
            total += len(i)
            require(
                total <= 100000
                and len(v) == len(norm)
                and i.max() < len(v)
                and np.isfinite(v).all()
                and np.abs(v).max() <= 1000,
                "Limit, invalid coordinate or index",
            )
            mat = g["materials"][pr["material"]] if "material" in pr else {}
            m = mat.get("pbrMetallicRoughness", {})
            c = m.get("baseColorFactor", [0.6, 0.6, 0.6, 1])
            require(
                c[3] == 1 and mat.get("alphaMode", "OPAQUE") == "OPAQUE",
                "Only opaque materials supported",
            )
            rgb = [
                round(
                    12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055, 5
                )
                for x in c[:3]
            ]
            rough, metal = m.get("roughnessFactor", 0.5), m.get("metallicFactor", 0)
            emit = mat.get("emissiveFactor", [0, 0, 0])
            require(
                all(
                    math.isfinite(x) and 0 <= x <= 1
                    for x in [*rgb, rough, metal, *emit]
                ),
                "Material outside range",
            )
            pts, idx = np.unique(v, axis=0, return_inverse=True)
            f = idx.reshape(-1)[i]
            tri = pts[f].astype(float)
            cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            area = np.linalg.norm(cross, axis=1)
            require(np.all(area > 1e-11), "Degenerate triangle after GLB conversion")
            volume = float(np.einsum("ij,ij->", tri[:, 0], cross) / 6)
            require(volume > 0, "Nonpositive volume")
            a = f.ravel() * len(pts) + np.roll(f, -1, axis=1).ravel()
            r = (a % len(pts)) * len(pts) + a // len(pts)
            require(
                len(np.unique(a)) == len(a) and np.array_equal(np.sort(a), np.sort(r)),
                "Open or non-manifold GLB: avoid touching copies",
            )
            corner = norm[i].astype(float)
            ln = np.linalg.norm(corner, axis=2, keepdims=True)
            require(np.all(np.isfinite(ln)) and np.all(ln > 0.1), "Invalid normal")
            parts.append(
                dict(
                    name=node.get("name", "part"),
                    v=pts,
                    f=f,
                    n=np.rint(127 * corner / ln).astype("i1"),
                    rgb=rgb,
                    rough=rough,
                    metal=metal,
                    emit=emit,
                    volume=volume,
                )
            )
    require(parts, "No visible parts")
    return parts


def evaluate(engine, src, d, step=False):
    check_source(src)
    d.mkdir(exist_ok=True, parents=True)
    (d / "part.pipe").write_text(src + "\n")
    opts = ["eval", "--strict", "--scene", "--json"] + (
        ["--no-fs"] if engine == "sculta" else []
    )
    ms = run(engine, opts + ["--out", "model.glb", "part.pipe"], d)
    require((d / "stdout").stat().st_size <= 2**21, "Too many parts")
    rows = json.loads((d / "stdout").read_text())
    p = rows["parts"]
    require(rows["ok"] and 0 < len(p) <= 96, "Invalid number of shapes")
    require(
        all(q["watertight"] for q in p.values())
        and not rows.get("boolean_approximate"),
        "Strict solid required",
    )
    group = parse_glb((d / "model.glb").read_bytes())
    v = np.vstack([i["v"] for i in group]).astype(float)
    require(len(v) <= 60000, "Too many points")
    if step:
        require(engine == "sculta", "STEP requires sculta")
        run(engine, opts + ["--out", "model.step", "part.pipe"], d)
        b = (d / "model.step").read_bytes()
        require(
            b.startswith(b"ISO-10303-21;")
            and b"END-ISO-10303-21;" in b
            and b"ADVANCED_FACE" in b,
            "Invalid STEP",
        )
    return dict(
        engine=engine,
        parts=[g["name"] for g in group],
        ms=ms,
        points=len(v),
        triangles=sum(len(g["f"]) for g in group),
        volume=round(sum(g["volume"] for g in group), 7),
        bbox=np.round([v.min(axis=0), v.max(axis=0)], 6).tolist(),
        shells=sum(i.get("components", 1) for i in p.values()),
        holes=sum(i.get("genus", 0) for i in p.values()),
        warnings=[str(w)[:180] for w in rows.get("warnings", [])[:6]],
    )
