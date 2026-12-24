import unittest
from pathlib import Path

from support import temp_backend

from avi_core import ApiError
from avi_scripts import MAX_REVISIONS, ScriptTimeline, decode, encode


class DecodeEncodeTests(unittest.TestCase):
    def test_roundtrip_keeps_bom_and_line_endings(self):
        raw = b"\xef\xbb\xbfone\r\ntwo\r\n"
        text, enc, bom, eol = decode(raw)
        self.assertEqual((text, enc, bom, eol), ("one\ntwo\n", "utf-8", True, "crlf"))
        self.assertEqual(encode(text, enc, bom, eol), raw)

    def test_mixed_and_lf(self):
        self.assertEqual(decode(b"a\nb\n")[3], "lf")
        self.assertEqual(decode(b"a\r\nb\n")[3], "mixed")

    def test_cp1252_fallback_removes_control_chars(self):
        text, enc, bom, _ = decode(b"caf\xe9\x00")
        self.assertEqual((text, enc, bom), ("café", "cp1252", False))


class ScriptTimelineTests(unittest.TestCase):
    def setUp(self):
        self._ctx = temp_backend()
        self.be, self.tmp = self._ctx.__enter__()
        self.watch = self.tmp / "watched"
        self.watch.mkdir()
        self.script = self.watch / "demo.ps1"
        self.script.write_text("line1\n", encoding="utf-8")
        self.tl = ScriptTimeline(self.be)
        self.tl.save_settings({"folders": [{"path": str(self.watch), "recursive": False}],
                               "extensions": [".ps1"], "auto": False, "minutes": 1})
        self.tl.scan()
        self.sid = self.tl.list_scripts()[0]["id"]

    def tearDown(self):
        self._ctx.__exit__(None, None, None)

    def _revs(self):
        return sorted(r["n"] for r in self.tl.revisions(self.sid))

    def test_settings_roundtrip(self):
        s = self.tl.settings()
        self.assertEqual(s["folders"], [{"path": str(self.watch), "recursive": False}])
        self.assertEqual(s["extensions"], [".ps1"])
        self.assertFalse(s["auto"])

    def test_scan_records_only_changes(self):
        stats = self.tl.scan()
        self.assertEqual((stats["checked"], stats["changed"]), (1, 0))
        self.assertEqual(self._revs(), [1])
        self.assertEqual(self.tl.revisions(self.sid)[0]["note"], "Initial snapshot")
        self.script.write_text("line1\nline2\n", encoding="utf-8")
        stats = self.tl.scan()
        self.assertEqual((stats["checked"], stats["changed"]), (1, 1))
        self.assertEqual(self._revs(), [1, 2])
        revs = self.tl.revisions(self.sid)
        self.assertEqual((revs[0]["n"], revs[0]["note"]), (2, ""))
        self.assertEqual(revs[1]["note"], "Initial snapshot")

    def test_diff_prev_and_current(self):
        self.script.write_text("line2\n", encoding="utf-8")
        self.tl.scan()
        prev = self.tl.diff(self.sid, 2, "prev")
        self.assertIn("-line1", prev)
        self.assertIn("+line2", prev)
        self.script.write_text("line3\n", encoding="utf-8")
        current = self.tl.diff(self.sid, 2, "current")
        self.assertIn("-line2", current)
        self.assertIn("+line3", current)
        with self.assertRaises(ApiError):
            self.tl.diff(self.sid, 99, "prev")

    def test_restore_puts_old_content_back_and_is_reversible(self):
        self.script.write_text("changed\n", encoding="utf-8")
        self.tl.scan()
        self.tl.restore(self.sid, 1, "tester")
        self.assertEqual(self.script.read_text(encoding="utf-8"), "line1\n")
        revs = self.tl.revisions(self.sid)
        self.assertTrue(any(r["note"].startswith("Restored from r1") for r in revs))

    def test_revision_cap_and_starred_protection(self):
        self.tl.star_revision(self.sid, 1, True)
        for i in range(MAX_REVISIONS + 4):
            self.script.write_text(f"version {i}\n", encoding="utf-8")
            self.tl.scan()
        kept = self._revs()
        self.assertEqual(len(kept), MAX_REVISIONS + 1)   # starred r1 + newest 10 unstarred
        self.assertIn(1, kept)
        self.assertEqual(max(kept), MAX_REVISIONS + 5)

    def test_missing_file_is_reported(self):
        self.script.unlink()
        stats = self.tl.scan()
        self.assertEqual(stats["missing"], 1)
        self.assertTrue(self.tl.list_scripts()[0]["missing"])

    def test_star_script_and_notes(self):
        self.assertTrue(self.tl.star_script(self.sid, True))
        self.tl.set_note(self.sid, 1, "baseline")
        self.assertEqual(self.tl.revision_text(self.sid, 1)[0], "line1\n")
        self.assertEqual([r["note"] for r in self.tl.revisions(self.sid)], ["baseline"])
        with self.assertRaises(ApiError):
            self.tl.star_revision(self.sid, 99, True)

    def test_bad_settings_and_delete(self):
        self.tl.save_settings({"folders": [], "extensions": [], "auto": True, "minutes": "not-a-number"})
        self.assertEqual(self.tl.settings()["minutes"], 2)
        self.tl.delete_script(self.sid)
        self.tl.scan()
        self.assertEqual(self.tl.list_scripts(), [])


if __name__ == "__main__":
    unittest.main()
