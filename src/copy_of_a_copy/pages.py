"""HTML pages for the local viewer. No scripts; every dynamic value is a number or a fixed string."""

from __future__ import annotations

import base64
from html import escape

STYLE = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #1e1c1b; color: #d5ccb8; font: 16px/1.55 Georgia, "Times New Roman", serif; }
main { max-width: 1180px; margin: 0 auto; padding: 40px 28px 56px; }
h1 { font-weight: normal; font-size: 26px; letter-spacing: 0.06em; margin: 0 0 6px; }
p { margin: 0 0 14px; color: #a99f8c; max-width: 720px; }
.work { display: flex; gap: 40px; align-items: flex-start; flex-wrap: wrap; margin-top: 26px; }
.work img { width: 640px; max-width: 100%; height: auto; display: block; }
.wide img { width: 100%; height: auto; display: block; margin-top: 26px; }
table { border-collapse: collapse; font-size: 15px; min-width: 260px; }
td { padding: 4px 0; border-bottom: 1px solid #36322e; }
td.v { text-align: right; padding-left: 28px; font-variant-numeric: tabular-nums; color: #e8dfcb; }
nav { margin-top: 26px; display: flex; flex-wrap: wrap; gap: 8px 16px; }
nav a, nav span { color: #d5ccb8; text-decoration: none; border-bottom: 1px solid #5a534a; }
nav span { color: #6c645a; border-bottom-color: transparent; }
nav a:hover { color: #fff6e2; border-bottom-color: #d5ccb8; }
nav a.here { color: #fff6e2; border-bottom-color: #fff6e2; }
"""

MILESTONES = (0, 1, 2, 5, 10, 20, 50, 100)


def _img(png: bytes, size: tuple[int, int], alt: str) -> str:
    data = base64.b64encode(png).decode("ascii")
    return f'<img src="data:image/png;base64,{data}" width="{size[0]}" height="{size[1]}" alt="{escape(alt)}">'


def _page(title: str, body: str, refresh: bool = False) -> bytes:
    meta = '<meta http-equiv="refresh" content="3">' if refresh else ""
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"{meta}<title>{escape(title)}</title><link rel=\"stylesheet\" href=\"/style.css\"></head>"
        f"<body><main>{body}</main></body></html>"
    ).encode("utf-8")


def _nav(current: int, last: int) -> str:
    links = []

    def link(g: int, text: str) -> None:
        if 0 <= g <= last and g != current:
            links.append(f'<a href="/g/{g}">{escape(text)}</a>')
        elif g == current:
            links.append(f'<a class="here" href="/g/{g}">{escape(text)}</a>')
        else:
            links.append(f"<span>{escape(text)}</span>")

    if current >= 0:
        link(current - 1, "previous")
        link(current + 1, "next")
    for g in MILESTONES:
        if g <= last:
            link(g, str(g))
    links.append('<a href="/measures">measures</a>')
    return "<nav>" + "".join(links) + "</nav>"


def generation_page(generation: int, last: int, done: int, png: bytes, size: tuple[int, int],
                    rows: list[tuple[str, str]]) -> bytes:
    title = "The original" if generation == 0 else f"Generation {generation}"
    intro = (
        "The original work. The copyist will learn from it once, draw a copy, and from then on learn only from its own copies."
        if generation == 0 else
        f"Copy number {generation}, drawn from memory after learning only from copy number {generation - 1}."
    )
    table = "<table>" + "".join(
        f'<tr><td>{escape(name)}</td><td class="v">{escape(value)}</td></tr>' for name, value in rows) + "</table>"
    status = "" if done >= last else f"<p>The copyist is working: {done} of {last} copies are ready.</p>"
    body = (
        f"<h1>Copy of a Copy &middot; {escape(title)}</h1><p>{escape(intro)}</p>{status}"
        f'<div class="work">{_img(png, size, title)}{table}</div>{_nav(generation, done)}'
    )
    return _page(title, body)


def waiting_page(generation: int, done: int, last: int) -> bytes:
    what = "the measures" if generation < 0 else f"generation {generation}"
    body = (
        "<h1>Copy of a Copy</h1>"
        f"<p>The copyist has drawn {done} of {last} copies. {escape(what.capitalize())} is not ready yet; "
        "this page reloads by itself.</p>" + _nav(-1, done)
    )
    return _page("Copying", body, refresh=True)


def measures_page(png: bytes, size: tuple[int, int], last: int) -> bytes:
    body = (
        "<h1>Copy of a Copy &middot; Measures</h1>"
        "<p>Each band is one colour of the original, followed through every generation: its height is the share "
        "of pixels closest to that colour, and it is painted with the average of those pixels. Below, what is "
        "measured on each copy.</p>"
        f'<div class="wide">{_img(png, size, "Measures over the generations")}</div>{_nav(-1, last)}'
    )
    return _page("Measures", body)
