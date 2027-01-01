from __future__ import annotations

from datetime import UTC, datetime

NOW = datetime(2026, 8, 29, tzinfo=UTC)


def _mk(model, gid, title, shelves, pages, rating, added_year, my_rating=0):
    return model.NormalizedBook(
        book_id=gid,
        title=title,
        author="Author",
        isbn="",
        pages=pages,
        published=2000,
        average_rating=rating,
        date_added=datetime(added_year, 1, 1, tzinfo=UTC),
        my_rating=my_rating,
        shelves=shelves,
        url="u",
    )


def _shelf(model):
    return [
        _mk(model, "101", "A Short SF", ["science-fiction"], 250, 4.50, 2019),
        _mk(model, "202", "Big Fantasy", ["fantasy"], 900, 4.20, 2026, my_rating=5),
        _mk(model, "303", "YA Space", ["science-fiction", "young-adult"], 280, 3.90, 2020),
        _mk(model, "404", "Learn Code", ["computer-science"], None, 4.00, 2018),
        _mk(model, "505", "Old Mystery", ["mystery"], 320, 4.60, 2015),
        _mk(model, "707", "Classic Tale", ["classic"], 150, 4.10, 2022),
    ]


class TestExpandGenres:
    def test_alias_expands_to_group(self, criteria) -> None:
        tokens = criteria.expand_genres(["sci-fi"], {"science-fiction": ["sci-fi", "sf"]})
        assert "science-fiction" in tokens and "sci-fi" in tokens and "sf" in tokens

    def test_unknown_genre_matches_itself(self, criteria) -> None:
        assert criteria.expand_genres(["cozy"], {}) == {"cozy"}


class TestAllVocabTokens:
    def test_unions_canonicals_and_aliases(self, criteria) -> None:
        vocab = {"digital": ["ebook", "kindle"], "audio": ["audiobook"]}
        assert criteria.all_vocab_tokens(vocab) == {
            "digital",
            "ebook",
            "kindle",
            "audio",
            "audiobook",
        }


class TestFilters:
    def _ids(self, selection):
        return [b.book_id for b in selection.shortlist]

    def test_genre_filter(self, criteria, model) -> None:
        crit = criteria.Criteria(genre_tokens={"science-fiction"}, limit=10)
        sel = criteria.select(_shelf(model), crit, NOW)
        assert set(self._ids(sel)) == {"101", "303"}

    def test_max_pages_flags_unknown_and_excludes_long(self, criteria, model) -> None:
        crit = criteria.Criteria(max_pages=300, limit=10)
        sel = criteria.select(_shelf(model), crit, NOW)
        assert set(self._ids(sel)) == {"101", "303", "707"}  # 250, 280, 150
        assert [b.book_id for b in sel.unknown_pages] == ["404"]  # unknown page count

    def test_unrated_excludes_rated(self, criteria, model) -> None:
        crit = criteria.Criteria(unrated=True, limit=10)
        sel = criteria.select(_shelf(model), crit, NOW)
        assert "202" not in self._ids(sel)  # rated 5

    def test_added_years_ago_via_added_before(self, criteria, model) -> None:
        crit = criteria.Criteria(added_before=datetime(2023, 8, 29, tzinfo=UTC), limit=10)
        sel = criteria.select(_shelf(model), crit, NOW)
        assert "202" not in self._ids(sel)  # added 2026


