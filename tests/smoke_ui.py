"""Offscreen UI smoke test for the ZENTREK desktop app."""
import csv
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Use temporary sample data only when no local database exists.
db = ROOT / "Database" / "AVI_Database.csv"
created_sample = not db.exists()
if created_sample:
    db.parent.mkdir(parents=True, exist_ok=True)
    with db.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "category", "machine", "symptoms", "solution"])
        w.writerows([
            ["1", "Camera not detected after reboot", "Camera", "AVI-01", "Camera missing from device list", "Follow approved camera diagnostics."],
            ["2", "Program loading failed", "Software", "AVI-02", "Program path not found", "Verify the approved program path."],
        ])

try:
    from PySide6.QtWidgets import QApplication
    import avi_hub_qt as H

    app = QApplication([])
    window = H.MainWindow()
    window.resize(1480, 920)
    window.show()
    for view in ("dashboard", "registry", "wizard", "knowledge", "shift"):
        window.go(view)
        app.processEvents()
    print("UI smoke test OK")
finally:
    if created_sample and db.exists():
        db.unlink()
