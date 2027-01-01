# ADR-0001: Read shelves from Hardcover or a Goodreads library export

## Status

Accepted, 2027-01-01.

## Context

The next-book skill, then called `goodreads-next-book`, read the Want to Read and Read shelves by paging through Goodreads' shelf RSS feed. Goodreads retired shelf RSS on 2026-10-28. Every `/review/list_rss/` URL now returns 404, shelf pages require signing in, and Goodreads has issued no developer API keys since 2020.

The options considered:

- **Goodreads' public shelf widget** needs no sign-in, but returns at most 100 books a request. By 2027-01-01 it ignored sort order as well, so every request returned the same 100. It carries only title, author, book id, and the reader's rating.
- **Scraping with a signed-in session cookie** returns everything, but turns a login cookie into a stored secret, runs into bot challenges, and likely breaks Goodreads' terms.
- **The Goodreads library export** (My Books → Import and export) is official and covers every shelf, but is manual. As of 2027-01-01 its columns include Book Id, Title, Author, ISBN, ISBN13, My Rating, Binding, Number of Pages, Year Published, Original Publication Year, Date Added, Bookshelves, Exclusive Shelf, and Owned Copies. It has no community average rating.
- **Hardcover** imports the Goodreads export and offers a GraphQL API (beta) with personal access tokens. It returns date added, page count, community rating, release year, ISBN, series with positions, community genre and mood tags, the reader's lists, an owned field, and the shelved edition's format. Its ratings come from a much smaller community than Goodreads'.
- **StoryGraph** and **Fable** have no API. **Readwise Books** has one, but it returns no series, genres, or community rating.

The maintainer wants to use Hardcover and Goodreads side by side before settling on one.

## Decision

Read from two sources. Filtering, scoring, the series-order check, and output stay shared.

**Hardcover.** Call the GraphQL API with a personal access token taken only from the `HARDCOVER_TOKEN` environment variable, never a command-line argument, which other processes can see. Read Want to Read and Read, paging past the API's per-request row cap, plus the reader's lists. Map the data as follows:

- **Series:** use the featured series when it has a position, otherwise the first series entry that has one. Build read-shelf progress from every series a read book belongs to, so a book filed under two series still counts toward both.
- **Shelves:** the reader's list names become shelf tags.
- **Ownership:** a true owned field adds the `owned` tag.
- **Edition format:** use the edition's format label and its reading format (print, audiobook, or ebook).
- **Tags:** keep community genre and mood tags on each book for filtering and for the agent.
- **Ratings:** rank by the community average weighted by how many ratings it rests on. Pull each average toward the shelf's typical rating as if it had 25 more ratings at that value, and score a book with no ratings at the typical rating. A single 5-star rating then can't lead the shortlist. The minimum-rating filter still uses the plain average.
- **Dates:** keep each book's release date, and the last read date for read books. A release date after today keeps a book off the shortlist and lists it as not out yet. The read date of a series' furthest-read book decides sequel read windows.

The token needs only read permissions: `read:me:content`, `read:library`, `read:lists`, and `read:catalog`. Tokens created before August 2026 have full access, so the setup docs recommend a read-only token and link to Hardcover's new-token form with those permissions already ticked. When Hardcover answers a missing permission with `403 insufficient_scope`, report the permission in plain words and give that link, with the missing permission added. Rely on that response rather than checking permissions up front, since Hardcover names what is missing. A mode that writes must document the write permissions it adds.

**Goodreads library export.** Read the CSV from `--export PATH` or the `GOODREADS_EXPORT_CSV` environment variable. Map the data as follows:

- **Shelves:** take to-read and read books from Exclusive Shelf, and shelf tags from Bookshelves.
- **Series:** parse the title's "(Series, #N)" marker.
- **Ownership:** Owned Copies above zero adds the `owned` tag.
- **Edition format:** take it from Binding.
- **Ratings:** there is no community rating. A minimum-rating filter is skipped with a note in the output, and rating adds nothing to the score. Many books then score the same, so ties go to the book on the shelf longest unless the request prefers recent additions.
- **Dates:** take the read date from Date Read. There is no release date, so a book only counts as not out yet when its publication year is in the future.

**Choosing a source.** `--source hardcover|goodreads` wins. Without it, `--export` means Goodreads. Otherwise use Hardcover when `HARDCOVER_TOKEN` is set, else the Goodreads export when `GOODREADS_EXPORT_CSV` is set. When both are configured, Hardcover is the default because its data is live. `--compare` runs the same request against both sources and reports each shortlist and the books both picked.

**Edition format is a positive signal only.** A matching shelved edition satisfies `--format`. A mismatch is treated like an untagged book and listed for enrichment, because the shelved edition records what the reader picked, not what exists. The reader's own shelf tags and the owned field stay decisive.

Remove the RSS reader, `GOODREADS_USER_ID`, `GOODREADS_TO_READ_RSS_URL`, and the RSS-only `--per-page`, `--shelf`, and `--series-shelf` options. Use the Python standard library only. Never print, log, or echo the token, including in error messages. Tests use synthetic fixtures, never a real reader's library or token. Writing to either service is out of scope here; the owned mode ([#70](https://github.com/richwklein/skills/issues/70)) covers it.

## Consequences

- Goodreads data is only as fresh as the reader's last export. Refreshing it means exporting again.
- Rating filters differ by source: unavailable for the Goodreads export, and based on far fewer ratings on Hardcover.
- Hardcover's API is beta, and its tokens can be reset. If the API changes, the Goodreads export keeps working.
- Both sources give the format and series checks more to work with than the RSS feed did.
- Two sources mean two parsers and two sets of fixtures to maintain.

## More information

- [Goodreads help: RSS feeds have been retired](https://help.goodreads.com/s/announcements/a03ar00001MMNGwAAP/rss-feeds-have-been-retired)
- [onursenture/onursenture.github.com #38](https://github.com/onursenture/onursenture.github.com/pull/38): `/review/list_rss/` returning 404 since 2026-10-28
- [Hardcover API documentation](https://docs.hardcover.app)
- [ADR-0002](0002-rename-to-book-tracker-and-route-by-mode-and-source.md): the skill's name and structure