class TestFormatFilter:
    # Realistic known-format universe (subset of format-vocabulary.json).
    VOCAB = {"digital", "ebook", "kindle", "physical", "paperback", "audiobook", "owned"}

    def _shelf(self, model):
        return [
            _mk(model, "d1", "Kindle Read", ["science-fiction", "kindle"], 200, 4.4, 2019),
            _mk(model, "p1", "Paper Read", ["science-fiction", "paperback"], 210, 4.3, 2019),
            _mk(model, "u1", "Untagged", ["science-fiction"], 220, 4.2, 2019),
        ]

    def test_digital_matches_tagged_and_excludes_physical(self, criteria, model) -> None:
        crit = criteria.Criteria(
            format_tokens={"digital", "ebook", "kindle"},
            format_vocab_tokens=self.VOCAB,
            limit=10,
        )
        sel = criteria.select(self._shelf(model), crit, NOW)
        assert [b.book_id for b in sel.shortlist] == ["d1"]  # kindle matches
        assert [b.book_id for b in sel.unknown_formats] == ["u1"]  # no format tag

    def test_untagged_surfaces_for_enrichment_not_dropped(self, criteria, model) -> None:
        crit = criteria.Criteria(
            format_tokens={"physical", "paperback"},
            format_vocab_tokens=self.VOCAB,
            limit=10,
        )
        sel = criteria.select(self._shelf(model), crit, NOW)
        assert [b.book_id for b in sel.shortlist] == ["p1"]
        # The kindle book is tagged the wrong format -> excluded, not enrichment.
        assert [b.book_id for b in sel.unknown_formats] == ["u1"]

    def test_vocab_tokens_default_to_requested_facet(self, criteria, model) -> None:
        # With no full vocabulary supplied, a book carrying no requested-format tag is
        # treated as unknown (enrichment), never silently matched.
        crit = criteria.Criteria(format_tokens={"kindle"}, limit=10)
        sel = criteria.select(self._shelf(model), crit, NOW)
        assert [b.book_id for b in sel.shortlist] == ["d1"]
        assert {b.book_id for b in sel.unknown_formats} == {"p1", "u1"}


class TestScoringAndShape:
    def test_prefer_neglected_ranks_oldest_first(self, criteria, model) -> None:
        crit = criteria.Criteria(prefer="neglected", limit=10)
        sel = criteria.select(_shelf(model), crit, NOW)
        # Oldest addition (2015) should outrank a same-ish-rated newer book.
        assert sel.shortlist[0].book_id == "505"

    def test_wildcard_breaks_out_of_top_shelf(self, criteria, model) -> None:
        # Three sci-fi outscore the horror book, but the wildcard slot must skip the
        # higher-scoring third sci-fi ("c") in favor of a book off the top shelf ("d").
        books = [
            _mk(model, "a", "SF One", ["science-fiction"], 200, 4.9, 2016),
            _mk(model, "b", "SF Two", ["science-fiction"], 200, 4.8, 2016),
            _mk(model, "c", "SF Three", ["science-fiction"], 200, 4.7, 2016),
            _mk(model, "d", "Horror", ["horror"], 200, 4.6, 2016),
        ]
        crit = criteria.Criteria(prefer="none", limit=3)
        sel = criteria.select(books, crit, NOW)
        assert [b.book_id for b in sel.shortlist] == ["a", "b", "d"]

    def test_counts_reported(self, criteria, model) -> None:
        crit = criteria.Criteria(genre_tokens={"science-fiction"}, limit=1)
        sel = criteria.select(_shelf(model), crit, NOW)
        assert sel.fetched_count == 6
        assert sel.filtered_count == 2
        assert len(sel.shortlist) == 1


def _series_book(model, gid, series, pos, rating=4.30, added_year=2019):
    title = f"Book {pos} ({series}, #{pos})"
    return model.NormalizedBook(
        book_id=gid,
        title=title,
        author="Author",
        isbn="",
        pages=250,
        published=2000,
        average_rating=rating,
        date_added=datetime(added_year, 1, 1, tzinfo=UTC),
        my_rating=0,
        shelves=["fantasy"],
        url="u",
        series=series,
        series_position=float(pos),
    )


class TestSeriesProgress:
    def test_builds_position_sets_per_series(self, criteria, model) -> None:
        read = [
            _series_book(model, "r1", "Swordheart", 1),
            _series_book(model, "r2", "Swordheart", 2),
        ]
        progress = criteria.build_series_progress(read)
        assert progress == {"swordheart": {1.0, 2.0}}

    def test_ignores_standalones(self, criteria, model) -> None:
        standalone = _mk(model, "s1", "The Body", ["horror"], 300, 4.1, 2019)
        assert criteria.build_series_progress([standalone]) == {}


