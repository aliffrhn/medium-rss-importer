"""Small, dependency-free HTML helpers for Medium feed content."""

from __future__ import annotations

import html
import re
import urllib.parse
from html.parser import HTMLParser


ALLOWED_TAGS = {
    "a",
    "blockquote",
    "br",
    "code",
    "em",
    "figcaption",
    "figure",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "img",
    "li",
    "ol",
    "p",
    "pre",
    "strong",
    "ul",
}
VOID_TAGS = {"br", "hr", "img"}
ALLOWED_ATTRIBUTES = {
    "a": {"href", "title"},
    "img": {"alt", "height", "src", "title", "width"},
}
SAFE_SCHEMES = {"", "http", "https", "mailto"}


def text_content(markup: str) -> str:
    text = re.sub(r"<br\s*/?>", " ", markup, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(html.unescape(text).replace("\xa0", " ").split())


def safe_url(value: str) -> bool:
    value = html.unescape(value).strip()
    if value.lower().startswith(("javascript:", "data:", "vbscript:")):
        return False
    return urllib.parse.urlparse(value).scheme.lower() in SAFE_SCHEMES


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.output: list[str] = []
        self.suppressed_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"script", "style"}:
            self.suppressed_depth += 1
            return
        if self.suppressed_depth or tag not in ALLOWED_TAGS:
            return

        clean_attrs: list[str] = []
        allowed = ALLOWED_ATTRIBUTES.get(tag, set())
        for name, value in attrs:
            name = name.lower()
            if name not in allowed or value is None:
                continue
            if name in {"href", "src"} and not safe_url(value):
                continue
            clean_attrs.append(f'{name}="{html.escape(html.unescape(value), quote=True)}"')

        if tag == "a":
            clean_attrs.extend(['target="_blank"', 'rel="noopener noreferrer"'])
        if tag == "img":
            clean_attrs.append('loading="lazy"')

        suffix = f" {' '.join(clean_attrs)}" if clean_attrs else ""
        self.output.append(f"<{tag}{suffix}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style"}:
            self.suppressed_depth = max(0, self.suppressed_depth - 1)
            return
        if not self.suppressed_depth and tag in ALLOWED_TAGS and tag not in VOID_TAGS:
            self.output.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if not self.suppressed_depth:
            self.output.append(html.escape(data, quote=False))

    def handle_entityref(self, name: str) -> None:
        if not self.suppressed_depth:
            self.output.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if not self.suppressed_depth:
            self.output.append(f"&#{name};")


def replace_iframes(markup: str) -> str:
    def replace(match: re.Match[str]) -> str:
        iframe = match.group(0)
        src_match = re.search(r"\bsrc=[\"']([^\"']+)[\"']", iframe, re.IGNORECASE)
        if not src_match:
            return ""
        src = html.unescape(src_match.group(1))
        query = urllib.parse.parse_qs(urllib.parse.urlparse(src).query)
        original_url = query.get("url", [""])[0]
        target = original_url if safe_url(original_url) else ""
        if not target:
            return ""
        escaped = html.escape(target, quote=True)
        return f'<p><a href="{escaped}">View embedded media</a></p>'

    return re.sub(r"<iframe\b.*?</iframe>", replace, markup, flags=re.IGNORECASE | re.DOTALL)


def sanitize_html(markup: str) -> str:
    parser = _Sanitizer()
    parser.feed(replace_iframes(markup.replace("\xa0", " ")))
    parser.close()
    return "".join(parser.output).strip()


def strip_opening_title(markup: str, item_title: str) -> tuple[str, str | None]:
    match = re.match(r"\s*<h[1-3]>(.*?)</h[1-3]>", markup, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return markup, None
    heading = text_content(match.group(1))
    normalize = lambda value: re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    normalized_heading = normalize(heading)
    normalized_title = normalize(item_title)
    if normalized_title not in normalized_heading and normalized_heading not in normalized_title:
        return markup, None
    original_title = heading if normalized_heading != normalized_title else None
    return markup[match.end() :].lstrip(), original_title


def extract_excerpt(markup: str, minimum_length: int = 55) -> tuple[str, str]:
    for match in re.finditer(r"<p>(.*?)</p>", markup, flags=re.IGNORECASE | re.DOTALL):
        paragraph = text_content(match.group(1))
        if len(paragraph) >= minimum_length:
            remaining = markup[: match.start()] + markup[match.end() :]
            return paragraph, remaining.strip()
    fallback = text_content(markup)
    return fallback[:220].rstrip(), markup

