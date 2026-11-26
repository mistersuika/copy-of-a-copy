"""Command line: render a lineage, regenerate the documentation images, or open the viewer."""

from __future__ import annotations

import argparse
import sys

from . import DEFAULT_GENERATIONS, DEFAULT_SEED, MAX_GENERATIONS, __version__

MAX_SEED = 10**9
DEFAULT_PORT = 8772


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="copy-of-a-copy",
        description="A small copyist that learns only from its own copies, generation after generation.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("render", help="render a lineage of copies to PNG files")
    r.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"seed of the original (default: {DEFAULT_SEED})")
    r.add_argument("--generations", type=int, default=DEFAULT_GENERATIONS,
                   help=f"number of copies, 1 to {MAX_GENERATIONS} (default: {DEFAULT_GENERATIONS})")
    r.add_argument("--all", action="store_true", help="also write every generation to out/generations/")
    r.add_argument("-o", "--output", default="out", help="output directory (default: out)")

    s = sub.add_parser("serve", help="run the local viewer")
    s.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"seed of the original (default: {DEFAULT_SEED})")
    s.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    s.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"bind port (default: {DEFAULT_PORT})")

    d = sub.add_parser("docs", help="regenerate the images in docs/")
    d.add_argument("-o", "--output", default="docs", help="output directory (default: docs)")
    return parser


def _seed_ok(seed: int) -> bool:
    if not 0 <= seed < MAX_SEED:
        print(f"error: seed must be between 0 and {MAX_SEED - 1}", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "render":
        if not _seed_ok(args.seed):
            return 2
        if not 1 <= args.generations <= MAX_GENERATIONS:
            print(f"error: generations must be between 1 and {MAX_GENERATIONS}", file=sys.stderr)
            return 2
        from .render import render_all
        for path in render_all(args.seed, args.generations, args.output, every=args.all):
            print(path)
        return 0
    if args.command == "docs":
        from .render import write_docs
        for path in write_docs(args.output):
            print(path)
        return 0
    if not _seed_ok(args.seed):
        return 2
    if not 0 < args.port < 65536:
        print("error: port must be between 1 and 65535", file=sys.stderr)
        return 2
    from .server import serve
    try:
        serve(args.host, args.port, args.seed)
    except OSError as exc:
        print(f"error: cannot start server ({exc.strerror or exc})", file=sys.stderr)
        return 1
    return 0
