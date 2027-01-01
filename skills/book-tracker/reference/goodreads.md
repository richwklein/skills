# Source: Goodreads library export

Reads the CSV file Goodreads produces from **My Books → Import and export → Export
Library**. Goodreads retired its shelf RSS feeds in October 2026 and its shelf pages now
require signing in, so the export is the only supported way to read Goodreads shelves.

## Setup

1. On Goodreads, go to **My Books → Import and export** and choose **Export Library**.
   When the file is ready, download it (`goodreads_library_export.csv`).
2. Point the script at it with `--export PATH`, or set `GOODREADS_EXPORT_CSV` to the
   path so every run finds it.
3. Run with `--source goodreads`. Passing `--export` alone also selects Goodreads.

The export is a snapshot. When the user has changed their shelves since, ask them to
export again; otherwise recent additions won't appear.

## What it reads

- **to-read** and **read** books, from the export's exclusive shelf. Currently-reading
  books are left out.
- The reader's **shelves** (Bookshelves column), which drive `--genre` and `--format`.
- Per book: date added, the reader's rating, page count, original publication year,
  ISBN, the edition's binding (Hardcover, Paperback, Kindle Edition, Audiobook, …), and
  owned copies. Owned copies above zero counts as `owned`.
- **Date read** for books on the read shelf, used by `--read-after` and `--read-before`.
- **Series** from the title's "(Series, #N)" marker.

## What to know when presenting

- **No community ratings.** The export doesn't include average ratings. A
  `--min-rating` filter is skipped and the report says so. Pass that on, and for
  rating-driven requests look up ratings for a wider shortlist before choosing.
- **Series** rely on the title marker, so a series entry without "#N" (an omnibus, some
  companions) is treated as a standalone.
- **Binding** is the edition the reader shelved. It confirms a format match but says
  nothing about other editions, and it isn't proof of ownership.
- **Release status** comes from the year only: a book published in a future year is
  listed as not out yet, but one due later this year still counts as released. Check
  before recommending a very recent book.
- **Read dates** are often missing, especially for books marked read long ago or in
  bulk. The report says how many possible sequels a read window left out for that
  reason.

## Errors

| Message | Meaning and fix |
|---|---|
| Goodreads export not found | The path is wrong or the file moved. Check `--export` or `GOODREADS_EXPORT_CSV`. |
| … doesn't look like a Goodreads library export | The file is missing the export's columns. Ask the user to export again from Goodreads. |
| Could not read the Goodreads export | The file couldn't be opened or decoded. Ask the user to download it again. |
