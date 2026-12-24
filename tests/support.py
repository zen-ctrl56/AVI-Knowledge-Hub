"""Shared helpers for the unit tests: every test runs against a throw-away data folder."""
import csv
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HEADER = ("id", "title", "category", "machine", "symptoms", "solution")


@contextmanager
def temp_backend(rows=None):
    """Give a fresh Backend its own temporary BASE/DEFAULT/TEMPLATE, restore them on exit."""
    import avi_core
    tmp = Path(tempfile.mkdtemp(prefix="zentrek_test_"))
    saved = avi_core.BASE, avi_core.DEFAULT, avi_core.TEMPLATE
    data = tmp / "Database"
    data.mkdir(parents=True)
    db = data / "AVI_Database.csv"
    with open(db, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows or [])
    avi_core.BASE = tmp
    avi_core.DEFAULT = db
    avi_core.TEMPLATE = data / "AVI_Database_TEMPLATE.csv"
    try:
        yield avi_core.Backend(), tmp
    finally:
        avi_core.BASE, avi_core.DEFAULT, avi_core.TEMPLATE = saved
        shutil.rmtree(tmp, ignore_errors=True)
