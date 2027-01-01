"""``book-tracker`` entry point: dispatch to the requested mode."""

from __future__ import annotations

import argparse

from .next_book import cli as next_cli


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="book-tracker",
        description="Work with your book tracker (Hardcover or a Goodreads library export).",
    )
    modes = parser.add_subparsers(dest="mode", required=True, metavar="MODE")
    next_cli.add_parser(modes)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)
