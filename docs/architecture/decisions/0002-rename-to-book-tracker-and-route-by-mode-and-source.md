# ADR-0002: Rename goodreads-next-book to book-tracker and route by mode and source

## Status

Accepted, 2027-01-01.

## Context

[ADR-0001](0001-read-shelves-from-hardcover-or-a-goodreads-export.md) makes the skill read Hardcover as well as Goodreads, so the name `goodreads-next-book` is no longer accurate. A second feature is planned: an owned mode that marks books as owned, with their format, from photos and screenshots ([#70](https://github.com/richwklein/skills/issues/70)). It needs the same sources and the same token setup.

Each skill installs on its own, so two skills cannot share code once installed. The Agent Skills format requires a skill's `name` to match its folder name. The skills installer reportedly installs only the first skill it finds with a given name. The maintainer's local copy of the skill is a plain copy, not linked to this repository.

The options considered:

- **Keep the name.** It is misleading once Hardcover is a source.
- **Rename to `next-book` and build the owned feature as a separate skill.** Each skill stays single-purpose, but the source code has to be copied into both and kept identical.
- **One skill with a mode per feature, under a broader name.** The modes share sources, code, and setup, at the cost of a description that has to cover every mode's triggers.
- **Keep the old name working through a symlink.** A symlinked folder breaks the name-must-match-folder rule and risks duplicate installs.
- **Keep a placeholder skill under the old name for a release.** It only helps other installers, and only the maintainer uses this skill.

## Decision

Rename the skill and its folder to `book-tracker`, and rename its tests to `tests/book_tracker`. Make it a clean rename, with no symlink or placeholder.

Give each feature a mode. The `book-tracker` script takes the mode as a subcommand: `book-tracker next` for the next-book recommendation now, and an owned mode later (#70).

Keep `SKILL.md` short. It picks the mode and the source, then sends the agent to the matching documents under `reference/`: one per mode, starting with `next-book.md`, and one per source, `hardcover.md` and `goodreads.md`. Mode documents hold a mode's instructions. Source documents hold each source's setup, fields, and limits, so a run loads only what applies to it.

Keep the same split in the code. Each source has its own module under `lib/sources/`, each mode has its own package under `lib/`, and the book model in `lib/model.py` is shared. Modes reach a source only through `lib/sources`, never through another source's internals.

Existing installs must be removed and `book-tracker` installed in their place. Mark the change as breaking, so release-please bumps the major version and the release notes flag it.

## Consequences

- One install and one setup serve every mode, and the source code exists once.
- The skill description must trigger on every mode's requests without growing vague. Each new mode is weighed against that.
- `SKILL.md` stays small as modes and sources grow, because details live in documents that load only when needed.
- Anyone with `goodreads-next-book` installed has to reinstall. The old name stops working.
- The name fits book-tracking work beyond choosing the next book.

## More information

- [Agent Skills specification](https://agentskills.io/specification): `name` must match the parent folder
- [vercel-labs/skills troubleshooting](https://www.mintlify.com/vercel-labs/skills/resources/troubleshooting): duplicate skill names
