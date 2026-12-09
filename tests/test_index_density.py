"""Behavioral checks for counting nearby index photographers."""
import importlib.util
import math
from pathlib import Path
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "analysis" / "index_density.py"
SPEC = importlib.util.spec_from_file_location("index_density", SCRIPT)
density = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(density)

KM_PER_DEG = math.radians(1) * density.EARTH_KM


class PhotographersWithin(unittest.TestCase):
    def count(self, points, lat, lon, radii=(1, 25), exclude=None):
        index = density.Index(*zip(*points)) if points else density.Index([], [], [])
        return index.photographers_within(lat, lon, radii, exclude=exclude)

    def test_counts_distinct_photographers_not_photos(self):
        points = [(10.0, 20.0, "a"), (10.0, 20.001, "a"), (10.001, 20.0, "b")]
        self.assertEqual(self.count(points, 10.0, 20.0), [2, 2])

    def test_radius_boundary(self):
        inside, outside = 24.9 / KM_PER_DEG, 25.1 / KM_PER_DEG
        points = [(inside, 0.0, "in"), (outside, 0.0, "out"), (0.5 / KM_PER_DEG, 0.0, "near")]
        self.assertEqual(self.count(points, 0.0, 0.0), [1, 2])

    def test_own_photographer_is_left_out(self):
        points = [(5.0, 5.0, "own"), (5.0, 5.0001, "other")]
        self.assertEqual(self.count(points, 5.0, 5.0, exclude="own"), [1, 1])
        self.assertEqual(self.count(points, 5.0, 5.0, exclude="absent"), [2, 2])

    def test_longitude_wraps_at_the_antimeridian(self):
        points = [(0.0, 179.95, "east"), (0.0, -179.95, "west")]
        self.assertEqual(self.count(points, 0.0, 180.0), [0, 2])

    def test_longitude_window_is_wide_near_the_pole(self):
        # At 89.9 degrees, 90 degrees of longitude is about 15.5 km.
        points = [(89.9, 0.0, "a"), (89.9, 90.0, "b"), (89.9, 180.0, "c")]
        self.assertEqual(self.count(points, 89.9, 0.0), [1, 3])

    def test_empty_neighbourhood(self):
        self.assertEqual(self.count([(40.0, 40.0, "x")], -40.0, -40.0), [0, 0])
        self.assertEqual(self.count([], 0.0, 0.0), [0, 0])


class Bins(unittest.TestCase):
    def test_every_count_has_one_bin(self):
        for count, label in ((0, "0"), (9, "1-9"), (10, "10-49"), (999, "200-999"), (1000, "1,000+")):
            self.assertEqual(density.bin_label(*density.bin_of(count)), label)


if __name__ == "__main__":
    unittest.main()
