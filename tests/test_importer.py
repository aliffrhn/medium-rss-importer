from __future__ import annotations

import json
from pathlib import Path

import pytest

from medium_rss_importer.importer import ImportOptions, import_feed, parse_feed, resolve_feed_url


FIXTURE = Path(__file__).parent / "fixtures" / "feed.xml"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("aliffrhn", "https://medium.com/feed/@aliffrhn"),
        ("@aliffrhn", "https://medium.com/feed/@aliffrhn"),
        ("https://medium.com/@aliffrhn", "https://medium.com/feed/@aliffrhn"),
        ("https://aliffrhn.medium.com", "https://aliffrhn.medium.com/feed"),
        ("https://medium.com/feed/@aliffrhn", "https://medium.com/feed/@aliffrhn"),
    ],
)
def test_resolve_feed_url(source: str, expected: str) -> None:
    assert resolve_feed_url(source) == expected


def test_rejects_non_medium_url() -> None:
    with pytest.raises(ValueError, match="medium.com"):
        resolve_feed_url("https://example.com/feed")


def test_parse_feed_extracts_portable_metadata_and_sanitizes_html() -> None:
    articles = parse_feed(FIXTURE.read_bytes())
    first = articles[0]

    assert len(articles) == 2
    assert first["id"] == "a0c6686b134d"
    assert first["slug"] == "a-practical-first-article"
    assert first["categories"] == ["Technology", "Learning"]
    assert first["publishedAt"] == "2026-02-01T10:30:00+00:00"
    assert first["readingTimeMinutes"] == 1
    assert "<h3>A practical first article</h3>" not in first["bodyHtml"]
    assert "<script" not in first["bodyHtml"]
    assert "onclick" not in first["bodyHtml"]
    assert 'rel="noopener noreferrer"' in first["bodyHtml"]
    assert "alert('not included')" not in first["bodyHtml"]
    assert "View embedded media" in articles[1]["bodyHtml"]


def test_import_writes_json_html_and_local_images(tmp_path: Path) -> None:
    def fake_image_fetcher(url: str) -> tuple[bytes, str]:
        assert url == "https://cdn-images-1.medium.com/example.png"
        return b"fake png", "image/png"

    output = tmp_path / "export"
    articles = import_feed(
        FIXTURE.read_bytes(), ImportOptions(output=output), image_fetcher=fake_image_fetcher
    )

    index = json.loads((output / "articles.json").read_text())
    first_dir = output / "articles" / "a-practical-first-article"
    body = (first_dir / "index.html").read_text()
    article_json = json.loads((first_dir / "article.json").read_text())

    assert len(articles) == 2
    assert len(index) == 2
    assert article_json["bodyPath"] == "articles/a-practical-first-article/index.html"
    assert article_json["thumbnail"] == "articles/a-practical-first-article/01.png"
    assert (first_dir / "01.png").read_bytes() == b"fake png"
    assert 'src="./01.png"' in body


def test_limit_exclusion_and_skip_images(tmp_path: Path) -> None:
    articles = import_feed(
        FIXTURE.read_bytes(),
        ImportOptions(
            output=tmp_path,
            download_images=False,
            limit=1,
            excluded_ids=frozenset({"a0c6686b134d"}),
        ),
    )
    assert [article["id"] for article in articles] == ["ada7a4942f84"]


def test_skip_images_keeps_remote_thumbnail(tmp_path: Path) -> None:
    articles = import_feed(
        FIXTURE.read_bytes(),
        ImportOptions(output=tmp_path, download_images=False, limit=1),
    )
    assert articles[0]["thumbnail"] == "https://cdn-images-1.medium.com/example.png"
    assert articles[0]["thumbnailAlt"] == "A useful diagram"


def test_invalid_feed_has_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="valid RSS/XML"):
        import_feed(b"<not-rss", ImportOptions(output=tmp_path))


def test_clean_removes_stale_article_directories(tmp_path: Path) -> None:
    stale = tmp_path / "articles" / "old-post"
    stale.mkdir(parents=True)
    (stale / "keep.txt").write_text("stale")

    import_feed(
        FIXTURE.read_bytes(),
        ImportOptions(output=tmp_path, download_images=False, clean=True, limit=1),
    )
    assert not stale.exists()
