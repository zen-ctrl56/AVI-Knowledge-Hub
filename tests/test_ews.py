import subprocess
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from support import temp_backend

from avi_core import ApiError
from avi_extras import EwsStore


class EwsTests(unittest.TestCase):
    def setUp(self):
        self._cm = temp_backend()
        self.be, self.tmp = self._cm.__enter__()
        self.ews = EwsStore(self.be)
        self.watch = self.tmp / "Uploads"
        self.watch.mkdir()
        (self.watch / "frame.bin").write_bytes(b"x" * (3 * 1024 * 1024))

    def tearDown(self):
        self._cm.__exit__(None, None, None)

    def test_storage_monitor_measures_and_records_history(self):
        mid = self.ews.add_monitor({"name": "Uploads size", "kind": "storage", "path": str(self.watch),
                                    "measure": "folder_gb", "warn": 0.01, "crit": 0.05})
        r = self.ews.run_monitor(mid, now=datetime(2026, 12, 24, 9, 0))
        self.assertEqual(r["state"], "ok")
        self.assertEqual(r["value"], round(3 * 1024 * 1024 / 1024 ** 3, 3))
        self.assertEqual(r["unit"], "GB")
        r2 = self.ews.run_monitor(mid, now=datetime(2026, 12, 24, 10, 0))
        self.assertEqual(r2["state"], "ok")
        hist = self.ews.history(mid)
        self.assertEqual(len(hist), 2)                       # storage is tracked over time
        self.assertEqual(hist[0]["t"], "2026-12-24T09:00:00")
        self.assertAlmostEqual(hist[1]["v"], r2["value"])

    def test_disk_measure_works_for_existing_folder(self):
        mid = self.ews.add_monitor({"name": "Drive free", "kind": "storage", "path": str(self.watch),
                                    "measure": "disk_free_pct", "warn": 0, "crit": -1})
        r = self.ews.run_monitor(mid)
        self.assertIn(r["state"], ("ok", "warn"))
        self.assertTrue(0 <= r["value"] <= 100)
        self.assertEqual(r["unit"], "%")

    def test_threshold_boundaries(self):
        ev = EwsStore.evaluate
        self.assertEqual(ev(80, 80, 90, "above"), "warn")
        self.assertEqual(ev(90, 80, 90, "above"), "crit")
        self.assertEqual(ev(79.9, 80, 90, "above"), "ok")
        self.assertEqual(ev(20, 20, 10, "below"), "warn")
        self.assertEqual(ev(10, 20, 10, "below"), "crit")
        self.assertEqual(ev(20.1, 20, 10, "below"), "ok")
        self.assertEqual(ev(None, 20, 10, "above"), "unknown")
        self.assertEqual(ev(500, None, None, "above"), "ok")

    def test_custom_monitor_crud_without_code_changes(self):
        mid = self.ews.add_monitor({"name": "Uploads size", "kind": "storage", "path": str(self.watch),
                                    "measure": "folder_gb", "warn": 0.01, "crit": 0.05})
        self.assertEqual(mid, "m-uploads-size")
        self.assertEqual(len(self.ews.monitors()), 1)
        self.ews.update_monitor(mid, {"warn": 0.001, "crit": 0.002})
        m = self.ews.get_monitor(mid)
        self.assertEqual((m["warn"], m["crit"]), (0.001, 0.002))
        r = self.ews.run_monitor(mid)
        self.assertEqual(r["state"], "crit")
        # saved on disk, picked up by a fresh store with no code change
        saved = EwsStore(self.be).monitors()
        self.assertEqual(saved[0]["name"], "Uploads size")
        self.assertEqual(saved[0]["warn"], 0.001)
        self.ews.remove_monitor(mid)
        self.assertEqual(self.ews.monitors(), [])

    def test_validation_errors(self):
        with self.assertRaises(ApiError):
            self.ews.add_monitor({"name": "", "kind": "storage", "path": str(self.watch)})
        with self.assertRaises(ApiError):
            self.ews.add_monitor({"name": "No path", "kind": "storage", "path": ""})
        with self.assertRaises(ApiError):
            self.ews.add_monitor({"name": "No script", "kind": "ps1", "script": ""})
        with self.assertRaises(ApiError):
            self.ews.remove_monitor("does-not-exist")
        mid = self.ews.add_monitor({"name": "Gone", "kind": "storage", "path": str(self.tmp / "missing_dir" / "x")})
        r = self.ews.run_monitor(mid)
        self.assertEqual(r["state"], "error")
        self.assertIn("Path not found", r["message"])

    def test_discovered_ps1_script_becomes_monitor(self):
        d = self.ews.scripts_dir()
        d.mkdir(parents=True)
        (d / "Check_Queue.ps1").write_text(
            "<#\n.SYNOPSIS\nQueued inspection jobs\n#>\n# EWS-NAME: Queue backlog\n# EWS-UNIT: jobs\n"
            "# EWS-WARN: 50\n# EWS-CRIT: 100\n# EWS-DIR: above\nWrite-Output 'value=75'\n", encoding="utf-8")
        ms = self.ews.monitors()
        self.assertEqual(len(ms), 1)
        m = ms[0]
        self.assertTrue(m["discovered"])
        self.assertEqual(m["name"], "Queue backlog")
        self.assertEqual(m["unit"], "jobs")
        self.assertEqual((m["warn"], m["crit"]), (50.0, 100.0))
        self.assertEqual(m["note"], "Queued inspection jobs")
        self.ews._ps1_runner = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "value=75 jobs waiting\n", "")
        r = self.ews.run_monitor(m["id"])
        self.assertEqual(r["state"], "warn")
        self.assertEqual(r["value"], 75.0)
        self.assertEqual(r["message"], "jobs waiting")
        with self.assertRaises(ApiError):
            self.ews.remove_monitor(m["id"])           # script monitors are removed by deleting the file
        with self.assertRaises(ApiError):
            self.ews.update_monitor(m["id"], {"name": "x"})

    def test_create_and_copy_scripts_need_no_app_update(self):
        dest = self.ews.create_script("Watch_Temp", "Temperature probe")
        self.assertTrue(Path(dest).exists())
        ms = self.ews.monitors()
        self.assertEqual(ms[0]["name"], "Watch Temp")
        self.assertTrue(ms[0]["discovered"])
        with self.assertRaises(ApiError):
            self.ews.create_script("Watch_Temp")
        src = self.tmp / "External.ps1"
        src.write_text("# EWS-NAME: External\nWrite-Output 1\n", encoding="utf-8")
        copied = self.ews.add_script(str(src))
        self.assertTrue(Path(copied).exists())
        self.assertIn("script-external", [m["id"] for m in self.ews.monitors()])
        with self.assertRaises(ApiError):
            self.ews.add_script(str(self.tmp / "not_a_script.txt"))

    def test_ps1_output_parsing(self):
        m = {"warn": 80, "crit": 90, "direction": "above"}
        self.assertEqual(EwsStore.parse_output('{"value": 42, "status": "ok", "message": "fine"}', m),
                         {"value": 42.0, "state": "ok", "message": "fine"})
        p = EwsStore.parse_output("noise\nvalue=85 high\n", m)
        self.assertEqual((p["value"], p["message"]), (85.0, "high"))
        self.assertEqual(EwsStore.parse_output("63.5\n", m)["value"], 63.5)
        self.assertIsNone(EwsStore.parse_output("nothing numeric here", m)["value"])

    def test_ps1_failures_are_reported_not_raised(self):
        d = self.ews.scripts_dir()
        d.mkdir(parents=True)
        script = d / "Broken.ps1"
        script.write_text("Write-Output x\n", encoding="utf-8")
        self.ews._ps1_runner = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "boom")
        r = self.ews.run_ps1({"script": str(script)})
        self.assertEqual(r["state"], "error")
        self.assertIn("boom", r["message"])
        r = self.ews.run_ps1({"script": str(d / "Missing.ps1")})
        self.assertEqual(r["state"], "error")
        self.assertEqual(self.ews.run_ps1({"script": str(script)}, timeout=30)["state"], "error")

    def test_check_all_orders_by_severity_and_persists(self):
        good = self.ews.add_monitor({"name": "A ok", "kind": "storage", "path": str(self.watch),
                                     "measure": "folder_gb", "warn": 6, "crit": 9})
        bad = self.ews.add_monitor({"name": "B crit", "kind": "storage", "path": str(self.watch),
                                    "measure": "folder_gb", "warn": 0.001, "crit": 0.002})
        d = self.ews.scripts_dir()
        d.mkdir(parents=True)
        (d / "Warn.ps1").write_text("# EWS-NAME: C warn\n# EWS-WARN: 1\n# EWS-CRIT: 2\n", encoding="utf-8")
        self.ews._ps1_runner = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "1.5\n", "")
        rows = self.ews.check_all(now=datetime(2026, 12, 24, 12, 0))
        self.assertEqual([r["id"] for r in rows], [bad, "script-warn", good])
        self.assertEqual([r["state"] for r in rows], ["crit", "warn", "ok"])
        again = self.ews.last_results()
        self.assertEqual(set(again), {good, bad, "script-warn"})
        self.assertEqual(again[bad]["at"], "2026-12-24T12:00:00")
        self.assertEqual(self.ews.format_value(again[good]), f"{again[good]['value']:.1f} GB")
        self.assertEqual(len(self.ews.history(bad, 500)), 1)   # storage check samples are tracked too

    def test_extras_exposes_ews(self):
        from avi_extras import Extras
        ex = Extras(self.be)
        self.assertIs(ex.ews, ex.ews)
        self.assertEqual(ex.ews.monitors(), [])


if __name__ == "__main__":
    unittest.main()