class TestSeriesOrder:
    def _ids(self, selection):
        return [b.book_id for b in selection.shortlist]

    def test_out_of_order_demoted_below_standalone(self, criteria, model) -> None:
        # A high-rated series #3 with nothing read must sort below a lower-rated standalone.
        series3 = _series_book(model, "s3", "Swordheart", 3, rating=4.9)
        standalone = _mk(model, "solo", "Standalone", ["fantasy"], 250, 4.0, 2019)
        crit = criteria.Criteria(limit=10)
        sel = criteria.select([series3, standalone], crit, NOW, progress={})
        assert self._ids(sel) == ["solo", "s3"]  # demoted, but still reachable
        assert sel.series_out_of_order == {"s3"}

    def test_next_in_series_is_in_order(self, criteria, model) -> None:
        # Read #1 -> #2 is the valid next read: not demoted, not flagged.
        book2 = _series_book(model, "b2", "Swordheart", 2)
        progress = criteria.build_series_progress([_series_book(model, "r1", "Swordheart", 1)])
        sel = criteria.select([book2], criteria.Criteria(limit=10), NOW, progress=progress)
        assert sel.series_out_of_order == set()
        assert sel.series_redirects == []

    def test_redirect_points_to_earliest_unread_on_shelf(self, criteria, model) -> None:
        # Read up to #2; shelf holds #3 and #5. #5 is out of order and redirects to #3.
        book3 = _series_book(model, "b3", "Dungeon Crawler Carl", 3)
        book5 = _series_book(model, "b5", "Dungeon Crawler Carl", 5)
        progress = criteria.build_series_progress(
            [_series_book(model, "r2", "Dungeon Crawler Carl", 2)]
        )
        sel = criteria.select([book5, book3], criteria.Criteria(limit=10), NOW, progress=progress)
        assert sel.series_out_of_order == {"b5"}  # #3 is in order, #5 is not
        assert len(sel.series_redirects) == 1
        redirect = sel.series_redirects[0]
        assert redirect.series == "Dungeon Crawler Carl"
        assert redirect.read_max == 2.0
        assert redirect.next_on_shelf.book_id == "b3"

    def test_unstarted_series_has_no_read_max(self, criteria, model) -> None:
        book2 = _series_book(model, "b2", "Curse Bearer", 2)
        sel = criteria.select([book2], criteria.Criteria(limit=10), NOW, progress={})
        assert len(sel.series_redirects) == 1
        assert sel.series_redirects[0].read_max is None
        # No earlier entry on the shelf -> nothing to redirect to.
        assert sel.series_redirects[0].next_on_shelf is None

    def test_sub_one_prequel_is_not_a_redirect_target(self, criteria, model) -> None:
        # Nothing read; the shelf holds only a #0.5 prequel and an out-of-order #3.5.
        # The prequel must not stand in as "start here" -> no redirect target.
        prequel = _series_book(model, "p", "Mistborn", 0.5)
        later = _series_book(model, "l", "Mistborn", 3.5)
        sel = criteria.select([later, prequel], criteria.Criteria(limit=10), NOW, progress={})
        assert len(sel.series_redirects) == 1
        assert sel.series_redirects[0].next_on_shelf is None

    def test_fractional_at_least_one_still_qualifies(self, criteria, model) -> None:
        # A #2.5 novella after the read #2 is a legitimate next read, not a prequel.
        novella = _series_book(model, "n", "Sworn Soldier", 2.5)
        gap_book = _series_book(model, "g", "Sworn Soldier", 5)
        progress = criteria.build_series_progress([_series_book(model, "r2", "Sworn Soldier", 2)])
        sel = criteria.select(
            [gap_book, novella], criteria.Criteria(limit=10), NOW, progress=progress
        )
        assert sel.series_redirects[0].next_on_shelf.book_id == "n"

    def test_no_progress_disables_check(self, criteria, model) -> None:
        # progress=None (the --no-series-check path) never penalizes or flags.
        series3 = _series_book(model, "s3", "Swordheart", 3, rating=4.9)
        sel = criteria.select([series3], criteria.Criteria(limit=10), NOW, progress=None)
        assert sel.series_out_of_order == set()
        assert sel.series_redirects == []


