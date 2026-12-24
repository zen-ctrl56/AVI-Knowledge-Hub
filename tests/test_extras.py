import json
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from support import temp_backend

from avi_core import ApiError
from avi_extras import FleetStore, FlowStore, TelemetryStore, ToolsStore, legacy_to_graph, new_graph, validate_graph


class TelemetryTests(unittest.TestCase):
    DAY = date(2026, 12, 24)

    def test_tick_samples_once_per_minute_and_logs_events(self):
        with temp_backend() as (be, _):
            t = TelemetryStore(be)
            t0 = datetime(2026, 12, 24, 8, 0, 0)
            first = {"AVI-01": {"display": "Running"}, "AVI-02": {"display": "Stopped"}}
            self.assertTrue(t.tick(first, now=t0))
            self.assertFalse(t.tick(first, now=t0 + timedelta(seconds=10)))   # sample throttled
            changed = {"AVI-01": {"display": "Stopped"}, "AVI-02": {"display": "Stopped"}}
            self.assertTrue(t.tick(changed, now=t0 + timedelta(seconds=20)))
            samples, events = t.read_day(self.DAY)
            self.assertEqual(len(samples), 1)
            self.assertEqual((samples[0]["n"], samples[0]["run"], samples[0]["stop"]), (2, 1, 1))
            self.assertEqual(len(events), 1)
            self.assertEqual((events[0]["id"], events[0]["from"], events[0]["to"]), ("AVI-01", "Running", "Stopped"))

    def test_summary_and_csv_export(self):
        with temp_backend() as (be, tmp):
            t = TelemetryStore(be)
            t0 = datetime(2026, 12, 24, 8, 0, 0)
            t.tick({"AVI-01": {"display": "Running"}, "AVI-02": {"display": "Stopped"}}, now=t0)
            t.tick({"AVI-01": {"display": "Stopped"}, "AVI-02": {"display": "Stopped"}}, now=t0 + timedelta(seconds=20))
            s = t.summary(self.DAY)
            self.assertEqual(s["peak"]["hour"], 8)
            self.assertEqual(s["uptime_pct"], 50.0)
            self.assertEqual(s["stop_events"], 1)
            self.assertEqual(len(s["timeline"]), 1)
            self.assertEqual(s["timeline"][0]["kind"], "down")
            out = tmp / "telemetry.csv"
            t.export_csv(self.DAY, out)
            text = out.read_text(encoding="utf-8-sig")
            self.assertIn("Telemetry for 2026-12-24", text)
            self.assertIn("08:00", text)
            self.assertIn("AVI-01", text)

    def test_disabled_store_writes_nothing(self):
        with temp_backend() as (be, _):
            t = TelemetryStore(be)
            t.enabled = False
            self.assertFalse(t.tick({"AVI-01": {"display": "Running"}}, now=datetime(2026, 12, 24, 8, 0, 0)))
            self.assertEqual(t.read_day(self.DAY), ([], []))


class FleetTests(unittest.TestCase):
    def test_clean_machine_validation(self):
        self.assertEqual(FleetStore.clean_machine({"host": "avi-01.plant.local"})["port"], 3389)
        self.assertEqual(FleetStore.clean_machine({"host": "192.168.1.21", "port": "3390"})["port"], 3390)
        for bad in ({"host": "bad host"}, {"host": ""}, {"host": "192.168.1.21", "port": "abc"},
                    {"host": "192.168.1.21", "port": 70000}):
            with self.assertRaises(ApiError):
                FleetStore.clean_machine(bad)

    def test_category_machine_and_rdp_text(self):
        with temp_backend() as (be, _):
            f = FleetStore(be)
            cid = f.add_category("Line 1")
            with self.assertRaises(ApiError):
                f.add_category("line 1")
            mid = f.upsert_machine(cid, {"name": "AVI 01", "host": "192.168.1.21", "user": "operator", "domain": "PLANT"})
            machine = f.load()["categories"][0]["machines"][0]
            self.assertEqual((machine["id"], machine["name"], machine["port"]), (mid, "AVI 01", 3389))
            rdp = FleetStore.rdp_text(machine)
            self.assertIn("full address:s:192.168.1.21\r\n", rdp)
            self.assertIn("username:s:PLANT\\operator\r\n", rdp)
            self.assertIn("administrative session:i:0\r\n", rdp)
            self.assertNotIn("server port", rdp)
            f.upsert_machine(cid, {"id": mid, "name": "AVI 01", "host": "192.168.1.21", "port": 3399, "admin": True,
                                   "fullscreen": True})
            rdp = FleetStore.rdp_text(f.load()["categories"][0]["machines"][0])
            self.assertIn("server port:i:3399\r\n", rdp)
            self.assertIn("administrative session:i:1\r\n", rdp)
            self.assertIn("screen mode id:i:2\r\n", rdp)
            f.rename_category(cid, "Line A")
            self.assertEqual(f.load()["categories"][0]["name"], "Line A")
            f.delete_machine(cid, mid)
            self.assertEqual(f.load()["categories"][0]["machines"], [])
            f.delete_category(cid)
            self.assertEqual(f.load()["categories"], [])
            with self.assertRaises(ApiError) as cm:
                f.upsert_machine("missing", {"host": "192.168.1.21"})
            self.assertEqual(cm.exception.status, 404)

    def test_load_tolerates_corrupt_categories(self):
        with temp_backend() as (be, _):
            (be.path.parent / "Remote_Fleet.json").write_text(json.dumps(
                {"categories": [{"id": "c1", "name": "X", "machines": "oops"}, "junk"]}), encoding="utf-8")
            cats = FleetStore(be).load()["categories"]
            self.assertEqual(len(cats), 1)
            self.assertEqual(cats[0]["machines"], [])


