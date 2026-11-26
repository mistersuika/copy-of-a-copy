"""Images held as three flat lists of floats between 0 and 1."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Image:
    width: int
    height: int
    r: list[float]
    g: list[float]
    b: list[float]

    @classmethod
    def filled(cls, width: int, height: int, color) -> "Image":
        n = width * height
        return cls(width, height, [float(color[0])] * n, [float(color[1])] * n, [float(color[2])] * n)

    def channels(self) -> tuple[list[float], list[float], list[float]]:
        return (self.r, self.g, self.b)

    def copy(self) -> "Image":
        return Image(self.width, self.height, list(self.r), list(self.g), list(self.b))

    def to_bytes(self) -> bytes:
        out = bytearray(self.width * self.height * 3)
        for ch, src in enumerate(self.channels()):
            out[ch::3] = bytes(0 if v <= 0.0 else 255 if v >= 1.0 else int(v * 255.0 + 0.5) for v in src)
        return bytes(out)

    @classmethod
    def from_bytes(cls, width: int, height: int, data: bytes) -> "Image":
        if len(data) != width * height * 3:
            raise ValueError("wrong number of bytes")
        inv = 1.0 / 255.0
        return cls(width, height, *([v * inv for v in data[ch::3]] for ch in range(3)))

    def quantized(self) -> "Image":
        """The image as it would be after being saved as an ordinary 8-bit file."""
        return Image.from_bytes(self.width, self.height, self.to_bytes())

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, color, alpha: float = 1.0) -> None:
        x0, x1 = max(0, x0), min(self.width, x1)
        y0, y1 = max(0, y0), min(self.height, y1)
        if x1 <= x0:
            return
        for y in range(y0, y1):
            a = y * self.width + x0
            b = y * self.width + x1
            for dst, c in zip(self.channels(), color):
                if alpha >= 1.0:
                    dst[a:b] = [float(c)] * (x1 - x0)
                else:
                    dst[a:b] = [d + (c - d) * alpha for d in dst[a:b]]

    def paste(self, other: "Image", x0: int, y0: int) -> None:
        for y in range(other.height):
            ty = y0 + y
            if not 0 <= ty < self.height:
                continue
            xa = max(0, -x0)
            xb = min(other.width, self.width - x0)
            if xb <= xa:
                continue
            s0 = y * other.width
            d0 = ty * self.width + x0
            for dst, src in zip(self.channels(), other.channels()):
                dst[d0 + xa:d0 + xb] = src[s0 + xa:s0 + xb]


def upscale(img: Image, factor: int) -> Image:
    """Enlarge by an integer factor with bilinear interpolation (for presentation only)."""
    w, h = img.width, img.height
    ow, oh = w * factor, h * factor
    xs = []
    for ox in range(ow):
        fx = (ox + 0.5) / factor - 0.5
        x0 = min(w - 1, max(0, int(fx // 1)))
        x1 = min(w - 1, x0 + 1)
        t = min(1.0, max(0.0, fx - x0))
        xs.append((x0, x1, t))
    out = []
    for src in img.channels():
        rows = []
        for y in range(h):
            row = src[y * w:(y + 1) * w]
            rows.append([row[a] + (row[b] - row[a]) * t for a, b, t in xs])
        dst: list[float] = []
        for oy in range(oh):
            fy = (oy + 0.5) / factor - 0.5
            y0 = min(h - 1, max(0, int(fy // 1)))
            y1 = min(h - 1, y0 + 1)
            t = min(1.0, max(0.0, fy - y0))
            ra, rb = rows[y0], rows[y1]
            dst.extend(a + (b - a) * t for a, b in zip(ra, rb))
        out.append(dst)
    return Image(ow, oh, *out)


def downsample(img: Image, factor: int) -> Image:
    ow, oh = img.width // factor, img.height // factor
    inv = 1.0 / (factor * factor)
    out = []
    for src in img.channels():
        dst: list[float] = []
        for oy in range(oh):
            acc = [0.0] * ow
            for dy in range(factor):
                start = (oy * factor + dy) * img.width
                row = src[start:start + ow * factor]
                for dx in range(factor):
                    acc = [a + v for a, v in zip(acc, row[dx::factor])]
            dst.extend(a * inv for a in acc)
        out.append(dst)
    return Image(ow, oh, *out)
