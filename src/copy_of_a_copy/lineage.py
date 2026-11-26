"""A line of copies: each generation is learned from, and drawn over, the one before.

Generation zero is the original. Generation n is what the copyist draws after
learning from generation n - 1 and nothing else.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from .artwork import compose
from .copyist import Settings, recopy
from .measures import Measures, measure, present_colours
from .raster import Image


def generation_rng(seed: int, generation: int) -> random.Random:
    """An independent, reproducible random source for one generation."""
    return random.Random(seed * 1_000_003 + generation)


@dataclass
class Lineage:
    seed: int
    width: int
    height: int
    settings: Settings = field(default_factory=Settings)
    images: list[bytes] = field(default_factory=list, init=False)
    measures: list[Measures] = field(default_factory=list, init=False)
    memory_sizes: list[int] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        first, used = compose(self.seed, self.width, self.height)
        # Only colours that can actually be found in the original are followed.
        self.palette = present_colours(first, used)
        self._last = first
        self.images.append(first.to_bytes())
        self.measures.append(measure(first, self.palette))
        self.memory_sizes.append(0)

    @property
    def generations(self) -> int:
        return len(self.images) - 1

    def draw_next(self) -> tuple[Image, int, Measures]:
        """Draw the next copy without adding it yet: the copy, the size of the memory, its measures."""
        g = self.generations + 1
        copy, memory = recopy(self._last, generation_rng(self.seed, g), self.settings)
        return copy, memory.size, measure(copy, self.palette)

    def add(self, copy: Image, memory_size: int, measures: Measures) -> None:
        self._last = copy
        self.measures.append(measures)
        self.memory_sizes.append(memory_size)
        self.images.append(copy.to_bytes())  # last, so the generation count only grows once all is in place

    def step(self) -> None:
        self.add(*self.draw_next())

    def run(self, generations: int, progress: Callable[[int], None] | None = None) -> "Lineage":
        while self.generations < generations:
            self.step()
            if progress:
                progress(self.generations)
        return self

    def image(self, generation: int) -> Image:
        return Image.from_bytes(self.width, self.height, self.images[generation])
