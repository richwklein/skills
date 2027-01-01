from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

NOW = datetime(2026, 8, 29, tzinfo=UTC)


def _book(model, book_id, title, rating=4.3, **kwargs):
    series, position = model.parse_series(title)
    return model.NormalizedBook(
        book_id,
        title,
        "Author",
        average_rating=rating,
        date_added=datetime(2020, 1, 1, tzinfo=UTC),
        series=series,
        series_position=position,
        **kwargs,
    )


def _args(cli, *argv):
    return cli.build_parser().parse_args(["next", *argv])


@pytest.fixture
def fake_load(next_cli, sources, monkeypatch):
    """Replace source loading with in-memory libraries, recording each call."""
    calls: list[dict] = []
    libraries: dict[str, object] = {}

    def load(name, export=None, include_read=True):
        calls.append({"name": name, "export": export, "include_read": include_read})
        return libraries[name]

    monkeypatch.setattr(next_cli.sources, "load", load)

    def set_library(name, to_read, read=None, ratings=True, warnings=()):
        libraries[name] = sources.Library(
            source=name,
            to_read=to_read,
            read=read,
            has_community_ratings=ratings,
            warnings=list(warnings),
        )

    return calls, set_library


@pytest.fixture
def clean_env(monkeypatch):
    monkeypatch.delenv("HARDCOVER_TOKEN", raising=False)
    monkeypatch.delenv("GOODREADS_EXPORT_CSV", raising=False)


class TestArguments:
    def test_mode_is_required(self, cli) -> None:
        with pytest.raises(SystemExit):
            cli.build_parser().parse_args([])

    def test_added_before_widens_to_end_of_day(self, cli, next_cli) -> None:
        args = _args(cli, "--added-before", "2024-01-01")
        crit = next_cli._criteria_from_args(args, {}, {}, NOW)
        # A book added anytime on 2024-01-01 must fall on the included side of the cutoff.
        assert crit.added_before == datetime(2024, 1, 1, 23, 59, 59, 999999, tzinfo=UTC)


class TestLoadVocab:
    def test_missing_file_warns_and_returns_empty(self, next_cli, capsys) -> None:
        assert next_cli._load_vocab(Path("/nonexistent/does-not-exist.json")) == {}
        assert "warning" in capsys.readouterr().err

    def test_valid_file_loads_silently(self, next_cli, capsys) -> None:
        assert next_cli._load_vocab()  # default path -> shelf-vocabulary.json
        assert capsys.readouterr().err == ""


class TestRun:
    def test_series_check_demotes_out_of_order(self, cli, next_cli, model, fake_load) -> None:
        calls, set_library = fake_load
        to_read = [_book(model, "301", "Sword 3 (Swordheart, #3)"), _book(model, "900", "Solo")]
        set_library("hardcover", to_read, read=[])
        report = json.loads(next_cli.run(_args(cli, "--source", "hardcover", "--json"), NOW))
        assert report["seriesOutOfOrder"] == ["301"]
        assert report["shortlist"][0]["id"] == "900"
        assert calls[0]["include_read"] is True

    def test_no_series_check_skips_read_shelf(self, cli, next_cli, model, fake_load) -> None:
        calls, set_library = fake_load
        set_library("hardcover", [_book(model, "301", "Sword 3 (Swordheart, #3)")])
        args = _args(cli, "--source", "hardcover", "--no-series-check", "--json")
        report = json.loads(next_cli.run(args, NOW))
        assert calls[0]["include_read"] is False
        assert report["seriesOutOfOrder"] == []

    def test_min_rating_skipped_with_note_without_ratings(
        self, cli, next_cli, model, fake_load
    ) -> None:
        _, set_library = fake_load
        set_library("goodreads", [_book(model, "1", "Unrated Shelf", rating=None)], ratings=False)
        args = _args(cli, "--export", "/x.csv", "--min-rating", "4.5", "--json")
        report = json.loads(next_cli.run(args, NOW))
        assert [b["id"] for b in report["shortlist"]] == ["1"]  # not filtered out
        assert "minimum-rating filter was skipped" in report["notes"][0]

    def test_export_argument_selects_goodreads(self, cli, next_cli, model, fake_load) -> None:
        calls, set_library = fake_load
        set_library("goodreads", [_book(model, "1", "Book")], ratings=False)
        next_cli.run(_args(cli, "--export", "/x.csv"), NOW)
        assert calls[0] == {"name": "goodreads", "export": "/x.csv", "include_read": True}

    def test_source_warnings_go_to_stderr(self, cli, next_cli, model, fake_load, capsys) -> None:
        _, set_library = fake_load
        set_library("hardcover", [_book(model, "1", "Book")], warnings=["Read shelf failed."])
        next_cli.run(_args(cli, "--source", "hardcover"), NOW)
        assert "warning: Read shelf failed." in capsys.readouterr().err


