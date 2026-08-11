"""Command-line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .importer import ImportOptions, import_feed, import_from_source


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="medium-rss-importer",
        description="Export a Medium RSS feed as portable JSON, HTML, and local images.",
    )
    parser.add_argument("source", nargs="?", help="Medium username, profile URL, or RSS feed URL")
    parser.add_argument("--feed-file", type=Path, help="Read a previously downloaded RSS/XML file")
    parser.add_argument("-o", "--output", type=Path, default=Path("medium-export"))
    parser.add_argument("--skip-images", action="store_true", help="Keep remote image URLs")
    parser.add_argument("--clean", action="store_true", help="Remove old article folders before importing")
    parser.add_argument("--limit", type=int, help="Import at most this many feed items")
    parser.add_argument("--exclude-id", action="append", default=[], help="Skip a Medium post ID; repeatable")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if bool(args.source) == bool(args.feed_file):
        parser.error("provide exactly one source or --feed-file")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    options = ImportOptions(
        output=args.output,
        download_images=not args.skip_images,
        clean=args.clean,
        limit=args.limit,
        excluded_ids=frozenset(args.exclude_id),
    )
    try:
        if args.feed_file:
            articles = import_feed(args.feed_file.read_bytes(), options)
        else:
            articles = import_from_source(args.source, options)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"Imported {len(articles)} article(s) into {args.output.resolve()}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

