# Contributing

Thanks for helping make Medium RSS Importer more useful.

## Before opening a change

- Search existing issues and pull requests.
- Open an issue first for a new output format, breaking CLI change, or large refactor.
- Keep the importer framework-neutral and avoid mandatory runtime dependencies unless they solve a clear problem.
- Do not add real private feeds, credentials, access tokens, or copyrighted article archives to fixtures.

Small bug fixes, documentation corrections, and test improvements can go directly to a pull request.

## Local setup

```bash
git clone https://github.com/aliffrhn/medium-rss-importer.git
cd medium-rss-importer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pytest
```

## Pull requests

1. Add or update tests for behavior changes.
2. Run `pytest` locally.
3. Update the README when CLI behavior or generated files change.
4. Keep commits focused and describe the user-visible outcome in the pull request.

By contributing, you agree that your contributions are licensed under the project's MIT License.

