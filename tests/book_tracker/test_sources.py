from __future__ import annotations

import pytest

TOKEN_ENV = {"HARDCOVER_TOKEN": "t"}
EXPORT_ENV = {"GOODREADS_EXPORT_CSV": "/x.csv"}


class TestChoose:
    def test_explicit_source_wins(self, sources) -> None:
        assert sources.choose("goodreads", env=TOKEN_ENV) == "goodreads"

    def test_export_argument_means_goodreads(self, sources) -> None:
        assert sources.choose(None, export="/x.csv", env=TOKEN_ENV) == "goodreads"

    def test_token_preferred_when_both_configured(self, sources) -> None:
        assert sources.choose(None, env={**TOKEN_ENV, **EXPORT_ENV}) == "hardcover"

    def test_export_env_used_without_token(self, sources) -> None:
        assert sources.choose(None, env=EXPORT_ENV) == "goodreads"

    def test_nothing_configured(self, sources) -> None:
        with pytest.raises(sources.ConfigError, match="No book source configured"):
            sources.choose(None, env={})


class TestConfigured:
    def test_lists_sources_in_preference_order(self, sources) -> None:
        env = {**TOKEN_ENV, **EXPORT_ENV}
        assert sources.configured(env=env) == ["hardcover", "goodreads"]

    def test_export_argument_counts(self, sources) -> None:
        assert sources.configured(export="/x.csv", env={}) == ["goodreads"]


class TestLoad:
    def test_hardcover_without_token(self, sources) -> None:
        with pytest.raises(sources.ConfigError, match="HARDCOVER_TOKEN"):
            sources.load("hardcover", env={})

    def test_goodreads_without_path(self, sources) -> None:
        with pytest.raises(sources.ConfigError, match="--export PATH"):
            sources.load("goodreads", env={})

    def test_goodreads_from_env(self, sources, export_path) -> None:
        library = sources.load("goodreads", env={"GOODREADS_EXPORT_CSV": str(export_path)})
        assert library.source == "goodreads" and library.to_read

    def test_unknown_source(self, sources) -> None:
        with pytest.raises(sources.ConfigError, match="Unknown source"):
            sources.load("storygraph", env={})
