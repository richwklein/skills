from __future__ import annotations


class TestParseSeries:
    def test_comma_marker(self, model) -> None:
        assert model.parse_series("Daggerbound (Swordheart, #2)") == ("Swordheart", 2.0)

    def test_missing_comma(self, model) -> None:
        assert model.parse_series("When Among Crows (Curse Bearer #1)") == ("Curse Bearer", 1.0)

    def test_fractional_position(self, model) -> None:
        name, pos = model.parse_series("Mistborn: Secret History (Mistborn, #3.5)")
        assert name == "Mistborn" and pos == 3.5

    def test_standalone_has_no_series(self, model) -> None:
        assert model.parse_series("The Body") == (None, None)

    def test_parenthetical_without_position_is_not_a_series(self, model) -> None:
        # An omnibus range carries no single position -> treat as a standalone, not #1.
        assert model.parse_series("The Broken Earth (Omnibus #1-3)") == (None, None)

    def test_series_key_collapses_case_and_whitespace(self, model) -> None:
        assert model.series_key("The Nico di Angelo  Adventures") == "the nico di angelo adventures"


class TestNormalizedBook:
    def test_genre_tokens_include_community_genres(self, model) -> None:
        book = model.NormalizedBook("1", "T", "A", shelves=["Fantasy"], genres=["Science Fiction"])
        assert book.genre_tokens == {"fantasy", "science-fiction"}

    def test_all_series_lists_primary_first(self, model) -> None:
        book = model.NormalizedBook(
            "1", "T", "A", series="Big", series_position=4.0, other_series=[("Small", 2.0)]
        )
        assert book.all_series() == [("Big", 4.0), ("Small", 2.0)]

    def test_to_dict_is_source_neutral(self, model) -> None:
        record = model.NormalizedBook("1", "T", "A", source="hardcover", url="u").to_dict()
        assert record["id"] == "1" and record["source"] == "hardcover" and record["url"] == "u"
        assert not any(key.startswith("goodreads") for key in record)

    def test_released_by_prefers_the_release_date(self, model) -> None:
        from datetime import date

        today = date(2027, 1, 1)
        book = model.NormalizedBook("1", "T", "A", published=2026, release_date=date(2027, 6, 15))
        assert not book.released_by(today)
        book.release_date = date(2026, 12, 31)
        assert book.released_by(today)

    def test_released_by_falls_back_to_the_year(self, model) -> None:
        from datetime import date

        today = date(2027, 1, 1)
        assert not model.NormalizedBook("1", "T", "A", published=2028).released_by(today)
        assert model.NormalizedBook("1", "T", "A", published=2027).released_by(today)
        assert model.NormalizedBook("1", "T", "A").released_by(today)
