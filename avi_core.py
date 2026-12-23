# -*- coding: utf-8 -*-
"""
ZENTREK / AVI Knowledge Hub  -  backend core (shared data rules, unchanged from the original app)
==================================================================================================

Unchanged backend rules
  * CSV database  Database/AVI_Database.csv  (id,title,category,machine,symptoms,solution)
  * ZENTREK_Floorplan.json (machines, pinboard notes, floor shapes)  - lock file + timestamped backup + atomic write
  * Attachments.json + Attachments/   (PNG/JPG/GIF/PDF, max 15 MB)
  * Wizard_Flows.json                 (editable troubleshooting flows)
  * Heartbeats/<ID>.json              (SmartVision heartbeat, +-120 s validity window)
  * ZENTREK_Editor.json               (SHA-256 editor password, owner-passkey protected change)
  * 2026 Flex shift roster
"""
import base64, calendar, csv, hashlib, hmac, json, mimetypes, os, secrets, shutil, subprocess, sys
import tempfile, threading, time, uuid, webbrowser
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

# ───────────────────────── configuration (same defaults as the original) ─────────────────────────
EDITOR_USER = "ZENTREK"
DEFAULT_EDITOR_PASSWORD = "Zentrek"
OWNER_PASSKEY = "ZEN"
FIELDS = ("id", "title", "category", "machine", "symptoms", "solution")
VERSION = "6.0"
FROZEN = getattr(sys, "frozen", False)
BASE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
DEFAULT = BASE / "Database" / "AVI_Database.csv"
TEMPLATE = BASE / "Database" / "AVI_Database_TEMPLATE.csv"
ALLOWED_ATTACH = (".png", ".jpg", ".jpeg", ".gif", ".pdf")
MAX_ATTACH = 15 * 1024 * 1024

ISSUES = {
    "Camera not detected": [
        ("Is the camera visible in approved device diagnostics?", "If not, record the camera ID and check approved connection/power procedures."),
        ("Does the camera application show an error code?", "Record the exact error and search the knowledge base.")],
    "Program loading failed": [
        ("Is the selected program path correct?", "Verify against the approved program location; do not modify production programs."),
        ("Does the message identify a missing file or access error?", "Record the exact message and follow approved escalation steps.")],
    "Lighting abnormal": [
        ("Is the issue consistent across repeated inspections?", "Record the affected station and compare with approved reference settings."),
        ("Is an alarm displayed?", "Record the alarm before requesting maintenance.")],
    "Inspection result abnormal": [
        ("Is the correct approved inspection program selected?", "Verify program identity with the authorized process owner."),
        ("Does the issue repeat on multiple samples?", "Document observations and escalate per site procedure.")],
}


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message, self.status = message, status


