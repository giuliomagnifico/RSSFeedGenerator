import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from news_feeds import AP, REUTERS, MAX_ITEMS, build_feed, generate, parse_feed, parse_page


def page(*items):
    return ("<html><body><main>" + "".join(items) + "</main></body></html>").encode()


def card(title, link, date=None):
    date_html = f'<time datetime="{date}"></time>' if date else ""
    return f'<article><a href="{link}"><h2>{title}</h2></a>{date_html}</article>'


DATE = "2026-12-18T05:00:00Z"


class NewsFeedTests(unittest.TestCase):
    def test_reuters_filters_and_normalizes(self):
        link = "/technology/ai/example-story-2026-12-18/"
        html = page(
            card("A Reuters technology headline", link + "?utm_source=test", DATE),
            card("A Reuters technology headline", link),
            card("Another source headline", "https://example.com/technology/other-2026-12-18/"),
            card("Technology section link", "/technology/"),
            '<nav>' + card("Unrelated navigation story", "/world/news-2026-12-18/") + '</nav>',
        )
        articles = parse_page(html, REUTERS)
        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].link, "https://www.reuters.com" + link)
        self.assertIsNotNone(articles[0].published)

    def test_ap_keeps_original_links(self):
        html = page(
            card("Headline &amp; other details", "/article/technology-abc?utm_source=site", DATE),
            card("Another publisher", "https://example.org/article/abc"),
            card("Technology section", "/technology"),
            card("Article without a date", "/article/undated"),
        )
        articles = parse_page(html, AP)
        self.assertEqual(len(articles), 2)
        self.assertEqual(articles[0].link, "https://apnews.com/article/technology-abc")
        self.assertEqual(articles[0].title, "Headline & other details")
        self.assertIsNone(articles[1].published)
        self.assertEqual(parse_feed(build_feed(articles, AP), AP), articles)

    def test_merge_and_order(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            previous = page(card("An older article", "/article/old", DATE))
            fresh = page(card("A newer article", "/article/new"))
            with patch("news_feeds.fetch_page", return_value=previous):
                generate(AP, output)
            with patch("news_feeds.fetch_page", return_value=fresh):
                generate(AP, output)
                snapshot = output.read_bytes()
                generate(AP, output)
            self.assertEqual(output.read_bytes(), snapshot)
            self.assertEqual([a.title for a in parse_feed(snapshot, AP)], ["A newer article", "An older article"])

    def test_blocked_or_empty_preserves_previous(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            previous = build_feed(parse_page(page(card("An older article", "/article/old", DATE)), AP), AP)
            output.write_bytes(previous)
            for bad_payload in (page(), b"<html>blocked</html>", b"broken HTML"):
                with patch("news_feeds.fetch_page", return_value=bad_payload):
                    with self.assertRaises(ValueError):
                        generate(AP, output)
                self.assertEqual(output.read_bytes(), previous)
            with patch("news_feeds.fetch_page", side_effect=OSError("network error")):
                with self.assertRaises(OSError):
                    generate(AP, output)
            self.assertEqual(output.read_bytes(), previous)

    def test_maximum_items(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / AP.filename
            html = page(*[card(f"Article number {i}", f"/article/{i}") for i in range(MAX_ITEMS + 5)])
            with patch("news_feeds.fetch_page", return_value=html):
                generate(AP, output)
            self.assertEqual(len(parse_feed(output.read_bytes(), AP)), MAX_ITEMS)


if __name__ == "__main__":
    unittest.main()
