import json, tempfile, unittest, struct
from pathlib import Path
from engine import evaluate, parse_glb, check_source

TRACK = "ties = box(2.5,0.24,0.18, at=(0,-5.7,0.09)) | array(20,(0,0.6,0)) | color(0.56,0.52,0.48)\nrail=box(0.07,12,0.15,at=(-0.75,0,0.255)) | array(2,(1.5,0,0)) | color(0.35,0.4,0.48)"
PANEL = "panel=box(12,0.08,2.5) | cut(box(1.35,0.3,1.05), at=[(i*2-5,0,0.3) for i in range(6)]) | color(0.12,0.45,0.75)"


class TestEngine(unittest.TestCase):
    def test_files(self):
        for s in [
            'x=load("x")',
            'world(hdri="foo")',
            'x=box(2) | mat("steel",texture="a")',
            'x=box(1) | mat("../foo")',
            "x=box(1) | unknown(1)",
            "x=box(1)\x00",
        ]:
            with self.assertRaises(ValueError):
                check_source(s)

    def test_real(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("sculta", "bob"):
                r = evaluate(name, TRACK, Path(folder) / name)
                self.assertEqual(r["triangles"], 264)
                self.assertEqual(r["shells"], 22)
                self.assertEqual(r["bbox"][1][1], 0.33)
                self.assertCountEqual(r["parts"], ["ties", "rail"])
                self.assertEqual(r["holes"], 0)
                b = (Path(folder) / name / "model.glb").read_bytes()
                self.assertEqual(len(parse_glb(b)), 2)
                with self.assertRaises(ValueError):
                    parse_glb(b[:-1])
                size = struct.unpack_from("<I", b, 12)[0]
                g = json.loads(b[20 : 20 + size])
                a = g["accessors"][g["meshes"][0]["primitives"][0]["indices"]]
                start = 28 + size + g["bufferViews"][a["bufferView"]]["byteOffset"]
                damaged = bytearray(b)
                width = {5123: 2, 5125: 4}[a["componentType"]]
                damaged[start : start + width] = damaged[
                    start + width : start + width * 2
                ]
                with self.assertRaisesRegex(ValueError, "Degenerate"):
                    parse_glb(damaged)
                d = Path(folder) / (name + "p")
                r = evaluate(name, PANEL, d, step=(name == "sculta"))
                self.assertEqual(r["holes"], 6)
                if name == "sculta":
                    self.assertTrue(
                        (d / "model.step").read_bytes().startswith(b"ISO-10303-21;")
                    )

    def test_nonsolid(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                evaluate("bob", "x = box(2,2,0)", Path(folder))


if __name__ == "__main__":
    unittest.main()
