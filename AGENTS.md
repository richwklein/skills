# Repository Instructions

These instructions apply to any agent (Claude Code, Copilot, etc.) working in this repository.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/) for commit messages. The release workflow (release-please) parses these to generate changelogs and version bumps.

Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `build`, `ci`, `perf`, `style`.

Breaking changes: append `!` after the type (e.g., `feat!: rename public API`) or add a `BREAKING CHANGE:` footer.

### CHANGELOG sections

`release-please-config.json` sets `changelog-sections` so the generated `CHANGELOG.md` surfaces substantive work, not just `feat`/`fix`. Visible sections: `feat` (Features), `fix` (Bug Fixes), `perf` (Performance Improvements), `refactor` (Code Refactoring), `docs` (Documentation), `chore` (Miscellaneous Chores). The remaining types (`build`, `ci`, `test`, `style`) are hidden to keep dependency-bump and CI churn out of release notes. This affects only what is listed in the changelog — it does not change which types trigger a version bump.

## Branching

- `main` is the default branch and is protected by a ruleset.
- All work happens in feature branches merged via pull request.
- Squash merges only — no merge commits, no rebase merges.
- Branches must be up to date with `main` before merging (`strict_required_status_checks_policy`).

### Branch prefixes

Name branches with a hyphen-delimited type prefix that mirrors the Conventional Commit type. The PR labeler workflow uses this prefix to apply the matching label automatically.

| Prefix                                                                                              | Label           |
| --------------------------------------------------------------------------------------------------- | --------------- |
| `feat-`, `feature-`                                                                                 | `enhancement`   |
| `fix-`, `bug-`, `bugfix-`                                                                           | `bug`           |
| `docs-`, `doc-`                                                                                     | `documentation` |
| `chore-`, `refactor-`, `test-`, `build-`, `ci-`, `perf-`, `style-`, `task-`, `maint-`, `maintenance-` | `task`        |

Example: `feature-add-search`, `fix-login-redirect`, `docs-readme-update`.

## Pull requests

This repo ships four PR templates aligned with the issue templates: `bug.md`, `enhancement.md`, `task.md`, `documentation.md` in `.github/PULL_REQUEST_TEMPLATE/`.

Pick one by appending `?template=<name>.md` to the compare URL, for example:

```text
https://github.com/<owner>/<repo>/compare/main...<branch>?template=enhancement.md
```

Type labels (`bug`, `enhancement`, `task`, `documentation`) are applied automatically by the PR labeler workflow based on the branch prefix above. Apply `breaking-change` manually when a PR introduces a backwards-incompatible change.

## Required local checks

Before pushing, run `make check` to verify formatting, lint, and tests locally. The workflows that gate merge are `analyze` (CodeQL), `lint`, and `test`.

## Drift audit

Install the audit skill: `npx skills add richwklein/skills`

Run `/repo-template-audit richwklein/repo-template-base` to check that template-tracked files and GitHub repo settings still match the template.

## Skill authoring

See [CONVENTIONS.md](CONVENTIONS.md) for the full skill authoring specification (uses RFC 2119 language).

## Architecture decision records

ADRs under `docs/architecture/decisions/` are task-specific reference material. Do not load them into context at session startup or read the whole directory by default.

When a task evaluates or changes a skill's architecture or repository-wide tooling, or explicitly references an ADR, scan the [decision index](docs/architecture/decisions/index.md) for applicable titles, then read only the relevant records. Follow links to additional records only when needed to resolve a constraint or supersession. Check each record's status: Proposed drafts provide context, not approved requirements.

Skip ADR discovery for dependency bumps, formatting, and isolated fixes that do not affect an architectural decision. Use plain links for discovery; do not add automatic imports of ADR contents to agent instruction files.
