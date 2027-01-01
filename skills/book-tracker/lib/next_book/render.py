"""Render a selection as well-formed Markdown for the agent to present.

Sources never pass their credentials to this module, so none can leak into a report.
"""

from __future__ import annotations

import re

from ..model import NormalizedBook
from .criteria import Criteria, Selection, SeriesRedirect, SeriesStanding

_ROLES = ("Best match", "Strong alternative", "Wildcard")
_MAX_MOODS = 5
_MAX_REDIRECTS = 5


def _role(index: int, wildcard: bool = True) -> str:
    roles = _ROLES if wildcard else _ROLES[:2]
    return roles[index] if index < len(roles) else f"Option {index + 1}"


def _fmt_pos(pos: float | None) -> str:
    """Series position as ``#3`` (whole) or ``#3.5`` (novella), not ``#3.0``."""
    if pos is None:
        return "#?"
    return f"#{int(pos)}" if pos == int(pos) else f"#{pos}"


def _rating(book: NormalizedBook) -> str:
    if book.average_rating is None:
        return "avg rating n/a"
    n = book.ratings_count
    count = f" from {n} rating{'' if n == 1 else 's'}" if n else ""
    return f"avg rating {book.average_rating:.2f}{count}"


def _standing_line(standing: SeriesStanding) -> str:
    count = f"{standing.books_read} book{'' if standing.books_read == 1 else 's'}"
    through = _fmt_pos(standing.read_through)
    if standing.last_finished is not None:
        when = f"finished {through} on {standing.last_finished.date().isoformat()}"
    else:
        when = f"read through {through}"
    return f"- you've read {count} in {standing.series} ({when})"


def _line(
    book: NormalizedBook, out_of_order: bool, standing: SeriesStanding | None = None
) -> list[str]:
    pages = f"{book.pages}p" if book.pages is not None else "pages unknown"
    added = book.date_added.date().isoformat() if book.date_added else "date unknown"
    shelves = ", ".join(book.shelves) if book.shelves else "—"
    parts = [
        f"- {_rating(book)} · {pages} · added {added}",
        f"- shelves: {shelves}",
    ]
    if book.moods:
        parts.append(f"- moods: {', '.join(book.moods[:_MAX_MOODS])}")
    if book.series:
        parts.append(f"- series: {book.series} ({_fmt_pos(book.series_position)})")
    if standing is not None:
        parts.append(_standing_line(standing))
    if out_of_order:
        parts.append("- ⚠ out of series order — see **Series order** below")
    if book.url:
        parts.append(f"- {book.url}")
    return parts


def _redirect_line(redirect: SeriesRedirect) -> str:
    nxt = redirect.next_on_shelf
    if redirect.read_max is not None:
        progress = f"you've read through {_fmt_pos(redirect.read_max)}"
    else:
        progress = "you haven't started this series"
    if nxt is None:
        return (
            f"- **{redirect.series}** — {progress}; the next entries aren't on your to-read shelf."
        )
    return (
        f"- **{redirect.series}** — {progress}; read **{nxt.title}** "
        f"({_fmt_pos(redirect.next_position)}) next _(on your to-read shelf)_."
    )


def _sequel_scope(c: Criteria) -> str:
    scope = "Only the next unread book in series you've started"
    after = c.read_after.date().isoformat() if c.read_after else None
    before = c.read_before.date().isoformat() if c.read_before else None
    if after and before:
        return f"{scope}, where you finished the book before it between {after} and {before}."
    if after:
        return f"{scope}, where you finished the book before it on or after {after}."
    if before:
        return f"{scope}, where you finished the book before it on or before {before}."
    return f"{scope}."


def _release(book: NormalizedBook) -> str:
    if book.release_date is not None:
        return book.release_date.isoformat()
    return f"in {book.published}"


def _coverage(selection: Selection) -> str:
    return (
        f"Fetched {selection.fetched_count} from the shelf; "
        f"{selection.filtered_count} matched the criteria; "
        f"showing {len(selection.shortlist)}."
    )


def _shortlist(selection: Selection, level: str) -> list[str]:
    lines: list[str] = []
    wildcard = selection.criteria.prefer != "most-read"
    for i, book in enumerate(selection.shortlist):
        role = _role(i, wildcard)
        lines.append(f"{level} {i + 1}. {book.title} — {book.author}  _({role})_")
        lines.extend(
            _line(
                book,
                book.book_id in selection.series_out_of_order,
                selection.series_standing.get(book.book_id),
            )
        )
        lines.append("")
    return lines


