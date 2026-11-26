"""Generation zero: the original abstract work the copyist starts from.

A seeded composition in the spirit of early modernist colour studies: a loose
grid of colour fields separated by fine paper gaps, a few large discs and arcs
laid over it as glazes, thin drawn lines, and a handful of small accent dots in
colours that appear nowhere else. The dots and lines are the rare details; the
fields are the common ones.
"""

from __future__ import annotations

import math
import random

from .raster import Image, downsample

PAPER = (0.945, 0.915, 0.855)
INK = (0.115, 0.110, 0.130)

# Field colours, with how often each is chosen. A few colours dominate, some are rare.
FIELDS = (
    ("ochre", (0.855, 0.640, 0.270), 6),
    ("sand", (0.870, 0.790, 0.640), 5),
    ("prussian", (0.150, 0.255, 0.420), 5),
    ("cerulean", (0.380, 0.590, 0.720), 4),
    ("terracotta", (0.770, 0.380, 0.250), 4),
    ("sage", (0.560, 0.640, 0.500), 4),
    ("rose", (0.880, 0.650, 0.620), 3),
    ("viridian", (0.190, 0.450, 0.400), 3),
    ("slate", (0.500, 0.545, 0.590), 3),
    ("madder", (0.620, 0.205, 0.265), 2),
    ("violet", (0.450, 0.365, 0.560), 2),
    ("umber", (0.360, 0.260, 0.200), 2),
    ("lemon", (0.940, 0.830, 0.380), 1),
)
ACCENTS = (
    ("vermilion", (0.900, 0.270, 0.130)),
    ("cobalt", (0.120, 0.300, 0.760)),
    ("emerald", (0.090, 0.610, 0.450)),
    ("lemon", (0.970, 0.860, 0.250)),
)

SUPERSAMPLE = 3


def _cuts(rng: random.Random, n: int, lo: float, hi: float) -> list[float]:
    weights = [rng.uniform(0.55, 1.6) for _ in range(n)]
    total = sum(weights)
    out = [lo]
    for w in weights:
        out.append(out[-1] + (hi - lo) * w / total)
    out[-1] = hi
    return out


def _pick(rng: random.Random, avoid: set[str]) -> tuple[str, tuple[float, float, float]]:
    choices = [(name, col, w) for name, col, w in FIELDS if name not in avoid]
    total = sum(w for _, _, w in choices)
    r = rng.random() * total
    for name, col, w in choices:
        r -= w
        if r <= 0:
            return name, col
    return choices[-1][0], choices[-1][1]


def _shade(col, amount: float):
    return tuple(min(1.0, max(0.0, c * (1.0 + amount))) for c in col)


def _disc(img: Image, cx: float, cy: float, r_out: float, r_in: float, col, alpha: float,
          half: str | None = None) -> None:
    w, h = img.width, img.height
    x0, x1 = max(0, int(cx - r_out) - 1), min(w, int(cx + r_out) + 2)
    y0, y1 = max(0, int(cy - r_out) - 1), min(h, int(cy + r_out) + 2)
    ro2, ri2 = r_out * r_out, r_in * r_in
    for y in range(y0, y1):
        dy = y + 0.5 - cy
        if half == "top" and dy > 0 or half == "bottom" and dy < 0:
            continue
        base = y * w
        for x in range(x0, x1):
            dx = x + 0.5 - cx
            d2 = dx * dx + dy * dy
            if ri2 <= d2 < ro2:
                i = base + x
                for ch, c in zip(img.channels(), col):
                    ch[i] += (c - ch[i]) * alpha


def _line(img: Image, x0: float, y0: float, x1: float, y1: float, width: float, col) -> None:
    w, h = img.width, img.height
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    half = width / 2.0
    bx0, bx1 = max(0, int(min(x0, x1) - width) - 1), min(w, int(max(x0, x1) + width) + 2)
    by0, by1 = max(0, int(min(y0, y1) - width) - 1), min(h, int(max(y0, y1) + width) + 2)
    for y in range(by0, by1):
        py = y + 0.5 - y0
        base = y * w
        for x in range(bx0, bx1):
            px = x + 0.5 - x0
            along = (px * dx + py * dy) / length
            if 0.0 <= along <= length and abs(px * nx + py * ny) <= half:
                i = base + x
                img.r[i], img.g[i], img.b[i] = col


