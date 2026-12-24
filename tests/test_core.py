import base64
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from support import temp_backend

from avi_core import ApiError


def _write_heartbeat(be, mid, **fields):
    p = be.path.parent / "Heartbeats" / (mid + ".json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fields), encoding="utf-8")


def _stamp(seconds_ago=0):
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat().replace("+00:00", "Z")


class HeartbeatContractTests(unittest.TestCase):
    def test_running_and_stopped(self):
        with temp_backend() as (be, _):
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True)
            hb = be.read_heartbeat("AVI-01")
            self.assertEqual(hb["state"], "Running")
            self.assertFalse(hb["attention"])
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=False)
            self.assertEqual(be.read_heartbeat("AVI-01")["state"], "Stopped")

    def test_attention_field_aliases(self):
        with temp_backend() as (be, _):
            for field, value in (("attention_detected", True), ("attention_detected", "yes"),
                                 ("attention_detected", "TRUE"), ("smartvision_attention", True),
                                 ("attention", True)):
                _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True, **{field: value})
                hb = be.read_heartbeat("AVI-01")
                self.assertTrue(hb["attention"], f"{field}={value!r}")
                self.assertIn("attention", hb["reason"].lower())

    def test_no_attention_by_default(self):
        with temp_backend() as (be, _):
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True, attention_detected=False)
            self.assertFalse(be.read_heartbeat("AVI-01")["attention"])

    def test_stale_missing_and_invalid_are_unknown(self):
        with temp_backend() as (be, _):
            self.assertEqual(be.read_heartbeat("AVI-01")["state"], "Unknown")
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(600), smartvision_running=True)
            self.assertEqual(be.read_heartbeat("AVI-01")["state"], "Unknown")
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running="yes")
            self.assertEqual(be.read_heartbeat("AVI-01")["state"], "Unknown")
            _write_heartbeat(be, "AVI-01", timestamp_utc="not-a-date", smartvision_running=True)
            self.assertEqual(be.read_heartbeat("AVI-01")["state"], "Unknown")
            self.assertEqual(be.read_heartbeat("../AVI-01")["state"], "Unknown")

    def test_manual_attention_is_ignored_maintenance_overrides(self):
        with temp_backend() as (be, _):
            be.machines[0]["status"] = "Attention"
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True)
            self.assertEqual(be.machine_display_status("AVI-01"), "Running")
            be.machines[0]["status"] = "Maintenance"
            self.assertEqual(be.machine_display_status("AVI-01"), "Maintenance")
            be.machines[0]["status"] = ""
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True, attention_detected=True)
            self.assertEqual(be.machine_display_status("AVI-01"), "Attention")

    def test_status_map_reports_attention(self):
        with temp_backend() as (be, _):
            _write_heartbeat(be, "AVI-01", timestamp_utc=_stamp(), smartvision_running=True, attention_detected=True)
            entry = be.status_map()["AVI-01"]
            self.assertEqual(entry["display"], "Attention")
            self.assertTrue(entry["attention"])


class LayoutTests(unittest.TestCase):
    def test_legacy_attention_dropped_maintenance_kept(self):
        with temp_backend() as (be, _):
            cm, _, _ = be._clean_layout({"machines": [
                {"id": "AVI-01", "status": "Attention", "x": 2, "y": -1},
                {"id": "AVI-02", "status": "Maintenance", "x": 0.5, "y": 0.5}], "notes": [], "shapes": []})
            self.assertEqual(cm[0]["status"], "")
            self.assertEqual(cm[0]["x"], 1.0)
            self.assertEqual(cm[0]["y"], 0.0)
            self.assertEqual(cm[1]["status"], "Maintenance")

    def test_invalid_or_duplicate_machine_ids_rejected(self):
        with temp_backend() as (be, _):
            for machines in ([{"id": "AVI-01"}, {"id": "AVI-01"}], [{"id": "../escape"}], [{"id": ""}]):
                with self.assertRaises(ApiError):
                    be._clean_layout({"machines": machines, "notes": [], "shapes": []})

    def test_save_layout_roundtrip_and_lock_cleanup(self):
        with temp_backend() as (be, _):
            be.save_layout({"machines": [{"id": "AVI-01", "name": "Line 1", "status": "Maintenance", "x": 0.2, "y": 0.3}],
                            "notes": [{"title": "Shift handover", "body": "ok"}], "shapes": []})
            layout = json.loads((be.path.parent / "ZENTREK_Floorplan.json").read_text(encoding="utf-8"))
            self.assertEqual(layout["machines"][0]["status"], "Maintenance")
            self.assertFalse((be.path.parent / "ZENTREK_Floorplan.json.lock").exists())
            self.assertEqual(be.machines[0]["status"], "Maintenance")


class ShiftTests(unittest.TestCase):
    def test_assignment_rules(self):
        self.assertEqual(be_shift(date(2026, 4, 5)), ["RD", "RD", "RD"])      # Sunday
        self.assertIsNone(be_shift(date(2025, 4, 7)))
        # 2026-04-06 is a Monday in week 0 -> cycle[0][0]
        self.assertEqual(be_shift(date(2026, 4, 6)), [1, 2, 3])
        self.assertEqual(be_shift(date(2026, 4, 7)), [1, 2, 3])

    def test_month_grid_has_every_week_complete(self):
        with temp_backend() as (be, _):
            out = be.shift_month(2026, 12)
            days = [d for wk in out["weeks"] for d in wk]
            self.assertTrue(all(len(wk) == 7 for wk in out["weeks"]))
            self.assertTrue(any(d["date"] == "2026-12-24" and d["inMonth"] for d in days))


def be_shift(day):
    from avi_core import Backend
    return Backend.shift_assignment(day)


class DatabaseTests(unittest.TestCase):
    def test_upsert_save_delete_roundtrip(self):
        with temp_backend() as (be, _):
            be.upsert_row(None, {"title": "Camera not detected", "category": "Camera", "machine": "AVI-01",
                                 "symptoms": "missing", "solution": "check cable"})
            self.assertEqual(be.rows[0]["id"], "1")
            self.assertTrue(be.dirty)
            be.upsert_row(0, {"title": "Camera not detected (edited)", "category": "Camera", "machine": "AVI-01"})
            be.save_db()
            self.assertFalse(be.dirty)
            be.delete_row(0)
            self.assertEqual(be.rows, [])
            with self.assertRaises(ApiError):
                be.upsert_row(None, {"title": "  "})
            with self.assertRaises(ApiError):
                be.delete_row(5)

    def test_add_attachment_validation(self):
        with temp_backend() as (be, _):
            with self.assertRaises(ApiError):
                be.add_attachment("1", "tool.exe", base64.b64encode(b"MZ").decode())
            be.add_attachment("1", "photo.png", base64.b64encode(b"\x89PNG").decode())
            stored = be.load_attachments()["1"]
            self.assertEqual(len(stored), 1)
            self.assertTrue(stored[0].endswith("_photo.png"))
            self.assertIsNotNone(be.attachment_path(stored[0]))


if __name__ == "__main__":
    unittest.main()
