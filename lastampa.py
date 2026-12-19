#!/usr/bin/env python3
"""Refresh the widget's La Stampa feed from the publisher's public RSS."""
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

import Config

SOURCE = "https://www.lastampa.it/rss/copertina.xml"
PROJECT_URL = "https://giuliomagnifico.github.io/RSSFeedGenerator/"
LIMIT = 20
MAX_BYTES = 2 * 1024 * 1024


def make_feed(payload):
    source = ET.fromstring(payload).find("channel")
    if source is None:
        raise ValueError("missing RSS channel")

    articles = {}
    for item in source.findall("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        published = (item.findtext("pubDate") or "").strip()
        url = urlsplit(link)
        if not title or url.scheme != "https" or url.netloc not in {"www.lastampa.it", "lastampa.it"}:
            continue
        try:
            date = parsedate_to_datetime(published)
            if date.tzinfo is None:
                continue
        except ValueError:
            continue
        if link not in articles or date > articles[link][0]:
            articles[link] = (date, title, published)

    if not articles:
        raise ValueError("no valid dated items in the publisher feed")

    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    for tag, value in (
        ("title", "La Stampa RSS Feed - Articoli Principali"),
        ("link", PROJECT_URL),
        ("description", "Titoli e link dal feed ufficiale di La Stampa"),
        ("language", "it-IT"),
        ("generator", "La Stampa by Giulio Magnifico"),
    ):
        ET.SubElement(channel, tag).text = value
    for link, (_, title, published) in sorted(
        articles.items(), key=lambda article: article[1][0], reverse=True
    )[:LIMIT]:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = link
        ET.SubElement(item, "guid", isPermaLink="true").text = link
        ET.SubElement(item, "pubDate").text = published

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    request = Request(SOURCE, headers={
        "User-Agent": "RSSFeedGenerator/1.0 (+" + PROJECT_URL + ")",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9",
    })
    with urlopen(request, timeout=25) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("publisher feed exceeds the size limit")

    # Validate the new XML before replacing the previous feed.
    feed = make_feed(payload)
    output = Path(Config.outputpath) / "lastampa.xml"
    pending = output.with_suffix(".xml.tmp")
    pending.write_bytes(feed)
    pending.replace(output)
    print(f"La Stampa: {len(ET.fromstring(feed).findall('./channel/item'))} articles")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, ET.ParseError) as error:
        raise SystemExit(f"La Stampa feed unchanged: {error}") from None