class TestEditionFormat:
    VOCAB = {"digital", "ebook", "kindle-edition", "physical", "hardcover", "paperback", "owned"}
    DIGITAL = {"digital", "ebook", "kindle-edition"}

    def _book(self, model, gid, shelves, editions):
        book = _mk(model, gid, gid, shelves, 200, 4.0, 2019)
        book.edition_formats = editions
        return book

    def _select(self, criteria, books, tokens):
        crit = criteria.Criteria(format_tokens=tokens, format_vocab_tokens=self.VOCAB, limit=10)
        return criteria.select(books, crit, NOW)

    def test_matching_edition_passes(self, criteria, model) -> None:
        sel = self._select(criteria, [self._book(model, "k", [], ["Kindle Edition"])], self.DIGITAL)
        assert [b.book_id for b in sel.shortlist] == ["k"]

    def test_other_edition_goes_to_enrichment_not_dropped(self, criteria, model) -> None:
        sel = self._select(criteria, [self._book(model, "h", [], ["Hardcover"])], self.DIGITAL)
        assert sel.shortlist == []
        assert [b.book_id for b in sel.unknown_formats] == ["h"]

    def test_reader_tags_beat_edition(self, criteria, model) -> None:
        # Tagged paperback by the reader, though the shelved edition is Kindle.
        book = self._book(model, "p", ["paperback"], ["Kindle Edition"])
        sel = self._select(criteria, [book], self.DIGITAL)
        assert sel.shortlist == [] and sel.unknown_formats == []


class TestCommunityGenres:
    def test_genre_filter_matches_community_genres(self, criteria, model) -> None:
        book = _mk(model, "g", "Tagged by readers", [], 200, 4.0, 2019)
        book.genres = ["Science Fiction"]
        crit = criteria.Criteria(genre_tokens={"science-fiction"}, limit=10)
        assert [b.book_id for b in criteria.select([book], crit, NOW).shortlist] == ["g"]


class TestSeriesMemberships:
    def test_read_book_advances_every_series_it_belongs_to(self, criteria, model) -> None:
        read = _series_book(model, "r1", "Cycle (8 volume)", 1)
        read.other_series = [("Cycle (3 volume)", 1.0)]
        progress = criteria.build_series_progress([read])
        assert progress == {"cycle (8 volume)": {1.0}, "cycle (3 volume)": {1.0}}


class TestAgeTiebreak:
    def test_neglected_orders_ties_oldest_first(self, criteria, model) -> None:
        # No ratings and all saturated on age: every score ties.
        books = [
            _mk(model, "new", "Newer", ["fantasy"], 200, None, 2019),
            _mk(model, "old", "Older", ["fantasy"], 200, None, 2012),
            _mk(model, "mid", "Middle", ["fantasy"], 200, None, 2016),
        ]
        sel = criteria.select(books, criteria.Criteria(prefer="neglected", limit=10), NOW)
        assert [b.book_id for b in sel.shortlist] == ["old", "mid", "new"]

    def test_recent_orders_ties_newest_first(self, criteria, model) -> None:
        # Both are past the age saturation point, so "recent" scores them equally.
        books = [
            _mk(model, "a", "A", ["fantasy"], 200, None, 2012),
            _mk(model, "b", "B", ["fantasy"], 200, None, 2015),
        ]
        sel = criteria.select(books, criteria.Criteria(prefer="recent", limit=10), NOW)
        assert [b.book_id for b in sel.shortlist] == ["b", "a"]

    def test_no_preference_orders_ties_oldest_first(self, criteria, model) -> None:
        books = [
            _mk(model, "new", "Newer", ["fantasy"], 200, None, 2026),
            _mk(model, "none", "Undated", ["fantasy"], 200, None, 2020),
            _mk(model, "old", "Older", ["fantasy"], 200, None, 2012),
        ]
        books[1].date_added = None
        sel = criteria.select(books, criteria.Criteria(limit=10), NOW)
        assert [b.book_id for b in sel.shortlist] == ["old", "new", "none"]


class TestRatingWeight:
    def _rated(self, model, gid, rating, count):
        book = _mk(model, gid, gid, ["fantasy"], 200, rating, 2019)
        book.ratings_count = count
        return book

    def test_few_ratings_do_not_outrank_many(self, criteria, model) -> None:
        books = [
            self._rated(model, "lone-five", 5.0, 1),
            self._rated(model, "well-loved", 4.6, 150),
            self._rated(model, "typical", 3.9, 80),
        ]
        sel = criteria.select(books, criteria.Criteria(limit=10), NOW)
        assert [b.book_id for b in sel.shortlist][:2] == ["well-loved", "lone-five"]

    def test_unrated_book_scores_as_shelf_typical(self, criteria, model) -> None:
        books = [
            self._rated(model, "weak", 3.2, 300),
            self._rated(model, "unrated", None, 0),
            self._rated(model, "strong", 4.4, 300),
        ]
        sel = criteria.select(books, criteria.Criteria(limit=10), NOW)
        assert [b.book_id for b in sel.shortlist] == ["strong", "unrated", "weak"]

    def test_without_counts_the_average_stands(self, criteria, model) -> None:
        books = [self._rated(model, "a", 4.0, None), self._rated(model, "b", 4.5, None)]
        sel = criteria.select(books, criteria.Criteria(limit=10), NOW)
        assert [b.book_id for b in sel.shortlist] == ["b", "a"]


