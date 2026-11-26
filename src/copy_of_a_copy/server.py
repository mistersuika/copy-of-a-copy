"""Local viewer: one lineage of copies, computed in memory and shown read-only.

Nothing is written to disk and nothing is logged. A background thread draws
the copies one after another; the pages only read what is already there.
"""

from __future__ import annotations

import re
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import DEFAULT_GENERATIONS, DEFAULT_SEED, HEIGHT, WIDTH, __version__
from . import pages
from .lineage import Lineage
from .pngutil import encode_png
from .sheets import measures_sheet

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8772
MAX_PATH = 32

CSP = (
    "default-src 'none'; style-src 'self'; img-src data:; form-action 'none'; "
    "base-uri 'none'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), interest-cohort=()",
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
}
GENERATION_PATH = re.compile(r"/g/(0|[1-9][0-9]{0,2})")


class Gallery:
    """The lineage the viewer shows, with its PNG files cached in memory."""

    def __init__(self, seed: int = DEFAULT_SEED, generations: int = DEFAULT_GENERATIONS,
                 width: int = WIDTH, height: int = HEIGHT) -> None:
        self.lock = threading.Lock()
        self.last = generations
        self.lineage = Lineage(seed, width, height)
        self._png: dict[int, bytes] = {}
        self._measures: bytes | None = None
        self._measures_size = (0, 0)
        self._thread: threading.Thread | None = None

    @property
    def done(self) -> int:
        with self.lock:
            return self.lineage.generations

    def run(self) -> None:
        """Draw every copy (blocking)."""
        while True:
            with self.lock:
                if self.lineage.generations >= self.last:
                    return
            # Copying happens outside the lock so pages stay responsive; only this thread writes.
            drawn = self.lineage.draw_next()
            with self.lock:
                self.lineage.add(*drawn)

    def start(self) -> None:
        self._thread = threading.Thread(target=self.run, name="copyist", daemon=True)
        self._thread.start()

    def generation(self, g: int) -> tuple[bytes, tuple[int, int], list[tuple[str, str]]] | None:
        with self.lock:
            if g > self.lineage.generations:
                return None
            png = self._png.get(g)
            if png is None:
                png = encode_png(self.lineage.width, self.lineage.height, self.lineage.images[g])
                self._png[g] = png
            m = self.lineage.measures[g]
            rows = [
                ("Original colours left", f"{m.surviving} of {len(self.lineage.palette)}"),
                ("Colourfulness", f"{m.colourfulness:.1f}"),
                ("Contrast", f"{m.contrast:.1f}"),
                ("Edges", f"{m.edges:.2f}"),
            ]
            if g > 0:
                rows.append(("Prototypes remembered", str(self.lineage.memory_sizes[g])))
            return png, (self.lineage.width, self.lineage.height), rows

    def measures(self) -> tuple[bytes, tuple[int, int]] | None:
        with self.lock:
            if self.lineage.generations < self.last:
                return None
            if self._measures is None:
                img = measures_sheet(self.lineage)
                self._measures = encode_png(img.width, img.height, img.to_bytes())
                self._measures_size = (img.width, img.height)
            return self._measures, self._measures_size


def make_handler(gallery: Gallery, allowed_hosts: frozenset[str]):
    class Handler(BaseHTTPRequestHandler):
        server_version = "CopyOfACopy"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def version_string(self) -> str:
            return self.server_version

        def log_message(self, format: str, *args) -> None:
            # Deliberately silent: no addresses, paths, or times are logged.
            return

        def log_error(self, format: str, *args) -> None:
            return

        def _send(self, status: HTTPStatus, body: bytes, content_type: str = "text/html; charset=utf-8",
                  head: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            if status == HTTPStatus.METHOD_NOT_ALLOWED:
                self.send_header("Allow", "GET, HEAD")
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def _plain(self, status: HTTPStatus, head: bool = False) -> None:
            self._send(status, f"{status.value} {status.phrase}\n".encode("ascii"), "text/plain; charset=utf-8", head)

        def _get(self, head: bool) -> None:
            # Rejects foreign Host headers, which also blocks DNS rebinding.
            if self.headers.get("Host", "") not in allowed_hosts:
                self._plain(HTTPStatus.BAD_REQUEST, head)
                return
            path = self.path
            if len(path) > MAX_PATH:
                self._plain(HTTPStatus.NOT_FOUND, head)
                return
            if path == "/style.css":
                self._send(HTTPStatus.OK, pages.STYLE.encode("utf-8"), "text/css; charset=utf-8", head)
                return
            if path == "/measures":
                view = gallery.measures()
                if view is None:
                    body = pages.waiting_page(-1, gallery.done, gallery.last)
                else:
                    body = pages.measures_page(view[0], view[1], gallery.last)
                self._send(HTTPStatus.OK, body, head=head)
                return
            match = GENERATION_PATH.fullmatch(path)
            if path == "/" or match:
                g = 0 if path == "/" else int(match.group(1))
                if g > gallery.last:
                    self._plain(HTTPStatus.NOT_FOUND, head)
                    return
                view = gallery.generation(g)
                if view is None:
                    body = pages.waiting_page(g, gallery.done, gallery.last)
                else:
                    body = pages.generation_page(g, gallery.last, gallery.done, *view)
                self._send(HTTPStatus.OK, body, head=head)
                return
            self._plain(HTTPStatus.NOT_FOUND, head)

        def do_GET(self) -> None:
            self._get(head=False)

        def do_HEAD(self) -> None:
            self._get(head=True)

        def _not_allowed(self) -> None:
            self.close_connection = True
            self._plain(HTTPStatus.METHOD_NOT_ALLOWED)

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_TRACE = do_CONNECT = _not_allowed

    return Handler


def allowed_hosts_for(host: str, port: int) -> frozenset[str]:
    names = {host, "127.0.0.1", "localhost"}
    hosts = {f"{name}:{port}" for name in names}
    hosts.add(f"[::1]:{port}")
    return frozenset(hosts)


def build_server(host: str, port: int, gallery: Gallery) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), BaseHTTPRequestHandler)
    httpd.daemon_threads = True
    # The handler is attached once the real port is known (port 0 picks one).
    actual = httpd.server_address[1]
    httpd.RequestHandlerClass = make_handler(gallery, allowed_hosts_for(host, actual))
    return httpd


def serve(host: str, port: int, seed: int = DEFAULT_SEED) -> None:
    if host not in ("127.0.0.1", "localhost", "::1"):
        print(f"Warning: binding to {host} exposes the work beyond this machine.", file=sys.stderr)
    gallery = Gallery(seed)
    httpd = build_server(host, port, gallery)
    gallery.start()
    shown = f"[{host}]" if ":" in host else host
    print(f"Copy of a Copy {__version__} is open at http://{shown}:{httpd.server_address[1]}/  (Ctrl+C to stop)",
          flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
