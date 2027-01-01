"""Read a Goodreads library export (My Books → Import and export → Export Library).

The export holds every shelf in one CSV. It has no community average rating, so a
``Library`` from here reports ``has_community_ratings=False``.
"""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

from ..model import NormalizedBook, parse_series
from . import GOODREADS, ConfigError, Library, SourceError

REQUIRED_COLUMNS = ("Book Id", "Title", "Author", "Exclusive Shelf")
EXCLUSIVE_SHELVES = frozenset({"to-read", "read", "currently-reading"})
BOOK_URL = "https://www.goodreads.com/book/show/{}"
UNKNOWN_BINDINGS = frozenset({"", "unknown binding"})


def _int_or_none(value: str | None) -> int | None:
    try:
        n = int((value or "").strip())
    except ValueError:
        return None
    # Goodreads uses 0 to mean "unknown" for page count / publication year.
    return n or None


def _float(value: str | None) -> float:
    try:
        return float((value or "").strip())
    except ValueError:
        return 0.0


def _date_or_none(value: str | None) -> datetime | None:
    try:
        return datetime.strptime((value or "").strip(), "%Y/%m/%d").replace(tzinfo=UTC)
    except ValueError:
        return None


def _isbn(row: dict[str, str]) -> str:
    # Goodreads writes ISBNs as Excel formulas (="9780…") so spreadsheets keep the digits.
    for column in ("ISBN13", "ISBN"):
        value = (row.get(column) or "").strip().lstrip("=").strip('"')
        if value:
            return value
    return ""


def _shelves(row: dict[str, str]) -> list[str]:
    tags = [t.strip() for t in (row.get("Bookshelves") or "").split(",") if t.strip()]
    shelves = [t for t in tags if t not in EXCLUSIVE_SHELVES]
    if (_int_or_none(row.get("Owned Copies")) or 0) > 0 and "owned" not in shelves:
        shelves.append("owned")
    return shelves


def book_from_row(row: dict[str, str]) -> NormalizedBook:
    title = (row.get("Title") or "").strip()
    series, position = parse_series(title)
    binding = (row.get("Binding") or "").strip()
    book_id = (row.get("Book Id") or "").strip()
    return NormalizedBook(
        book_id=book_id,
        title=title,
        author=" ".join((row.get("Author") or "").split()),
        source=GOODREADS,
        isbn=_isbn(row),
        pages=_int_or_none(row.get("Number of Pages")),
        published=_int_or_none(row.get("Original Publication Year"))
        or _int_or_none(row.get("Year Published")),
        date_added=_date_or_none(row.get("Date Added")),
        date_read=_date_or_none(row.get("Date Read")),
        my_rating=_float(row.get("My Rating")),
        shelves=_shelves(row),
        url=BOOK_URL.format(book_id) if book_id else "",
        series=series,
        series_position=position,
        edition_formats=[binding] if binding.lower() not in UNKNOWN_BINDINGS else [],
    )


def read_export(path: Path, include_read: bool = True) -> Library:
    """Parse the export into to-read and read books."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise ConfigError(
                    f"{path.name} doesn't look like a Goodreads library export "
                    f"(missing {', '.join(missing)})."
                )
            rows = list(reader)
    except FileNotFoundError as exc:
        raise ConfigError(f"Goodreads export not found: {path.name}") from exc
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise SourceError(f"Could not read the Goodreads export {path.name}.") from exc

    to_read = [book_from_row(r) for r in rows if r.get("Exclusive Shelf") == "to-read"]
    read = (
        [book_from_row(r) for r in rows if r.get("Exclusive Shelf") == "read"]
        if include_read
        else None
    )
    return Library(source=GOODREADS, to_read=to_read, read=read, has_community_ratings=False)
