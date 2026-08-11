"""Feed parsing, image localization, and portable bundle writing."""

from __future__ import annotations

import html
import json
import math
import mimetypes
import re
import shutil
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable

from .html_tools import extract_excerpt, sanitize_html, strip_opening_title, text_content


CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"
USER_AGENT = "medium-rss-importer/0.1 (+https://github.com/aliffrhn/medium-rss-importer)"
ImageFetcher = Callable[[str], tuple[bytes, str | None]]


@dataclass(frozen=True)
class ImportOptions:
    output: Path
    download_images: bool = True
    clean: bool = False
    limit: int | None = None
    excluded_ids: frozenset[str] = frozenset()


def resolve_feed_url(source: str) -> str:
    source = source.strip()
    if not source:
        raise ValueError("Medium username or feed URL cannot be empty")
    if source.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(source)
        if not parsed.netloc.lower().endswith("medium.com"):
            raise ValueError("Only medium.com profile and feed URLs are supported")
        if "/feed/" in parsed.path or parsed.path.startswith("/feed"):
            return source
        path = parsed.path.rstrip("/")
        if not path:
            if parsed.netloc.lower() != "medium.com":
                return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, "/feed", "", "", ""))
            raise ValueError("The Medium URL must point to a profile")
        return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, f"/feed{path}", "", "", ""))
    username = source.removeprefix("@").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", username):
        raise ValueError("Medium usernames may contain letters, numbers, dots, dashes, and underscores")
    return f"https://medium.com/feed/@{username}"


def fetch_bytes(url: str, *, accept: str = "*/*", timeout: int = 45) -> tuple[bytes, str | None]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(), response.headers.get("Content-Type")


def fetch_image(url: str) -> tuple[bytes, str | None]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            return fetch_bytes(url, accept="image/avif,image/webp,image/apng,image/*,*/*;q=0.8", timeout=60)
        except Exception as error:  # pragma: no cover - timing/network branch
            last_error = error
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    assert last_error is not None
    raise last_error


def clean_slug(url: str, fallback: str) -> str:
    final_segment = urllib.parse.urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    value = re.sub(r"-[a-f0-9]{10,16}$", "", final_segment, flags=re.IGNORECASE)
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not value:
        value = re.sub(r"[^a-z0-9]+", "-", fallback.lower()).strip("-")
    return value or "untitled"


def post_id(item: ET.Element) -> str:
    guid = item.findtext("guid", default="").strip()
    if guid:
        return guid.rstrip("/").rsplit("/", 1)[-1]
    link = item.findtext("link", default="").split("?", 1)[0]
    match = re.search(r"-([a-f0-9]{10,16})$", urllib.parse.urlparse(link).path, re.IGNORECASE)
    return match.group(1) if match else link


def image_extension(url: str, content_type: str | None) -> str:
    suffix = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if suffix in {".jpeg", ".jpg", ".png", ".gif", ".webp", ".avif"}:
        return ".jpg" if suffix == ".jpeg" else suffix
    mime = (content_type or "").split(";", 1)[0]
    guessed = mimetypes.guess_extension(mime) if mime else None
    return ".jpg" if guessed in {".jpe", ".jpeg"} else (guessed or ".jpg")


def localize_images(
    markup: str,
    article_dir: Path,
    title: str,
    image_fetcher: ImageFetcher,
) -> tuple[str, str | None, str]:
    matches = list(re.finditer(r'<img\b[^>]*?src="([^"]+)"[^>]*>', markup, re.IGNORECASE | re.DOTALL))
    urls = [match.group(1) for match in matches if "medium.com/_/stat" not in match.group(1)]
    if not urls:
        return markup, None, f"{title} article thumbnail"

    article_dir.mkdir(parents=True, exist_ok=True)
    replacements: dict[str, str] = {}
    hero_url = urls[0]
    hero_tag = next(match.group(0) for match in matches if match.group(1) == hero_url)
    alt_match = re.search(r'alt="([^"]*)"', hero_tag, re.IGNORECASE)
    hero_alt = html.unescape(alt_match.group(1)).strip() if alt_match else ""

    for index, url in enumerate(dict.fromkeys(urls), start=1):
        try:
            data, content_type = image_fetcher(html.unescape(url))
        except Exception as error:
            print(f"warning: could not download {url}: {error}")
            continue
        filename = f"{index:02d}{image_extension(url, content_type)}"
        (article_dir / filename).write_bytes(data)
        replacements[url] = f"./{filename}"

    def replace(match: re.Match[str]) -> str:
        original = match.group(1)
        if "medium.com/_/stat" in original:
            return ""
        replacement = replacements.get(original)
        return match.group(0).replace(original, replacement) if replacement else match.group(0)

    localized = re.sub(
        r'<img\b[^>]*?src="([^"]+)"[^>]*>', replace, markup, flags=re.IGNORECASE | re.DOTALL
    )
    thumbnail = replacements.get(hero_url)
    return localized, thumbnail, hero_alt or f"{title} article thumbnail"


