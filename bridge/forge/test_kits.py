import tempfile, unittest
from pathlib import Path
from kits import kits, station, recipe
from engine import evaluate


class Kits(unittest.TestCase):
    def test_bundle(self):
        expected = {
            "door",
            "window",
            "bogie",
            "bench",
            "track",
            "stairs",
            "escalator",
            "pillars",
            "lamps",
            "wall",
            "tunnel",
            "wagon",
            "gear",
            "panel",
        }
        self.assertLessEqual(expected, set(kits))
        with tempfile.TemporaryDirectory() as td:
            for name in kits:
                with self.subTest(name=name):
                    cfg = recipe({"id": "demo", "kit": name})
                    d = Path(td) / name
                    r = evaluate(cfg["engine"], cfg["pipe"], d, cfg.get("step", False))
                    self.assertGreater(r["triangles"], 0)
                    self.assertLessEqual(set(cfg["paint"]), set(r["parts"]))

    def test_params(self):
        for p in ({"count": 99999}, {"count": 2.2}, {"invalid": 0}, {"count": True}):
            with self.assertRaises(ValueError):
                recipe({"id": "demo", "kit": "track", "params": p})
        cases = station()
        self.assertLessEqual(len(cases), 24)
        self.assertEqual(len(cases), len(set(x["id"] for x in cases)))


if __name__ == "__main__":
    unittest.main()
