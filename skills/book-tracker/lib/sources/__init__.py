"""Book sources: choose one from configuration and load the reader's library from it.

Modes reach a source only through this module. Each source lives in its own module
and returns a ``Library``; error messages raised from here never contain a token.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from ..model import NormalizedBook

HARDCOVER = "hardcover"
GOODREADS = "goodreads"
NAMES = (HARDCOVER, GOODREADS)
LABELS = {HARDCOVER: "Hardcover", GOODREADS: "Goodreads export"}

ENV_TOKEN = "HARDCOVER_TOKEN"
ENV_EXPORT = "GOODREADS_EXPORT_CSV"


class SourceError(Exception):
    """A source could not be read. The message is safe to show the reader."""


class ConfigError(SourceError):
    """The source is missing or misconfigured, rather than failing at runtime."""


@dataclass
class Library:
    source: str
    to_read: list[NormalizedBook]
    # ``None`` when the read shelf was not requested or could not be read.
    read: list[NormalizedBook] | None
    has_community_ratings: bool
    warnings: list[str] = field(default_factory=list)


def configured(export: str | None = None, env: Mapping[str, str] = os.environ) -> list[str]:
    """Sources with the setup they need, in default-preference order."""
    found = []
    if env.get(ENV_TOKEN):
        found.append(HARDCOVER)
    if export or env.get(ENV_EXPORT):
        found.append(GOODREADS)
    return found


def choose(
    requested: str | None,
    export: str | None = None,
    env: Mapping[str, str] = os.environ,
) -> str:
    """Pick the source: explicit choice, then ``--export``, then whatever is configured."""
    if requested:
        return requested
    if export:
        return GOODREADS
    found = configured(env=env)
    if not found:
        raise ConfigError(
            f"No book source configured. Set ${ENV_TOKEN} for Hardcover, or pass "
            f"--export PATH (or set ${ENV_EXPORT}) for a Goodreads library export."
        )
    return found[0]


def load(
    name: str,
    export: str | None = None,
    include_read: bool = True,
    env: Mapping[str, str] = os.environ,
    post=None,
) -> Library:
    """Load the reader's library from the named source."""
    if name == HARDCOVER:
        from . import hardcover

        token = env.get(ENV_TOKEN, "")
        if not token:
            raise ConfigError(f"Hardcover needs a personal access token in ${ENV_TOKEN}.")
        kwargs = {"post": post} if post is not None else {}
        return hardcover.fetch_library(token, include_read=include_read, **kwargs)
    if name == GOODREADS:
        from . import goodreads

        path = export or env.get(ENV_EXPORT, "")
        if not path:
            raise ConfigError(
                f"The Goodreads source needs --export PATH or ${ENV_EXPORT} pointing at "
                "your library export CSV."
            )
        return goodreads.read_export(Path(path).expanduser(), include_read=include_read)
    raise ConfigError(f"Unknown source {name!r}. Choose one of: {', '.join(NAMES)}.")
