"""Read the reader's shelves from the Hardcover GraphQL API (beta).

The token travels only in the Authorization header; no message raised here includes it.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime

from ..model import NormalizedBook, normalize_tag
from . import HARDCOVER, ConfigError, Library, SourceError

API_URL = "https://api.hardcover.app/v1/graphql"
USER_AGENT = "book-tracker-skill"
BOOK_URL = "https://hardcover.app/books/{}"
WANT_TO_READ = 1
READ = 3
# The API silently caps list fields at 1,000 rows, so shelves are paged well below that.
PAGE_SIZE = 500
TIMEOUT_SECONDS = 30
READING_FORMATS = {1: "print", 2: "audiobook", 4: "ebook"}
NEW_TOKEN_URL = "https://hardcover.app/account/api/keys/new"
READ_SCOPES = ("read:me:content", "read:library", "read:lists", "read:catalog")
SCOPE_NAMES = {
    "read:me:content": "identify your account",
    "read:library": "read your library",
    "read:lists": "read your lists",
    "read:catalog": "read book details",
    "read:catalog:data": "read book details",
}

Poster = Callable[[bytes, dict[str, str]], bytes]

ME_QUERY = "query { me { id } }"
SHELF_QUERY = """
query ($uid: Int!, $status: Int!, $limit: Int!, $offset: Int!) {
  user_books(
    where: {user_id: {_eq: $uid}, status_id: {_eq: $status}}
    order_by: {id: asc}
    limit: $limit
    offset: $offset
  ) {
    date_added
    last_read_date
    rating
    owned
    book {
      id
      slug
      title
      pages
      rating
      ratings_count
      release_date
      release_year
      cached_tags
      contributions(limit: 3) { contribution author { name } }
      book_series { position featured series { name } }
    }
    edition { isbn_13 isbn_10 pages edition_format reading_format_id }
  }
}
"""
LISTS_QUERY = """
query ($uid: Int!) {
  lists(where: {user_id: {_eq: $uid}}) { name list_books { book_id } }
}
"""


def _post(body: bytes, headers: dict[str, str]) -> bytes:
    request = urllib.request.Request(API_URL, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


def token_link(scopes: tuple[str, ...] = READ_SCOPES) -> str:
    """Hardcover's new-token form with the given permissions already ticked."""
    return f"{NEW_TOKEN_URL}?scope={'+'.join(dict.fromkeys(scopes))}"


