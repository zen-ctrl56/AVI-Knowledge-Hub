# -*- coding: utf-8 -*-
"""
User base + activity log for the AVI Knowledge Hub (separate from avi_core.py, which is untouched).

  * Users.json            users with salted PBKDF2 password hashes + the owner passkey hash
  * Activity/YYYY-MM.jsonl one JSON line per action:  who, what, when
Owner passkey (default 1234567890) is required to add users, reset passwords, enable/disable/remove users
and to change the owner passkey itself.  Anyone signed in can change their own password.
The old single "ZENTREK" editor account is carried over as the first user, so existing logins keep working.
"""
import csv, hashlib, hmac, json, os, re, threading, time
from datetime import date, datetime
from pathlib import Path

from avi_core import ApiError, atomic_write_json, EDITOR_USER

DEFAULT_OWNER_PASSKEY = "1234567890"
PBKDF2_ITER = 200_000
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{2,32}$")
MIN_PASSWORD = 8
MIN_PASSKEY = 6


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _hash(secret, salt_hex=None):
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    return salt.hex(), hashlib.pbkdf2_hmac("sha256", str(secret).encode("utf-8"), salt, PBKDF2_ITER).hex()


def _verify(secret, salt_hex, hash_hex):
    try:
        return hmac.compare_digest(_hash(secret, salt_hex)[1], hash_hex)
    except (ValueError, TypeError):
        return False


