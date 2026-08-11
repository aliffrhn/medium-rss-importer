# Medium RSS Importer

Export your Medium posts into files you control: portable JSON metadata, clean HTML, and locally downloaded images.

```text
Medium profile or RSS file
          │
          ▼
  medium-rss-importer
          │
          ├── articles.json
          └── articles/<slug>/
                ├── article.json
                ├── index.html
                └── images
```

It is deliberately framework-neutral. Put the generated folder in a static site, load it from React/Vite, transform it in a build script, or keep it as a portable archive.

## What it does

- Accepts `@username`, a Medium profile URL, a Medium RSS URL, or a saved RSS file.
- Extracts titles, excerpts, publication dates, categories, reading time, canonical links, and article HTML.
- Downloads article images so your copy does not depend on Medium's image CDN.
- Removes scripts, inline event handlers, iframes, and unsafe URL schemes from generated HTML.
- Writes predictable, human-readable files with no database and no runtime service.
- Uses only the Python standard library at runtime.

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/aliffrhn/medium-rss-importer.git
cd medium-rss-importer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
medium-rss-importer @your-medium-name
```

The export is written to `./medium-export` by default.

You can also run it without installing the command globally:

```bash
python -m medium_rss_importer @your-medium-name
```

## Usage

Import by username:

```bash
medium-rss-importer @aliffrhn --output ./public/medium
```

Import from a profile or feed URL:

```bash
medium-rss-importer https://aliffrhn.medium.com --output ./public/medium
medium-rss-importer https://medium.com/feed/@aliffrhn --output ./public/medium
```

Use a previously downloaded feed for repeatable or offline builds:

```bash
medium-rss-importer --feed-file ./feed.xml --output ./public/medium
```

Useful options:

```text
-o, --output PATH    Output folder (default: medium-export)
--skip-images        Keep remote image URLs instead of downloading images
--limit NUMBER       Import at most NUMBER feed items
--exclude-id ID      Skip a Medium post ID; may be repeated
--clean              Remove old article folders before writing the new export
```

Run `medium-rss-importer --help` for the complete command reference.

## Generated files

```text
medium-export/
├── articles.json
└── articles/
    └── my-article/
        ├── article.json
        ├── index.html
        ├── 01.jpg
        └── 02.png
```

`articles.json` is the collection index. Each record looks like this:

```json
{
  "id": "a0c6686b134d",
  "slug": "my-article",
  "title": "My article",
  "excerpt": "A short opening summary...",
  "publishedAt": "2026-02-01T10:30:00+00:00",
  "readingTimeMinutes": 4,
  "categories": ["Technology"],
  "sourceUrl": "https://medium.com/@name/my-article-a0c6686b134d",
  "bodyPath": "articles/my-article/index.html",
  "thumbnail": "articles/my-article/01.jpg",
  "thumbnailAlt": "Article cover"
}
```

The per-article `article.json` contains the same metadata. `index.html` contains only the article body, not a complete webpage, so you can place it inside your own layout.

## Use it with Vite or React

Export into Vite's public directory:

```bash
medium-rss-importer @your-name --output ./public/medium --clean
```

Then fetch the collection:

```js
const articles = await fetch("/medium/articles.json").then((response) => response.json())
```

To display one article, fetch `/${article.bodyPath}` below the `/medium/` base and render the returned HTML. See [`examples/vite`](examples/vite) for a complete minimal component.

Generated HTML is sanitized by the importer. If you modify the pipeline to accept content from other sources, review that content before rendering it with a framework's raw-HTML API.

## Refreshing content

Run the same command whenever you publish a new Medium post. Existing files for matching slugs are overwritten. Old article directories remain by default to avoid unexpected deletion.

Add `--clean` when you want the output to mirror the current feed exactly:

```bash
medium-rss-importer @your-name --output ./public/medium --clean
```

## Important Medium RSS limitation

This tool can only import posts present in the RSS response. Medium may expose only a limited number of recent posts and does not provide pagination through this feed.

For older posts, save or assemble an RSS/XML file containing those entries and use `--feed-file`. This project does not scrape private posts, bypass access controls, or crawl your full Medium history.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pytest
```

The test suite uses a local RSS fixture and never needs a Medium account or network access.

## Project status

This is an early open-source release. The JSON schema and CLI are intentionally small, but may evolve before version 1.0. See [CONTRIBUTING.md](CONTRIBUTING.md) before proposing a change.

## License

[MIT](LICENSE) © 2026 Alif Farhan.

