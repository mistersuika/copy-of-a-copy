import os
import tempfile
import unittest
from unittest import mock

from copy_of_a_copy import cli, render
from copy_of_a_copy.copyist import Settings
from copy_of_a_copy.font import GLYPHS, text_width
from copy_of_a_copy.lineage import Lineage
from copy_of_a_copy.pngutil import encode_png
from copy_of_a_copy.raster import Image, upscale
from copy_of_a_copy.sheets import bands, comparison, filmstrip, measures_sheet

from helpers import png_chunks, png_pixels

SMALL = Settings(glances=300, prototypes=16, rounds=3)


def small_lineage(seed=2, generations=3):
    return Lineage(seed, 48, 60, SMALL).run(generations)


class PngTest(unittest.TestCase):
    def test_only_three_chunks(self):
        data = encode_png(3, 2, bytes(range(18)))
        self.assertEqual(png_chunks(data), [b"IHDR", b"IDAT", b"IEND"])
        self.assertEqual(png_pixels(data), (3, 2, bytes(range(18))))

    def test_rejects_bad_sizes(self):
        with self.assertRaises(ValueError):
            encode_png(2, 2, b"\x00" * 11)
        with self.assertRaises(ValueError):
            encode_png(0, 2, b"")


class RasterTest(unittest.TestCase):
    def test_bytes_round_trip(self):
        img = Image.from_bytes(2, 1, bytes([0, 128, 255, 10, 20, 30]))
        self.assertEqual(img.to_bytes(), bytes([0, 128, 255, 10, 20, 30]))

    def test_upscale_keeps_uniform(self):
        img = upscale(Image.filled(3, 2, (0.2, 0.4, 0.6)), 2)
        self.assertEqual((img.width, img.height), (6, 4))
        self.assertTrue(all(abs(v - 0.4) < 1e-9 for v in img.g))


class SheetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lineage = small_lineage()

    def test_sheets_have_expected_sizes(self):
        c = comparison(self.lineage)
        self.assertEqual(c.width, 48 * 2 + 48 + 2 * 96)
        f = filmstrip(self.lineage)
        self.assertGreater(f.width, 48 * 3)
        m = measures_sheet(self.lineage)
        self.assertGreater(m.width, 0)

    def test_bands_add_up_to_one(self):
        shares = bands(self.lineage.images[2], self.lineage.palette)
        self.assertEqual(len(shares), len(self.lineage.palette))
        self.assertAlmostEqual(sum(s for s, _ in shares), 1.0, places=9)

    def test_font_covers_labels(self):
        for text in ("GENERATION 100", "ORIGINAL COLOURS LEFT", "COLOURFULNESS", "CONTRAST", "EDGES",
                     "EACH BAND IS ONE COLOUR OF THE ORIGINAL, AS IT BECOMES IN EVERY GENERATION"):
            self.assertTrue(all(ch in GLYPHS for ch in text), text)
            self.assertGreater(text_width(text, 2), 0)


class RenderTest(unittest.TestCase):
    def test_render_all_writes_clean_files(self):
        lineage = small_lineage(generations=2)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(render, "run_lineage", return_value=lineage):
            paths = render.render_all(2, 2, tmp, every=True)
            names = sorted(os.path.relpath(p, tmp) for p in paths)
            self.assertIn("original.png", names)
            self.assertIn("copy-002.png", names)
            self.assertIn("measures.csv", names)
            self.assertIn(os.path.join("generations", "generation-002.png"), names)
            for p in paths:
                if p.endswith(".png"):
                    with open(p, "rb") as handle:
                        self.assertEqual(png_chunks(handle.read()), [b"IHDR", b"IDAT", b"IEND"])
            with open(os.path.join(tmp, "measures.csv"), encoding="ascii") as handle:
                lines = handle.read().splitlines()
            self.assertEqual(lines[0], "generation,surviving,colourfulness,contrast,edges,entropy,prototypes")
            self.assertEqual(len(lines), 4)
            with open(os.path.join(tmp, "original.png"), "rb") as handle:
                self.assertEqual(png_pixels(handle.read())[2], lineage.images[0])


class CliTest(unittest.TestCase):
    def test_rejects_bad_arguments(self):
        with mock.patch("sys.stderr"):
            self.assertEqual(cli.main(["render", "--seed", "-1"]), 2)
            self.assertEqual(cli.main(["render", "--generations", "0"]), 2)
            self.assertEqual(cli.main(["render", "--generations", "201"]), 2)
            self.assertEqual(cli.main(["serve", "--port", "0"]), 2)

    def test_default_port(self):
        self.assertEqual(cli.DEFAULT_PORT, 8772)


if __name__ == "__main__":
    unittest.main()