def remote_thumbnail(markup: str, title: str) -> tuple[str | None, str]:
    for match in re.finditer(r'<img\b[^>]*?src="([^"]+)"[^>]*>', markup, re.IGNORECASE | re.DOTALL):
        if "medium.com/_/stat" in match.group(1):
            continue
        alt_match = re.search(r'alt="([^"]*)"', match.group(0), re.IGNORECASE)
        alt = html.unescape(alt_match.group(1)).strip() if alt_match else ""
        return html.unescape(match.group(1)), alt or f"{title} article thumbnail"
    return None, f"{title} article thumbnail"


def parse_feed(feed_bytes: bytes, excluded_ids: frozenset[str] = frozenset()) -> list[dict[str, object]]:
    try:
        root = ET.fromstring(feed_bytes)
    except ET.ParseError as error:
        raise ValueError(f"Feed is not valid RSS/XML: {error}") from error
    items = root.findall("./channel/item")
    if not items:
        raise ValueError("Feed does not contain any RSS items")
    articles: list[dict[str, object]] = []

    for item in items:
        identifier = post_id(item)
        if identifier in excluded_ids:
            continue
        title = item.findtext("title", default="Untitled").strip() or "Untitled"
        source_url = item.findtext("link", default="").split("?", 1)[0]
        slug = clean_slug(source_url, title)
        raw_markup = item.findtext(f"{{{CONTENT_NS}}}encoded", default="")
        body_html = sanitize_html(raw_markup)
        body_html, original_title = strip_opening_title(body_html, title)
        excerpt, body_html = extract_excerpt(body_html)
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", default=""))
        except (TypeError, ValueError) as error:
            raise ValueError(f"Article {title!r} has an invalid or missing publication date") from error
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        categories = [value.text.strip() for value in item.findall("category") if value.text and value.text.strip()]
        word_count = len(text_content(body_html).split()) + len(excerpt.split())
        article: dict[str, object] = {
            "id": identifier,
            "slug": slug,
            "title": title,
            "excerpt": excerpt,
            "publishedAt": published.isoformat(),
            "readingTimeMinutes": max(1, math.ceil(word_count / 230)),
            "categories": categories,
            "sourceUrl": source_url,
            "bodyHtml": body_html,
        }
        if original_title:
            article["originalTitle"] = original_title
        articles.append(article)
    return articles


def import_feed(
    feed_bytes: bytes,
    options: ImportOptions,
    *,
    image_fetcher: ImageFetcher = fetch_image,
) -> list[dict[str, object]]:
    articles = parse_feed(feed_bytes, options.excluded_ids)
    if options.limit is not None:
        articles = articles[: options.limit]

    output = options.output.resolve()
    articles_root = output / "articles"
    if options.clean and articles_root.exists():
        shutil.rmtree(articles_root)
    articles_root.mkdir(parents=True, exist_ok=True)

    metadata: list[dict[str, object]] = []
    for article in articles:
        body_html = str(article.pop("bodyHtml"))
        article_dir = articles_root / str(article["slug"])
        article_dir.mkdir(parents=True, exist_ok=True)
        thumbnail: str | None = None
        thumbnail_alt = f"{article['title']} article thumbnail"
        if options.download_images:
            body_html, thumbnail, thumbnail_alt = localize_images(
                body_html, article_dir, str(article["title"]), image_fetcher
            )
        else:
            thumbnail, thumbnail_alt = remote_thumbnail(body_html, str(article["title"]))
        article["bodyPath"] = f"articles/{article['slug']}/index.html"
        if thumbnail:
            article["thumbnail"] = (
                f"articles/{article['slug']}/{thumbnail.removeprefix('./')}"
                if thumbnail.startswith("./")
                else thumbnail
            )
            article["thumbnailAlt"] = thumbnail_alt
        (article_dir / "index.html").write_text(body_html + "\n", encoding="utf-8")
        (article_dir / "article.json").write_text(
            json.dumps(article, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        metadata.append(article)

    output.mkdir(parents=True, exist_ok=True)
    (output / "articles.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return metadata


def import_from_source(
    source: str,
    options: ImportOptions,
    *,
    image_fetcher: ImageFetcher = fetch_image,
) -> list[dict[str, object]]:
    feed_bytes, _ = fetch_bytes(resolve_feed_url(source), accept="application/rss+xml,application/xml,text/xml")
    return import_feed(feed_bytes, options, image_fetcher=image_fetcher)
