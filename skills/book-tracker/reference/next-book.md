# Mode: next

Recommends the user's next read from their **Want to Read** shelf. The script handles
retrieval, structured filtering, and scoring; you handle the semantic reasoning and any
enrichment. Read the source document for the source in use as well: it covers setup and
what that source can and can't answer.

## Two-layer contract

1. **Deterministic script (`book-tracker next`)** loads the shelf from the source,
   applies structured hard filters (genre, author, rating, page count, publication
   year, date added, format, unrated), scores survivors with **shelf age as a
   first-class signal**, cross-references the **Read** shelf so a book later in a
   series than you've reached is demoted (with a redirect to the right next entry),
   and returns a best / alternative / wildcard shortlist.
2. **You (the agent)** translate the user's request into script flags, then resolve
   genuinely semantic criteria (tone, "light vacation read", themes, audiobook
   quality) on the **returned shortlist only**, enriching via Open Library (by ISBN)
   and then web search. Do not enrich the whole shelf. On Hardcover, the shortlist
   carries community **moods** ("dark", "funny", "hopeful"), which answer many tone
   requests without enrichment.

## Invocation

```text
book-tracker next [--source hardcover|goodreads] [--export PATH] [--compare] [filters…]
```

### Filters (map the user's request onto these)

| Request phrasing | Flag |
|---|---|
| genre / shelf | `--genre science-fiction` (repeatable; aliases like `sci-fi`, `ya` expand) |
| by an author | `--author "Le Guin"` |
| well-rated | `--min-rating 4.2` (Hardcover only; see below) |
| under / over N pages | `--max-pages 300` / `--min-pages 400` |
| published era | `--published-before 2000` / `--published-after 2015` |
| added long ago / recently | `--added-years-ago 3`, `--added-before/--after YYYY-MM-DD` |
| digital / physical / audio | `--format digital` (also `physical`, `audio`, `owned`, `library`; repeatable) |
| "been ignoring" (unrated) | `--unrated` |
| long-neglected vs fresh interest | `--prefer neglected` / `--prefer recent` |
| shorter reads, "something quick" (a soft preference, not a cutoff) | `--prefer-short` |
| next book in a series I've started, a sequel | `--sequels` |
| sequel to something I read last year | `--read-after 2026-01-01 --read-before 2026-12-31` (implies `--sequels`) |
| sequel in the series I've read the most of | `--sequels --prefer most-read` |
| how many to show | `--limit 3` (default) |
| ignore series order entirely | `--no-series-check` |
| compare Hardcover with Goodreads | `--compare` (needs both sources configured) |
| machine-readable output | `--json` (for programmatic enrichment) |

Example — "highest-rated sci-fi I've been ignoring for years":
`book-tracker next --genre sci-fi --unrated --min-rating 4.2 --prefer neglected`

**Ratings by source.** The Goodreads export has no community ratings. On that source a
`--min-rating` filter is skipped, the report says so, and ratings don't affect the
ranking. When a request depends on ratings and only the export is configured, tell the
user, raise `--limit` (for example to 10), and look up ratings for those candidates
before choosing. Hardcover's ratings come from a smaller community than Goodreads' did.
The ranking weights each average by how many ratings it rests on, so a lone 5-star
rating doesn't lead the shortlist. The report shows the count; still treat an average
from a handful of ratings as weak. `--min-rating` compares the plain average.

**Ties** go to the book that has been on the shelf longest, unless the request prefers
recent additions (`--prefer recent`).

**Sequels.** `--sequels` keeps only books that are the next unread step in a series the
reader has started: later than anything they've read in it, with the book before it
read. `--read-after` and `--read-before` narrow that to series whose furthest-read book
was finished in the window; a series with no finish date for that book is left out and
counted in a note. `--prefer most-read` ranks sequels by how many books the reader has
read in their series, ahead of rating and everything else, and shows them in that order
with no wildcard slot. Sequels and `most-read` need
the Read shelf, so they can't combine with `--no-series-check`. Resolve "last year" and
similar phrases to dates from today's date.

