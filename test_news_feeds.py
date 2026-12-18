import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from news_feeds import AP, REUTERS, MAX_ITEMS, build_feed, generate, parse_feed


def rss(*items):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    for title, link, date, source in items:
        item = ET.SubElement(channel, "item")
        for tag, value in (("title", title), ("link", link), ("pubDate", date), ("source", source)):
            if value:
                ET.SubElement(item, tag).text = value
    return ET.tostring(root)


DATE = "Fri, 18 Dec 2026 05:00:00 GMT"
EARLIER = "Thu, 17 Dec 2026 05:00:00 GMT"


class NewsFeedTests(unittest.TestCase):
    def test_reuters_filters_and_normalizes(self):
        payload = rss(
            ("Headline - Reuters", "https://news.google.com/rss/articles/ABC?oc=5", DATE, "Reuters"),
            ("Headline - Reuters", "https://news.google.com/rss/articles/ABC?hl=en", DATE, "Reuters"),
            ("Other", "https://news.google.com/rss/articles/DEF", DATE, "Other publisher"),
            ("Invalid", "https://example.com/technology/story", DATE, "Reuters"),
            ("Bad date", "https://news.google.com/rss/articles/XYZ", "invalid", "Reuters"),
            ("Section", "https://www.reuters.com/technology/", DATE, "Reuters"),
        )
        articles = parse_feed(payload, REUTERS)
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].title, "Headline")
        self.assertEqual(articles[0].link, "https://news.google.com/rss/articles/ABC")

    def test_ap_keeps_original_links(self):
        payload = rss(
            ("Headline & detail", "https://apnews.com/article/technology-abc?utm_source=flipboard", DATE, ""),
            ("Another", "https://example.org/article/abc", DATE, ""),
            ("Section", "https://apnews.com/technology", DATE, ""),
        )
        articles = parse_feed(payload, AP)
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].link, "https://apnews.com/article/technology-abc")
        self.assertEqual(parse_feed(build_feed(articles, AP), AP), articles)
        item = ET.fromstring(build_feed(articles, AP)).find("./channel/item")
        self.assertEqual(item.findtext("guid"), articles[0].link)
        self.assertEqual(item.find("description"), None)

    def test_merge_and_sort(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            previous = rss(("Old", "https://apnews.com/article/old", EARLIER, ""))
            fresh = rss(("New", "https://apnews.com/article/new", DATE, ""))
            with patch("news_feeds.fetch_feed", return_value=previous):
                generate(AP, output)
            with patch("news_feeds.fetch_feed", return_value=fresh):
                generate(AP, output)
                snapshot = output.read_bytes()
                generate(AP, output)
            self.assertEqual(output.read_bytes(), snapshot)
            self.assertEqual([a.title for a in parse_feed(snapshot, AP)], ["New", "Old"])

    def test_failed_or_empty_upstream_preserves_previous(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            previous = rss(("Old", "https://apnews.com/article/old", EARLIER, ""))
            output.write_bytes(previous)
            for bad_payload in (rss(), b"<html>blocked</html>", b"broken XML"):
                with patch("news_feeds.fetch_feed", return_value=bad_payload):
                    with self.assertRaises((ValueError, ET.ParseError)):
                        generate(AP, output)
                self.assertEqual(output.read_bytes(), previous)
            with patch("news_feeds.fetch_feed", side_effect=OSError("network error")):
                with self.assertRaises(OSError):
                    generate(AP, output)
            self.assertEqual(output.read_bytes(), previous)

    def test_maximum_items(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            payload = rss(*[(str(i), f"https://apnews.com/article/{i}", DATE, "") for i in range(MAX_ITEMS + 5)])
            with patch("news_feeds.fetch_feed", return_value=payload):
                generate(AP, output)
            self.assertEqual(len(parse_feed(output.read_bytes(), AP)), MAX_ITEMS)


if __name__ == "__main__":
    unittest.main()
