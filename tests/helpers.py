import struct
import zlib


def png_chunks(data: bytes) -> list[bytes]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    i, tags = 8, []
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        tags.append(data[i + 4:i + 8])
        i += 12 + n
    return tags


def png_pixels(data: bytes) -> tuple[int, int, bytes]:
    i, idat, w, h = 8, b"", 0, 0
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        tag, body = data[i + 4:i + 8], data[i + 8:i + 8 + n]
        if tag == b"IHDR":
            w, h = struct.unpack(">II", body[:8])
        elif tag == b"IDAT":
            idat += body
        i += 12 + n
    raw = zlib.decompress(idat)
    stride = w * 3
    rows = [raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(h)]
    return w, h, b"".join(rows)
