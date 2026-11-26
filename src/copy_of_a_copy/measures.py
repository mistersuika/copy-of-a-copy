"""What is measured on every generation.

All measures are computed on the 8-bit image exactly as it is saved, on the
0-255 scale.

surviving     How many colours of the original are still present. A colour
              counts as present when at least 0.05 % of the pixels lie within
              a distance of 24 of it in RGB. Only colours that pass this test
              in the original itself are counted.
colourfulness The colourfulness measure of Hasler and Suesstrunk (2003),
              computed from the red-green and yellow-blue opponent channels.
              Grey images score close to 0.
contrast      Standard deviation of lightness. A uniform image scores 0.
edges         Average absolute difference in lightness between neighbouring
              pixels, horizontally and vertically.
entropy       Shannon entropy, in bits, of the colour histogram after rounding
              each channel to 16 levels.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .raster import Image

PRESENT_DISTANCE = 24.0
PRESENT_SHARE = 0.0005
LEVELS = 16

FIELDS = ("surviving", "colourfulness", "contrast", "edges", "entropy")


@dataclass(frozen=True)
class Measures:
    surviving: int
    colourfulness: float
    contrast: float
    edges: float
    entropy: float

    def as_row(self) -> list[str]:
        return [str(self.surviving), f"{self.colourfulness:.2f}", f"{self.contrast:.2f}",
                f"{self.edges:.3f}", f"{self.entropy:.3f}"]


def present_colours(img: Image, palette) -> list[tuple[float, float, float]]:
    """The colours of ``palette`` (given as 0-1 floats) that are still present in ``img``."""
    data = img.to_bytes()
    n = img.width * img.height
    need = max(1, math.ceil(PRESENT_SHARE * n))
    limit = PRESENT_DISTANCE * PRESENT_DISTANCE
    # Count each distinct pixel colour once, then compare the few distinct colours to the palette.
    hist: dict[tuple[int, int, int], int] = {}
    for i in range(0, len(data), 3):
        key = (data[i], data[i + 1], data[i + 2])
        hist[key] = hist.get(key, 0) + 1
    out = []
    for col in palette:
        cr, cg, cb = (c * 255.0 for c in col)
        count = 0
        for (r, g, b), k in hist.items():
            if (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2 <= limit:
                count += k
                if count >= need:
                    out.append(col)
                    break
    return out


def measure(img: Image, palette) -> Measures:
    data = img.to_bytes()
    n = img.width * img.height
    r, g, b = data[0::3], data[1::3], data[2::3]

    rg = [x - y for x, y in zip(r, g)]
    yb = [0.5 * (x + y) - z for x, y, z in zip(r, g, b)]

    def mean_std(values):
        m = sum(values) / n
        return m, math.sqrt(max(0.0, sum(v * v for v in values) / n - m * m))

    m_rg, s_rg = mean_std(rg)
    m_yb, s_yb = mean_std(yb)
    colourfulness = math.hypot(s_rg, s_yb) + 0.3 * math.hypot(m_rg, m_yb)

    lum = [0.2126 * x + 0.7152 * y + 0.0722 * z for x, y, z in zip(r, g, b)]
    _, contrast = mean_std(lum)

    w, h = img.width, img.height
    total, count = 0.0, 0
    for y in range(h):
        row = lum[y * w:(y + 1) * w]
        total += sum(abs(a - c) for a, c in zip(row, row[1:]))
        count += w - 1
        if y + 1 < h:
            below = lum[(y + 1) * w:(y + 2) * w]
            total += sum(abs(a - c) for a, c in zip(row, below))
            count += w
    edges = total / count if count else 0.0

    shift = 8 - int(math.log2(LEVELS))
    hist: dict[int, int] = {}
    for x, y, z in zip(r, g, b):
        key = (x >> shift) << 8 | (y >> shift) << 4 | (z >> shift)
        hist[key] = hist.get(key, 0) + 1
    entropy = -sum((c / n) * math.log2(c / n) for c in hist.values())

    return Measures(len(present_colours(img, palette)), colourfulness, contrast, edges, entropy)