class TestCompare:
    def test_needs_both_sources(self, cli, next_cli, sources, clean_env, monkeypatch) -> None:
        monkeypatch.setenv("HARDCOVER_TOKEN", "t")
        with pytest.raises(sources.ConfigError, match="missing: Goodreads export"):
            next_cli.run(_args(cli, "--compare"), NOW)

    def test_reports_both_sources(self, cli, next_cli, model, fake_load, monkeypatch) -> None:
        monkeypatch.setenv("HARDCOVER_TOKEN", "t")
        _, set_library = fake_load
        set_library("hardcover", [_book(model, "h", "Shared")])
        set_library("goodreads", [_book(model, "g", "Shared", rating=None)], ratings=False)
        out = next_cli.run(_args(cli, "--compare", "--export", "/x.csv"), NOW)
        assert "## Hardcover" in out and "## Goodreads export" in out
        assert "- Shared — Author" in out.split("## Picked by both")[1]

    def test_json_keyed_by_source(self, cli, next_cli, model, fake_load, monkeypatch) -> None:
        monkeypatch.setenv("HARDCOVER_TOKEN", "t")
        _, set_library = fake_load
        set_library("hardcover", [_book(model, "h", "One")])
        set_library("goodreads", [_book(model, "g", "Two")], ratings=False)
        args = _args(cli, "--compare", "--export", "/x.csv", "--json")
        assert set(json.loads(next_cli.run(args, NOW))) == {"hardcover", "goodreads"}


class TestExitCodes:
    def test_no_source_configured(self, cli, clean_env, capsys) -> None:
        assert cli.main(["next"]) == 2
        assert "No book source configured" in capsys.readouterr().err

    def test_source_error_is_exit_one(self, cli, next_cli, sources, monkeypatch, capsys) -> None:
        def boom(*_args, **_kwargs):
            raise sources.SourceError("Could not reach the Hardcover API.")

        monkeypatch.setattr(next_cli.sources, "load", boom)
        assert cli.main(["next", "--source", "hardcover"]) == 1
        assert "Could not reach" in capsys.readouterr().err

    def test_end_to_end_with_export(self, cli, clean_env, export_path, capsys) -> None:
        assert cli.main(["next", "--export", str(export_path)]) == 0
        out = capsys.readouterr().out
        assert out.startswith("# Next-book candidates (Goodreads export)")
        assert "Fetched 4 from the shelf" in out


class TestMostReadOption:
    def test_needs_the_read_shelf(self, cli, capsys) -> None:
        assert cli.main(["next", "--prefer", "most-read", "--no-series-check"]) == 2
        assert "needs the Read shelf" in capsys.readouterr().err

    def test_json_reports_how_far_into_the_series(self, cli, next_cli, model, fake_load) -> None:
        _, set_library = fake_load
        read = [_book(model, "r1", "One (Saga, #1)"), _book(model, "r2", "Two (Saga, #2)")]
        set_library("hardcover", [_book(model, "3", "Three (Saga, #3)")], read=read)
        args = _args(cli, "--source", "hardcover", "--prefer", "most-read", "--json")
        report = json.loads(next_cli.run(args, NOW))
        assert report["shortlist"][0]["seriesRead"] == {
            "series": "Saga",
            "booksRead": 2,
            "readThrough": 2.0,
            "lastFinished": None,
        }


class TestSequelOptions:
    def test_read_window_implies_sequels_and_covers_the_whole_day(self, cli, next_cli) -> None:
        args = _args(cli, "--read-after", "2026-01-01", "--read-before", "2026-12-31")
        crit = next_cli._criteria_from_args(args, {}, {}, NOW)
        assert crit.sequels is True
        assert crit.read_before == datetime(2026, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)

    def test_sequels_need_the_read_shelf(self, cli, capsys) -> None:
        assert cli.main(["next", "--sequels", "--no-series-check"]) == 2
        assert "needs the Read shelf" in capsys.readouterr().err

    def test_failed_read_shelf_is_noted(self, cli, next_cli, model, fake_load) -> None:
        _, set_library = fake_load
        set_library("hardcover", [_book(model, "2", "Two (Saga, #2)")], read=None)
        report = json.loads(
            next_cli.run(_args(cli, "--source", "hardcover", "--sequels", "--json"), NOW)
        )
        assert report["shortlist"] == []
        assert report["notes"] == [
            "Your Read shelf couldn't be read, so no sequels could be found."
        ]

    def test_json_lists_books_not_out_yet(self, cli, next_cli, model, fake_load) -> None:
        _, set_library = fake_load
        set_library("hardcover", [_book(model, "9", "Future", published=2030)], read=[])
        report = json.loads(next_cli.run(_args(cli, "--source", "hardcover", "--json"), NOW))
        assert [b["id"] for b in report["notOutYet"]] == ["9"]

    def test_export_year_decides_release(self, cli, next_cli, clean_env, tmp_path) -> None:
        header = "Book Id,Title,Author,Year Published,Original Publication Year,Exclusive Shelf"
        rows = [
            "1,Next Year,Author,2027,2027,to-read",
            "2,Later This Year,Author,2026,2026,to-read",
            "3,Old,Author,1990,1990,to-read",
        ]
        export = tmp_path / "export.csv"
        export.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
        report = json.loads(next_cli.run(_args(cli, "--export", str(export), "--json"), NOW))
        assert [b["id"] for b in report["notOutYet"]] == ["1"]
        assert sorted(b["id"] for b in report["shortlist"]) == ["2", "3"]
