import copy
import json
import unittest
from pathlib import Path
from oracle import compute


class TestGeometry(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((Path(__file__).parent / "fixtures/geometry.json").read_text())

    def test_graph(self):
        result = compute(self.fixture)
        self.assertEqual(result["pairs"], 28)
        self.assertEqual(result["edges"], 6)
        self.assertEqual(result["reachable"], ["A", "B", "C", "D", "F", "G", "SOL"])
        self.assertEqual(result["path"], ["SOL", "A", "B", "G"])

    def test_zero_range(self):
        data = copy.deepcopy(self.fixture)
        data["max_leg_ly"] = 0
        result = compute(data)
        self.assertEqual(result["reachable"], ["SOL"])
        self.assertEqual(result["path"], [])

    def test_broken_coordinates_and_duplicates(self):
        for key, value in [("distance_ly", -1), ("ra_deg", 360), ("dec_deg", 91), ("id", "SOL")]:
            with self.subTest(key=key):
                data = copy.deepcopy(self.fixture)
                data["objects"][1][key] = value
                with self.assertRaises(ValueError):
                    compute(data)


if __name__ == "__main__":
    unittest.main()
