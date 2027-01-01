from __future__ import annotations

import io
import json
import urllib.error

import pytest

TOKEN = "test-token-not-real"


def _user_book(book_id, title, **overrides):
    row = {
        "date_added": "2019-03-01",
        "rating": None,
        "owned": False,
        "book": {
            "id": book_id,
            "slug": f"book-{book_id}",
            "title": title,
            "pages": 250,
            "rating": 4.25,
            "ratings_count": 80,
            "release_year": 2001,
            "cached_tags": {
                "Genre": [{"tag": "Science Fiction"}],
                "Mood": [{"tag": "dark"}, {"tag": "tense"}],
            },
            "contributions": [
                {"contribution": None, "author": {"name": "Ann Author"}},
                {"contribution": "Illustrator", "author": {"name": "Ivy Artist"}},
            ],
            "book_series": [],
        },
        "edition": {
            "isbn_13": "9780000000011",
            "isbn_10": None,
            "pages": None,
            "edition_format": "Kindle Edition",
            "reading_format_id": 4,
        },
    }
    for key, value in overrides.items():
        if key in row["book"]:
            row["book"][key] = value
        else:
            row[key] = value
    return row


class FakeApi:
    """Answers the source's queries from in-memory shelves and records each request."""

    def __init__(self, want=(), read=(), lists=(), me=({"id": 7},)):
        self.shelves = {1: list(want), 3: list(read)}
        self.lists = list(lists)
        self.me = list(me)
        self.requests: list[dict] = []
        self.headers: list[dict[str, str]] = []
        self.fail_status: int | None = None

    def __call__(self, body: bytes, headers: dict[str, str]) -> bytes:
        payload = json.loads(body)
        self.requests.append(payload)
        self.headers.append(headers)
        query, variables = payload["query"], payload["variables"]
        if "me {" in query:
            return json.dumps({"data": {"me": self.me}}).encode()
        if "lists(" in query:
            return json.dumps({"data": {"lists": self.lists}}).encode()
        status = variables["status"]
        if status == self.fail_status:
            raise TimeoutError("read timed out")
        start, limit = variables["offset"], variables["limit"]
        rows = self.shelves[status][start : start + limit]
        return json.dumps({"data": {"user_books": rows}}).encode()


class TestFetchLibrary:
    def test_maps_fields(self, hardcover) -> None:
        api = FakeApi(want=[_user_book(11, "Far Stars")])
        library = hardcover.fetch_library(TOKEN, post=api)
        book = library.to_read[0]
        assert library.source == "hardcover" and library.has_community_ratings
        assert book.book_id == "11"
        assert book.author == "Ann Author"  # illustrators left out
        assert book.isbn == "9780000000011"
        assert (book.pages, book.published) == (250, 2001)
        assert (book.average_rating, book.ratings_count) == (4.25, 80)
        assert book.date_added.year == 2019 and book.date_added.tzinfo is not None
        assert book.genres == ["Science Fiction"]
        assert book.moods == ["dark", "tense"]
        assert book.edition_formats == ["Kindle Edition", "ebook"]
        assert book.url == "https://hardcover.app/books/book-11"

    def test_release_and_read_dates(self, hardcover) -> None:
        upcoming = _user_book(11, "Soon")
        upcoming["book"]["release_date"] = "2027-06-15"
        finished = _user_book(12, "Done", last_read_date="2026-12-04")
        api = FakeApi(want=[upcoming], read=[finished])
        library = hardcover.fetch_library(TOKEN, post=api)
        assert library.to_read[0].release_date.isoformat() == "2027-06-15"
        assert library.read[0].date_read.date().isoformat() == "2026-12-04"
        assert library.to_read[0].date_read is None

    def test_author_records_for_one_person_collapse(self, hardcover) -> None:
        contributions = [
            {"contribution": None, "author": {"name": "K.D.  Writer"}},
            {"contribution": None, "author": {"name": "Kurt Writer"}},
            {"contribution": "Author", "author": {"name": "Bo  Partner"}},
        ]
        api = FakeApi(want=[_user_book(11, "Duo", contributions=contributions)])
        book = hardcover.fetch_library(TOKEN, post=api).to_read[0]
        assert book.author == "K.D. Writer, Bo Partner"

    def test_lists_become_shelves_and_owned_field_adds_owned(self, hardcover) -> None:
        api = FakeApi(
            want=[_user_book(11, "Far Stars", owned=True), _user_book(12, "Near Stars")],
            lists=[
                {"name": "Fantasy", "list_books": [{"book_id": 12}]},
                {"name": "Owned", "list_books": [{"book_id": 12}]},
            ],
        )
        books = {b.book_id: b for b in hardcover.fetch_library(TOKEN, post=api).to_read}
        assert books["11"].shelves == ["owned"]
        assert books["12"].shelves == ["Fantasy", "Owned"]  # no duplicate owned tag

    def test_featured_series_is_primary_and_others_kept(self, hardcover) -> None:
        series = [
            {"position": 2, "featured": False, "series": {"name": "Cycle (3 volume)"}},
            {"position": 4, "featured": True, "series": {"name": "Cycle (8 volume)"}},
            {"position": None, "featured": False, "series": {"name": "Unnumbered"}},
        ]
        api = FakeApi(want=[_user_book(11, "The Middle", book_series=series)])
        book = hardcover.fetch_library(TOKEN, post=api).to_read[0]
        assert (book.series, book.series_position) == ("Cycle (8 volume)", 4.0)
        assert book.other_series == [("Cycle (3 volume)", 2.0)]

    def test_featured_without_position_falls_back(self, hardcover) -> None:
        series = [
            {"position": None, "featured": True, "series": {"name": "World"}},
            {"position": 3, "featured": False, "series": {"name": "Arc"}},
        ]
        api = FakeApi(want=[_user_book(11, "Third", book_series=series)])
        book = hardcover.fetch_library(TOKEN, post=api).to_read[0]
        assert (book.series, book.series_position) == ("Arc", 3.0)

    def test_unrated_book_has_no_average(self, hardcover) -> None:
        api = FakeApi(want=[_user_book(11, "New", rating=0, ratings_count=0)])
        assert hardcover.fetch_library(TOKEN, post=api).to_read[0].average_rating is None

    def test_pages_through_shelves(self, hardcover, monkeypatch) -> None:
        monkeypatch.setattr(hardcover, "PAGE_SIZE", 2)
        api = FakeApi(want=[_user_book(i, f"Book {i}") for i in range(5)])
        library = hardcover.fetch_library(TOKEN, include_read=False, post=api)
        assert [b.book_id for b in library.to_read] == ["0", "1", "2", "3", "4"]
        offsets = [r["variables"]["offset"] for r in api.requests if "offset" in r["variables"]]
        assert offsets == [0, 2, 4]

    def test_read_shelf_skipped_on_request(self, hardcover) -> None:
        api = FakeApi(want=[_user_book(11, "Far Stars")])
        library = hardcover.fetch_library(TOKEN, include_read=False, post=api)
        assert library.read is None
        assert all(r["variables"].get("status") != 3 for r in api.requests)

    def test_read_shelf_failure_degrades_to_warning(self, hardcover) -> None:
        api = FakeApi(want=[_user_book(11, "Far Stars")], read=[_user_book(1, "Old")])
        api.fail_status = 3
        library = hardcover.fetch_library(TOKEN, post=api)
        assert library.read is None
        assert len(library.to_read) == 1
        assert "series-order check skipped" in library.warnings[0]


