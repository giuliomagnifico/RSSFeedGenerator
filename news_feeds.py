#!/usr/bin/env python3
"""Generate headline-only RSS from public publisher-specific upstream feeds."""
import os
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

MAX_ITEMS = 100
MAX_BYTES = 5 * 1024 * 1024
ROOT = Path(__file__).resolve().parent
SITE = "https://giuliomagnifico.github.io/RSSFeedGenerator/"
HEADERS = {
    "User-Agent": "RSSFeedGenerator/1.0 (+https://github.com/giuliomagnifico/RSSFeedGenerator)",
    "Accept": "application/rss+xml, application/xml, text/xml",
}


@dataclass(frozen=True)
class Feed:
    title: str
    website: str
    upstream: str
    filename: str
    description: str


REUTERS = Feed(
    "Reuters Technology",
    "https://www.reuters.com/technology/",
    "https://news.google.com/rss/search?q=when%3A7d+site%3Areuters.com%2Ftechnology&hl=en-US&gl=US&ceid=US%3Aen",
    "reuters-technology.xml",
    "Reuters technology headlines indexed by Google News.",
)
AP = Feed(
    "AP News Technology",
    "https://apnews.com/technology",
    "https://flipboard.com/@associatedpress/technology-uvt65hdqz.rss",
    "apnews-technology.xml",
    "Technology headlines selected by Associated Press on Flipboard.",
)


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    published: datetime


def parse_date(value):
    if not value:
        return None
    try:
        try:
            result = parsedate_to_datetime(value)
        except (ValueError, TypeError, IndexError, OverflowError):
            result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)
        return result.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        return None


def canonical_url(value, feed):
    if not value:
        return None
    try:
        url = urlsplit(value.strip())
    except ValueError:
        return None
    if url.scheme not in ("http", "https") or url.username or url.password:
        return None
    host = url.hostname
    if host in ("reuters.com", "www.reuters.com") and feed == REUTERS:
        if not url.path.startswith("/technology/") or url.path.rstrip("/").count("/") < 2:
            return None
        return urlunsplit(("https", "www.reuters.com", url.path.rstrip("/") + "/", "", ""))
    if host == "news.google.com" and feed == REUTERS:
        prefixes = ("/rss/articles/", "/articles/", "/read/")
        if any(url.path.startswith(prefix) and len(url.path) > len(prefix) for prefix in prefixes):
            # Keep Google's stable article link rather than trying to decode private endpoints.
            return urlunsplit(("https", host, url.path, "", ""))
    if host in ("apnews.com", "www.apnews.com") and feed == AP:
        if url.path.startswith("/article/") and len(url.path) > len("/article/"):
            return urlunsplit(("https", "apnews.com", url.path.rstrip("/"), "", ""))
    return None


def parse_feed(payload, feed):
    root = ET.fromstring(payload)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Expected an RSS document")
    articles = {}
    for item in root.findall("./channel/item"):
        link = canonical_url(item.findtext("link"), feed)
        title = " ".join((item.findtext("title") or "").split())
        published = parse_date(item.findtext("pubDate"))
        if feed == REUTERS:
            source = (item.findtext("source") or "").strip().lower()
            if source and source != "reuters":
                continue
            if title.endswith(" - Reuters"):
                title = title[:-len(" - Reuters")].strip()
        if not link or not title or not published:
            continue
        article = Article(title, link, published)
        if link not in articles or published >= articles[link].published:
            articles[link] = article
    return list(articles.values())


def fetch_feed(url):
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=30) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Upstream feed is too large")
    return payload


def build_feed(articles, feed):
    root = ET.Element("rss", version="2.0", attrib={
        "xmlns:atom": "http://www.w3.org/2005/Atom",
    })
    channel = ET.SubElement(root, "channel")
    for tag, value in (
        ("title", feed.title),
        ("link", feed.website),
        ("description", feed.description),
        ("language", "en-US"),
        ("generator", "RSSFeedGenerator by Giulio Magnifico"),
    ):
        ET.SubElement(channel, tag).text = value
    ET.SubElement(channel, "atom:link", {
        "href": SITE + feed.filename,
        "rel": "self",
        "type": "application/rss+xml",
    })
    for article in articles:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = article.title
        ET.SubElement(item, "link").text = article.link
        ET.SubElement(item, "guid", isPermaLink="true").text = article.link
        ET.SubElement(item, "pubDate").text = format_datetime(article.published, usegmt=True)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def generate(feed, output=None):
    output = Path(output) if output is not None else ROOT / feed.filename
    fresh = parse_feed(fetch_feed(feed.upstream), feed)
    if not fresh:
        raise ValueError(f"No valid articles for {feed.title}; preserving existing XML")
    previous = parse_feed(output.read_bytes(), feed) if output.exists() else []
    merged = {article.link: article for article in previous}
    merged.update({article.link: article for article in fresh})
    articles = sorted(merged.values(), key=lambda article: (article.published, article.link), reverse=True)[:MAX_ITEMS]
    payload = build_feed(articles, feed)
    if not parse_feed(payload, feed):
        raise ValueError("Generated feed is invalid; preserving existing XML")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=output.parent, delete=False) as handle:
            temporary = handle.name
            handle.write(payload)
        os.replace(temporary, output)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
    print(f"Updated {output.name}: {len(articles)} articles ({len(fresh)} from upstream)")
