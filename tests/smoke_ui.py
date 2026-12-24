"""Offscreen UI smoke test: builds the main window with sample data, visits every page in both themes, saves screenshots."""
import csv, os, shutil, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Sample data lives in a throw-away folder: running the smoke test never reads or writes a real Database/.
WORK = Path(tempfile.mkdtemp(prefix="zentrek_smoke_"))
DATA = WORK / "Database"
DATA.mkdir(parents=True)
db = DATA / "AVI_Database.csv"
with open(db, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id", "title", "category", "machine", "symptoms", "solution"])
    w.writerows([
        ["1", "Camera not detected after reboot", "Camera", "AVI-01", "Camera missing from device list", "Reseat USB cable and restart the camera service."],
        ["2", "Program loading failed", "Software", "AVI-02", "Message: path not found", "Verify the approved program path and re-select the program."],
        ["3", "Lighting flicker on station 2", "Lighting", "AVI-01", "Brightness inconsistent between shots", "Check strobe controller cable; compare with reference settings."],
    ])

import avi_core
avi_core.BASE = WORK
avi_core.DEFAULT = db
avi_core.TEMPLATE = DATA / "AVI_Database_TEMPLATE.csv"

from PySide6.QtWidgets import QApplication
import avi_hub_qt as H

app = QApplication([])
w = H.MainWindow()

# Status-source regression checks: Attention is heartbeat-driven; only Maintenance
# may be manually forced. Legacy saved "Attention" values are ignored.
from unittest.mock import patch
_status_machine = w.be.machines[0]
_status_mid = _status_machine["id"]
_status_original = _status_machine.get("status", "")
try:
    _status_machine["status"] = "Attention"
    with patch.object(w.be, "read_heartbeat", return_value={"state": "Running", "attention": False, "reason": "test"}):
        assert w.be.machine_display_status(_status_mid) == "Running"
    with patch.object(w.be, "read_heartbeat", return_value={"state": "Running", "attention": True, "reason": "test"}):
        assert w.be.machine_display_status(_status_mid) == "Attention"
    _status_machine["status"] = "Maintenance"
    with patch.object(w.be, "read_heartbeat", return_value={"state": "Running", "attention": False, "reason": "test"}):
        assert w.be.machine_display_status(_status_mid) == "Maintenance"
finally:
    _status_machine["status"] = _status_original
assert w.be._clean_layout({"machines": [{"id": "AVI-01", "status": "Attention"}], "notes": [], "shapes": []})[0][0]["status"] == ""
assert w.be._clean_layout({"machines": [{"id": "AVI-01", "status": "Maintenance"}], "notes": [], "shapes": []})[0][0]["status"] == "Maintenance"

w.resize(1480, 920)
w.show()
out = Path(os.environ.get("ZENTREK_SMOKE_SHOTS", ROOT / "screenshots"))
out.mkdir(exist_ok=True)


def pump(n=10):
    for _ in range(n):
        app.processEvents()


# ── sample data for the new pages (CI only) ──
ids = [m["id"] for m in w.lay["machines"]]
profile = {6: 8, 7: 14, 8: 20, 9: 24, 10: 26, 11: 25, 12: 14, 13: 21, 14: 26, 15: 24, 16: 18, 17: 9}
t = datetime.now().replace(hour=6, minute=0, second=0, microsecond=0)
w.ex.telemetry.prev = None
while t.hour < 18:
    run = profile[t.hour]
    w.ex.telemetry.tick({m: {"display": "Running" if i < run else "Stopped"} for i, m in enumerate(ids)}, now=t)
    t += timedelta(minutes=2)
tools_dir = DATA / "_sample_tools"
tools_dir.mkdir(exist_ok=True)
(tools_dir / "Clear_Vision_Cache.ps1").write_text("# Clears the SmartVision image cache\nWrite-Host 'done'\n")
(tools_dir / "Restart_SmartVision.ps1").write_text("<#\n.SYNOPSIS\nRestarts the SmartVision service\n#>\n")
try:
    w.ex.tools.add_folder(str(tools_dir), label="Vision tools")
except Exception:
    pass
try:
    cid = w.ex.fleet.add_category("Line 1")
    for i, (n, ip) in enumerate((("AVI 01", "192.168.1.21"), ("AVI 02", "192.168.1.22"), ("AVI 03", "192.168.1.23"))):
        w.ex.fleet.upsert_machine(cid, {"name": n, "host": ip, "user": "operator", "domain": "PLANT", "note": "Vision station"})
    w.ex.fleet.add_category("Line 2")
    w.remote["online"] = {m["id"]: (i != 2) for i, m in enumerate(w.ex.fleet.load()["categories"][0]["machines"])}
except Exception:
    pass
w.token = w.be.login("ZENTREK", "Zentrek")          # editor mode so edit controls show up in the screenshots
w.user = "ZENTREK"

# EWS sample data: a storage monitor with recorded samples plus an auto-discovered .ps1 monitor
tracked = WORK / "Vision_Uploads"
tracked.mkdir(exist_ok=True)
(tracked / "frame_0001.bin").write_bytes(b"x" * (2 * 1024 * 1024))
w.ex.ews.add_monitor({"name": "Upload drive free", "kind": "storage", "path": str(tracked), "measure": "disk_free_pct", "warn": 25, "crit": 10})
w.ex.ews.add_monitor({"name": "Upload folder size", "kind": "storage", "path": str(tracked), "measure": "folder_gb", "warn": 0.0005, "crit": 0.001})
for h in range(6):
    w.ex.ews._log_sample("m-upload-drive-free", 42.0 - h * 1.5, now=datetime.now() - timedelta(hours=6 - h))
w.ex.ews.create_script("Watch_Queue_Length", "Number of queued inspection jobs")
import subprocess as _sp
w.ex.ews._ps1_runner = lambda cmd, **kw: _sp.CompletedProcess(cmd, 0, "value=85 jobs waiting\n", "")
w.ex.ews.check_all()
w.ex.ews._ps1_runner = None

views = ("dashboard", "registry", "wizard", "knowledge", "shift", "telemetry", "ews", "tools", "remote")
for theme in ("dark", "light"):
    w.theme = theme
    w.apply_theme()
    for view in views:
        w.wiz["mode"] = "run"
        w.go(view)
        pump()
        w.grab().save(str(out / f"{theme}_{view}.png"))
        print("saved", theme, view)
    w.dash_view = "overview"
    w.go("dashboard")
    pump()
    w.grab().save(str(out / f"{theme}_dashboard_overview.png"))
    print("saved", theme, "dashboard_overview")
    w.dash_view = "board"
    w.flow_state.update(graph=None, dirty=False)
    w.wiz["mode"] = "design"
    w.go("wizard")
    pump(20)
    w.flow_editor.view.fit_all()
    pump()
    w.grab().save(str(out / f"{theme}_flow_designer.png"))
    print("saved", theme, "flow_designer")
    w.wiz["mode"] = "run"
print("UI smoke test OK")
shutil.rmtree(WORK, ignore_errors=True)
