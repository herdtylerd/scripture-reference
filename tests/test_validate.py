import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from validate import collect_search_urls, extract_json, is_church_url, url_key, validate_items  # noqa: E402

GOOD = "https://www.churchofjesuschrist.org/study/general-conference/2000/04/a?lang=eng"


def item(url, **kw):
    d = {"title": "T", "speaker_or_author": "S", "type": "talk", "year": 2000, "url": url,
         "why_relevant": "One short sentence."}
    d.update(kw)
    return d


class TestIsChurchUrl(unittest.TestCase):
    def test_accepts(self):
        for u in [GOOD, "https://churchofjesuschrist.org/study", "https://abc.churchofjesuschrist.org/x",
                  "https://www.churchofjesuschrist.org:443/x"]:
            self.assertTrue(is_church_url(u), u)

    def test_rejects(self):
        for u in ["http://www.churchofjesuschrist.org/x",
                  "https://churchofjesuschrist.org.evil.com/x",
                  "https://evilchurchofjesuschrist.org/x",
                  "https://www.churchofjesuschrist.org@evil.com/x",
                  "https://user:pw@www.churchofjesuschrist.org/x",
                  "https://www.churchofjesuschrist.org:8443/x",
                  "https://example.com/?u=https://churchofjesuschrist.org",
                  "ftp://churchofjesuschrist.org/x", "javascript:alert(1)", "", None, 5, "https://"]:
            self.assertFalse(is_church_url(u), u)


class TestMatching(unittest.TestCase):
    def test_key_ignores_query_fragment_slash_www(self):
        self.assertEqual(url_key(GOOD), url_key("https://churchofjesuschrist.org/study/general-conference/2000/04/a/#p3"))

    def test_collect_nested(self):
        blocks = [{"type": "web_search_tool_result", "content": [
            {"type": "web_search_result", "url": GOOD},
            {"type": "web_search_result", "url": "https://example.com/x"}]}]
        self.assertEqual(list(collect_search_urls(blocks).values()), [GOOD])


class TestExtractJson(unittest.TestCase):
    def test_variants(self):
        self.assertEqual(extract_json('{"items": []}'), {"items": []})
        self.assertEqual(extract_json('Here:\n```json\n{"items": [1]}\n```\nDone'), {"items": [1]})
        self.assertEqual(extract_json("[1, 2]"), [1, 2])

    def test_malformed(self):
        for bad in ["", "no json", '{"items": [', "{oops}"]:
            with self.assertRaises(ValueError, msg=bad):
                extract_json(bad)


class TestValidateItems(unittest.TestCase):
    def setUp(self):
        self.urls = collect_search_urls([{"type": "web_search_result", "url": GOOD}])

    def test_keeps_valid_and_uses_search_url(self):
        items, dropped = validate_items({"items": [item(GOOD.split("?")[0])]}, self.urls)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], GOOD)
        self.assertEqual(dropped, [])

    def test_drops_not_in_search(self):
        items, dropped = validate_items([item("https://www.churchofjesuschrist.org/study/other")], self.urls)
        self.assertEqual(items, [])
        self.assertIn("not in search results", dropped[0])

    def test_drops_bad_domain_and_http(self):
        raw = [item("http://www.churchofjesuschrist.org/study/general-conference/2000/04/a"),
               item("https://example.com/study/general-conference/2000/04/a")]
        items, dropped = validate_items(raw, self.urls)
        self.assertEqual(items, [])
        self.assertEqual(len(dropped), 2)

    def test_dedupes(self):
        items, dropped = validate_items([item(GOOD), item(GOOD + "&x=1")], self.urls)
        self.assertEqual(len(items), 1)
        self.assertEqual(len(dropped), 1)

    def test_normalizes_fields(self):
        raw = [item(GOOD, type="podcast", year="2001", why_relevant=" ".join(["w"] * 50))]
        items, _ = validate_items(raw, self.urls)
        self.assertEqual(items[0]["type"], "other")
        self.assertEqual(items[0]["year"], 2001)
        self.assertLessEqual(len(items[0]["why_relevant"].split()), 30)

    def test_bad_shape(self):
        with self.assertRaises(ValueError):
            validate_items({"nope": 1}, self.urls)
        items, dropped = validate_items(["str", item(GOOD, title="")], self.urls)
        self.assertEqual(items, [])
        self.assertEqual(len(dropped), 2)


if __name__ == "__main__":
    unittest.main()
