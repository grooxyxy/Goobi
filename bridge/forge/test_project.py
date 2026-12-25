import unittest, tempfile, os, zipfile
from pathlib import Path
from project import build, inspect_job, revision_dir, preview, package


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["GOOBI_WORK"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_edit(self):
        a = build("Metro", [dict(id="a", kit="track"), dict(id="b", kit="gear")])
        self.assertEqual(len(a["changed"]), 2)
        d = revision_dir("Metro", 1)
        self.assertEqual(package("Metro", 1)[:4], b"GBA1")
        self.assertTrue((d / "b.step").exists())
        b = build("Metro", [dict(id="b", params={"teeth": 25})], 1)
        self.assertEqual(b["changed"], ["b"])
        self.assertEqual(b["built"], 1)
        with self.assertRaises(ValueError):
            build("Metro", [dict(id="b", params={"teeth": 21})], 1)
        c = build("Metro", [dict(id="a", at=[0, 2, 0])], 2)
        self.assertEqual(c["built"], 0)
        self.assertEqual(inspect_job("Metro")["revision"], 3)
        for bad in ("../a", "a/b", "../", "__proto__"):
            with self.assertRaises(ValueError):
                build(bad, [dict(id="c", kit="bench")])
        with self.assertRaises(ValueError):
            build(
                "Metro", [dict(id="c", kit="bench"), dict(id="z", pipe="a=box(-1)")], 3
            )
        self.assertEqual(inspect_job("Metro")["revision"], 3)
        self.assertEqual(build("Metro", [], 3, restore=1)["revision"], 4)
        self.assertEqual(package("Metro", 4), package("Metro", 1))
        with self.assertRaises(ValueError):
            build("New", [dict(id="c", kit="bench")], restore=7)
        with self.assertRaises(ValueError):
            build(
                "Metro",
                [dict(id="bad", pipe="x=box(5)", paint={"not_here": "teal"})],
                4,
            )

    def test_preview(self):
        a = build(
            "Dua",
            [
                dict(id="p", kit="panel", step=True),
                dict(id="g", kit="gear", at=[0, -1, 0]),
            ],
        )
        self.assertEqual(2, a["meshes"])
        p = preview("Dua", 1)
        self.assertTrue(Path(p).read_bytes().startswith(b"\x89PNG"))

    def test_android_camera(self):
        import math, re
        from project import document

        # Android passes the legacy rotY value as pitch, rotX as yaw.
        def eye(preset):
            scene = document("Test", [], {}, [[-1] * 3, [1] * 3], preset)
            props = {k: float(v) for k, v in re.findall(
                r"(pos[XYZ]|orbitDistance|rot[XY]): ([-0-9.]+)", scene["layout"]
            )}
            pitch, yaw = map(math.radians, (props["rotY"], props["rotX"]))
            dist = props["orbitDistance"]
            return (props["posX"] + dist * math.sin(yaw) * math.cos(pitch),
                    props["posZ"] - dist * math.sin(pitch),
                    props["posY"] + dist * math.cos(yaw) * math.cos(pitch))

        self.assertLess(math.dist(eye("senja"), (4.45, 2.64, 6.52)), 0.02)
        self.assertTrue(all(coord > 0 for coord in eye("")))

    def test_senja(self):
        a = build("Senja", [], preset="senja")
        d = revision_dir("Senja", 1)
        self.assertEqual(a["meshes"], 16)
        self.assertTrue(
            0 < a["triangles"] <= 100000
            and 0 < a["points"] <= 60000
            and a["materials"] <= 32
        )
        with zipfile.ZipFile(d / "Senja.w3d") as z:
            self.assertIn("textures/Senja.png", z.namelist())
            for path in z.namelist():
                if path.endswith(".w3dm"):
                    data = z.read(path)
                    if b"\nUV " in data:
                        self.assertIn(b"activeuv 0", data.split(b"\nV ", 1)[0])
            self.assertIsNone(z.testzip())
        self.assertTrue((d / "Senja.gba1").stat().st_size < 12582912)


if __name__ == "__main__":
    unittest.main()
