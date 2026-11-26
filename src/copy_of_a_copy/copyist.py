"""The copyist: a very small model that learns an image and then redraws it from memory.

Learning
    The copyist takes a fixed number of glances at the image: square patches at
    random places. It summarises what it saw with k-means: the patches are
    grouped into at most ``prototypes`` groups and each group is remembered
    only as its average patch, together with how many glances fell into it.
    A group that ends up with no glance is forgotten.

Recalling
    To redraw the image, the copyist walks over it on an overlapping grid. At
    each place it looks at the coarse layout of the patch (the average colour
    of its four quarters), compares it with the layout of every remembered
    prototype, and picks one at random. Prototypes that look closer are much
    more likely, and prototypes it saw more often are somewhat more likely.
    The chosen average patches are laid down with a soft triangular window,
    so neighbours that overlap by half are blended into one surface.

Nothing else happens to the image. There is no blur, no fading and no colour
shift applied on purpose: every loss comes from what the copyist failed to
glance at, from remembering averages instead of examples, and from its
preference for what it saw most often.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .raster import Image


@dataclass(frozen=True)
class Settings:
    patch: int = 8           # side of a patch in pixels; the grid step is half of it
    glances: int = 2000      # patches looked at while learning
    prototypes: int = 64     # most prototypes the copyist can remember
    rounds: int = 6          # k-means rounds
    closeness: float = 0.0025  # how strictly recall follows the layout (lower is stricter)
    familiarity: float = 0.5   # how much recall favours prototypes seen often


@dataclass
class Memory:
    """What the copyist keeps after learning: average patches, their layouts and their counts."""

    patch: int
    patches: list[list[float]]
    layouts: list[list[float]]
    counts: list[int]

    @property
    def size(self) -> int:
        return len(self.patches)


def read_patch(img: Image, x0: int, y0: int, p: int) -> list[float]:
    """A p by p patch as one flat list (red rows, then green, then blue). Edges are extended."""
    w, h = img.width, img.height
    xs = [min(w - 1, max(0, x)) for x in range(x0, x0 + p)]
    rows = [min(h - 1, max(0, y)) * w for y in range(y0, y0 + p)]
    out: list[float] = []
    for ch in img.channels():
        if 0 <= x0 and x0 + p <= w:
            for row in rows:
                out.extend(ch[row + x0:row + x0 + p])
        else:
            for row in rows:
                out.extend(ch[row + x] for x in xs)
    return out


def layout(patch: list[float], p: int) -> list[float]:
    """The average colour of each quarter of a patch: twelve numbers."""
    q = p // 2
    inv = 1.0 / (q * q)
    out = []
    for c in range(3):
        base = c * p * p
        for by in (0, q):
            for bx in (0, q):
                s = 0.0
                for y in range(by, by + q):
                    start = base + y * p + bx
                    s += sum(patch[start:start + q])
                out.append(s * inv)
    return out


def _distance(a: list[float], b: list[float]) -> float:
    s = 0.0
    for x, y in zip(a, b):
        d = x - y
        s += d * d
    return s


def _nearest(v: list[float], layouts: list[list[float]]) -> int:
    best, best_d = 0, math.inf
    for k, c in enumerate(layouts):
        d = _distance(v, c)
        if d < best_d:
            best, best_d = k, d
    return best


def learn(img: Image, rng: random.Random, settings: Settings = Settings()) -> Memory:
    """Glance at the image and summarise what was seen."""
    p = settings.patch
    if img.width < p or img.height < p:
        raise ValueError("image is smaller than one patch")
    seen = []
    for _ in range(settings.glances):
        x = rng.randrange(0, img.width - p + 1)
        y = rng.randrange(0, img.height - p + 1)
        patch = read_patch(img, x, y, p)
        seen.append((patch, layout(patch, p)))

    start = rng.sample(range(len(seen)), min(settings.prototypes, len(seen)))
    layouts = [seen[i][1] for i in start]
    patches: list[list[float]] = [seen[i][0] for i in start]
    counts = [1] * len(start)
    for _ in range(settings.rounds):
        sums: dict[int, list[float]] = {}
        tally: dict[int, int] = {}
        for patch, lay in seen:
            k = _nearest(lay, layouts)
            acc = sums.get(k)
            if acc is None:
                sums[k] = list(patch)
                tally[k] = 1
            else:
                sums[k] = [a + v for a, v in zip(acc, patch)]
                tally[k] += 1
        kept = sorted(sums)  # prototypes nobody resembled are forgotten here
        patches = [[v / tally[k] for v in sums[k]] for k in kept]
        counts = [tally[k] for k in kept]
        layouts = [layout(pt, p) for pt in patches]
    return Memory(p, patches, layouts, counts)


def _window(p: int) -> list[float]:
    # Triangular weights; two windows offset by half a patch add up to one.
    return [(min(i, p - 1 - i) * 2 + 1) / p for i in range(p)]


def recall(img: Image, memory: Memory, rng: random.Random, settings: Settings = Settings()) -> Image:
    """Redraw ``img`` using only the prototypes in ``memory``."""
    p = memory.patch
    step = p // 2
    w, h = img.width, img.height
    total = sum(memory.counts)
    prior = [settings.familiarity * math.log(c / total) for c in memory.counts]
    inv_t = 1.0 / settings.closeness
    win = _window(p)
    acc = [[0.0] * (w * h) for _ in range(3)]
    weight = [0.0] * (w * h)
    ox, oy = rng.randrange(step), rng.randrange(step)
    pp = p * p
    for ty in range(oy - step, h, step):
        for tx in range(ox - step, w, step):
            lay = layout(read_patch(img, tx, ty, p), p)
            dists = [_distance(lay, c) for c in memory.layouts]
            near = min(dists)
            scores = [pr - (d - near) * inv_t for pr, d in zip(prior, dists)]
            top = max(scores)
            odds = [math.exp(s - top) for s in scores]
            r = rng.random() * sum(odds)
            k = 0
            while k < len(odds) - 1 and r > odds[k]:
                r -= odds[k]
                k += 1
            chosen = memory.patches[k]
            for yy in range(p):
                y = ty + yy
                if not 0 <= y < h:
                    continue
                wy = win[yy]
                row = y * w
                for xx in range(p):
                    x = tx + xx
                    if not 0 <= x < w:
                        continue
                    ww = wy * win[xx]
                    i = row + x
                    j = yy * p + xx
                    acc[0][i] += chosen[j] * ww
                    acc[1][i] += chosen[pp + j] * ww
                    acc[2][i] += chosen[2 * pp + j] * ww
                    weight[i] += ww
    out = Image(w, h, *[[a / s for a, s in zip(ch, weight)] for ch in acc])
    return out.quantized()  # each copy is kept as an ordinary 8-bit image


def recopy(img: Image, rng: random.Random, settings: Settings = Settings()) -> tuple[Image, Memory]:
    """Learn from the image, then redraw it from that memory alone."""
    memory = learn(img, rng, settings)
    return recall(img, memory, rng, settings), memory
