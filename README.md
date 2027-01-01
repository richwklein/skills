# skills

Claude Code skills for [@richwklein](https://github.com/richwklein) repositories.

## Installation

```bash
npx skills add richwklein/skills
```

## Available skills

### repo-template-audit

Compares a local repo against a GitHub template repo to surface file drift and GitHub settings drift.

```text
/repo-template-audit <owner/repo>
```

Pass the template repo to compare against (e.g., `richwklein/repo-template-base` or `richwklein/repo-template-astro`). The skill walks the template's directory tree and fetches live GitHub settings from both repos to produce a drift report.

### prepare-image

Resizes and optimizes a source image to meet a repository's documented image rules (width, height or aspect ratio, size limit, format), or validates an existing image directory against those rules.

```text
/prepare-image <source> <output-name> [--width N] [--height N | --aspect R]
               [--fit auto|cover|pad-blur] [--position center|top|bottom|left|right|attention|entropy]
               [--max-kb N] [--dir path] [--format jpeg|keep]
/prepare-image --check [--dir path] [--width N] [--height N | --aspect R]
               [--max-kb N] [--width-mode exact|at-least]
```

The skill reads the host repository's `README.md` and `AGENTS.md` to discover image constraints, confirms parameters with you before writing, and uses `sharp` (from the host repo's `node_modules`) to EXIF-rotate, resize, and compress images. With `--height` or `--aspect` the output fills that exact box: `auto` fit crops when little is lost and otherwise centers the whole image over a blurred copy of itself (`pad-blur`).

### book-tracker

Works with your book tracker: [Hardcover](https://hardcover.app) through its API, or a Goodreads library export. Its `next` mode recommends your next read from your **Want to Read** shelf, applying request-time filters (genre, author, rating, page count, publication year, shelf age, format) and preferring long-neglected books unless none reasonably match.

```text
book-tracker next [--source hardcover|goodreads] [--export PATH] [--compare]
                  [--genre NAME] [--format digital|physical|audio|owned] [--min-rating R]
                  [--max-pages N] [--prefer neglected|recent|most-read] [--prefer-short]
                  [--sequels] [--read-after YYYY-MM-DD] [--read-before YYYY-MM-DD]
```

Ask naturally ("what should I read next", "pick a short sci-fi I've been ignoring") and the skill maps your request onto the deterministic `book-tracker` script, then enriches the shortlist via Open Library. Set `HARDCOVER_TOKEN` to a Hardcover personal access token ([read-only permissions](https://hardcover.app/account/api/keys/new?scope=read:me:content+read:library+read:lists+read:catalog) are enough), and/or point `GOODREADS_EXPORT_CSV` at the file from Goodreads' **My Books → Import and export → Export Library**. With both set, `--compare` shows each source's picks side by side.

This skill was previously `goodreads-next-book`, which read Goodreads' shelf RSS feed until Goodreads retired it in October 2026. Remove that install and add `book-tracker` in its place.

## License

[MIT](LICENSE) © Richard Klein
