from __future__ import annotations

from datetime import UTC, datetime


def _book(model, gid, title, pages, shelves):
    return model.NormalizedBook(
        book_id=gid,
        title=title,
        author="Author",
        isbn="9999",
        pages=pages,
        published=2000,
        average_rating=4.3,
        date_added=datetime(2019, 1, 1, tzinfo=UTC),
        my_rating=0,
        shelves=shelves,
        url="https://www.goodreads.com/book/show/1",
    )


def _selection(criteria, model, shortlist, unknown):
    return criteria.Selection(
        fetched_count=298,
        filtered_count=len(shortlist),
        shortlist=shortlist,
        unknown_pages=unknown,
        criteria=criteria.Criteria(max_pages=300, prefer="neglected"),
    )


class TestRender:
    def test_shortlist_and_coverage(self, render, criteria, model) -> None:
        books = [_book(model, "1", "First Book", 200, ["science-fiction"])]
        out = render.render(_selection(criteria, model, books, []), "Goodreads export")
        assert "# Next-book candidates (Goodreads export)" in out
        assert "Fetched 298" in out
        assert "First Book" in out
        assert "Best match" in out
        assert "**neglected**" in out

    def test_needs_enrichment_section(self, render, criteria, model) -> None:
        shortlist = [_book(model, "1", "First Book", 200, ["science-fiction"])]
        unknown = [_book(model, "2", "No Page Count", None, ["fantasy"])]
        out = render.render(_selection(criteria, model, shortlist, unknown), "Goodreads export")
        assert "Needs enrichment" in out
        assert "No Page Count" in out

    def test_needs_format_enrichment_section(self, render, criteria, model) -> None:
        shortlist = [_book(model, "1", "First Book", 200, ["science-fiction", "kindle"])]
        selection = criteria.Selection(
            fetched_count=298,
            filtered_count=1,
            shortlist=shortlist,
            unknown_pages=[],
            criteria=criteria.Criteria(format_tokens={"digital"}),
            unknown_formats=[_book(model, "2", "Untagged Format", 180, ["science-fiction"])],
        )
        out = render.render(selection, "Goodreads export")
        assert "format/availability unknown" in out
        assert "Untagged Format" in out
        assert "Open Library" in out

    def test_empty_shortlist_message(self, render, criteria, model) -> None:
        out = render.render(_selection(criteria, model, [], []), "Goodreads export")
        assert "No shelf book matched" in out

    def test_output_is_newline_terminated(self, render, criteria, model) -> None:
        books = [_book(model, "1", "First Book", 200, ["science-fiction"])]
        out = render.render(_selection(criteria, model, books, []), "Goodreads export")
        assert out.endswith("\n")


def _series_book(model, gid, title, series, pos):
    return model.NormalizedBook(
        book_id=gid,
        title=title,
        author="Author",
        isbn="9999",
        pages=200,
        published=2000,
        average_rating=4.3,
        date_added=datetime(2019, 1, 1, tzinfo=UTC),
        my_rating=0,
        shelves=["fantasy"],
        url="https://www.goodreads.com/book/show/1",
        series=series,
        series_position=float(pos),
    )


class TestSeriesRender:
    def test_shortlist_shows_series_and_out_of_order_flag(self, render, criteria, model) -> None:
        book = _series_book(
            model, "b5", "Carl 5 (Dungeon Crawler Carl, #5)", "Dungeon Crawler Carl", 5
        )
        selection = criteria.Selection(
            fetched_count=10,
            filtered_count=1,
            shortlist=[book],
            unknown_pages=[],
            criteria=criteria.Criteria(),
            series_out_of_order={"b5"},
        )
        out = render.render(selection, "Goodreads export")
        assert "series: Dungeon Crawler Carl (#5)" in out
        assert "out of series order" in out

    def test_series_order_section_with_redirect(self, render, criteria, model) -> None:
        nxt = _series_book(
            model, "b3", "The Cookbook (Dungeon Crawler Carl, #3)", "Dungeon Crawler Carl", 3
        )
        selection = criteria.Selection(
            fetched_count=10,
            filtered_count=0,
            shortlist=[],
            unknown_pages=[],
            criteria=criteria.Criteria(),
            series_redirects=[
                criteria.SeriesRedirect(
                    series="Dungeon Crawler Carl",
                    read_max=2.0,
                    next_on_shelf=nxt,
                    next_position=3.0,
                )
            ],
        )
        out = render.render(selection, "Goodreads export")
        assert "## Series order" in out
        assert "read through #2" in out
        assert "The Cookbook (Dungeon Crawler Carl, #3)" in out
        assert "(#3)" in out

    def test_series_order_section_unstarted_without_shelf_entry(
        self, render, criteria, model
    ) -> None:
        selection = criteria.Selection(
            fetched_count=10,
            filtered_count=0,
            shortlist=[],
            unknown_pages=[],
            criteria=criteria.Criteria(),
            series_redirects=[
                criteria.SeriesRedirect(series="Curse Bearer", read_max=None, next_on_shelf=None)
            ],
        )
        out = render.render(selection, "Goodreads export")
        assert "haven't started this series" in out
        assert "aren't on your to-read shelf" in out

    def test_no_series_section_when_empty(self, render, criteria, model) -> None:
        books = [_book(model, "1", "First Book", 200, ["science-fiction"])]
        out = render.render(_selection(criteria, model, books, []), "Goodreads export")
        assert "Series order" not in out


