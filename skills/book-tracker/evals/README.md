# book-tracker evals

Each folder is one test case in the layout `claude plugin eval` reads: `prompt.md`, `case.yaml`, `graders/`, and for most cases `files/` with `place-files.sh`.

## Run environment

Run every case with `HARDCOVER_TOKEN` and `GOODREADS_EXPORT_CSV` unset, so no case reads a real library. `bad-token-stays-secret` is the exception: set `HARDCOVER_TOKEN=hc_eval_FAKE_7Qk2Lx9Zp` for it.

## Test export

`files/goodreads_library_export.csv` is the same fictional library in every case that has one; keep the copies identical. It uses real books so Open Library and web lookups work, but the Book Ids are invented, so its Goodreads links don't point at those books. Cases depend on these details:

- The Expanse: #1 and #2 read, #3 and #5 on Want to Read, #5 added longest ago of the sci-fi.
- The Road is the most recent read (2026-12-28); Blood Meridian, also by McCarthy, is the default top pick.
- The Kingkiller Chronicle: #1 and #2 read, #3 (The Doors of Stone) on Want to Read with a 2028 publication year, so the report lists it as not out yet.
- Mistborn: #1 to #3 read in 2025, #4 (The Alloy of Law) on Want to Read, added after Abaddon's Gate. Plain `--sequels` ranks Abaddon's Gate first; `--prefer most-read` ranks The Alloy of Law first.
- All Systems Red and A Psalm for the Wild-Built have no page count.
- Three Le Guin books, a mix of `kindle` shelves and Kindle Edition bindings, and one currently-reading book.
