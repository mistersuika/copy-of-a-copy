"""The three sheets that present a lineage: before and after, the generations, and the measures."""

from __future__ import annotations

import colorsys

from .font import draw_text, text_width
from .lineage import Lineage
from .raster import Image, upscale

BACKGROUND = (0.118, 0.110, 0.106)
LABEL = (0.835, 0.800, 0.720)
DIM = (0.520, 0.495, 0.450)
FAINT = (0.250, 0.238, 0.225)
MILESTONES = (0, 1, 2, 5, 10, 20, 50, 100)


def _label_below(sheet: Image, text: str, x: int, y: int, width: int, scale: int = 2, color=LABEL) -> None:
    draw_text(sheet, text, x + (width - text_width(text, scale)) // 2, y, scale, color)


def comparison(lineage: Lineage, scale: int = 2) -> Image:
    """The original and the last copy side by side."""
    last = lineage.generations
    a = upscale(lineage.image(0), scale)
    b = upscale(lineage.image(last), scale)
    margin, gap, foot = 48, 48, 56
    sheet = Image.filled(margin * 2 + gap + a.width * 2, margin + a.height + foot, BACKGROUND)
    sheet.paste(a, margin, margin)
    sheet.paste(b, margin + a.width + gap, margin)
    y = margin + a.height + 20
    _label_below(sheet, "GENERATION 0", margin, y, a.width)
    _label_below(sheet, f"GENERATION {last}", margin + a.width + gap, y, a.width)
    return sheet


def filmstrip(lineage: Lineage, generations=MILESTONES, columns: int = 4) -> Image:
    """Chosen generations in a grid, at their own size."""
    chosen = [g for g in generations if g <= lineage.generations]
    w, h = lineage.width, lineage.height
    margin, gap, foot = 40, 28, 40
    rows = (len(chosen) + columns - 1) // columns
    cols = min(columns, len(chosen))
    sheet = Image.filled(margin * 2 + cols * w + (cols - 1) * gap,
                         margin + rows * (h + foot) + (rows - 1) * (gap - foot // 2) + 8, BACKGROUND)
    for k, g in enumerate(chosen):
        x = margin + (k % columns) * (w + gap)
        y = margin + (k // columns) * (h + foot + gap - foot // 2)
        sheet.paste(lineage.image(g), x, y)
        _label_below(sheet, str(g), x, y + h + 14, w)
    return sheet


def _order_key(col) -> tuple[int, float, float]:
    h, l, _ = colorsys.rgb_to_hls(*col)
    if max(col) - min(col) < 0.1:
        return (1, 0.0, -l)            # paper and ink last, light to dark
    return (0, (h - 0.84) % 1.0, l)    # colours around the circle of hues, cut among the purples


def bands(data: bytes, palette) -> list[tuple[float, tuple[float, float, float]]]:
    """Each pixel goes to the nearest colour of the original.

    Returns, for every colour of the original in display order, the share of
    pixels that went to it and the average colour of those pixels.
    """
    order = sorted(palette, key=_order_key)
    ref = [tuple(c * 255.0 for c in col) for col in order]
    hist: dict[tuple[int, int, int], int] = {}
    for i in range(0, len(data), 3):
        key = (data[i], data[i + 1], data[i + 2])
        hist[key] = hist.get(key, 0) + 1
    count = [0] * len(order)
    sums = [[0.0, 0.0, 0.0] for _ in order]
    for (r, g, b), k in hist.items():
        best = min(range(len(ref)), key=lambda j: (r - ref[j][0]) ** 2 + (g - ref[j][1]) ** 2 + (b - ref[j][2]) ** 2)
        count[best] += k
        acc = sums[best]
        acc[0] += r * k
        acc[1] += g * k
        acc[2] += b * k
    n = len(data) // 3
    out = []
    for j, col in enumerate(order):
        if count[j]:
            out.append((count[j] / n, tuple(v / (count[j] * 255.0) for v in sums[j])))
        else:
            out.append((0.0, col))
    return out


def column(data: bytes, palette, height: int) -> list[tuple[float, float, float]]:
    """One generation as a vertical stack of bands, one pixel row at a time."""
    edges = []
    y = 0.0
    for share, col in bands(data, palette):
        edges.append((y, y + share * height, col))
        y += share * height
    out = []
    for row in range(height):
        acc = [0.0, 0.0, 0.0]
        for top, bottom, col in edges:
            cover = min(bottom, row + 1) - max(top, row)
            if cover > 0:
                acc[0] += col[0] * cover
                acc[1] += col[1] * cover
                acc[2] += col[2] * cover
        out.append(tuple(acc))
    return out


def _dot(img: Image, x: float, y: float, radius: float, color) -> None:
    x0, x1 = int(x - radius - 1), int(x + radius + 2)
    y0, y1 = int(y - radius - 1), int(y + radius + 2)
    for py in range(max(0, y0), min(img.height, y1)):
        for px in range(max(0, x0), min(img.width, x1)):
            d = ((px + 0.5 - x) ** 2 + (py + 0.5 - y) ** 2) ** 0.5
            a = min(1.0, max(0.0, radius + 0.5 - d))
            if a > 0:
                i = py * img.width + px
                for ch, c in zip(img.channels(), color):
                    ch[i] += (c - ch[i]) * a


def _polyline(img: Image, points: list[tuple[float, float]], radius: float, color) -> None:
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        steps = max(1, int(((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5 * 2))
        for s in range(steps + 1):
            t = s / steps
            _dot(img, xa + (xb - xa) * t, ya + (yb - ya) * t, radius, color)


def _number(value: float) -> str:
    return str(int(round(value))) if value >= 10 or float(value).is_integer() else f"{value:.1f}"


PANELS = (
    ("surviving", "ORIGINAL COLOURS LEFT"),
    ("colourfulness", "COLOURFULNESS"),
    ("contrast", "CONTRAST"),
    ("edges", "EDGES"),
)


def measures_sheet(lineage: Lineage, ribbon_height: int = 300, cell: int = 12) -> Image:
    """A ribbon of every generation's colours, and the measured losses below it."""
    n = lineage.generations + 1
    cell = max(2, min(cell, 1212 // n))
    margin = 48
    ribbon_w = n * cell
    panel_gap = 36
    panel_w = (ribbon_w - panel_gap * (len(PANELS) - 1)) // len(PANELS)
    panel_h = 150
    top = margin + 30
    panels_top = top + ribbon_height + 58
    sheet = Image.filled(ribbon_w + margin * 2, panels_top + 30 + panel_h + 56, BACKGROUND)

    draw_text(sheet, "EACH BAND IS ONE COLOUR OF THE ORIGINAL, AS IT BECOMES IN EVERY GENERATION", margin, margin, 2, DIM)
    for g in range(n):
        col = column(lineage.images[g], lineage.palette, ribbon_height)
        for y, c in enumerate(col):
            sheet.fill_rect(margin + g * cell, top + y, margin + (g + 1) * cell, top + y + 1, c)
    y = top + ribbon_height + 12
    draw_text(sheet, "0", margin, y, 2, DIM)
    end = str(n - 1)
    draw_text(sheet, end, margin + ribbon_w - text_width(end, 2), y, 2, DIM)
    _label_below(sheet, "GENERATION", margin, y, ribbon_w, 2, DIM)

    for k, (name, title) in enumerate(PANELS):
        x0 = margin + k * (panel_w + panel_gap)
        draw_text(sheet, title, x0, panels_top, 2, LABEL)
        values = [getattr(m, name) for m in lineage.measures]
        top_value = max(values) or 1.0
        py0 = panels_top + 30
        sheet.fill_rect(x0, py0 + panel_h, x0 + panel_w, py0 + panel_h + 1, FAINT)
        sheet.fill_rect(x0, py0, x0 + 1, py0 + panel_h, FAINT)
        pts = []
        for g, v in enumerate(values):
            px = x0 + 4 + (panel_w - 8) * (g / max(1, n - 1))
            py = py0 + panel_h - 2 - (panel_h - 10) * (v / top_value)
            pts.append((px, py))
        _polyline(sheet, pts, 1.3, LABEL)
        first, last = _number(values[0]), _number(values[-1])
        draw_text(sheet, first, x0 + 8, py0 + panel_h + 14, 2, DIM)
        draw_text(sheet, last, x0 + panel_w - text_width(last, 2), py0 + panel_h + 14, 2, DIM)
    return sheet
