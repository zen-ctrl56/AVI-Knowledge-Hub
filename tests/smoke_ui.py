"""Offscreen UI smoke test: builds the main window with sample data, visits every page in both themes, saves screenshots."""
import csv, os, sys
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

db = ROOT / "Database" / "AVI_Database.csv"          # sample records (only created if no real database exists)
if not db.exists():
    db.parent.mkdir(exist_ok=True)
    with open(db, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "category", "machine", "symptoms", "solution"])
        w.writerows([
            ["1", "Camera not detected after reboot", "Camera", "AVI-01", "Camera missing from device list", "Reseat USB cable and restart the camera service."],
            ["2", "Program loading failed", "Software", "AVI-02", "Message: path not found", "Verify the approved program path and re-select the program."],
            ["3", "Lighting flicker on station 2", "Lighting", "AVI-01", "Brightness inconsistent between shots", "Check strobe controller cable; compare with reference settings."],
        ])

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
out = ROOT / "screenshots"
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
tools_dir = ROOT / "Database" / "_sample_tools"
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

views = ("dashboard", "registry", "wizard", "knowledge", "shift", "telemetry", "tools", "remote")
for theme in ("dark", "light"):
    w.theme = theme
    w.apply_theme()
    for view in views:
        w.wiz["mode"] = "run"
        w.go(view)
        pump()
        w.grab().save(str(out / f"{theme}_{view}.png"))
        print("saved", theme, view)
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