def _grain(img: Image, rng: random.Random, amount: float) -> None:
    """A faint, fine paper grain: the first thing any copy forgets."""
    for i in range(img.width * img.height):
        n = (rng.random() + rng.random() - 1.0) * amount
        img.r[i] += n
        img.g[i] += n
        img.b[i] += n * 0.9


def original(seed: int, width: int, height: int) -> Image:
    """Paint generation zero for a seed."""
    return compose(seed, width, height)[0]


def compose(seed: int, width: int, height: int) -> tuple[Image, list[tuple[float, float, float]]]:
    """Paint generation zero and return it with every colour that was laid on it."""
    rng = random.Random(seed * 7919 + 17)
    ss = SUPERSAMPLE
    W, H = width * ss, height * ss
    img = Image.filled(W, H, PAPER)
    unit = min(W, H)

    margin = 0.075 * unit
    gap = max(1.0, 0.0062 * unit)
    cols = _cuts(rng, rng.randint(4, 6), margin, W - margin)
    rows = _cuts(rng, rng.randint(6, 8), margin, H - margin)
    names: dict[tuple[int, int], str] = {}
    used: list[tuple[float, float, float]] = [PAPER, INK]

    def use(col):
        if col not in used:
            used.append(col)
        return col

    for j in range(len(rows) - 1):
        for i in range(len(cols) - 1):
            avoid = {names.get((i - 1, j), ""), names.get((i, j - 1), "")}
            if rng.random() < 0.09:
                names[(i, j)] = "paper"
                continue
            name, col = _pick(rng, avoid)
            names[(i, j)] = name
            use(col)
            xa, xb = int(cols[i] + gap / 2), int(cols[i + 1] - gap / 2)
            ya, yb = int(rows[j] + gap / 2), int(rows[j + 1] - gap / 2)
            tilt = rng.uniform(-0.07, 0.07)
            steps = max(1, yb - ya)
            for y in range(ya, yb):
                img.fill_rect(xa, y, xb, y + 1, _shade(col, tilt * ((y - ya) / steps - 0.5)))

    # Large glazes over the grid.
    for _ in range(rng.randint(1, 2)):
        _, col = _pick(rng, set())
        cx, cy = rng.uniform(0.25, 0.75) * W, rng.uniform(0.22, 0.7) * H
        r = rng.uniform(0.16, 0.27) * unit
        _disc(img, cx, cy, r, 0.0, col, 0.82)
        use(col)
        _, ring = _pick(rng, set())
        _disc(img, cx, cy, r * 0.62, r * 0.48, ring, 0.9)
        use(ring)
    _, col = _pick(rng, set())
    cx, cy = rng.uniform(0.2, 0.8) * W, rng.uniform(0.55, 0.9) * H
    _disc(img, cx, cy, rng.uniform(0.10, 0.17) * unit, 0.0, col, 0.88, half=rng.choice(("top", "bottom")))
    use(col)

    # Thin drawn lines.
    for _ in range(rng.randint(2, 3)):
        if rng.random() < 0.5:
            y = rng.uniform(0.12, 0.88) * H
            _line(img, rng.uniform(0.03, 0.3) * W, y, rng.uniform(0.6, 0.97) * W, y + rng.uniform(-0.25, 0.25) * H,
                  0.0042 * unit, INK)
        else:
            x = rng.uniform(0.12, 0.88) * W
            _line(img, x, rng.uniform(0.03, 0.3) * H, x + rng.uniform(-0.2, 0.2) * W, rng.uniform(0.6, 0.97) * H,
                  0.0042 * unit, INK)

    # Small accents in colours used nowhere else.
    for k in range(rng.randint(4, 6)):
        _, col = ACCENTS[(k + seed) % len(ACCENTS)]
        r = rng.uniform(0.010, 0.018) * unit
        _disc(img, rng.uniform(0.08, 0.92) * W, rng.uniform(0.06, 0.94) * H, r, 0.0, col, 1.0)
        use(col)

    out = downsample(img, ss)
    _grain(out, rng, 0.012)
    return out.quantized(), used
