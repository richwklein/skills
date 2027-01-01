"""The ``next`` mode: load a source, filter, score, and render next-read candidates."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .. import sources
from ..sources import GOODREADS, HARDCOVER, LABELS, ConfigError, Library, SourceError
from .criteria import (
    Criteria,
    Selection,
    SeriesStanding,
    all_vocab_tokens,
    build_series_last_read,
    build_series_progress,
    expand_genres,
)
from .criteria import select as select_books
from .render import render, render_compare

_REFERENCE = Path(__file__).resolve().parents[2] / "reference"
_VOCAB_PATH = _REFERENCE / "shelf-vocabulary.json"
_FORMAT_VOCAB_PATH = _REFERENCE / "format-vocabulary.json"
_NO_RATINGS_NOTE = (
    "{label} has no community ratings, so the minimum-rating filter was skipped and "
    "ratings don't affect the ranking."
)
_NO_READ_SHELF_NOTE = "Your Read shelf couldn't be read, so no sequels could be found."
_NO_READ_SHELF_RANK_NOTE = (
    "Your Read shelf couldn't be read, so books couldn't be ranked by how much of their "
    "series you've read."
)


def _load_vocab(path: Path = _VOCAB_PATH) -> dict[str, list[str]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        # Degrade to no aliases rather than crash, but say so: silent failure would
        # quietly change results (e.g. --genre sci-fi stops expanding).
        print(
            f"warning: could not load {path.name} ({type(exc).__name__}); "
            "alias expansion disabled.",
            file=sys.stderr,
        )
        return {}


def _parse_date(value: str) -> datetime:
    # Date-only cutoffs are evaluated at UTC start-of-day. ``--added-before`` is later
    # widened to end-of-day so same-day additions are included (see _criteria_from_args).
    try:
        return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {value!r}") from exc


def add_parser(subparsers: argparse._SubParsersAction) -> argparse.ArgumentParser:
    p = subparsers.add_parser(
        "next",
        help="Rank next-read candidates from the Want to Read shelf.",
        description="Search the Want to Read shelf and rank next-read candidates.",
    )
    p.add_argument(
        "--source",
        choices=sources.NAMES,
        help=(
            f"Where to read shelves. Default: --export implies goodreads; otherwise "
            f"hardcover when ${sources.ENV_TOKEN} is set, else goodreads when "
            f"${sources.ENV_EXPORT} is set."
        ),
    )
    p.add_argument(
        "--export",
        metavar="PATH",
        help=f"Goodreads library export CSV. Falls back to ${sources.ENV_EXPORT}.",
    )
    p.add_argument(
        "--compare",
        action="store_true",
        help="Run the same request against Hardcover and the Goodreads export.",
    )
    p.add_argument(
        "--genre",
        action="append",
        default=[],
        metavar="NAME",
        help="Genre/shelf to require; repeatable. Matched via shelf vocabulary.",
    )
    p.add_argument(
        "--format",
        action="append",
        default=[],
        metavar="FACET",
        help=(
            "Availability facet: digital, physical, audio, owned, library (repeatable). "
            "Books the source can't settle surface for enrichment rather than being dropped."
        ),
    )
    p.add_argument("--author", help="Substring match against author name.")
    p.add_argument(
        "--min-rating",
        type=float,
        metavar="R",
        help="Minimum community average rating (Hardcover only).",
    )
    p.add_argument("--max-pages", type=int, metavar="N", help="Maximum page count.")
    p.add_argument("--min-pages", type=int, metavar="N", help="Minimum page count.")
    p.add_argument("--published-before", type=int, metavar="YEAR")
    p.add_argument("--published-after", type=int, metavar="YEAR")
    p.add_argument("--added-before", type=_parse_date, metavar="YYYY-MM-DD")
    p.add_argument("--added-after", type=_parse_date, metavar="YYYY-MM-DD")
    p.add_argument(
        "--added-years-ago", type=float, metavar="N", help="Only books added at least N years ago."
    )
    p.add_argument(
        "--unrated", action="store_true", help="Only books you have not rated (been ignoring)."
    )
    p.add_argument(
        "--prefer",
        choices=("neglected", "recent", "most-read", "none"),
        default="none",
        help=(
            "neglected/recent weight shelf age; most-read puts sequels to the series "
            "you've read the most of first."
        ),
    )
    p.add_argument(
        "--prefer-short", action="store_true", help="Favor shorter books in the ranking."
    )
    p.add_argument(
        "--sequels",
        action="store_true",
        help="Only the next unread book in series you've started.",
    )
    p.add_argument(
        "--read-after",
        type=_parse_date,
        metavar="YYYY-MM-DD",
        help="Sequels to series whose latest read book you finished on or after this date.",
    )
    p.add_argument(
        "--read-before",
        type=_parse_date,
        metavar="YYYY-MM-DD",
        help="Sequels to series whose latest read book you finished on or before this date.",
    )
    p.add_argument(
        "--limit", type=int, default=3, metavar="K", help="How many to show (default 3)."
    )
    p.add_argument(
        "--no-series-check",
        action="store_true",
        help="Skip reading the Read shelf and the series-order demotion/redirects.",
    )
    p.add_argument("--json", action="store_true", help="Emit JSON instead of Markdown.")
    p.set_defaults(handler=main)
    return p


def _criteria_from_args(
    args: argparse.Namespace,
    vocab: dict[str, list[str]],
    format_vocab: dict[str, list[str]],
    now: datetime,
) -> Criteria:
    added_before = args.added_before
    if added_before is not None:
        # Include the whole calendar day: without this, a book added at 08:00 on the
        # cutoff date would be excluded by the strict start-of-day comparison.
        added_before = added_before + timedelta(days=1) - timedelta(microseconds=1)
    if args.added_years_ago is not None:
        cutoff = now - timedelta(days=args.added_years_ago * 365.25)
        added_before = min(added_before, cutoff) if added_before else cutoff
    read_before = args.read_before
    if read_before is not None:
        read_before = read_before + timedelta(days=1) - timedelta(microseconds=1)
    return Criteria(
        genre_tokens=expand_genres(args.genre, vocab),
        format_tokens=expand_genres(args.format, format_vocab),
        format_vocab_tokens=all_vocab_tokens(format_vocab),
        author=args.author,
        min_rating=args.min_rating,
        max_pages=args.max_pages,
        min_pages=args.min_pages,
        published_before=args.published_before,
        published_after=args.published_after,
        added_before=added_before,
        added_after=args.added_after,
        unrated=args.unrated,
        prefer=args.prefer,
        prefer_short=args.prefer_short,
        sequels=_wants_sequels(args),
        read_after=args.read_after,
        read_before=read_before,
        limit=args.limit,
    )


def _wants_sequels(args: argparse.Namespace) -> bool:
    return bool(args.sequels or args.read_after or args.read_before)


def select_from(library: Library, args: argparse.Namespace, now: datetime) -> Selection:
    criteria = _criteria_from_args(args, _load_vocab(), _load_vocab(_FORMAT_VOCAB_PATH), now)
    notes: list[str] = []
    if criteria.min_rating is not None and not library.has_community_ratings:
        criteria.min_rating = None
        notes.append(_NO_RATINGS_NOTE.format(label=LABELS[library.source]))
    progress = last_read = None
    if not args.no_series_check and library.read is not None:
        progress = build_series_progress(library.read)
        last_read = build_series_last_read(library.read)
    else:
        if criteria.sequels:
            notes.append(_NO_READ_SHELF_NOTE)
        if criteria.prefer == "most-read":
            notes.append(_NO_READ_SHELF_RANK_NOTE)
    selection = select_books(library.to_read, criteria, now, progress, last_read)
    selection.notes = notes + selection.notes
    return selection


def _load(name: str, args: argparse.Namespace) -> Library:
    library = sources.load(name, export=args.export, include_read=not args.no_series_check)
    for warning in library.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return library


def _standing_json(standing: SeriesStanding | None) -> dict[str, object] | None:
    if standing is None:
        return None
    return {
        "series": standing.series,
        "booksRead": standing.books_read,
        "readThrough": standing.read_through,
        "lastFinished": standing.last_finished.isoformat() if standing.last_finished else None,
    }


def _selection_json(selection: Selection, source: str) -> dict[str, object]:
    return {
        "source": source,
        "fetchedCount": selection.fetched_count,
        "filteredCount": selection.filtered_count,
        "notes": selection.notes,
        "shortlist": [
            {**b.to_dict(), "seriesRead": _standing_json(selection.series_standing.get(b.book_id))}
            for b in selection.shortlist
        ],
        "needsEnrichment": [b.to_dict() for b in selection.unknown_pages],
        "needsFormatEnrichment": [b.to_dict() for b in selection.unknown_formats],
        "notOutYet": [b.to_dict() for b in selection.not_out_yet],
        "seriesOutOfOrder": sorted(selection.series_out_of_order),
        "seriesRedirects": [
            {
                "series": r.series,
                "readMax": r.read_max,
                "nextOnShelf": r.next_on_shelf.to_dict() if r.next_on_shelf else None,
                "nextPosition": r.next_position,
            }
            for r in selection.series_redirects
        ],
    }


def run(args: argparse.Namespace, now: datetime) -> str:
    """Produce the report for the chosen source, or for both with ``--compare``."""
    if _wants_sequels(args) and args.no_series_check:
        raise ConfigError("Finding sequels needs the Read shelf; drop --no-series-check.")
    if args.prefer == "most-read" and args.no_series_check:
        raise ConfigError("--prefer most-read needs the Read shelf; drop --no-series-check.")
    if args.compare:
        missing = [n for n in (HARDCOVER, GOODREADS) if n not in sources.configured(args.export)]
        if missing:
            raise ConfigError(
                "--compare needs both sources configured; missing: "
                + ", ".join(LABELS[n] for n in missing)
                + "."
            )
        results = [
            (name, select_from(_load(name, args), args, now)) for name in (HARDCOVER, GOODREADS)
        ]
        if args.json:
            return json.dumps({name: _selection_json(sel, name) for name, sel in results}, indent=2)
        return render_compare([(LABELS[name], sel) for name, sel in results])

    name = sources.choose(args.source, args.export)
    selection = select_from(_load(name, args), args, now)
    if args.json:
        return json.dumps(_selection_json(selection, name), indent=2)
    return render(selection, LABELS[name])


def main(args: argparse.Namespace) -> int:
    try:
        report = run(args, datetime.now(UTC))
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except SourceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(report)
    return 0