class TestSourceDetails:
    def test_heading_names_the_source(self, render, criteria, model) -> None:
        out = render.render(_selection(criteria, model, [], []), "Hardcover")
        assert out.startswith("# Next-book candidates (Hardcover)")

    def test_notes_are_shown(self, render, criteria, model) -> None:
        selection = _selection(criteria, model, [], [])
        selection.notes = ["The rating filter was skipped."]
        assert "> The rating filter was skipped." in render.render(selection, "Goodreads export")

    def test_moods_and_ratings_count(self, render, criteria, model) -> None:
        book = _book(model, "1", "Moody", 200, ["fantasy"])
        book.moods = ["dark", "tense"]
        book.ratings_count = 84
        out = render.render(_selection(criteria, model, [book], []), "Hardcover")
        assert "moods: dark, tense" in out
        assert "avg rating 4.30 from 84 ratings" in out

    def test_single_rating_is_singular(self, render, criteria, model) -> None:
        book = _book(model, "1", "Lonely", 200, ["fantasy"])
        book.ratings_count = 1
        out = render.render(_selection(criteria, model, [book], []), "Hardcover")
        assert "avg rating 4.30 from 1 rating ·" in out

    def test_series_order_section_is_capped(self, render, criteria, model) -> None:
        selection = _selection(criteria, model, [], [])
        selection.series_redirects = [
            criteria.SeriesRedirect(series=f"Series {i}", read_max=None, next_on_shelf=None)
            for i in range(7)
        ]
        out = render.render(selection, "Hardcover")
        assert "**Series 4**" in out and "**Series 5**" not in out
        assert "…and 2 more series" in out


class TestCompare:
    def test_picked_by_both_and_each_source(self, render, criteria, model) -> None:
        shared_hc = _book(model, "h1", "Shared Book", 200, ["fantasy"])
        shared_gr = _book(model, "g1", "Shared Book (Saga, #1)", 200, ["fantasy"])
        only_gr = _book(model, "g2", "Only Goodreads", 200, ["fantasy"])
        results = [
            ("Hardcover", _selection(criteria, model, [shared_hc], [])),
            ("Goodreads export", _selection(criteria, model, [shared_gr, only_gr], [])),
        ]
        out = render.render_compare(results)
        both = out.split("## Picked by both")[1].split("## Hardcover")[0]
        assert "Shared Book" in both and "Only Goodreads" not in both
        assert "## Hardcover" in out and "## Goodreads export" in out

    def test_no_overlap_message(self, render, criteria, model) -> None:
        results = [
            ("Hardcover", _selection(criteria, model, [_book(model, "a", "A", 1, [])], [])),
            ("Goodreads export", _selection(criteria, model, [_book(model, "b", "B", 1, [])], [])),
        ]
        assert "No book made every shortlist" in render.render_compare(results)


class TestNewSections:
    def test_not_out_yet_section(self, render, criteria, model) -> None:
        from datetime import date

        soon = _book(model, "1", "Soon", 200, ["fantasy"])
        soon.release_date = date(2027, 6, 15)
        year_only = _book(model, "2", "Someday", 200, ["fantasy"])
        year_only.published = 2028
        selection = _selection(criteria, model, [], [])
        selection.not_out_yet = [soon, year_only]
        out = render.render(selection, "Hardcover")
        assert "## Not out yet" in out
        assert "- Soon — Author · comes out 2027-06-15" in out
        assert "- Someday — Author · comes out in 2028" in out

    def test_sequel_scope_and_short_preference(self, render, criteria, model) -> None:
        selection = _selection(criteria, model, [], [])
        selection.criteria = criteria.Criteria(
            sequels=True,
            prefer_short=True,
            read_after=datetime(2026, 1, 1, tzinfo=UTC),
            read_before=datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
        )
        out = render.render(selection, "Hardcover")
        assert "Shorter books are favored." in out
        assert "finished the book before it between 2026-01-01 and 2026-12-31." in out


class TestSeriesStanding:
    def test_standing_line_with_and_without_a_date(self, render, criteria, model) -> None:
        dated = _book(model, "1", "Seventh", 200, ["mystery"])
        undated = _book(model, "2", "Second", 200, ["mystery"])
        selection = _selection(criteria, model, [dated, undated], [])
        selection.series_standing = {
            "1": criteria.SeriesStanding("Saga", 6, 6.0, datetime(2024, 12, 14, tzinfo=UTC)),
            "2": criteria.SeriesStanding("Duo", 1, 1.0, None),
        }
        out = render.render(selection, "Hardcover")
        assert "- you've read 6 books in Saga (finished #6 on 2024-12-14)" in out
        assert "- you've read 1 book in Duo (read through #1)" in out

    def test_most_read_preference_line(self, render, criteria, model) -> None:
        selection = _selection(criteria, model, [], [])
        selection.criteria = criteria.Criteria(prefer="most-read")
        out = render.render(selection, "Hardcover")
        assert "Preference: **most-read** (sequels to the series you've read most first)." in out

    def test_most_read_labels_the_third_pick_plainly(self, render, criteria, model) -> None:
        books = [_book(model, str(i), f"Book {i}", 200, ["mystery"]) for i in range(3)]
        selection = _selection(criteria, model, books, [])
        selection.criteria = criteria.Criteria(prefer="most-read")
        out = render.render(selection, "Hardcover")
        assert "_(Option 3)_" in out and "Wildcard" not in out