def _error_body(exc: urllib.error.HTTPError) -> dict:
    try:
        body = json.loads(exc.read() or b"{}")
    except (OSError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def _http_error(exc: urllib.error.HTTPError) -> SourceError:
    body = _error_body(exc)
    if exc.code == 401:
        return ConfigError(
            "Hardcover rejected the token in $HARDCOVER_TOKEN. It may have expired "
            "or been reset; create a new one in Hardcover's account settings."
        )
    if exc.code == 403 and body.get("error") == "insufficient_scope":
        scope = body.get("scope") or ""
        missing = scope.split() if isinstance(scope, str) else [str(s) for s in scope]
        needs = ", ".join(dict.fromkeys(SCOPE_NAMES.get(s, s) for s in missing))
        return ConfigError(
            f"The token in $HARDCOVER_TOKEN doesn't allow book-tracker to {needs or 'do this'}. "
            f"Create a token with the permissions it needs: {token_link((*READ_SCOPES, *missing))}"
        )
    if exc.code == 429:
        return SourceError("Hardcover is limiting requests right now; try again in a minute.")
    if exc.code == 403:
        reason = body.get("error_description") or body.get("message") or body.get("error")
        return SourceError(f"Hardcover refused the request{f': {reason}' if reason else '.'}")
    return SourceError(f"Hardcover returned HTTP {exc.code}.")


class _Client:
    def __init__(self, token: str, post: Poster) -> None:
        token = token.strip()
        if token.lower().startswith("bearer "):
            token = token[len("bearer ") :].strip()
        self._headers = {
            "content-type": "application/json",
            "user-agent": USER_AGENT,
            "authorization": f"Bearer {token}",
        }
        self._post = post

    def query(self, query: str, variables: dict[str, object] | None = None) -> dict:
        body = json.dumps({"query": query, "variables": variables or {}}).encode()
        try:
            raw = self._post(body, self._headers)
        except urllib.error.HTTPError as exc:
            raise _http_error(exc) from None
        except OSError:
            raise SourceError("Could not reach the Hardcover API.") from None
        try:
            payload = json.loads(raw)
        except ValueError:
            raise SourceError("Hardcover sent a response that isn't JSON.") from None
        if payload.get("errors"):
            message = payload["errors"][0].get("message", "unknown error")
            raise SourceError(f"Hardcover API error: {message}")
        return payload.get("data") or {}


def _shelf(client: _Client, uid: int, status: int) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        variables = {"uid": uid, "status": status, "limit": PAGE_SIZE, "offset": offset}
        batch = client.query(SHELF_QUERY, variables).get("user_books") or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            return rows
        offset += PAGE_SIZE


def _lists_by_book(client: _Client, uid: int) -> dict[int, list[str]]:
    by_book: dict[int, list[str]] = {}
    for entry in client.query(LISTS_QUERY, {"uid": uid}).get("lists") or []:
        for member in entry.get("list_books") or []:
            by_book.setdefault(member.get("book_id"), []).append(entry.get("name") or "")
    return by_book


def _series(book: dict) -> tuple[str | None, float | None, list[tuple[str, float]]]:
    """Primary series (featured if it has a position), plus every other positioned one."""
    entries = [
        (entry["series"]["name"], float(entry["position"]), bool(entry.get("featured")))
        for entry in book.get("book_series") or []
        if entry.get("position") is not None and (entry.get("series") or {}).get("name")
    ]
    if not entries:
        return None, None, []
    name, position, _ = next((e for e in entries if e[2]), entries[0])
    others = [(n, p) for n, p, _ in entries if (n, p) != (name, position)]
    return name, position, others


def _tags(book: dict, category: str) -> list[str]:
    cached = book.get("cached_tags") or {}
    return [t["tag"] for t in cached.get(category) or [] if t.get("tag")]


def _same_person(a: str, b: str) -> bool:
    """Same surname and first initial: one author under two catalog records."""
    a_parts, b_parts = a.split(), b.split()
    return a_parts[-1].lower() == b_parts[-1].lower() and a[0].lower() == b[0].lower()


def _author(book: dict) -> str:
    contributions = [
        c for c in book.get("contributions") or [] if (c.get("author") or {}).get("name")
    ]
    authors = [c for c in contributions if c.get("contribution") in (None, "", "Author")]
    names: list[str] = []
    for contribution in authors or contributions[:1]:
        name = " ".join(contribution["author"]["name"].split())
        if name and not any(_same_person(name, kept) for kept in names):
            names.append(name)
    return ", ".join(names)


def _date_or_none(value: str | None) -> datetime | None:
    try:
        return datetime.strptime(value or "", "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None


def book_from_row(row: dict, lists_by_book: dict[int, list[str]]) -> NormalizedBook:
    book = row.get("book") or {}
    edition = row.get("edition") or {}
    series, position, others = _series(book)
    shelves = [name for name in lists_by_book.get(book.get("id"), []) if name]
    if row.get("owned") and "owned" not in {normalize_tag(s) for s in shelves}:
        shelves.append("owned")
    formats = [label] if (label := (edition.get("edition_format") or "").strip()) else []
    if reading := READING_FORMATS.get(edition.get("reading_format_id")):
        formats.append(reading)
    slug = book.get("slug") or ""
    rating = book.get("rating")
    released = _date_or_none(book.get("release_date"))
    return NormalizedBook(
        book_id="" if book.get("id") is None else str(book["id"]),
        title=(book.get("title") or "").strip(),
        author=_author(book),
        source=HARDCOVER,
        isbn=edition.get("isbn_13") or edition.get("isbn_10") or "",
        pages=book.get("pages") or edition.get("pages") or None,
        published=book.get("release_year") or None,
        average_rating=float(rating) if rating else None,
        ratings_count=book.get("ratings_count"),
        date_added=_date_or_none(row.get("date_added")),
        my_rating=float(row.get("rating") or 0),
        shelves=shelves,
        url=BOOK_URL.format(slug) if slug else "",
        series=series,
        series_position=position,
        other_series=others,
        edition_formats=formats,
        genres=_tags(book, "Genre"),
        moods=_tags(book, "Mood"),
        release_date=released.date() if released else None,
        date_read=_date_or_none(row.get("last_read_date")),
    )


def fetch_library(token: str, include_read: bool = True, post: Poster = _post) -> Library:
    """Want to Read, and optionally Read, with the reader's lists as shelf tags."""
    client = _Client(token, post)
    me = client.query(ME_QUERY).get("me") or []
    if not me:
        raise ConfigError("The token in $HARDCOVER_TOKEN isn't linked to a Hardcover account.")
    uid = me[0]["id"]
    lists_by_book = _lists_by_book(client, uid)
    to_read = [book_from_row(r, lists_by_book) for r in _shelf(client, uid, WANT_TO_READ)]
    read: list[NormalizedBook] | None = None
    warnings: list[str] = []
    if include_read:
        try:
            read = [book_from_row(r, lists_by_book) for r in _shelf(client, uid, READ)]
        except SourceError as exc:
            warnings.append(f"{exc} Could not read your Read shelf; series-order check skipped.")
    return Library(
        source=HARDCOVER,
        to_read=to_read,
        read=read,
        has_community_ratings=True,
        warnings=warnings,
    )