class TestRedirectAcrossSeries:
    def test_redirect_finds_opener_filed_under_another_series(self, criteria, model) -> None:
        later = _series_book(model, "jak", "The Saga", 4.5)
        opener = _series_book(model, "one", "The Original Trilogy", 1)
        opener.other_series = [("The Saga", 1.0)]
        sel = criteria.select([later, opener], criteria.Criteria(limit=10), NOW, progress={})
        redirect = sel.series_redirects[0]
        assert redirect.series == "The Saga"
        assert redirect.next_on_shelf.book_id == "one"
        assert redirect.next_position == 1.0

    def test_redirects_follow_the_ranking(self, criteria, model) -> None:
        low = _series_book(model, "low", "Low Series", 3, rating=3.5)
        high = _series_book(model, "high", "High Series", 3, rating=4.8)
        sel = criteria.select([low, high], criteria.Criteria(limit=10), NOW, progress={})
        assert [r.series for r in sel.series_redirects] == ["High Series", "Low Series"]


class TestNotOutYet:
    def test_unreleased_books_leave_the_shortlist(self, criteria, model) -> None:
        from datetime import date

        soon = _mk(model, "soon", "Soon", ["fantasy"], 200, 4.9, 2025)
        soon.release_date = date(2026, 12, 1)
        later_sf = _mk(model, "sf", "Later SF", ["science-fiction"], 200, 4.9, 2025)
        later_sf.release_date = date(2027, 3, 1)
        out = _mk(model, "out", "Out", ["fantasy"], 200, 4.0, 2025)
        crit = criteria.Criteria(genre_tokens={"fantasy"}, limit=10)
        sel = criteria.select([soon, later_sf, out], crit, NOW)
        assert [b.book_id for b in sel.shortlist] == ["out"]
        assert [b.book_id for b in sel.not_out_yet] == ["soon"]  # the sci-fi didn't match


def _read(model, gid, series, pos, finished):
    book = _series_book(model, gid, series, pos)
    book.date_read = finished
    return book


class TestSequels:
    def _shelf(self, model):
        return [
            _series_book(model, "a3", "Alpha", 3),
            _series_book(model, "a4", "Alpha", 4),
            _series_book(model, "b1", "Beta", 1),
            _mk(model, "solo", "Solo", ["fantasy"], 200, 4.9, 2019),
        ]

    def _select(self, criteria, model, read, **kwargs):
        crit = criteria.Criteria(sequels=True, limit=10, **kwargs)
        return criteria.select(
            self._shelf(model),
            crit,
            NOW,
            criteria.build_series_progress(read),
            criteria.build_series_last_read(read),
        )

    def test_only_the_next_book_in_started_series(self, criteria, model) -> None:
        read = [_read(model, "r2", "Alpha", 2, datetime(2026, 5, 1, tzinfo=UTC))]
        sel = self._select(criteria, model, read)
        assert [b.book_id for b in sel.shortlist] == ["a3"]

    def test_read_window(self, criteria, model) -> None:
        read = [_read(model, "r2", "Alpha", 2, datetime(2026, 5, 1, tzinfo=UTC))]
        inside = self._select(criteria, model, read, read_after=datetime(2026, 1, 1, tzinfo=UTC))
        outside = self._select(criteria, model, read, read_after=datetime(2026, 6, 1, tzinfo=UTC))
        assert [b.book_id for b in inside.shortlist] == ["a3"]
        assert outside.shortlist == [] and outside.notes == []

    def test_missing_finish_date_is_noted(self, criteria, model) -> None:
        read = [_read(model, "r2", "Alpha", 2, None)]
        sel = self._select(criteria, model, read, read_before=datetime(2026, 12, 31, tzinfo=UTC))
        assert sel.shortlist == []
        assert sel.notes == [
            "1 possible sequel was left out because the book before it has no finish date."
        ]

    def test_no_read_shelf_finds_nothing(self, criteria, model) -> None:
        crit = criteria.Criteria(sequels=True, limit=10)
        assert criteria.select(self._shelf(model), crit, NOW, None).shortlist == []

    def test_last_read_uses_the_furthest_entry(self, criteria, model) -> None:
        read = [
            _read(model, "r1", "Alpha", 1, datetime(2026, 9, 1, tzinfo=UTC)),
            _read(model, "r2", "Alpha", 2, datetime(2025, 3, 1, tzinfo=UTC)),
        ]
        assert criteria.build_series_last_read(read) == {"alpha": datetime(2025, 3, 1, tzinfo=UTC)}


