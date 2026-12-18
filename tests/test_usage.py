import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from usage import add_usage, format_usage  # noqa: E402


class TestUsage(unittest.TestCase):
    def test_accumulates_objects_and_dicts_across_pauses(self):
        t = {}
        add_usage(t, NS(input_tokens=1000, output_tokens=200, cache_creation_input_tokens=None,
                        cache_read_input_tokens=None, server_tool_use=NS(web_search_requests=3)))
        add_usage(t, {"input_tokens": 500, "output_tokens": 100, "server_tool_use": {"web_search_requests": 2}})
        self.assertEqual((t["input_tokens"], t["output_tokens"], t["web_searches"]), (1500, 300, 5))

    def test_missing_fields_are_zero(self):
        t = {}
        add_usage(t, NS())
        self.assertEqual(t["input_tokens"], 0)
        self.assertEqual(t["web_searches"], 0)

    def test_cost_estimate(self):
        line = format_usage({"input_tokens": 40_000, "output_tokens": 6_000, "web_searches": 4}, "claude-sonnet-5-5")
        self.assertIn("input=40,000", line)
        self.assertIn("web_searches=4", line)
        self.assertIn("est_token_cost=$0.1400", line)  # 0.08 + 0.06

    def test_unknown_model(self):
        self.assertIn("n/a", format_usage({"input_tokens": 1}, "claude-future"))


if __name__ == "__main__":
    unittest.main()