**Release dates.** Books that haven't come out yet never make the shortlist; they're
listed under **Not out yet**.

**Genres.** `--genre` matches the reader's own shelves (Goodreads) or lists (Hardcover),
and on Hardcover also the community genre tags.

**Formats.** `--format` decides from the reader's own tags first (shelves or lists such
as `kindle` or `owned`, and the source's ownership record). Failing that, the edition on
the reader's shelf can confirm a match: a shelved Kindle edition satisfies
`--format digital`. A shelved edition in another format doesn't exclude the book; it is
listed for enrichment instead, since other editions may exist.

## Output

Well-formed Markdown (or JSON with `--json`):

- **Notes**: quoted lines under the coverage line when the source couldn't apply part
  of the request (for example the rating filter on the Goodreads export). Pass these on.
- **Shortlist**: numbered candidates, each with average rating (and how many ratings),
  page count, date added, shelves, moods (Hardcover), series and position, and a link.
  A book that continues a series the reader has started also says how many books
  they've read in it and when they finished the furthest one.
  Roles: best match, strong alternative, wildcard. A shortlisted book that is out of
  series order is flagged inline and points at the **Series order** section.
- A coverage line (`Fetched N; matched M; showing K`).
- **Series order**: only when the Read-shelf check demoted a series entry. Lists the
  five affected series whose demoted books rank highest, with how far you've read and
  the earliest still-unread entry on the Want to Read shelf to pick it up from (in any
  series that book belongs to), then how many more there are; `--json` lists them all.
  Present this so the user can course-correct; don't lead with a demoted book.
- **Not out yet**: books that match the request but come out after today, with their
  release date (or year). Mention them only if the user would care, for example a
  sequel they're waiting on.
- **Needs enrichment (page count unknown)**: only when a page filter is set and a
  matching book has no page count. Look these up before excluding them.
- **Needs enrichment (format/availability unknown)**: only when `--format` is set and
  nothing in the source settles a matching book's format. Resolve these via Open
  Library by ISBN (its `physical_format` and ebook/Internet Archive links), then web
  search. Report the result **as enrichment**, and note that an edition existing is not
  proof the user can access it.

With `--compare`, the report leads with **Picked by both**, then each source's coverage
line, notes, and shortlist. Series-order and enrichment sections are left out; run one
source on its own to get them.

Present about 3 recommendations: lead with the best match and why it fits, then the
alternative and the wildcard. Enrich finalists as needed to satisfy semantic
constraints, and say when a claim (e.g. tone or length) came from enrichment rather
than the source.

### Open Library values in plain language

Map Open Library's `ebook_access` (an Internet Archive-only signal) as:

| Raw value | Say instead |
|---|---|
| `public` | "free to read online" (public domain) |
| `borrowable` | "free to borrow online (library-style, one copy at a time)" |
| `printdisabled` | "not freely readable online — the only online scan is restricted to readers with a print disability; a paid ebook may still exist" |
| `no_ebook` | "no free online edition found (a paid ebook may still exist)" |

Likewise translate `physical_format` ("paperback"/"hardcover") plainly, and always add
that Open Library only sees free/Internet Archive copies, not paid Kindle/store
availability, so a "no free edition" result is not proof the book is unavailable
digitally.

## Known limitations

- **Semantic criteria** (tone, themes, "light read") are not structured filters. Use
  Hardcover moods where present; otherwise resolve them yourself on the shortlist.
- **Series order** is matched against the Read shelf by exact series name. It misses a
  series entry with no position (omnibus, some companions), a book read outside the
  tracker, and the same world split across differently named sub-series. Treat the
  result as strong but not exhaustive; if a shortlisted book smells like a mid-series or
  companion volume, confirm before recommending it.
- **Date added** may predate the book's move onto the Want to Read shelf. Use it for
  recent-interest / long-neglected scoring, but qualify precise shelf-tenure claims.
- **Format and ownership** are only as good as what the source records. An edition
  existing is not proof the user can access it right now.