class TestToken:
    def test_sent_as_bearer_header(self, hardcover) -> None:
        api = FakeApi()
        hardcover.fetch_library(TOKEN, post=api)
        assert api.headers[0]["authorization"] == f"Bearer {TOKEN}"

    def test_pasted_bearer_prefix_not_doubled(self, hardcover) -> None:
        api = FakeApi()
        hardcover.fetch_library(f"Bearer {TOKEN}", post=api)
        assert api.headers[0]["authorization"] == f"Bearer {TOKEN}"

    def test_token_never_in_request_body(self, hardcover) -> None:
        api = FakeApi(want=[_user_book(11, "Far Stars")])
        hardcover.fetch_library(TOKEN, post=api)
        assert all(TOKEN not in json.dumps(r) for r in api.requests)


class TestErrors:
    def _raise(self, exc):
        def post(_body, _headers):
            raise exc

        return post

    def test_rejected_token_is_config_error_without_token(self, hardcover, sources) -> None:
        err = urllib.error.HTTPError("https://api", 401, "Unauthorized", {}, io.BytesIO())
        with pytest.raises(sources.ConfigError, match="rejected the token") as info:
            hardcover.fetch_library(TOKEN, post=self._raise(err))
        assert TOKEN not in str(info.value)

    def _http(self, code, body):
        return urllib.error.HTTPError(
            "https://api", code, "Error", {}, io.BytesIO(json.dumps(body).encode())
        )

    def test_missing_scope_names_permission_and_link(self, hardcover, sources) -> None:
        err = self._http(403, {"error": "insufficient_scope", "scope": "read:lists"})
        with pytest.raises(sources.ConfigError, match="read your lists") as info:
            hardcover.fetch_library(TOKEN, post=self._raise(err))
        message = str(info.value)
        assert hardcover.token_link() in message
        assert TOKEN not in message

    def test_missing_write_scope_is_added_to_link(self, hardcover, sources) -> None:
        err = self._http(403, {"error": "insufficient_scope", "scope": ["write:lists"]})
        with pytest.raises(sources.ConfigError) as info:
            hardcover.fetch_library(TOKEN, post=self._raise(err))
        assert info.value.args[0].endswith("+read:catalog+write:lists")

    def test_other_forbidden_reports_reason(self, hardcover, sources) -> None:
        err = self._http(403, {"error": "unsupported_operation"})
        with pytest.raises(sources.SourceError, match="unsupported_operation") as info:
            hardcover.fetch_library(TOKEN, post=self._raise(err))
        assert not isinstance(info.value, sources.ConfigError)

    def test_rate_limited(self, hardcover, sources) -> None:
        err = self._http(429, {"error": "Too Many Requests"})
        with pytest.raises(sources.SourceError, match="try again in a minute"):
            hardcover.fetch_library(TOKEN, post=self._raise(err))

    def test_other_http_status(self, hardcover, sources) -> None:
        err = urllib.error.HTTPError("https://api", 503, "Unavailable", {}, io.BytesIO())
        with pytest.raises(sources.SourceError, match="HTTP 503"):
            hardcover.fetch_library(TOKEN, post=self._raise(err))

    def test_network_error(self, hardcover, sources) -> None:
        with pytest.raises(sources.SourceError, match="Could not reach"):
            hardcover.fetch_library(TOKEN, post=self._raise(TimeoutError("boom")))

    def test_graphql_error_message(self, hardcover, sources) -> None:
        def post(_body, _headers):
            return json.dumps({"errors": [{"message": "field 'x' not found"}]}).encode()

        with pytest.raises(sources.SourceError, match="field 'x' not found"):
            hardcover.fetch_library(TOKEN, post=post)

    def test_token_without_account(self, hardcover, sources) -> None:
        with pytest.raises(sources.ConfigError, match="isn't linked"):
            hardcover.fetch_library(TOKEN, post=FakeApi(me=()))
