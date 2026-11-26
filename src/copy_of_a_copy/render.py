"""Rendering a lineage to files."""

from __future__ import annotations

import os
import sys

from . import DEFAULT_GENERATIONS, DEFAULT_SEED, HEIGHT, WIDTH
from .lineage import Lineage
from .measures import FIELDS
from .pngutil import write_png
from .raster import Image
from .sheets import comparison, filmstrip, measures_sheet


def _save(img: Image, path: str) -> str:
    write_png(path, img.width, img.height, img.to_bytes())
    return path


def _progress(total: int):
    def report(g: int) -> None:
        if g % 10 == 0 or g == total:
            print(f"generation {g} of {total}", file=sys.stderr, flush=True)
    return report


def run_lineage(seed: int, generations: int, quiet: bool = False) -> Lineage:
    return Lineage(seed, WIDTH, HEIGHT).run(generations, None if quiet else _progress(generations))


def measures_csv(lineage: Lineage) -> str:
    lines = [",".join(("generation",) + FIELDS + ("prototypes",))]
    for g, m in enumerate(lineage.measures):
        lines.append(",".join([str(g)] + m.as_row() + [str(lineage.memory_sizes[g])]))
    return "\n".join(lines) + "\n"


def render_all(seed: int, generations: int, out_dir: str, every: bool = False) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    lineage = run_lineage(seed, generations)
    paths = [
        _save(lineage.image(0), os.path.join(out_dir, "original.png")),
        _save(lineage.image(generations), os.path.join(out_dir, f"copy-{generations:03d}.png")),
        _save(comparison(lineage), os.path.join(out_dir, "comparison.png")),
        _save(filmstrip(lineage), os.path.join(out_dir, "generations.png")),
        _save(measures_sheet(lineage), os.path.join(out_dir, "measures.png")),
    ]
    csv_path = os.path.join(out_dir, "measures.csv")
    with open(csv_path, "w", encoding="ascii", newline="\n") as handle:
        handle.write(measures_csv(lineage))
    paths.append(csv_path)
    if every:
        folder = os.path.join(out_dir, "generations")
        os.makedirs(folder, exist_ok=True)
        for g in range(generations + 1):
            paths.append(_save(lineage.image(g), os.path.join(folder, f"generation-{g:03d}.png")))
    return paths


def write_docs(out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    lineage = run_lineage(DEFAULT_SEED, DEFAULT_GENERATIONS)
    return [
        _save(comparison(lineage), os.path.join(out_dir, "comparison.png")),
        _save(filmstrip(lineage), os.path.join(out_dir, "generations.png")),
        _save(measures_sheet(lineage), os.path.join(out_dir, "measures.png")),
    ]
