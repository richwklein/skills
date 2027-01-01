from __future__ import annotations

import pytest


def _books(goodreads, export_path):
    library = goodreads.read_export(export_path)
    return library, {b.book_id: b for b in library.to_read}


class TestReadExport:
    def test_splits_to_read_and_read_shelves(self, goodreads, export_path) -> None:
        library, books = _books(goodreads, export_path)
        assert set(books) == {"101", "301", "201", "505"}  # currently-reading left out
        assert [b.book_id for b in library.read] == ["100"]
        assert library.source == "goodreads"
        assert library.has_community_ratings is False

    def test_fields(self, goodreads, export_path) -> None:
        _, books = _books(goodreads, export_path)
        sf = books["101"]
        assert sf.title == "A Short SF"
        assert sf.author == "Ann Author"
        assert sf.isbn == "9780000000011"  # Excel formula quoting stripped
        assert sf.pages == 250
        assert sf.published == 2001  # original publication year wins
        assert sf.date_added.year == 2019 and sf.date_added.tzinfo is not None
        assert sf.shelves == ["science-fiction"]  # exclusive shelf stripped
        assert sf.edition_formats == ["Kindle Edition"]
        assert sf.average_rating is None
        assert sf.url == "https://www.goodreads.com/book/show/101"

    def test_author_whitespace_collapsed(self, goodreads) -> None:
        row = {
            "Book Id": "9",
            "Title": "Hungry",
            "Author": " Jo  Hill ",
            "Exclusive Shelf": "to-read",
        }
        assert goodreads.book_from_row(row).author == "Jo Hill"

    def test_date_read_on_read_shelf(self, goodreads, export_path) -> None:
        library, books = _books(goodreads, export_path)
        assert library.read[0].date_read.date().isoformat() == "2021-05-02"
        assert books["101"].date_read is None

    def test_isbn_falls_back_to_isbn10(self, goodreads, export_path) -> None:
        _, books = _books(goodreads, export_path)
        assert books["301"].isbn == "0000000029"

    def test_zero_pages_and_year_are_unknown(self, goodreads, export_path) -> None:
        _, books = _books(goodreads, export_path)
        assert books["505"].pages is None
        assert books["505"].published == 1999  # falls back to Year Published

    def test_unknown_binding_is_no_format(self, goodreads, export_path) -> None:
        _, books = _books(goodreads, export_path)
        assert books["505"].edition_formats == []

    def test_owned_copies_adds_owned_tag(self, goodreads, export_path) -> None:
        _, books = _books(goodreads, export_path)
        assert "owned" in books["201"].shelves
        assert "owned" not in books["301"].shelves

    def test_series_from_title_marker(self, goodreads, export_path) -> None:
        library, books = _books(goodreads, export_path)
        assert (books["301"].series, books["301"].series_position) == ("Swordheart", 3.0)
        assert library.read[0].my_rating == 4.0

    def test_read_shelf_skipped_on_request(self, goodreads, export_path) -> None:
        assert goodreads.read_export(export_path, include_read=False).read is None


class TestExportErrors:
    def test_missing_file(self, goodreads, sources, tmp_path) -> None:
        with pytest.raises(sources.ConfigError, match="not found: nope.csv"):
            goodreads.read_export(tmp_path / "nope.csv")

    def test_not_an_export(self, goodreads, sources, tmp_path) -> None:
        other = tmp_path / "other.csv"
        other.write_text("Name,Value\na,1\n", encoding="utf-8")
        with pytest.raises(sources.ConfigError, match="doesn't look like a Goodreads"):
            goodreads.read_export(other)
