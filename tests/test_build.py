"""Quick checks of scripts/build.py (no downloads). Run: python3 -m unittest discover tests"""
import datetime
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import discover_apps  # noqa: E402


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


class Keys(unittest.TestCase):
    source = {"url": "https://example.com/{key}/hosts.txt", "key_env": "TEST_KEY"}

    def test_left_out_without_a_key(self):
        for value, expected in (("", ["open"]), (" \n", ["open"]), ("abc", ["open", "keyed"])):
            lists = {"x": {"sources": ["open", "keyed"]}}
            with mock.patch.dict(os.environ, {"TEST_KEY": value}):
                build.drop_sources_without_key(lists, {"open": {}, "keyed": self.source})
            self.assertEqual(lists["x"]["sources"], expected)

    def test_key_goes_in_the_url_but_not_in_errors(self):
        with mock.patch.dict(os.environ, {"TEST_KEY": "a/b c\n"}), \
                mock.patch("urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"0.0.0.0 a.com"
            self.assertEqual(build.fetch(self.source), "0.0.0.0 a.com")
            self.assertEqual(urlopen.call_args[0][0].full_url, "https://example.com/a%2Fb%20c/hosts.txt")
            self.assertEqual(build.error_text("bad a/b c and a%2Fb%20c", self.source), "bad *** and ***")

    def test_no_key_is_written_in_sources(self):
        for sid, src in json.loads((ROOT / "sources.json").read_text()).items():
            self.assertEqual("key_env" in src, "{key}" in src.get("url", ""), sid)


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


class AppSearch(unittest.TestCase):
    today = datetime.date(2026, 12, 17)

    def test_longest_unchecked_domains_go_first(self):
        checked = {"fresh.com": "2026-12-16", "old.com": "2026-12-01", "week.com": "2026-12-10"}
        self.assertEqual(discover_apps.due_domains(["fresh.com", "week.com", "old.com", "new.com"], checked, self.today),
                         ["new.com", "old.com", "week.com"])

    def test_failed_lookup_is_retried_without_holding_up_others(self):
        calls = []

        def flaky(domain):
            calls.append(domain)
            if domain == "busy.com" and calls.count(domain) < 3:
                raise OSError("502")
            return {"www." + domain}
        with mock.patch("builtins.print"), mock.patch.object(discover_apps, "WORKERS", 1):
            found, errors = discover_apps.look_up(["busy.com", "a.com", "b.com"], flaky, None, time.time() + 9, 0)
        self.assertEqual(calls, ["busy.com", "a.com", "b.com", "busy.com", "busy.com"])
        self.assertEqual((len(found), errors), (3, {}))

    def test_backup_and_time_limit(self):
        broken = mock.Mock(side_effect=OSError("502"))
        with mock.patch("builtins.print"):
            found, _ = discover_apps.look_up(["a.com"], broken, lambda d: {d}, time.time() + 9, 0)
            self.assertEqual(found, {"a.com": {"a.com"}})
            found, errors = discover_apps.look_up(["a.com"], broken, broken, time.time() + 9, 0)
            self.assertEqual((found, list(errors)), ({}, ["a.com"]))
            self.assertEqual(discover_apps.look_up(["a.com"], broken, broken, time.time() - 1), ({}, {}))

    def test_old_names_are_kept(self):
        apps = {"App": {"domains": ["a.com", "b.com"]}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "x.txt")
            out.write_text("# App\na.com\nold.a.com\nx.b.com\ngone.removed.com\n")
            discover_apps.write_names(out, "x.json", apps, {"a.com": {"new.a.com"}}, self.today)
            self.assertEqual(discover_apps.previous_names(out), {"a.com", "b.com", "old.a.com", "new.a.com", "x.b.com"})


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
