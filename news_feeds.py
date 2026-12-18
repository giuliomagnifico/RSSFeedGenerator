#!/usr/bin/env python3
"""Generate headline-only RSS from the publishers' public section pages."""
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

MAX_ITEMS = 100
MAX_BYTES = 5 * 1024 * 1024
ROOT = Path(__file__).resolve().parent
SITE = "https://giuliomagnifico.github.io/RSSFeedGenerator/"
HEADERS = {
    "User-Agent": "RSSFeedGenerator/1.0 (+https://github.com/giuliomagnifico/RSSFeedGenerator)",
    "Accept": "text/html, application/xhtml+xml",
}


@dataclass(frozen=True)
class Feed:
    title: str
    website: str
    filename: str
    description: str


REUTERS = Feed(
    "Reuters Technology",
    "https://www.reuters.com/technology/",
    "reuters-technology.xml",
    "Headlines from the Reuters Technology page.",
)
AP = Feed(
    "AP News Technology",
    "https://apnews.com/technology",
    "apnews-technology.xml",
    "Headlines from the AP News Technology page.",
)


@dataclass(frozen=True)
class Article:
    title: str
    link: str
    published: Optional[datetime]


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
        url = urlsplit(urljoin(feed.website, value.strip()))
    except ValueError:
        return None
    if url.scheme not in ("http", "https") or url.username or url.password:
        return None
    host = url.hostname
    if host in ("reuters.com", "www.reuters.com") and feed == REUTERS:
        # Reuters article URLs end with an ISO date, unlike section links.
        if not re.search(r"-\d{4}-\d{2}-\d{2}/?$", url.path):
            return None
        return urlunsplit(("https", "www.reuters.com", url.path.rstrip("/") + "/", "", ""))
    if host in ("apnews.com", "www.apnews.com") and feed == AP:
        if url.path.startswith("/article/") and len(url.path) > len("/article/"):
            return urlunsplit(("https", "apnews.com", url.path.rstrip("/"), "", ""))
    return None


def clean_text(value):
    return " ".join((value or "").split())


def article_date(anchor, link, feed):
    # Only use a timestamp from a container that belongs to this one story.
    for container in [anchor, *list(anchor.parents)[:5]]:
        if container.name in ("main", "body", "html"):
            break
        links = {canonical_url(a.get("href"), feed) for a in container.select("a[href]")}
        links.discard(None)
        if links - {link}:
            break
        for node in container.select("time[datetime], [itemprop=datePublished][content]"):
            date = parse_date(node.get("datetime") or node.get("content"))
            if date:
                return date
        for node in container.select("[data-timestamp]"):
            stamp = node.get("data-timestamp", "")
            try:
                value = float(stamp)
                if value > 1e12:
                    value /= 1000
                date = datetime.fromtimestamp(value, tz=timezone.utc)
                if 2000 <= date.year <= 2100:
                    return date
            except (ValueError, OverflowError, OSError):
                pass
    return None


def parse_page(payload, feed):
    soup = BeautifulSoup(payload, "html.parser")
    # Prefer the editorial content, not links from the site's global menu.
    scope = soup.select_one("main, [role=main], .Page-content")
    if scope is None:
        raise ValueError("No main article area found; preserving existing XML")
    for unwanted in scope.select("nav, footer, aside, [role=navigation]"):
        if unwanted.parent is not None:
            unwanted.decompose()
    results = {}
    for anchor in scope.select("a[href]"):
        link = canonical_url(anchor.get("href"), feed)
        if not link:
            continue
        heading = anchor.select_one("h1, h2, h3, h4, [data-testid=Heading]")
        if heading:
            title = clean_text(heading.get_text(" ", strip=True))
        else:
            title = clean_text(anchor.get_text(" ", strip=True))
        if not title or title.lower() in ("read more", "read full story", "watch", "view more"):
            continue
        if len(title) < 12:
            continue
        published = article_date(anchor, link, feed)
        if link not in results:
            results[link] = Article(title, link, published)
        elif published and not results[link].published:
            old = results[link]
            results[link] = Article(old.title, link, published)
    return list(results.values())


def parse_feed(payload, feed):
    root = ET.fromstring(payload)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Expected an RSS document")
    articles = {}
    for item in root.findall("./channel/item"):
        link = canonical_url(item.findtext("link"), feed)
        title = clean_text(item.findtext("title"))
        published = parse_date(item.findtext("pubDate"))
        if link and title:
            articles[link] = Article(title, link, published)
    return list(articles.values())


def fetch_page(url):
    request = Request(url, headers=HEADERS)
    # Ordinary HTTP request; errors (401/403/429 etc.) propagate without retries.
    with urlopen(request, timeout=30) as response:
        if response.headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
            raise ValueError("Expected an HTML section page")
        if urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
            raise ValueError("Unexpected redirect away from publisher")
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Page is too large")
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
        if article.published:
            ET.SubElement(item, "pubDate").text = format_datetime(article.published, usegmt=True)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def generate(feed, output=None):
    output = Path(output) if output is not None else ROOT / feed.filename
    fresh = parse_page(fetch_page(feed.website), feed)
    if not fresh:
        raise ValueError(f"No valid articles for {feed.title}; preserving existing XML")
    previous = parse_feed(output.read_bytes(), feed) if output.exists() else []
    # Preserve the section's editorial order and append older, unseen stories.
    old = {article.link: article for article in previous}
    merged = {}
    for article in fresh:
        prior = old.get(article.link)
        if prior and not article.published:
            article = Article(article.title, article.link, prior.published)
        merged[article.link] = article
    for article in previous:
        merged.setdefault(article.link, article)
    articles = list(merged.values())[:MAX_ITEMS]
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
    print(f"Updated {output.name}: {len(articles)} articles ({len(fresh)} from page)")
