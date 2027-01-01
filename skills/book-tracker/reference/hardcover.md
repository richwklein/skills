# Source: Hardcover

Reads the reader's shelves live from the [Hardcover](https://hardcover.app) API. The API
is in beta.

## Setup

1. Create a personal access token with read-only permissions.
   [This link](https://hardcover.app/account/api/keys/new?scope=read:me:content+read:library+read:lists+read:catalog)
   opens Hardcover's new-token form with them already ticked: `read:me:content`,
   `read:library`, `read:lists` and `read:catalog`. Hardcover lets you choose how long
   the token stays valid.
2. Make it available as `HARDCOVER_TOKEN` in the environment, for example by exporting
   it from a shell profile or a `.env` file the profile loads. Loading that file is the
   shell's job, not the script's.
3. Run with `--source hardcover`, or leave `--source` off: Hardcover is the default
   whenever the token is set.

The token is a secret. Never ask the user to paste it into the conversation, and never
pass it as an argument. If the user's library isn't on Hardcover yet, they can import
a Goodreads library export there first.

`next` only reads. A token made before August 2026 has full access to the account,
including deleting it, so suggest replacing it with a read-only one.

## What it reads

- **Want to Read** and **Read** shelves. The Read shelf drives the series-order check
  and is skipped with `--no-series-check`.
- The reader's **lists**, which act as shelves: a list named "Fantasy" or "Owned"
  matches `--genre fantasy` or `--format owned`. Lists imported from Goodreads keep
  their shelf names.
- Per book: date added, the reader's rating, page count, release date, ISBN,
  community average rating and how many ratings it rests on, community genre and mood
  tags, series and position, the owned field, and the format of the edition on the
  shelf. Read books also carry when the reader last finished them.

A run makes about four requests, plus one more for every 500 books on a shelf, well
within Hardcover's rate limits.

## What to know when presenting

- **Ratings** come from Hardcover's community, which is far smaller than Goodreads'.
  The report shows the ratings count; treat an average from a handful of ratings as weak.
- **Moods** ("dark", "funny", "hopeful", …) answer many tone requests directly. Say
  they come from Hardcover readers.
- **Series** come from Hardcover's series data, not the title. A book filed under more
  than one series (for example a 3-volume and an 8-volume edition of the same cycle)
  uses its featured series, and read progress counts toward every series a read book
  belongs to.
- **Ownership** is the owned field, or membership in a list named like "Owned". A
  Goodreads import brings the owned shelf across as a list and leaves the owned field
  unset.
- **Edition format** is whichever edition the book is shelved under. After a Goodreads
  import that's the edition the import matched, not necessarily the copy the reader has.
- **Import gaps.** Books Hardcover couldn't match on import are missing. If the user
  says a book is on their list but it doesn't appear, that is the likely reason.

## Errors

| Message | Meaning and fix |
|---|---|
| Hardcover rejected the token | The token expired or was reset. Create a new one and update `HARDCOVER_TOKEN`. |
| The token … doesn't allow book-tracker to … | The token is missing a permission. Give the user the link from the message, which opens the new-token form with the needed permissions ticked, then update `HARDCOVER_TOKEN`. |
| Hardcover is limiting requests | Too many requests in a short time. Wait a minute and retry. |
| Hardcover refused the request: … | Hardcover blocked the request for a reason other than permissions. Report the reason. |
| Could not reach the Hardcover API | Network problem or outage. Retry, or use `--source goodreads` if an export is available. |
| Hardcover API error: … | The API refused the request, often after a beta change. Report it; the Goodreads export still works. |
| Could not read your Read shelf | The recommendation still stands, without the series-order check. |
