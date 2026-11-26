import random
import unittest

from copy_of_a_copy.artwork import compose, original
from copy_of_a_copy.copyist import Settings, _window, layout, learn, read_patch, recall, recopy
from copy_of_a_copy.raster import Image

SMALL = Settings(glances=300, prototypes=16, rounds=4)


def stripes(width=32, height=32, colours=((0.9, 0.2, 0.1), (0.1, 0.2, 0.8))):
    img = Image.filled(width, height, colours[0])
    for x in range(0, width, 8):
        img.fill_rect(x, 0, x + 4, height, colours[1])
    return img


class ArtworkTest(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(original(3, 48, 60).to_bytes(), original(3, 48, 60).to_bytes())

    def test_seeds_differ(self):
        self.assertNotEqual(original(3, 48, 60).to_bytes(), original(4, 48, 60).to_bytes())

    def test_size_and_range(self):
        img = original(1, 40, 50)
        self.assertEqual((img.width, img.height), (40, 50))
        for ch in img.channels():
            self.assertEqual(len(ch), 2000)
            self.assertTrue(all(0.0 <= v <= 1.0 for v in ch))

    def test_palette_lists_colours_used(self):
        _, used = compose(2, 40, 50)
        self.assertGreaterEqual(len(used), 8)
        self.assertEqual(len(used), len(set(used)))


class PatchTest(unittest.TestCase):
    def test_read_patch_extends_edges(self):
        img = Image.filled(4, 4, (0.5, 0.25, 0.75))
        patch = read_patch(img, -2, -2, 8)
        self.assertEqual(len(patch), 8 * 8 * 3)
        self.assertEqual(set(patch[:64]), {0.5})

    def test_layout_quarters(self):
        img = Image.filled(8, 8, (0.0, 0.0, 0.0))
        img.fill_rect(4, 0, 8, 4, (1.0, 1.0, 1.0))
        lay = layout(read_patch(img, 0, 0, 8), 8)
        self.assertEqual(lay[:4], [0.0, 1.0, 0.0, 0.0])
        self.assertEqual(len(lay), 12)

    def test_windows_add_up_to_one(self):
        w = _window(8)
        for i in range(4):
            self.assertAlmostEqual(w[i] + w[i + 4], 1.0)


class LearnTest(unittest.TestCase):
    def test_memory_never_exceeds_prototypes(self):
        memory = learn(original(5, 48, 60), random.Random(1), SMALL)
        self.assertLessEqual(memory.size, SMALL.prototypes)
        self.assertEqual(sum(memory.counts), SMALL.glances)

    def test_uniform_image_is_remembered_as_one_prototype(self):
        memory = learn(Image.filled(24, 24, (0.3, 0.6, 0.9)), random.Random(2), SMALL)
        self.assertEqual(memory.size, 1)

    def test_rejects_tiny_image(self):
        with self.assertRaises(ValueError):
            learn(Image.filled(4, 4, (0, 0, 0)), random.Random(0), SMALL)


class RecallTest(unittest.TestCase):
    def test_uniform_image_is_a_fixed_point(self):
        img = Image.filled(24, 24, (0.2, 0.4, 0.6)).quantized()
        copy, _ = recopy(img, random.Random(3), SMALL)
        self.assertEqual(copy.to_bytes(), img.to_bytes())

    def test_copy_has_same_size_and_valid_values(self):
        img = original(6, 40, 48)
        copy, _ = recopy(img, random.Random(4), SMALL)
        self.assertEqual((copy.width, copy.height), (40, 48))
        self.assertTrue(all(0.0 <= v <= 1.0 for ch in copy.channels() for v in ch))

    def test_copy_is_made_only_of_remembered_colours(self):
        # Every pixel is a blend of remembered patches, so no channel can leave their range.
        img = stripes()
        rng = random.Random(5)
        memory = learn(img, rng, SMALL)
        copy = recall(img, memory, rng, SMALL)
        for c in range(3):
            lo = min(min(p[c * 64:(c + 1) * 64]) for p in memory.patches)
            hi = max(max(p[c * 64:(c + 1) * 64]) for p in memory.patches)
            channel = copy.channels()[c]
            self.assertGreaterEqual(min(channel), lo - 1 / 255)
            self.assertLessEqual(max(channel), hi + 1 / 255)

    def test_deterministic(self):
        img = original(7, 40, 48)
        a, _ = recopy(img, random.Random(9), SMALL)
        b, _ = recopy(img, random.Random(9), SMALL)
        self.assertEqual(a.to_bytes(), b.to_bytes())

    def test_two_colour_image_keeps_its_two_colours(self):
        # A simple, frequent structure survives a single copy almost intact.
        img = stripes().quantized()
        copy, _ = recopy(img, random.Random(6), SMALL)
        diff = sum(abs(a - b) for a, b in zip(img.to_bytes(), copy.to_bytes())) / len(img.to_bytes())
        self.assertLess(diff, 60)


if __name__ == "__main__":
    unittest.main()
