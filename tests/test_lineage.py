import unittest

from copy_of_a_copy.copyist import Settings
from copy_of_a_copy.lineage import Lineage
from copy_of_a_copy.measures import measure, present_colours
from copy_of_a_copy.raster import Image

SMALL = Settings(glances=400, prototypes=24, rounds=4)


class MeasureTest(unittest.TestCase):
    def test_uniform_image(self):
        img = Image.filled(20, 20, (0.5, 0.5, 0.5))
        m = measure(img, [(0.5, 0.5, 0.5), (1.0, 0.0, 0.0)])
        self.assertEqual(m.surviving, 1)
        self.assertAlmostEqual(m.colourfulness, 0.0, places=6)
        self.assertAlmostEqual(m.contrast, 0.0, places=6)
        self.assertAlmostEqual(m.edges, 0.0, places=6)
        self.assertAlmostEqual(m.entropy, 0.0, places=6)

    def test_half_and_half(self):
        img = Image.filled(20, 20, (0.0, 0.0, 0.0))
        img.fill_rect(10, 0, 20, 20, (1.0, 1.0, 1.0))
        m = measure(img, [(0.0, 0.0, 0.0), (1.0, 1.0, 1.0)])
        self.assertEqual(m.surviving, 2)
        self.assertAlmostEqual(m.entropy, 1.0, places=6)
        self.assertAlmostEqual(m.contrast, 127.5, delta=0.5)
        self.assertGreater(m.edges, 0.0)

    def test_tiny_colour_below_threshold_is_not_present(self):
        img = Image.filled(100, 100, (1.0, 1.0, 1.0))
        img.fill_rect(0, 0, 2, 2, (1.0, 0.0, 0.0))  # 4 pixels, under 0.05 %
        self.assertEqual(present_colours(img, [(1.0, 0.0, 0.0)]), [])
        img.fill_rect(0, 0, 3, 3, (1.0, 0.0, 0.0))  # 9 pixels, above
        self.assertEqual(present_colours(img, [(1.0, 0.0, 0.0)]), [(1.0, 0.0, 0.0)])


class LineageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lineage = Lineage(4, 64, 80, SMALL).run(12)

    def test_counts(self):
        L = self.lineage
        self.assertEqual(L.generations, 12)
        self.assertEqual(len(L.images), 13)
        self.assertEqual(len(L.measures), 13)
        self.assertEqual(len(L.memory_sizes), 13)
        self.assertTrue(all(1 <= k <= SMALL.prototypes for k in L.memory_sizes[1:]))

    def test_original_has_all_its_colours(self):
        L = self.lineage
        self.assertEqual(L.measures[0].surviving, len(L.palette))
        self.assertGreaterEqual(len(L.palette), 6)

    def test_copies_lose_colour_and_edges(self):
        first, last = self.lineage.measures[0], self.lineage.measures[-1]
        self.assertLess(last.surviving, first.surviving)
        self.assertLess(last.colourfulness, first.colourfulness)
        self.assertLess(last.edges, first.edges)

    def test_reproducible(self):
        again = Lineage(4, 64, 80, SMALL).run(3)
        self.assertEqual(again.images, self.lineage.images[:4])

    def test_generation_zero_is_the_original(self):
        from copy_of_a_copy.artwork import original
        self.assertEqual(self.lineage.images[0], original(4, 64, 80).to_bytes())


if __name__ == "__main__":
    unittest.main()
