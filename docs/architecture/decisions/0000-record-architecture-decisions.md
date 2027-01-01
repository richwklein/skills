# ADR-0000: Record architecture decisions

## Status

Accepted, 2027-01-01.

## Context

This repository publishes several agent skills. Each skill's design choices, such as where it reads data, what it is called, and how it relates to other skills, have so far lived only in issues, pull requests, and commit messages. [CONVENTIONS.md](../../../CONVENTIONS.md) specifies how to author any skill, but not why a particular skill works the way it does.

The maintainer's other projects record decisions in Michael Nygard's format with numbered titles, and keep longer design proposals separate from decision records.

Goodreads retiring its shelf RSS feed forces the first decisions worth recording here: where the Goodreads-based skill now reads books, and what it should be called. Earlier decisions are not backfilled.

## Decision

Use the Nygard core sections: **Status**, **Context**, **Decision**, and **Consequences**. Name files `NNNN-kebab-title.md` and titles `ADR-NNNN: Title`. Keep one substantial decision per record, beginning with this convention at ADR-0000.

Use the `adr-tools` CLI to create records and generate the committed [index](index.md). The root `.adr-dir` points to this directory. The repository pins adr-tools in [`.tool-versions`](../../../.tool-versions); install it through asdf. Create a record with `adr new <title>`, and regenerate the index after adding or retitling one:

```sh
adr generate toc > docs/architecture/decisions/index.md
make fix-md
```

Record a decision that shapes a skill's architecture, such as its data sources, external services, naming and compatibility, or its relationship to other skills, and any decision about repository-wide tooling. Rules that every skill must follow stay in CONVENTIONS.md.

Write a new ADR when proposing a substantial choice, before implementing it. Describe the problem, options, chosen approach, and tradeoffs. Start at **Proposed** and change the status to **Accepted** when the maintainer approves the decision. The CLI's default Accepted scaffold must be changed to Proposed for unreviewed drafts. Link the applicable ADR from the pull request that implements it.

Once accepted, preserve a record's body as decision history. Change its status notice and link to a new ADR when superseding or amending it. New implementation learnings belong in the relevant issue, PR, or a separate design document. Longer proposals belong under `docs/architecture/design/`.

Add a **More information** section for source links. Do not add sections that list files to maintain or checklists that restate the decision; contributors and agents find the affected code by searching it, and such lists go stale as files move. When a rule cannot be seen in the code, such as a manual check or a test fixture to extend, state it in the Decision.

## Consequences

- Contributors can find why a skill works the way it does without reconstructing issue and commit history.
- The format matches the maintainer's other projects, and the ADR CLI can list records and generate navigation.
- Choices can be reviewed before implementation, with their rationale available to guide the work.
- Accepted history remains stable, at the cost of writing a new record when a meaningful decision changes.
- Records stay short and do not drift as files move. Lengthy designs become separate documents rather than expanding an ADR.