class UserStore:
    LOCK_AFTER, LOCK_SECONDS = 5, 60

    def __init__(self, be):
        self.be = be
        self.mu = threading.RLock()
        self.fails = {}          # key -> [count, locked_until]

    def file(self):
        return self.be.path.parent / "Users.json"

    # ── storage ──
    def _default(self):
        salt, h = _hash(DEFAULT_OWNER_PASSKEY)
        users = []
        legacy = getattr(self.be, "editor_password_hash", None)
        if legacy:   # carry the old shared editor account over, so nobody is locked out
            users.append({"username": EDITOR_USER, "name": "Default editor", "legacy_sha256": legacy, "active": True,
                          "created": _now(), "last_login": ""})
        return {"version": 1, "owner": {"salt": salt, "hash": h, "changed": ""}, "users": users}

    def _load(self):
        p = self.file()
        try:
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8-sig"))
                if isinstance(d, dict) and isinstance(d.get("owner"), dict) and isinstance(d.get("users"), list):
                    return d
        except (OSError, ValueError):
            pass
        d = self._default()
        if not p.exists():
            try:
                atomic_write_json(p, d)
            except OSError:
                pass
        return d

    def _save(self, d):
        try:
            atomic_write_json(self.file(), d)
        except OSError as exc:
            raise ApiError(f"Could not save the user list: {exc}", 500)

    @staticmethod
    def _find(d, username):
        u = str(username).strip().lower()
        return next((x for x in d["users"] if x["username"].lower() == u), None)

    # ── brute-force protection ──
    def _check_lock(self, key):
        c = self.fails.get(key)
        if c and c[1] > time.time():
            raise ApiError(f"Too many attempts. Try again in {int(c[1] - time.time()) + 1} seconds.", 429)

    def _fail(self, key):
        c = self.fails.setdefault(key, [0, 0.0])
        c[0] += 1
        if c[0] >= self.LOCK_AFTER:
            c[0], c[1] = 0, time.time() + self.LOCK_SECONDS

    def _ok(self, key):
        self.fails.pop(key, None)

    # ── authentication ──
    def authenticate(self, username, password):
        key = "u:" + str(username).strip().lower()
        with self.mu:
            self._check_lock(key)
            d = self._load()
            u = self._find(d, username)
            ok = False
            if u and u.get("active", True):
                if u.get("hash"):
                    ok = _verify(password, u.get("salt", ""), u["hash"])
                elif u.get("legacy_sha256"):
                    ok = hmac.compare_digest(hashlib.sha256(str(password).encode("utf-8")).hexdigest(), u["legacy_sha256"])
                    if ok:   # upgrade the old unsalted hash on first successful login
                        u["salt"], u["hash"] = _hash(password)
                        u.pop("legacy_sha256", None)
            if not ok:
                self._fail(key)
                raise ApiError("Incorrect username or password.", 401)
            self._ok(key)
            u["last_login"] = _now()
            self._save(d)
            return {"username": u["username"], "name": u.get("name", "")}

    def _owner_ok(self, d, passkey):
        self._check_lock("owner")
        o = d["owner"]
        if _verify(passkey, o.get("salt", ""), o.get("hash", "")):
            self._ok("owner")
            return
        self._fail("owner")
        raise ApiError("Incorrect owner passkey.", 403)

    # ── queries ──
    def list_users(self):
        with self.mu:
            return [{"username": u["username"], "name": u.get("name", ""), "active": bool(u.get("active", True)),
                     "created": u.get("created", ""), "last_login": u.get("last_login", "")} for u in self._load()["users"]]

    @staticmethod
    def _check_password(pw):
        if len(str(pw)) < MIN_PASSWORD:
            raise ApiError(f"Password must contain at least {MIN_PASSWORD} characters.")

    def _active_count(self, d):
        return sum(1 for u in d["users"] if u.get("active", True))

    # ── owner-protected management ──
    def add_user(self, owner_passkey, username, name, password, confirm=None):
        with self.mu:
            d = self._load()
            self._owner_ok(d, owner_passkey)
            username = str(username).strip()
            if not USERNAME_RE.match(username):
                raise ApiError("User name: 2–32 characters, letters, numbers, dot, dash or underscore.")
            if self._find(d, username):
                raise ApiError("That user name already exists.")
            self._check_password(password)
            if confirm is not None and password != confirm:
                raise ApiError("The two passwords do not match.")
            salt, h = _hash(password)
            d["users"].append({"username": username, "name": str(name).strip()[:60], "salt": salt, "hash": h, "active": True,
                               "created": _now(), "last_login": ""})
            self._save(d)

    def set_password(self, owner_passkey, username, new_password, confirm=None):
        with self.mu:
            d = self._load()
            self._owner_ok(d, owner_passkey)
            u = self._find(d, username)
            if not u:
                raise ApiError("User not found.", 404)
            self._check_password(new_password)
            if confirm is not None and new_password != confirm:
                raise ApiError("The two passwords do not match.")
            u["salt"], u["hash"] = _hash(new_password)
            u.pop("legacy_sha256", None)
            self._save(d)

    def set_active(self, owner_passkey, username, active):
        with self.mu:
            d = self._load()
            self._owner_ok(d, owner_passkey)
            u = self._find(d, username)
            if not u:
                raise ApiError("User not found.", 404)
            if not active and u.get("active", True) and self._active_count(d) <= 1:
                raise ApiError("You can't disable the last active user.")
            u["active"] = bool(active)
            self._save(d)

    def remove_user(self, owner_passkey, username):
        with self.mu:
            d = self._load()
            self._owner_ok(d, owner_passkey)
            u = self._find(d, username)
            if not u:
                raise ApiError("User not found.", 404)
            if u.get("active", True) and self._active_count(d) <= 1:
                raise ApiError("You can't remove the last active user.")
            d["users"].remove(u)
            self._save(d)

    def change_owner_passkey(self, current, new, confirm=None):
        with self.mu:
            d = self._load()
            self._owner_ok(d, current)
            if len(str(new)) < MIN_PASSKEY:
                raise ApiError(f"The owner passkey must contain at least {MIN_PASSKEY} characters.")
            if confirm is not None and new != confirm:
                raise ApiError("The two passkeys do not match.")
            salt, h = _hash(new)
            d["owner"] = {"salt": salt, "hash": h, "changed": _now()}
            self._save(d)

    # ── self service ──
    def change_own_password(self, username, current, new, confirm=None):
        key = "u:" + str(username).strip().lower()
        with self.mu:
            self._check_lock(key)
            d = self._load()
            u = self._find(d, username)
            ok = bool(u) and ((u.get("hash") and _verify(current, u.get("salt", ""), u["hash"])) or
                              (u.get("legacy_sha256") and hmac.compare_digest(hashlib.sha256(str(current).encode()).hexdigest(), u["legacy_sha256"])))
            if not ok:
                self._fail(key)
                raise ApiError("Your current password is incorrect.", 403)
            self._check_password(new)
            if confirm is not None and new != confirm:
                raise ApiError("The two passwords do not match.")
            u["salt"], u["hash"] = _hash(new)
            u.pop("legacy_sha256", None)
            self._save(d)


