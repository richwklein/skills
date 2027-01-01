"""Deterministic hard-filtering and soft-scoring over normalized books.

The agent translates a natural request ("light sci-fi under 300 pages I've been
ignoring") into structured flags; this module never parses free text. It applies
hard filters, scores survivors with shelf age as a first-class signal, and shapes a
best / alternative / wildcard shortlist. Genuinely semantic criteria (tone, themes,
series status) are left to the agent to resolve on the returned shortlist.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ..model import NormalizedBook, normalize_tag, series_key

# Scoring weights. Documented here because they define ranking behavior.
_W_RATING = 0.5
_W_AGE = 0.3
_W_FIT = 0.2
_AGE_SATURATION_YEARS = 5.0
# An average resting on few ratings is pulled toward the shelf's typical rating; it
# counts fully only once it rests on well over this many ratings.
_RATING_PRIOR_COUNT = 25
# With --prefer-short, shorter books gain up to this much; length stops mattering
# past the cap.
_W_LENGTH = 0.3
_LENGTH_CAP_PAGES = 800
# Flat penalty for a book that comes later in a series than the reader has reached.
# It exceeds the maximum reachable positive score (rating + age + fit + length <= 1.3),
# so an out-of-order book always sorts below any in-order/standalone one without being
# removed — a mis-tagged standalone or a thin shelf can still surface it.
_SERIES_ORDER_PENALTY = 2.0

# Series progress: canonical series key -> the set of positions the reader has finished
# (from the read shelf). Empty/omitted means "no read-shelf data" — every book is then
# treated as in order, so the feature degrades cleanly when the check is skipped.
SeriesProgress = dict[str, set[float]]
# Series key -> when the reader finished its furthest-read entry (None if unrecorded).
SeriesLastRead = dict[str, datetime | None]

__all__ = [
    "Criteria",
    "Selection",
    "SeriesLastRead",
    "SeriesProgress",
    "SeriesRedirect",
    "all_vocab_tokens",
    "build_series_last_read",
    "build_series_progress",
    "expand_genres",
    "normalize_tag",
    "select",
]


def build_series_progress(read_books: list[NormalizedBook]) -> SeriesProgress:
    """Map each series the reader has touched to the set of positions they've finished.

    Every series a read book belongs to counts, so a book filed under two series
    advances both.
    """
    progress: SeriesProgress = {}
    for book in read_books:
        for name, position in book.all_series():
            progress.setdefault(series_key(name), set()).add(position)
    return progress


def build_series_last_read(read_books: list[NormalizedBook]) -> SeriesLastRead:
    """Map each started series to when the reader finished its furthest-read entry."""

    def rank(position: float, finished: datetime | None) -> tuple[float, float]:
        return position, finished.timestamp() if finished else float("-inf")

    furthest: dict[str, tuple[float, datetime | None]] = {}
    for book in read_books:
        for name, position in book.all_series():
            key = series_key(name)
            current = furthest.get(key)
            if current is None or rank(position, book.date_read) > rank(*current):
                furthest[key] = (position, book.date_read)
    return {key: finished for key, (_, finished) in furthest.items()}


def expand_genres(requested: list[str], vocab: dict[str, list[str]]) -> set[str]:
    """Return the normalized shelf tokens that satisfy the requested genres.

    ``vocab`` maps a canonical shelf name to its aliases. A requested genre matching
    a canonical name or any alias expands to that whole group; anything else matches
    only itself.
    """
    lookup: dict[str, set[str]] = {}
    for canonical, aliases in vocab.items():
        group = {normalize_tag(canonical), *(normalize_tag(a) for a in aliases)}
        for member in group:
            lookup[member] = group

    tokens: set[str] = set()
    for genre in requested:
        norm = normalize_tag(genre)
        tokens |= lookup.get(norm, {norm})
    return tokens


def all_vocab_tokens(vocab: dict[str, list[str]]) -> set[str]:
    """Every normalized token in a vocabulary — each canonical name plus its aliases.

    Used as the "known universe" for a facet so a book can be classified as tagged
    (has a token from this vocabulary) versus untagged (no format signal at all).
    """
    return expand_genres(list(vocab), vocab)


@dataclass
class Criteria:
    genre_tokens: set[str] = field(default_factory=set)
    author: str | None = None
    min_rating: float | None = None
    max_pages: int | None = None
    min_pages: int | None = None
    published_before: int | None = None
    published_after: int | None = None
    added_before: datetime | None = None
    added_after: datetime | None = None
    unrated: bool = False
    # Format/availability facet: the requested facet's tokens (e.g. digital -> {ebook,
    # kindle, …}), plus the union of all known format tokens so a book can be told apart
    # as tagged-but-wrong-format versus not tagged at all.
    format_tokens: set[str] = field(default_factory=set)
    format_vocab_tokens: set[str] = field(default_factory=set)
    # "neglected" | "recent" weight shelf age; "most-read" puts sequels to the series the
    # reader has read most of first.
    prefer: str = "none"
    prefer_short: bool = False
    # Only the next unread book in series the reader has started; with a read window,
    # only series whose furthest-read entry was finished inside it.
    sequels: bool = False
    read_after: datetime | None = None
    read_before: datetime | None = None
    limit: int = 3


@dataclass
class SeriesRedirect:
    """One series the reader can't jump into yet, with the book to read instead.

    ``read_max`` is the furthest position finished on the read shelf (``None`` if the
    series hasn't been started). ``next_on_shelf`` is the earliest still-unread entry
    sitting on the to-read shelf, or ``None`` when the earlier books aren't shelved, and
    ``next_position`` is its place in this series.
    """

    series: str
    read_max: float | None
    next_on_shelf: NormalizedBook | None
    next_position: float | None = None


@dataclass
class SeriesStanding:
    """How far the reader is into the series a shortlisted sequel continues.

    ``books_read`` counts distinct positions on the read shelf; ``last_finished`` is when
    the furthest-read one (``read_through``) was finished, if the source recorded it.
    """

    series: str
    books_read: int
    read_through: float
    last_finished: datetime | None


@dataclass
class Selection:
    fetched_count: int
    filtered_count: int
    shortlist: list[NormalizedBook]
    unknown_pages: list[NormalizedBook]
    criteria: Criteria
    # Books that clear every other filter but whose format the source can't settle —
    # surfaced for Open Library enrichment rather than silently dropped.
    unknown_formats: list[NormalizedBook] = field(default_factory=list)
    # Series-order awareness (populated only when read-shelf progress is supplied):
    # ids of shortlisted books that come later in a series than the reader has reached,
    # and, per affected series, where to pick the series back up.
    series_out_of_order: set[str] = field(default_factory=set)
    series_redirects: list[SeriesRedirect] = field(default_factory=list)
    # Plain-language caveats about this run, e.g. a filter the source couldn't apply.
    notes: list[str] = field(default_factory=list)
    # Books that match but come out after today, kept off the shortlist.
    not_out_yet: list[NormalizedBook] = field(default_factory=list)
    # Shortlisted sequels, by book id: how far the reader is into that series.
    series_standing: dict[str, SeriesStanding] = field(default_factory=dict)


def _read_max(book: NormalizedBook, progress: SeriesProgress) -> float | None:
    """Furthest finished position in this book's series, or ``None`` if untouched."""
    if book.series_key is None:
        return None
    positions = progress.get(book.series_key)
    return max(positions) if positions else None


def _in_order_at(key: str, position: float, progress: SeriesProgress) -> bool:
    """True once the reader has finished the entry just before ``position`` in a series.

    ``read_max >= p - 1`` also admits novellas like ``#2.5`` after ``#2``. Openers and
    prequels (``p <= 1``) are always in order.
    """
    if position <= 1:
        return True
    positions = progress.get(key)
    return bool(positions) and max(positions) >= position - 1


def _is_out_of_order(book: NormalizedBook, progress: SeriesProgress) -> bool:
    """True when earlier entries in the book's primary series are still unread."""
    p = book.series_position
    if book.series_key is None or p is None:
        return False
    return not _in_order_at(book.series_key, p, progress)


def _sequel_series(book: NormalizedBook, progress: SeriesProgress) -> list[tuple[str, str]]:
    """(name, key) of each series where this book is the next unread step: started, past
    what's read, and in order."""
    found = []
    for name, position in book.all_series():
        key = series_key(name)
        read = progress.get(key)
        if read and position > max(read) and _in_order_at(key, position, progress):
            found.append((name, key))
    return found


def _standing(
    book: NormalizedBook, progress: SeriesProgress, last_read: SeriesLastRead
) -> SeriesStanding | None:
    """How far the reader is into the series this book continues, the most-read one if
    it continues several."""
    best: SeriesStanding | None = None
    for name, key in _sequel_series(book, progress):
        read = progress[key]
        if best is None or len(read) > best.books_read:
            best = SeriesStanding(name, len(read), max(read), last_read.get(key))
    return best


def _finished_in_window(finished: datetime | None, criteria: Criteria) -> bool:
    if finished is None:
        return False
    if criteria.read_after is not None and finished < criteria.read_after:
        return False
    return criteria.read_before is None or finished <= criteria.read_before


def _genre_match(book: NormalizedBook, tokens: set[str]) -> bool:
    return bool(book.genre_tokens & tokens)


def _format_result(book: NormalizedBook, criteria: Criteria) -> str:
    """``pass``, ``fail``, or ``unknown`` for the requested format facet.

    The reader's own tags (shelves, lists, owned) decide. Failing that, the shelved
    edition's format can only confirm a match: an edition records what the reader
    picked, not what exists, so a mismatch is left for enrichment instead of dropped.
    """
    known = criteria.format_vocab_tokens or criteria.format_tokens
    tagged = book.shelf_tokens & known
    if tagged:
        return "pass" if tagged & criteria.format_tokens else "fail"
    if book.edition_format_tokens & criteria.format_tokens:
        return "pass"
    return "unknown"


def _passes(book: NormalizedBook, criteria: Criteria) -> tuple[bool, bool, bool]:
    """Return (passed, page_unknown, format_unknown).

    ``page_unknown``/``format_unknown`` flag a book that clears every other filter but
    cannot answer an active page or format filter (missing page count, or no format
    signal for the requested facet). Such books are surfaced for enrichment, not dropped.
    """
    if criteria.genre_tokens and not _genre_match(book, criteria.genre_tokens):
        return False, False, False
    if criteria.author and criteria.author.lower() not in book.author.lower():
        return False, False, False
    if criteria.min_rating is not None and (book.average_rating or 0.0) < criteria.min_rating:
        return False, False, False
    if criteria.published_after is not None:
        if book.published is None or book.published < criteria.published_after:
            return False, False, False
    if criteria.published_before is not None:
        if book.published is None or book.published > criteria.published_before:
            return False, False, False
    if criteria.added_after is not None:
        if book.date_added is None or book.date_added < criteria.added_after:
            return False, False, False
    if criteria.added_before is not None:
        if book.date_added is None or book.date_added > criteria.added_before:
            return False, False, False
    if criteria.unrated and book.my_rating != 0:
        return False, False, False

    if criteria.format_tokens:
        result = _format_result(book, criteria)
        if result == "unknown":
            return False, False, True  # no deciding format signal -> enrich (Open Library)
        if result == "fail":
            return False, False, False

    page_filter = criteria.max_pages is not None or criteria.min_pages is not None
    if page_filter and book.pages is None:
        return False, True, False
    if (
        criteria.max_pages is not None
        and book.pages is not None
        and book.pages > criteria.max_pages
    ):
        return False, False, False
    if (
        criteria.min_pages is not None
        and book.pages is not None
        and book.pages < criteria.min_pages
    ):
        return False, False, False
    return True, False, False


def _age_component(book: NormalizedBook, prefer: str, now: datetime) -> float:
    if prefer not in ("neglected", "recent") or book.date_added is None:
        return 0.5  # neutral: constant across books, so it does not affect ranking
    age_years = (now - book.date_added).days / 365.25
    saturated = min(max(age_years, 0.0) / _AGE_SATURATION_YEARS, 1.0)
    return saturated if prefer == "neglected" else 1.0 - saturated


def shelf_rating_prior(books: list[NormalizedBook]) -> float | None:
    """The shelf's typical community rating, or ``None`` when no book has one."""
    rated = [b.average_rating for b in books if b.average_rating]
    return sum(rated) / len(rated) if rated else None


def _rating_component(book: NormalizedBook, prior: float | None) -> float:
    average = book.average_rating
    if prior is None:
        return (average or 0.0) / 5.0
    if not average:
        return prior / 5.0
    count = book.ratings_count
    if count is None:
        return average / 5.0
    weighted = (count * average + _RATING_PRIOR_COUNT * prior) / (count + _RATING_PRIOR_COUNT)
    return weighted / 5.0


def _length_component(book: NormalizedBook) -> float:
    if book.pages is None:
        return 0.5
    return 1.0 - min(book.pages, _LENGTH_CAP_PAGES) / _LENGTH_CAP_PAGES


def score_book(
    book: NormalizedBook,
    criteria: Criteria,
    now: datetime,
    progress: SeriesProgress | None = None,
    prior: float | None = None,
) -> float:
    """Weighted score; with a ``prior``, an average resting on few ratings moves toward it."""
    rating = _rating_component(book, prior)
    age = _age_component(book, criteria.prefer, now)
    fit = 1.0 if criteria.genre_tokens and _genre_match(book, criteria.genre_tokens) else 0.0
    score = _W_RATING * rating + _W_AGE * age + _W_FIT * fit
    if criteria.prefer_short:
        score += _W_LENGTH * _length_component(book)
    if progress is not None and _is_out_of_order(book, progress):
        score -= _SERIES_ORDER_PENALTY
    return score


def _age_tiebreak(book: NormalizedBook, prefer: str) -> float:
    """Order equal scores newest first for ``recent``, otherwise oldest first.

    Age saturates after a few years, and the Goodreads export has no ratings, so many
    books tie; the skill favors long-neglected books unless asked otherwise. Books
    without a date added go last.
    """
    if book.date_added is None:
        return float("-inf")
    stamp = book.date_added.timestamp()
    return stamp if prefer == "recent" else -stamp


def _shape(scored: list[NormalizedBook], limit: int) -> list[NormalizedBook]:
    """Best / strong alternative / wildcard. The wildcard is the highest-scoring book
    that shares no shelf with the top pick, so the trio spans more than one cluster."""
    if limit <= 0 or not scored:
        return scored[: max(limit, 0)]
    if limit < 3 or len(scored) <= limit:
        return scored[:limit]

    picks = scored[: limit - 1]
    chosen = {b.book_id for b in picks}
    top_shelves = scored[0].genre_tokens
    wildcard = next(
        (
            b
            for b in scored[limit - 1 :]
            if b.book_id not in chosen and not (b.genre_tokens & top_shelves)
        ),
        scored[limit - 1],
    )
    return [*picks, wildcard]


def _series_redirects(
    books: list[NormalizedBook],
    out_of_order: list[NormalizedBook],
    progress: SeriesProgress,
) -> list[SeriesRedirect]:
    """One redirect per out-of-order series: where to resume it on the to-read shelf.

    The target is the earliest still-unread entry that sits on the shelf after what the
    reader has finished — which, when the shelf holds the very next book, is the correct
    in-order pick rather than the demoted one.
    """
    by_series: dict[str, list[tuple[float, NormalizedBook]]] = {}
    for book in books:
        for name, position in book.all_series():
            by_series.setdefault(series_key(name), []).append((position, book))

    redirects: list[SeriesRedirect] = []
    seen: set[str] = set()
    for book in out_of_order:
        key = book.series_key
        if key in seen:
            continue
        seen.add(key)
        read_max = _read_max(book, progress)
        pool = [(p, b) for p, b in by_series.get(key, []) if read_max is None or p > read_max]
        # A useful stepping stone is an in-order entry at a whole-series position (>= 1).
        # Two exclusions: another out-of-order book (e.g. #2 when #1 isn't shelved) helps
        # nobody, and a sub-1.0 prequel (#0.5) is typically written and shelved after the
        # main run, so it isn't a real "start here" either. When neither exists, leave the
        # redirect empty and let the section say the earlier books aren't on the shelf.
        in_order = [(p, b) for p, b in pool if p >= 1.0 and _in_order_at(key, p, progress)]
        position, next_on_shelf = min(in_order, key=lambda e: e[0]) if in_order else (None, None)
        redirects.append(
            SeriesRedirect(
                series=book.series,
                read_max=read_max,
                next_on_shelf=next_on_shelf,
                next_position=position,
            )
        )
    return redirects


def _wanted_sequel(
    book: NormalizedBook, criteria: Criteria, progress: SeriesProgress, last_read: SeriesLastRead
) -> bool | None:
    """Whether a book is a sequel the request asks for; ``None`` when only a missing
    finish date for the book before it keeps it out."""
    keys = [key for _, key in _sequel_series(book, progress)]
    if not keys:
        return False
    if criteria.read_after is None and criteria.read_before is None:
        return True
    finished = [last_read.get(key) for key in keys]
    if any(_finished_in_window(f, criteria) for f in finished):
        return True
    return None if all(f is None for f in finished) else False


def _undated_note(count: int) -> str:
    if count == 1:
        return "1 possible sequel was left out because the book before it has no finish date."
    return (
        f"{count} possible sequels were left out because the books before them have no finish date."
    )


def select(
    books: list[NormalizedBook],
    criteria: Criteria,
    now: datetime,
    progress: SeriesProgress | None = None,
    last_read: SeriesLastRead | None = None,
) -> Selection:
    # ``None`` means the series-order check is off (no read-shelf data): score, flag, and
    # redirect all no-op, and a sequels request finds nothing. An empty dict means the
    # read shelf WAS read and simply holds nothing for these series, so an unstarted
    # series is genuinely out of order.
    today = now.date()
    filtered: list[NormalizedBook] = []
    unknown_pages: list[NormalizedBook] = []
    unknown_formats: list[NormalizedBook] = []
    not_out_yet: list[NormalizedBook] = []
    undated_sequels = 0
    for book in books:
        wanted = (
            _wanted_sequel(book, criteria, progress or {}, last_read or {})
            if criteria.sequels
            else True
        )
        passed, page_unknown, format_unknown = _passes(book, criteria)
        if not wanted:
            undated_sequels += wanted is None and passed
            continue
        if not book.released_by(today):
            if passed:
                not_out_yet.append(book)
            continue
        if page_unknown:
            unknown_pages.append(book)
        if format_unknown:
            unknown_formats.append(book)
        if passed:
            filtered.append(book)

    prior = shelf_rating_prior(books)
    standings: dict[str, SeriesStanding] = {}
    if progress is not None:
        for book in filtered:
            if standing := _standing(book, progress, last_read or {}):
                standings[book.book_id] = standing

    def rank(book: NormalizedBook) -> tuple[float, ...]:
        key = (
            score_book(book, criteria, now, progress, prior),
            _age_tiebreak(book, criteria.prefer),
        )
        if criteria.prefer == "most-read":
            standing = standings.get(book.book_id)
            return (standing.books_read if standing else 0, *key)
        return key

    scored = sorted(filtered, key=rank, reverse=True)
    # With most-read the order itself is the answer, so no wildcard reshuffles it.
    if criteria.prefer == "most-read":
        shortlist = scored[: max(criteria.limit, 0)]
    else:
        shortlist = _shape(scored, criteria.limit)
    selection = Selection(
        fetched_count=len(books),
        filtered_count=len(filtered),
        shortlist=shortlist,
        unknown_pages=unknown_pages,
        criteria=criteria,
        unknown_formats=unknown_formats,
        notes=[_undated_note(undated_sequels)] if undated_sequels else [],
        not_out_yet=not_out_yet,
        series_standing={
            b.book_id: standings[b.book_id] for b in shortlist if b.book_id in standings
        },
    )
    if progress is not None:
        out_of_order = [b for b in scored if _is_out_of_order(b, progress)]
        selection.series_out_of_order = {
            b.book_id for b in shortlist if _is_out_of_order(b, progress)
        }
        selection.series_redirects = _series_redirects(books, out_of_order, progress)
    return selection
