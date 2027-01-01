---
name: book-tracker
description: >
  Work with the reader's book tracker: Hardcover, or a Goodreads library export. Picks
  the reader's next book from their Want to Read shelf, applying request-time criteria
  and preferring a shelf book unless none reasonably match. Use when the user asks "what
  should I read next", "pick my next book", wants a book off their Want to Read / to-read
  shelf, asks for filters like "sci-fi under 300 pages I've been ignoring", "highest-rated
  book I've been meaning to read", or "a sequel to something I read last year", or wants
  to compare picks from Hardcover and Goodreads.
---

# book-tracker

Pick the mode, then the reader's source, and read only those two documents. Each mode
is a subcommand of one deterministic script; the documents say how to call it and how
to present the result.

## 1. Mode

| Mode | Use when | Read |
|---|---|---|
| `next` | The user wants their next read chosen from the Want to Read shelf, or a comparison of picks across sources | [reference/next-book.md](reference/next-book.md) |

## 2. Source

| Source | Configured by | Read |
|---|---|---|
| Hardcover | `HARDCOVER_TOKEN` environment variable (a personal access token) | [reference/hardcover.md](reference/hardcover.md) |
| Goodreads library export | `--export PATH`, or the `GOODREADS_EXPORT_CSV` environment variable | [reference/goodreads.md](reference/goodreads.md) |

Without `--source`, the script chooses: `--export` means Goodreads; otherwise Hardcover
when `HARDCOVER_TOKEN` is set, else the Goodreads export when `GOODREADS_EXPORT_CSV` is
set. When both are configured, Hardcover is the default. If neither is, the script exits
with an error naming both setups; ask which source the user wants and walk them through
that source's document.

## Invocation

```text
book-tracker MODE [--source hardcover|goodreads] [--export PATH] [mode options…]
```

Run via PATH if installed, else `python3 <skill-dir>/book-tracker`, where `<skill-dir>`
is the directory containing this SKILL.md.

## Rules for every mode

- **`HARDCOVER_TOKEN` is a secret.** Never print it, echo it, or pass it as an argument.
  The script reads it from the environment and keeps it out of all output and errors.
- **Speak in plain language.** Translate source and API values into everyday terms
  before they reach the user; never surface raw codes.
- **Say where a claim came from.** Distinguish what the source recorded from what you
  found through enrichment (Open Library, web search).

## Dependencies

`python3` 3.12+ (standard library only). Hardcover needs network access to
`api.hardcover.app`. Enrichment uses the agent's web and Open Library access.