# ═════════════════════════════ activity log ═════════════════════════════
_CTRL = re.compile(r"[\x00-\x1f\x7f]")

FRIENDLY = {
    "Backend.upsert_row": "Article saved", "Backend.delete_row": "Article deleted", "Backend.save_db": "Database saved",
    "Backend.save_layout": "Floor plan / pinboard saved", "Backend.save_wizard_flow": "Wizard flow saved (quick edit)",
    "Backend.add_attachment": "Attachment added", "Backend.create_from_template": "Database created from template",
    "FlowStore.save_graph": "Flow chart saved", "FlowStore.delete": "Flow deleted",
    "ToolsStore.add_folder": "Tool folder added", "ToolsStore.remove_folder": "Tool folder removed",
    "ToolsStore.add_script": "Tool script added", "ToolsStore.remove_script": "Tool script removed",
    "ToolsStore.set_override": "Tool settings saved", "ToolsStore.launch": "Tool launched",
    "FleetStore.add_category": "Remote category added", "FleetStore.rename_category": "Remote category renamed",
    "FleetStore.delete_category": "Remote category deleted", "FleetStore.upsert_machine": "Remote machine saved",
    "FleetStore.delete_machine": "Remote machine deleted", "FleetStore.connect": "Remote Desktop opened",
    "TelemetryStore.export_csv": "Telemetry exported",
    "ScriptTimeline.save_settings": "Script timeline settings saved", "ScriptTimeline.star_script": "Script starred",
    "ScriptTimeline.star_revision": "Script revision starred", "ScriptTimeline.set_note": "Script revision note saved",
    "ScriptTimeline.restore": "Script restored", "ScriptTimeline.delete_script": "Script history deleted",
}


def describe_call(fn, args, kw):
    """(action, detail) for the activity log, built from a backend call. Never raises."""
    try:
        action = FRIENDLY.get(getattr(fn, "__qualname__", ""), getattr(fn, "__name__", "action").replace("_", " ").capitalize())
        parts = []
        for a in list(args) + list(kw.values()):
            if isinstance(a, dict):
                parts.append(str(a.get("title") or a.get("name") or a.get("host") or f"{len(a)} fields"))
            elif isinstance(a, (list, tuple, set)):
                parts.append(f"{len(a)} items")
            elif isinstance(a, bool) or a is None:
                continue
            else:
                parts.append(str(a))
        return action, " · ".join(p[:70] for p in parts)[:240]
    except Exception:
        return "Action", ""


class ActivityLog:
    def __init__(self, be):
        self.be = be
        self.mu = threading.Lock()

    def dir(self):
        return self.be.path.parent / "Activity"

    def file(self, month):
        return self.dir() / f"{month:%Y-%m}.jsonl"

    def log(self, user, action, detail=""):
        rec = {"t": _now(), "user": _CTRL.sub(" ", str(user or "viewer"))[:40], "action": _CTRL.sub(" ", str(action))[:80],
               "detail": _CTRL.sub(" ", str(detail))[:300]}
        try:
            with self.mu:
                self.dir().mkdir(parents=True, exist_ok=True)
                with open(self.file(date.today()), "a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            return True
        except OSError:
            return False

    def read(self, month, limit=5000):
        out = []
        try:
            with open(self.file(month), "r", encoding="utf-8") as f:
                for line in f:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        continue
        except OSError:
            return []
        out.reverse()
        return out[:limit]

    def export_csv(self, month, path):
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["Time", "User", "Action", "Detail"])
                for r in reversed(self.read(month, 100000)):
                    w.writerow([r.get("t", ""), r.get("user", ""), r.get("action", ""), r.get("detail", "")])
        except OSError as exc:
            raise ApiError(f"Export failed: {exc}", 500)