def atomic_write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".zentrek_", suffix=".json", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class Backend:
    """All data rules live here (ported 1:1 from the desktop app)."""

    def __init__(self):
        self.mu = threading.RLock()
        self.editor_password_hash = self.hash_secret(DEFAULT_EDITOR_PASSWORD)
        self.editor_password_hash = self.load_editor_password()
        self.editor_token = None
        self.rows, self.path, self.dirty = [], DEFAULT, False
        self.machines, self.notes, self.shapes, self.warnings = [], [], [], []
        self.load_layout()
        if DEFAULT.exists():
            self.load(DEFAULT)

    # ── auth ──
    @staticmethod
    def hash_secret(v):
        return hashlib.sha256(v.encode("utf-8")).hexdigest()

    def password_file(self):
        return BASE / "Database" / "ZENTREK_Editor.json"

    def load_editor_password(self):
        try:
            p = self.password_file()
            if p.exists():
                h = json.loads(p.read_text(encoding="utf-8")).get("password_sha256", "")
                if isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h):
                    return h
        except (OSError, ValueError, TypeError):
            pass
        return self.editor_password_hash

    def login(self, username, password):
        if hmac.compare_digest(str(username), EDITOR_USER) and hmac.compare_digest(
                self.hash_secret(str(password)), self.editor_password_hash):
            self.editor_token = secrets.token_urlsafe(24)
            return self.editor_token
        raise ApiError("Incorrect editor credentials.", 401)

    def logout(self):
        self.editor_token = None

    def require_editor(self, token):
        if not self.editor_token or not token or not hmac.compare_digest(self.editor_token, token):
            raise ApiError("Unlock Editor Mode before making changes.", 403)

    def change_password(self, owner, new, confirm):
        if not hmac.compare_digest(str(owner), OWNER_PASSKEY):
            raise ApiError("Invalid owner passkey.", 403)
        if len(new) < 8 or new != confirm:
            raise ApiError("Password must contain at least 8 characters and both entries must match.")
        try:
            atomic_write_json(self.password_file(), {"password_sha256": self.hash_secret(new)})
        except OSError as exc:
            raise ApiError(f"Password not saved: {exc}", 500)
        self.editor_password_hash = self.hash_secret(new)
        self.editor_token = None

    # ── floor layout / pinboard ──
    def layout_file(self):
        return self.path.parent / "ZENTREK_Floorplan.json"

    @staticmethod
    def default_machines():
        return [{"id": f"AVI-{i:02d}", "name": f"AVI {i:02d}", "status": "Idle", "symbol": "▣",
                 "x": 0.07 + ((i - 1) % 7) * 0.14, "y": 0.12 + ((i - 1) // 7) * 0.23} for i in range(1, 27)]

    def load_layout(self):
        self.warnings = []
        lp = self.layout_file()
        try:
            if lp.exists():
                d = json.loads(lp.read_text(encoding="utf-8"))
                machines = d.get("machines") or self.default_machines()
                notes, shapes = d.get("notes", []), d.get("shapes", [])
                if not all(isinstance(v, list) for v in (machines, notes, shapes)):
                    raise ValueError("Invalid layout data")
                self.machines, self.notes, self.shapes = machines, notes, shapes
            else:
                self.machines, self.notes, self.shapes = self.default_machines(), [], []
        except Exception as exc:
            self.machines, self.notes, self.shapes = self.default_machines(), [], []
            self.warnings.append("Using default floor plan. Existing file was not overwritten. " + str(exc))

    @staticmethod
    def _clean_layout(d):
        machines, notes, shapes = d.get("machines"), d.get("notes"), d.get("shapes")
        if not all(isinstance(v, list) for v in (machines, notes, shapes)):
            raise ApiError("Invalid layout data")
        seen, cm = set(), []
        for m in machines:
            mid = str(m.get("id", "")).strip()
            if not mid or mid in seen or Path(mid).name != mid:
                raise ApiError(f"Invalid or duplicate machine ID: {mid!r}")
            seen.add(mid)
            # Only Maintenance is a valid manual override. Legacy saved Attention values
            # are ignored so Attention can only come from heartbeat diagnostics.
            manual_status = "Maintenance" if str(m.get("status", "")).strip() == "Maintenance" else ""
            cm.append({"id": mid, "name": str(m.get("name", mid))[:60] or mid,
                       "status": manual_status, "symbol": str(m.get("symbol", "▣"))[:4] or "▣",
                       "x": max(0.0, min(1.0, float(m.get("x", 0.5)))), "y": max(0.0, min(1.0, float(m.get("y", 0.5))))})
        cn = [{"title": str(n.get("title", ""))[:200], "body": str(n.get("body", ""))[:4000]} for n in notes if str(n.get("title", "")).strip()]
        cs = [{"id": str(s.get("id") or uuid.uuid4().hex[:12]), "type": s.get("type") if s.get("type") in ("zone", "label", "wall") else "label",
               "label": str(s.get("label", ""))[:80], "x": max(0.0, min(1.0, float(s.get("x", 0.5)))),
               "y": max(0.0, min(1.0, float(s.get("y", 0.5))))} for s in shapes]
        return cm, cn, cs

    def save_layout(self, d):
        cm, cn, cs = self._clean_layout(d)
        target = self.layout_file()
        lock = Path(str(target) + ".lock")
        fd_lock = None
        try:
            lock.parent.mkdir(parents=True, exist_ok=True)
            try:
                fd_lock = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                raise ApiError("Layout save blocked: a save lock exists. Contact the designated editor.", 409)
            if target.exists():
                shutil.copy2(target, target.with_name(f"{target.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"))
            atomic_write_json(target, {"version": 2, "machines": cm, "notes": cn, "shapes": cs})
            self.machines, self.notes, self.shapes = cm, cn, cs
        except OSError as exc:
            raise ApiError(f"Layout save failed: {exc}", 500)
        finally:
            if fd_lock is not None:
                os.close(fd_lock)
                try:
                    os.unlink(lock)
                except OSError:
                    pass

    # ── SmartVision heartbeat ──
    def read_heartbeat(self, mid):
        if not mid or Path(mid).name != mid:
            return {"state": "Unknown", "reason": "Invalid machine ID"}
        p = self.path.parent / "Heartbeats" / (mid + ".json")
        try:
            if p.stat().st_size > 8192:
                raise ValueError("Heartbeat too large")
            data = json.loads(p.read_text(encoding="utf-8"))
            ts = datetime.fromisoformat(str(data["timestamp_utc"]).replace("Z", "+00:00"))
            if ts.tzinfo is None:
                raise ValueError("Timestamp missing timezone")
            age = (datetime.now(timezone.utc) - ts.astimezone(timezone.utc)).total_seconds()
            if age < -120 or age > 120:
                return {"state": "Unknown", "reason": "Heartbeat stale or clock mismatch"}
            running = data.get("smartvision_running")
            if not isinstance(running, bool):
                raise ValueError("Invalid process state")
            # New HTTP heartbeat infrastructure reports machine_state directly.
            # Older clients remain compatible through smartvision_running.
            machine_state = data.get("machine_state")
            attention = data.get("attention") is True or machine_state == "Attention"
            state = machine_state if machine_state in ("Running", "Stopped") else ("Running" if running else "Stopped")
            reason = "Heartbeat " + str(int(age)) + "s ago"
            if attention:
                reason += " · SmartVision diagnostic Attention"
            return {"state": state, "attention": attention, "reason": reason,
                    "timestamp": str(data["timestamp_utc"])}
        except (OSError, ValueError, KeyError, TypeError, UnicodeError):
            return {"state": "Unknown", "reason": "No valid recent heartbeat"}

    def machine_by_id(self, mid):
        return next((m for m in self.machines if m.get("id") == mid), None)

    def machine_display_status(self, mid):
        m = self.machine_by_id(mid)
        manual = str(m.get("status", "") if m else "").strip()
        if manual == "Maintenance":
            return "Maintenance"
        hb = self.read_heartbeat(mid)
        if hb.get("attention") is True:
            return "Attention"
        return hb["state"]

    def status_map(self):
        out = {}
        for m in self.machines:
            mid = m.get("id", "")
            hb = self.read_heartbeat(mid)
            manual = str(m.get("status", "") or "").strip()
            display = "Maintenance" if manual == "Maintenance" else (
                "Attention" if hb.get("attention") is True else hb["state"])
            out[mid] = {"display": display, "state": hb["state"], "attention": bool(hb.get("attention")),
                        "reason": hb["reason"], "timestamp": hb.get("timestamp")}
        return out

    # ── 2026 Flex shift roster ──
    @staticmethod
    def shift_assignment(day):
        if day.year != 2026:
            return None
        if day.weekday() == 6:
            return ["RD", "RD", "RD"]
        cycle = [[(1, 2, 3), (3, 2, 1), (3, 1, 2)], [(2, 3, 1), (1, 3, 2), (1, 2, 3)], [(3, 1, 2), (2, 1, 3), (2, 3, 1)]]
        week = ((day - date(2026, 4, 6)).days // 7) % 3
        return list(cycle[week][day.weekday() // 2])

    def shift_month(self, year, month):
        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(year, month)
        return {"year": year, "month": month, "weeks": [[{"date": d.isoformat(), "day": d.day, "inMonth": d.month == month,
                                                          "assignment": self.shift_assignment(d)} for d in wk] for wk in weeks]}

    # ── CSV database ──
    def load(self, path):
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as f:
                rd = csv.DictReader(f)
                if not set(FIELDS).issubset(rd.fieldnames or []):
                    raise ValueError("CSV headers do not match expected schema")
                rows = [{k: (r.get(k) or "") for k in FIELDS} for r in rd]
        except Exception as exc:
            raise ApiError(f"CSV load error: {exc}")
        self.rows, self.path, self.dirty = rows, Path(path), False
        self.load_layout()

    def reconnect(self):
        if DEFAULT.exists():
            self.load(DEFAULT)
        else:
            self.path, self.rows, self.dirty = DEFAULT, [], False
            self.load_layout()

    def create_from_template(self):
        if not TEMPLATE.exists():
            raise ApiError("Template file not found.")
        try:
            DEFAULT.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(TEMPLATE, DEFAULT)
        except OSError as exc:
            raise ApiError(str(exc), 500)
        self.load(DEFAULT)

    def save_db(self):
        if not self.path.exists():
            raise ApiError("Database missing. Create an approved CSV database at: " + str(self.path))
        target = Path(self.path)
        lock = Path(str(target) + ".lock")
        fd_lock = None
        try:
            try:
                fd_lock = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                raise ApiError("Database save lock exists. Contact the designated editor.", 409)
            shutil.copy2(target, target.with_name(f"{target.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.csv"))
            fd, tmp = tempfile.mkstemp(prefix=".avi_", suffix=".csv", dir=str(target.parent))
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(self.rows)
            os.replace(tmp, target)
            self.dirty = False
        except OSError as exc:
            raise ApiError(f"Save failed: {exc}", 500)
        finally:
            if fd_lock is not None:
                os.close(fd_lock)
                try:
                    os.unlink(lock)
                except OSError:
                    pass

    def upsert_row(self, index, fields):
        vals = {k: str(fields.get(k, "")).strip() for k in FIELDS if k != "id"}
        if not vals["title"]:
            raise ApiError("Article title is required.")
        if index is not None:
            if not (0 <= index < len(self.rows)):
                raise ApiError("Article not found.", 404)
            self.rows[index].update(vals)
        else:
            ids = [int(r["id"]) for r in self.rows if str(r.get("id", "")).isdigit()]
            vals["id"] = str(max(ids or [0]) + 1)
            self.rows.append({k: vals.get(k, "") for k in FIELDS})
        self.dirty = True

    def delete_row(self, index):
        if not (0 <= index < len(self.rows)):
            raise ApiError("Article not found.", 404)
        self.rows.pop(index)
        self.dirty = True

    # ── attachments ──
    def attachments_file(self):
        return self.path.parent / "Attachments.json"

    def load_attachments(self):
        try:
            p = self.attachments_file()
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            pass
        return {}

    def add_attachment(self, article_id, filename, data_b64):
        name = Path(str(filename)).name
        if Path(name).suffix.lower() not in ALLOWED_ATTACH:
            raise ApiError("Use PNG, JPG, GIF or PDF up to 15 MB.")
        try:
            raw = base64.b64decode(data_b64, validate=False)
        except Exception:
            raise ApiError("Attachment could not be decoded.")
        if len(raw) > MAX_ATTACH:
            raise ApiError("Use PNG, JPG, GIF or PDF up to 15 MB.")
        d = self.path.parent / "Attachments"
        try:
            d.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex[:10]}_{name}"
            (d / stored).write_bytes(raw)
            data = self.load_attachments()
            data.setdefault(str(article_id), []).append(stored)
            atomic_write_json(self.attachments_file(), data)
        except OSError as exc:
            raise ApiError(f"Attachment error: {exc}", 500)

    def attachment_path(self, name):
        p = self.path.parent / "Attachments" / Path(name).name
        return p if p.is_file() else None

    # ── wizard flows ──
    def wizard_file(self):
        return self.path.parent / "Wizard_Flows.json"

    def load_wizard_flows(self):
        try:
            p = self.wizard_file()
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return d
        except (OSError, ValueError):
            pass
        return {k: [{"question": q, "guidance": g} for q, g in v] for k, v in ISSUES.items()}

    def save_wizard_flow(self, name, question, yes, no):
        name, question = str(name).strip(), str(question).strip()
        if not name or not question:
            raise ApiError("Flow name and question are required.")
        flows = self.load_wizard_flows()
        flows[name] = [{"question": question, "yes": str(yes).strip(), "no": str(no).strip()}]
        try:
            atomic_write_json(self.wizard_file(), flows)
        except OSError as exc:
            raise ApiError(f"Wizard save failed: {exc}", 500)

    # ── snapshot for the UI ──
    def snapshot(self):
        return {
            "version": VERSION, "editor": bool(self.editor_token), "editorUser": EDITOR_USER,
            "db": {"path": str(self.path), "exists": self.path.exists(), "dirty": self.dirty, "count": len(self.rows),
                   "templateAvailable": TEMPLATE.exists() and not DEFAULT.exists()},
            "machines": self.machines, "notes": self.notes, "shapes": self.shapes, "status": self.status_map(),
            "rows": [dict(r, _i=i) for i, r in enumerate(self.rows)], "attachments": self.load_attachments(),
            "wizard": self.load_wizard_flows(), "warnings": self.warnings, "today": date.today().isoformat(),
        }