class ToolsTests(unittest.TestCase):
    def _folder(self, tmp):
        folder = Path(tmp) / "tools_src"
        folder.mkdir()
        (folder / "Restart_SmartVision.ps1").write_text(
            "<#\n.SYNOPSIS\nRestarts the SmartVision service\n#>\n", encoding="utf-8")
        (folder / "Clear_Vision_Cache.ps1").write_text("# Clears the SmartVision image cache\n", encoding="utf-8")
        (folder / "notes.txt").write_text("not a script\n", encoding="utf-8")
        return folder

    def test_folder_scan_overrides_and_command_line(self):
        with temp_backend() as (be, tmp):
            ts = ToolsStore(be)
            with self.assertRaises(ApiError):
                ts.add_folder(Path(tmp) / "missing")
            folder = self._folder(tmp)
            ts.add_folder(folder, label="Vision tools")
            with self.assertRaises(ApiError):
                ts.add_folder(folder)
            tools = ts.scan()
            self.assertEqual([t["name"] for t in tools], ["Clear Vision Cache", "Restart SmartVision"])
            self.assertEqual([t["desc"] for t in tools], ["Clears the SmartVision image cache", "Restarts the SmartVision service"])
            self.assertTrue(all(t["group"] == "Vision tools" for t in tools))

            target = folder / "Restart_SmartVision.ps1"
            ts.set_override(target, args="-Verbose", admin=True, keep_open=False)
            tool = next(t for t in ts.scan() if t["name"] == "Restart SmartVision")
            self.assertEqual((tool["args"], tool["admin"], tool["keep_open"]), ("-Verbose", True, False))
            cmd = ToolsStore.command_line(tool)
            self.assertIn("-NoProfile", cmd)
            self.assertIn("-ExecutionPolicy Bypass", cmd)
            self.assertNotIn("-NoExit", cmd)
            self.assertIn(f'-File "{target}"', cmd)
            self.assertIn("-Verbose", cmd)
            self.assertIn("-NoExit", ToolsStore.command_line(dict(tool, keep_open=True)))

            ts.set_override(target, hidden=True)
            self.assertEqual([t["name"] for t in ts.scan()], ["Clear Vision Cache"])
            hidden = next(t for t in ts.scan(include_hidden=True) if t["name"] == "Restart SmartVision")
            self.assertTrue(hidden["hidden"])

            ts.remove_folder(folder)
            self.assertEqual(ts.scan(), [])

    def test_add_script_rules(self):
        with temp_backend() as (be, tmp):
            ts = ToolsStore(be)
            folder = self._folder(tmp)
            with self.assertRaises(ApiError):
                ts.add_script(folder / "notes.txt")
            script = folder / "Clear_Vision_Cache.ps1"
            ts.add_script(script)
            with self.assertRaises(ApiError):
                ts.add_script(script)
            tools = ts.scan()
            self.assertEqual([t["name"] for t in tools], ["Clear Vision Cache"])
            self.assertEqual(tools[0]["group"], "Added scripts")
            ts.remove_script(script)
            self.assertEqual(ts.scan(), [])


class FlowGraphTests(unittest.TestCase):
    def test_new_graph_is_valid(self):
        g = new_graph("Is the problem visible?")
        clean = validate_graph(g)
        self.assertEqual(clean["start"], "n1")
        self.assertEqual(clean["nodes"]["n1"]["type"], "question")
        self.assertEqual(clean["nodes"]["n1"]["yes"], "n2")
        self.assertNotIn("yes", clean["nodes"]["n2"])

    def test_validate_graph_repairs_links(self):
        clean = validate_graph({"type": "graph", "start": "missing", "nodes": {
            "q": {"type": "question", "text": "Q?", "yes": "ghost", "no": "o"},
            "o": {"type": "outcome", "text": "Done"}}})
        self.assertEqual(clean["start"], "q")
        self.assertIsNone(clean["nodes"]["q"]["yes"])
        self.assertEqual(clean["nodes"]["q"]["no"], "o")
        for bad in ({"nodes": {}}, [], {"nodes": {"q": "not-a-dict"}}):
            with self.assertRaises(ApiError):
                validate_graph(bad)

    def test_legacy_steps_convert(self):
        g = legacy_to_graph([
            {"question": "Q1", "guidance": "G", "yes": "Do A", "no": "Do B"},
            {"question": "Q2", "guidance": "", "yes": "", "no": "Escalate"}])
        self.assertEqual(g["start"], "q1")
        self.assertEqual(g["nodes"]["q1"]["yes"], "o_q1_yes")
        self.assertEqual(g["nodes"]["q1"]["no"], "o_q1_no")
        self.assertEqual(g["nodes"]["o_q1_yes"]["guidance"], "Do A")
        self.assertIsNone(g["nodes"]["q2"]["yes"])
        self.assertEqual(g["nodes"]["q2"]["no"], "o_q2_no")
        self.assertTrue(validate_graph(g)["nodes"])

    def test_flow_store_save_and_delete(self):
        with temp_backend() as (be, _):
            fs = FlowStore(be)
            fs.save_graph("Camera flow", new_graph())
            flows = be.load_wizard_flows()
            self.assertTrue(str(flows["Camera flow"].get("type")) == "graph")
            with self.assertRaises(ApiError):
                fs.save_graph("   ", new_graph())
            fs.delete("Camera flow")
            self.assertNotIn("Camera flow", be.load_wizard_flows())
            with self.assertRaises(ApiError) as cm:
                fs.delete("no such flow")
            self.assertEqual(cm.exception.status, 404)


if __name__ == "__main__":
    unittest.main()