def _enrichment(title: str, intro: str, books: list[NormalizedBook]) -> list[str]:
    lines = [f"## {title}", "", intro, ""]
    for book in books:
        isbn = f" · ISBN {book.isbn}" if book.isbn else ""
        lines.append(f"- {book.title} — {book.author}{isbn}")
    lines.append("")
    return lines


def render(selection: Selection, source_label: str) -> str:
    c = selection.criteria
    lines: list[str] = [f"# Next-book candidates ({source_label})", ""]
    lines.append(_coverage(selection))
    if c.prefer == "most-read":
        lines.append("Preference: **most-read** (sequels to the series you've read most first).")
    elif c.prefer != "none":
        lines.append(f"Preference: **{c.prefer}** (shelf age weighted).")
    if c.prefer_short:
        lines.append("Shorter books are favored.")
    if c.sequels:
        lines.append(_sequel_scope(c))
    lines.append("")
    for note in selection.notes:
        lines.append(f"> {note}")
        lines.append("")

    if selection.shortlist:
        lines.append("## Shortlist")
        lines.append("")
        lines.extend(_shortlist(selection, "###"))
    else:
        lines.append(
            "_No shelf book matched. Consider relaxing a filter or looking beyond the shelf._"
        )
        lines.append("")

    if selection.series_redirects:
        lines.append("## Series order")
        lines.append("")
        lines.append(
            "These matched your request but come later in a series than your read shelf "
            "shows you've reached, so they were pushed down the ranking. Start from the "
            "book named instead:"
        )
        lines.append("")
        for redirect in selection.series_redirects[:_MAX_REDIRECTS]:
            lines.append(_redirect_line(redirect))
        if (hidden := len(selection.series_redirects) - _MAX_REDIRECTS) > 0:
            lines.append(f"- …and {hidden} more series (see `--json` for all).")
        lines.append("")

    if selection.not_out_yet:
        lines.append("## Not out yet")
        lines.append("")
        lines.append("These match your request but haven't been released, so they're left out:")
        lines.append("")
        for book in selection.not_out_yet:
            lines.append(f"- {book.title} — {book.author} · comes out {_release(book)}")
        lines.append("")

    if selection.unknown_pages:
        lines.extend(
            _enrichment(
                "Needs enrichment (page count unknown)",
                "A page filter was set, but these otherwise-matching books have no page "
                "count in the source. Look them up (Open Library by ISBN, then web) before "
                "excluding them:",
                selection.unknown_pages,
            )
        )

    if selection.unknown_formats:
        lines.extend(
            _enrichment(
                "Needs enrichment (format/availability unknown)",
                "A format filter was set, but nothing in the source settles the format of "
                "these otherwise-matching books: no format tag of yours, and no matching "
                "shelved edition. Look them up (Open Library by ISBN, then web) to confirm "
                "a digital vs physical edition exists, and label the result as enrichment "
                "— an edition existing is not proof you can access it:",
                selection.unknown_formats,
            )
        )

    return "\n".join(lines).rstrip() + "\n"


def _match_key(book: NormalizedBook) -> str:
    title = re.sub(r"\s*\([^)]*#[^)]*\)\s*$", "", book.title).split(":")[0]
    return re.sub(r"[^a-z0-9]", "", f"{title}|{book.author}".lower())


def render_compare(results: list[tuple[str, Selection]]) -> str:
    """Each source's shortlist side by side, led by the books every source picked."""
    labels = " vs ".join(label for label, _ in results)
    lines: list[str] = [f"# Next-book candidates: {labels}", ""]

    keys = [{_match_key(b) for b in sel.shortlist} for _, sel in results]
    common = set.intersection(*keys) if keys else set()
    lines.append("## Picked by both")
    lines.append("")
    both = [b for b in results[0][1].shortlist if _match_key(b) in common] if results else []
    if both:
        lines.extend(f"- {b.title} — {b.author}" for b in both)
    else:
        lines.append("_No book made every shortlist._")
    lines.append("")

    for label, selection in results:
        lines.append(f"## {label}")
        lines.append("")
        lines.append(_coverage(selection))
        lines.append("")
        for note in selection.notes:
            lines.append(f"> {note}")
            lines.append("")
        if selection.shortlist:
            lines.extend(_shortlist(selection, "###"))
        else:
            lines.append("_No shelf book matched._")
            lines.append("")

    lines.append(
        "_Series-order and enrichment details are left out of the comparison; run one "
        "source on its own to see them._"
    )
    return "\n".join(lines).rstrip() + "\n"