class TestPreferShort:
    def test_shorter_books_rise(self, criteria, model) -> None:
        books = [
            _mk(model, "long", "Long", ["fantasy"], 650, 4.2, 2012),
            _mk(model, "short", "Short", ["fantasy"], 160, 4.2, 2016),
        ]
        plain = criteria.select(books, criteria.Criteria(limit=10), NOW)
        short = criteria.select(books, criteria.Criteria(prefer_short=True, limit=10), NOW)
        assert [b.book_id for b in plain.shortlist] == ["long", "short"]
        assert [b.book_id for b in short.shortlist] == ["short", "long"]


class TestMostRead:
    def _pick(self, criteria, model, **kwargs):
        read = [
            _read(model, "a1", "Alpha", 1, None),
            _read(model, "a2", "Alpha", 2, None),
            _read(model, "a3", "Alpha", 3, datetime(2024, 12, 14, tzinfo=UTC)),
            _read(model, "b1", "Beta", 1, None),
        ]
        shelf = [
            _series_book(model, "a4", "Alpha", 4, rating=3.6),
            _series_book(model, "b2", "Beta", 2, rating=4.8),
            _mk(model, "solo", "Solo", ["fantasy"], 200, 4.9, 2019),
        ]
        crit = criteria.Criteria(limit=10, **kwargs)
        progress = criteria.build_series_progress(read)
        last_read = criteria.build_series_last_read(read)
        return criteria.select(shelf, crit, NOW, progress, last_read)

    def test_sequels_to_the_most_read_series_come_first(self, criteria, model) -> None:
        sel = self._pick(criteria, model, prefer="most-read")
        assert [b.book_id for b in sel.shortlist] == ["a4", "b2", "solo"]

    def test_standing_is_reported_for_shortlisted_sequels(self, criteria, model) -> None:
        sel = self._pick(criteria, model)
        standing = sel.series_standing["a4"]
        assert (standing.series, standing.books_read, standing.read_through) == ("Alpha", 3, 3.0)
        assert standing.last_finished == datetime(2024, 12, 14, tzinfo=UTC)
        assert "solo" not in sel.series_standing

    def test_most_read_leaves_shelf_age_neutral(self, criteria, model) -> None:
        books = [
            _mk(model, "new", "New", ["fantasy"], 200, 4.0, 2026),
            _mk(model, "old", "Old", ["fantasy"], 200, 4.0, 2012),
        ]
        sel = criteria.select(books, criteria.Criteria(prefer="most-read", limit=10), NOW, {})
        assert [b.book_id for b in sel.shortlist] == ["old", "new"]

    def test_most_read_has_no_wildcard_slot(self, criteria, model) -> None:
        read = [
            _read(model, "a1", "Alpha", 1, None),
            _read(model, "a2", "Alpha", 2, None),
            _read(model, "b1", "Beta", 1, None),
            _read(model, "b2", "Beta", 2, None),
            _read(model, "c1", "Gamma", 1, None),
        ]
        shelf = [
            _series_book(model, "a3", "Alpha", 3, rating=4.8),
            _series_book(model, "b3", "Beta", 3, rating=4.7),
            _series_book(model, "c2", "Gamma", 2, rating=4.6),
            _mk(model, "horror", "Horror", ["horror"], 200, 4.0, 2019),
        ]
        progress = criteria.build_series_progress(read)
        plain = criteria.select(shelf, criteria.Criteria(limit=3), NOW, progress)
        most = criteria.select(shelf, criteria.Criteria(prefer="most-read", limit=3), NOW, progress)
        assert plain.shortlist[2].book_id == "horror"  # wildcard leaves the fantasy cluster
        assert [b.book_id for b in most.shortlist] == ["a3", "b3", "c2"]
