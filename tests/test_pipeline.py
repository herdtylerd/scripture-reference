import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update  # noqa: E402


class TestRedact(unittest.TestCase):
    def test_key_never_logged(self):
        import os
        os.environ["ANTHROPIC_API_KEY"] = "sk-ant-api03-FAKEKEY1234567890"
        try:
            out = update.redact("error with key sk-ant-api03-FAKEKEY1234567890 and sk-ant-other_1")
        finally:
            del os.environ["ANTHROPIC_API_KEY"]
        self.assertNotIn("FAKEKEY", out)
        self.assertNotIn("sk-ant", out)


class TestDryRun(unittest.TestCase):
    def test_dry_run_writes_files_and_drops_bad_items(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "cfg.json"  # own config, independent of the real anchor settings
            cfg.write_text('{"anchor_date": "2026-01-01", "anchor_chapter": "1 Nephi 1", "timezone": "America/Denver"}')
            rc = update.main(["--dry-run", "--date", "2026-01-03", "--config", str(cfg), "--out-dir", d])
            self.assertEqual(rc, 0)
            today = json.loads((Path(d) / "today.json").read_text())
            self.assertEqual(today["date"], "2026-01-03")
            self.assertEqual(today["chapter"], "1 Nephi 3")  # config anchor 2026-01-01 = 1 Nephi 1
            self.assertEqual(len(today["items"]), 5)  # 3 bad fixture items dropped
            self.assertTrue(all("churchofjesuschrist.org" in i["url"] for i in today["items"]))
            self.assertTrue((Path(d) / "archive" / "2026-01-03.json").exists())
            idx = json.loads((Path(d) / "index.json").read_text())
            self.assertEqual(idx["dates"][0]["date"], "2026-01-03")

    def test_chapter_override(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(update.main(["--dry-run", "--chapter", "Alma 32", "--out-dir", d]), 0)
            self.assertEqual(json.loads((Path(d) / "today.json").read_text())["chapter"], "Alma 32")

    def test_failure_leaves_existing_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "today.json").write_text('{"keep": true}')
            orig = update.FIXTURE
            update.FIXTURE = Path(d) / "empty.json"
            update.FIXTURE.write_text('{"content": [{"type": "text", "text": "not json"}]}')
            try:
                rc = update.main(["--dry-run", "--out-dir", d])
            finally:
                update.FIXTURE = orig
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads((Path(d) / "today.json").read_text()), {"keep": True})


if __name__ == "__main__":
    unittest.main()
