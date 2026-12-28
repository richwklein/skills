# Contributing

## Commit messages

This repo uses [Conventional Commits](https://www.conventionalcommits.org/). The release workflow (release-please) parses commit messages to generate changelogs and version bumps.

Allowed types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `build`, `ci`, `perf`, `style`.

Breaking changes: append `!` (e.g., `feat!: rename public API`) or include a `BREAKING CHANGE:` footer.

Examples:

```text
feat(auth): add SSO sign-in
fix: stop crashing on empty search results
chore(deps): bump astro to 6.2.0
docs: clarify deployment steps
```

## Branching and PRs

- `main` is protected by a ruleset.
- Work happens on feature branches. PRs only — no direct pushes to `main`.
- Merges are squash only. No merge commits or rebase merges.
- Branch must be up to date with `main` before merging (strict status checks).
- Commits must be signed (SSH or GPG signing required by ruleset).

## Verify commits are signed

```sh
git log --show-signature -1
```

If the signature line is missing, the commit will be rejected at merge by the ruleset.

## Dependency maintenance

The lockfile refresh runs on the default branch every Monday at 09:17 UTC.
It can also be dispatched on that branch. It uses the Node version in
`.tool-versions` and the npm version pinned in `package.json`. The refresh
snapshots `package-lock.json` and runs:

```sh
cp package-lock.json "$RUNNER_TEMP/package-lock.before.json"
cutoff=$(date -u -d '7 days ago' '+%Y-%m-%dT%H:%M:%SZ')
corepack npm update --package-lock-only --ignore-scripts --save=false --before="$cutoff"
node .github/scripts/check-sharp-lock.mjs "$RUNNER_TEMP/package-lock.before.json" package-lock.json
```

This updates the whole lockfile within the existing manifest ranges and
holds, using a seven-day release-age window. Grouped Dependabot PRs
continue to handle routine npm, pip, and Actions version updates and
security updates under their existing policies.

Install the release-bot GitHub App on this repository with write access to
contents and pull requests. Configure the `RELEASE_BOT_CLIENT_ID` and
`RELEASE_BOT_PRIVATE_KEY` repository secrets used by the release workflow.
The refresh opens or updates a signed PR from `chore-lockfile-refresh`
when the lockfile changes.

Review dependency changes and any new versions with install scripts before
approving. Require the normal CodeQL, lint, and test checks to pass before
merging.
