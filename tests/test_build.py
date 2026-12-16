"""Quick checks of scripts/build.py (no downloads). Run: python3 -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402


class Parse(unittest.TestCase):
    def test_formats(self):
        blocked, allowed = build.parse(
            "# comment\n0.0.0.0 a.com b.com\nc.com\n||d.com^\n@@||ok.d.com^\n*.e.com\n||f.com/path^\n127.0.0.1 localhost\n")
        self.assertEqual(blocked, {"a.com", "b.com", "c.com", "d.com", "e.com"})
        self.assertEqual(allowed, {"ok.d.com"})

    def test_collapse(self):
        self.assertEqual(build.collapse({"a.com", "x.a.com", "b.com"}), {"a.com", "b.com"})


class FailedSources(unittest.TestCase):
    sources = {"one": {}, "two": {}, "allow": {"exceptions": True}, "tld": {"tlds": True}}

    def test_one_dead_source_does_not_freeze_the_list(self):
        self.assertEqual(build.blocking_failures(["one", "two"], {"one": "410"}, self.sources), [])

    def test_unsafe_failures_keep_the_old_list(self):
        self.assertTrue(build.blocking_failures(["one"], {"one": "410"}, self.sources))
        self.assertTrue(build.blocking_failures(["one", "allow"], {"allow": "410"}, self.sources))
        self.assertTrue(build.blocking_failures(["one", "tld"], {"tld": "410"}, self.sources))

    def test_shrink_limits(self):
        self.assertFalse(build.shrank_too_much(0, 5, False))
        self.assertFalse(build.shrank_too_much(100, 60, False))
        self.assertTrue(build.shrank_too_much(100, 40, False))
        self.assertTrue(build.shrank_too_much(100, 60, True))
        self.assertFalse(build.shrank_too_much(100, 95, True))


class Version(unittest.TestCase):
    def test_number(self):
        self.assertEqual(build.version("2026-12-16 03:17 UTC"), "2026.12.16.0317")

    def test_new_version_only_when_contents_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "list.txt")
            path.write_text("# Version: 1\n# Last modified: x\na.com\n")
            build.write_if_changed(path, "# Version: 2\n# Last modified: y\na.com\n")
            self.assertIn("Version: 1", path.read_text())
            build.write_if_changed(path, "# Version: 2\n# Last modified: y\na.com\nb.com\n")
            self.assertIn("Version: 2", path.read_text())
            path.write_text("# Last modified: x\na.com\n")  # older file without a version gets one
            build.write_if_changed(path, "# Version: 3\n# Last modified: y\na.com\n")
            self.assertIn("Version: 3", path.read_text())


class Config(unittest.TestCase):
    def test_lists_use_known_sources_and_lists(self):
        lists = json.loads((ROOT / "lists.json").read_text())
        sources = json.loads((ROOT / "sources.json").read_text())
        for name, meta in lists.items():
            self.assertFalse(set(meta["sources"]) - set(sources), name)
            self.assertFalse(set(meta.get("includes", [])) - set(lists), name)

    def test_installers_offer_existing_lists(self):
        lists = json.loads((ROOT / "lists.json").read_text())
        for name in ("starter", "family", "mini"):
            self.assertIn(name, lists)


if __name__ == "__main__":
    unittest.main()
