"""Source-neutral book record shared by every mode and built by every source."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import cached_property


def normalize_tag(value: str) -> str:
    """Canonical shelf/tag form: lowercased, spaces and underscores to hyphens."""
    return value.strip().lower().replace(" ", "-").replace("_", "-")


# Goodreads appends the series and the book's place in it to the title as a trailing
# parenthetical: ``Title (Series Name, #N)``. The comma is sometimes absent
# (``(Curse Bearer #1)``) and the position may be fractional for novellas/prequels
# (``(Mistborn, #3.5)``). ``[^()]`` keeps the match from crossing an unrelated paren.
_SERIES_RE = re.compile(r"\s*\((?P<name>[^()]+?)\s*,?\s*#(?P<pos>\d+(?:\.\d+)?)\)\s*$")


def parse_series(title: str) -> tuple[str | None, float | None]:
    """Split a Goodreads title into its series name and numeric position.

    Returns ``(None, None)`` for a standalone title or any trailing parenthetical
    that carries no ``#N`` position (e.g. an omnibus ``(Series #1-3)``), leaving the
    book to be treated as a standalone rather than mis-ordered.
    """
    match = _SERIES_RE.search(title)
    if not match:
        return None, None
    name = match.group("name").strip()
    if not name:
        return None, None
    return name, float(match.group("pos"))


def series_key(name: str) -> str:
    """Canonical series key for matching the same series across shelves.

    Lowercased with runs of whitespace collapsed, so ``The Nico di Angelo Adventures``
    on the to-read shelf keys the same as on the read shelf.
    """
    return " ".join(name.lower().split())


@dataclass
class NormalizedBook:
    """Stable internal model. Camel-cased keys in ``to_dict`` mirror the handoff record."""

    book_id: str
    title: str
    author: str
    source: str = ""
    isbn: str = ""
    pages: int | None = None
    published: int | None = None
    average_rating: float | None = None
    ratings_count: int | None = None
    date_added: datetime | None = None
    my_rating: float = 0.0
    # The reader's own tags: Goodreads shelves, or Hardcover list names. Also carries
    # ``owned`` when the source records ownership.
    shelves: list[str] = field(default_factory=list)
    url: str = ""
    # Primary series and this book's position in it. ``None`` for standalones.
    series: str | None = None
    series_position: float | None = None
    # Further series the book is filed under, as (name, position).
    other_series: list[tuple[str, float]] = field(default_factory=list)
    # Format of the edition on the reader's shelf, e.g. ``Kindle Edition`` or ``print``.
    edition_formats: list[str] = field(default_factory=list)
    # Community tags (Hardcover only).
    genres: list[str] = field(default_factory=list)
    moods: list[str] = field(default_factory=list)
    # First release date, when the source has one (Hardcover only).
    release_date: date | None = None
    # When the reader last finished the book (read shelf only).
    date_read: datetime | None = None

    @cached_property
    def shelf_tokens(self) -> frozenset[str]:
        """Normalized shelf tokens, computed once — reused across filtering/scoring/shaping."""
        return frozenset(normalize_tag(shelf) for shelf in self.shelves)

    @cached_property
    def genre_tokens(self) -> frozenset[str]:
        """Shelf tokens plus community genres, for genre matching."""
        return self.shelf_tokens | {normalize_tag(genre) for genre in self.genres}

    @cached_property
    def edition_format_tokens(self) -> frozenset[str]:
        return frozenset(normalize_tag(fmt) for fmt in self.edition_formats)

    @cached_property
    def series_key(self) -> str | None:
        """Canonical key for cross-shelf series matching, or ``None`` for a standalone."""
        return series_key(self.series) if self.series else None

    def all_series(self) -> list[tuple[str, float]]:
        """Every (series, position) membership, primary first."""
        primary = (
            [(self.series, self.series_position)]
            if self.series and self.series_position is not None
            else []
        )
        return primary + self.other_series

    def released_by(self, today: date) -> bool:
        """False only when the source says the book comes out after ``today``."""
        if self.release_date is not None:
            return self.release_date <= today
        return self.published is None or self.published <= today.year

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.book_id,
            "source": self.source,
            "title": self.title,
            "author": self.author,
            "isbn": self.isbn,
            "pages": self.pages,
            "published": self.published,
            "averageRating": self.average_rating,
            "ratingsCount": self.ratings_count,
            "dateAdded": self.date_added.isoformat() if self.date_added else None,
            "myRating": self.my_rating,
            "shelves": self.shelves,
            "genres": self.genres,
            "moods": self.moods,
            "editionFormats": self.edition_formats,
            "series": self.series,
            "seriesPosition": self.series_position,
            "releaseDate": self.release_date.isoformat() if self.release_date else None,
            "dateRead": self.date_read.isoformat() if self.date_read else None,
            "url": self.url,
        }
