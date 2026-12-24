# -*- coding: utf-8 -*-
"""
Script Timeline (experimental) - lightweight version history for many local scripts, stored as XML.

  Script_Timeline/Settings.xml      watched folders, extensions, auto-scan
  Script_Timeline/Index.xml         one line per tracked script (fast list)
  Script_Timeline/scripts/<id>.xml  the revisions of one script (content included)

Rules
  * a revision is recorded whenever a watched script's content changes (SHA-256 of the file)
  * only the latest 10 revisions of every script are kept; older ones are deleted automatically
  * a STARRED revision is protected from deletion (it does not count toward the 10)
  * scripts can be starred too (favourites, listed first)
"""
import difflib, hashlib, os, re, tempfile, threading
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from avi_core import ApiError

MAX_REVISIONS = 10
MAX_BYTES = 1_000_000
MAX_TRACKED = 3000
DEFAULT_EXTS = [".ps1", ".psm1", ".bat", ".cmd", ".py", ".vbs", ".sh"]
_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _now():
    return datetime.now().isoformat(timespec="seconds")


def script_id(path):
    return hashlib.sha1(os.path.normcase(os.path.abspath(str(path))).encode("utf-8")).hexdigest()[:12]


def _write_xml(root, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        ET.indent(root)
    except AttributeError:
        pass
    fd, tmp = tempfile.mkstemp(prefix=".tl_", suffix=".xml", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=True)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _read_xml(path):
    try:
        return ET.parse(str(path)).getroot()
    except (OSError, ET.ParseError):
        return None


def decode(raw):
    """-> (text with LF line ends, encoding, has_bom, eol)"""
    bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text, enc = raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        text, enc = raw.decode("cp1252", errors="replace"), "cp1252"
    crlf = text.count("\r\n")
    lf = text.replace("\r\n", "").count("\n")
    eol = "crlf" if crlf and not lf else "mixed" if crlf and lf else "lf"
    return _BAD_XML.sub("", text.replace("\r\n", "\n").replace("\r", "\n")), enc, bom, eol


def encode(text, enc="utf-8", bom=False, eol="lf"):
    t = text.replace("\n", "\r\n") if eol == "crlf" else text
    raw = t.encode(enc, errors="replace")
    return b"\xef\xbb\xbf" + raw if (bom and enc == "utf-8") else raw


def _line_counts(old, new):
    a, b = old.split("\n"), new.split("\n")
    if len(a) > 20000 or len(b) > 20000:
        return 0, 0
    added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return added, removed


class ScriptTimeline:
    def __init__(self, be):
        self.be = be
        self.mu = threading.RLock()

    # ── paths ──
    def root(self):
        return self.be.path.parent / "Script_Timeline"

    def _settings_file(self):
        return self.root() / "Settings.xml"

    def _index_file(self):
        return self.root() / "Index.xml"

    def _script_file(self, sid):
        return self.root() / "scripts" / f"{sid}.xml"

    # ── settings ──
    def settings(self):
        d = {"folders": [], "extensions": list(DEFAULT_EXTS), "auto": True, "minutes": 2}
        r = _read_xml(self._settings_file())
        if r is not None:
            d["auto"] = r.get("auto", "1") == "1"
            try:
                d["minutes"] = max(1, min(120, int(r.get("minutes", "2"))))
            except ValueError:
                pass
            ex = (r.findtext("extensions") or "").strip()
            if ex:
                d["extensions"] = [e if e.startswith(".") else "." + e for e in (x.strip().lower() for x in ex.split(",")) if e]
            d["folders"] = [{"path": f.get("path", ""), "recursive": f.get("recursive", "0") == "1"} for f in r.findall("folder") if f.get("path")]
        return d

    def save_settings(self, d):
        folders = []
        for f in d.get("folders", []):
            p = str(f.get("path", "")).strip().strip('"')
            if p and not any(os.path.normcase(p) == os.path.normcase(x["path"]) for x in folders):
                folders.append({"path": p, "recursive": bool(f.get("recursive"))})
        exts = [e if e.startswith(".") else "." + e for e in (str(x).strip().lower() for x in d.get("extensions", [])) if e]
        try:
            minutes = max(1, min(120, int(d.get("minutes", 2) or 2)))
        except (TypeError, ValueError):
            minutes = 2
        r = ET.Element("settings", auto="1" if d.get("auto", True) else "0", minutes=str(minutes))
        ET.SubElement(r, "extensions").text = ",".join(exts or DEFAULT_EXTS)
        for f in folders:
            ET.SubElement(r, "folder", path=f["path"], recursive="1" if f["recursive"] else "0")
        with self.mu:
            try:
                _write_xml(r, self._settings_file())
            except OSError as exc:
                raise ApiError(f"Could not save settings: {exc}", 500)

    # ── index ──
    def _load_index(self):
        idx = {}
        r = _read_xml(self._index_file())
        if r is not None:
            for e in r.findall("script"):
                try:
                    idx[e.get("id")] = {"id": e.get("id"), "path": e.get("path", ""), "name": e.get("name", ""), "starred": e.get("starred") == "1",
                                        "revisions": int(e.get("revisions", "0")), "latest": int(e.get("latest", "0")), "last_change": e.get("last_change", ""),
                                        "last_user": e.get("last_user", ""), "hash": e.get("hash", ""), "missing": e.get("missing") == "1"}
                except (TypeError, ValueError):
                    continue
        return idx

    def _save_index(self, idx):
        r = ET.Element("timeline", version="1")
        for e in idx.values():
            ET.SubElement(r, "script", id=e["id"], path=e["path"], name=e["name"], starred="1" if e["starred"] else "0", revisions=str(e["revisions"]),
                          latest=str(e["latest"]), last_change=e["last_change"], last_user=e["last_user"], hash=e["hash"], missing="1" if e["missing"] else "0")
        _write_xml(r, self._index_file())

    def list_scripts(self):
        with self.mu:
            items = list(self._load_index().values())
        items.sort(key=lambda e: (not e["starred"], e["last_change"]), reverse=False)
        items.sort(key=lambda e: e["last_change"], reverse=True)
        items.sort(key=lambda e: not e["starred"])
        return items

    # ── snapshots ──
    def _snapshot(self, path, raw, user, note=""):
        """Record one revision of `path`. Returns the index fields to merge. Caller must NOT hold self.mu."""
        sid = script_id(path)
        text, enc, bom, eol = decode(raw)
        h = hashlib.sha256(raw).hexdigest()
        with self.mu:
            root = _read_xml(self._script_file(sid))
            if root is None:
                root = ET.Element("script", id=sid, path=str(path), name=Path(path).name, starred="0", first_seen=_now())
            root.set("path", str(path))
            revs = root.findall("revision")
            n = (max(int(r.get("n", "0")) for r in revs) + 1) if revs else 1
            prev = max(revs, key=lambda r: int(r.get("n", "0"))) if revs else None
            added, removed = _line_counts((prev.findtext("content") or "") if prev is not None else "", text)
            rev = ET.SubElement(root, "revision", n=str(n), time=_now(), user=user or "unknown", sha256=h, size=str(len(raw)), lines=str(text.count("\n") + 1),
                                eol=eol, enc=enc, bom="1" if bom else "0", starred="0", added=str(added), removed=str(removed))
            if note:
                ET.SubElement(rev, "note").text = note[:300]
            ET.SubElement(rev, "content").text = text
            unstarred = [r for r in root.findall("revision") if r.get("starred") != "1"]
            while len(unstarred) > MAX_REVISIONS:        # keep only the newest 10 unstarred revisions
                oldest = min(unstarred, key=lambda r: int(r.get("n", "0")))
                root.remove(oldest)
                unstarred.remove(oldest)
            _write_xml(root, self._script_file(sid))
            return {"id": sid, "path": str(path), "name": Path(path).name, "starred": root.get("starred") == "1",
                    "revisions": len(root.findall("revision")), "latest": n, "last_change": _now(), "last_user": user or "unknown", "hash": h, "missing": False}

    # ── scanning ──
    def scan(self, user="system"):
        """Walk the watched folders and record a revision for every new / changed script."""
        st = self.settings()
        exts = set(st["extensions"])
        with self.mu:
            known = self._load_index()
        updates, seen = {}, set()
        stats = {"checked": 0, "new": 0, "changed": 0, "missing": 0, "skipped": 0}
        for folder in st["folders"]:
            root = Path(folder["path"])
            if not root.is_dir():
                continue
            try:
                it = root.rglob("*") if folder["recursive"] else root.glob("*")
                for p in it:
                    if len(known) + len(updates) >= MAX_TRACKED and script_id(p) not in known:
                        stats["skipped"] += 1
                        continue
                    if p.suffix.lower() not in exts or not p.is_file():
                        continue
                    sid = script_id(p)
                    seen.add(sid)
                    try:
                        if p.stat().st_size > MAX_BYTES:
                            stats["skipped"] += 1
                            continue
                        raw = p.read_bytes()
                    except OSError:
                        continue
                    stats["checked"] += 1
                    h = hashlib.sha256(raw).hexdigest()
                    e = known.get(sid)
                    if e and e["hash"] == h:
                        if e["missing"]:
                            updates[sid] = dict(e, missing=False)
                        continue
                    updates[sid] = self._snapshot(p, raw, user, "Initial snapshot" if not e else "")
                    stats["changed" if e else "new"] += 1
            except OSError:
                continue
        for sid, e in known.items():
            if sid not in seen and not e["missing"] and not Path(e["path"]).is_file():
                updates[sid] = dict(e, missing=True)
                stats["missing"] += 1
        if updates:
            with self.mu:                                  # merge into the fresh index so star toggles made meanwhile survive
                idx = self._load_index()
                for sid, u in updates.items():
                    cur = idx.get(sid)
                    if cur:
                        u = dict(u, starred=cur["starred"])
                    idx[sid] = u
                self._save_index(idx)
        return stats

    # ── reading ──
    def revisions(self, sid):
        with self.mu:
            root = _read_xml(self._script_file(sid))
        if root is None:
            return []
        out = []
        for r in root.findall("revision"):
            out.append({"n": int(r.get("n", "0")), "time": r.get("time", ""), "user": r.get("user", ""), "size": int(r.get("size", "0")),
                        "lines": int(r.get("lines", "0")), "added": int(r.get("added", "0")), "removed": int(r.get("removed", "0")),
                        "starred": r.get("starred") == "1", "note": r.findtext("note") or "", "sha256": r.get("sha256", "")})
        out.sort(key=lambda x: x["n"], reverse=True)
        return out

    def revision_text(self, sid, n):
        with self.mu:
            root = _read_xml(self._script_file(sid))
        if root is None:
            raise ApiError("History not found.", 404)
        for r in root.findall("revision"):
            if int(r.get("n", "0")) == int(n):
                return (r.findtext("content") or "", r.get("enc", "utf-8"), r.get("bom") == "1", r.get("eol", "lf"))
        raise ApiError("That revision no longer exists.", 404)

    def current_text(self, sid):
        e = self._load_index().get(sid)
        if not e or not Path(e["path"]).is_file():
            raise ApiError("The script file is missing.", 404)
        return decode(Path(e["path"]).read_bytes())[0]

    def diff(self, sid, n, mode="prev"):
        """Unified diff text.  mode 'prev' = previous revision -> this one,  'current' = this one -> file on disk."""
        revs = self.revisions(sid)
        nums = sorted(r["n"] for r in revs)
        if int(n) not in nums:
            raise ApiError("That revision no longer exists.", 404)
        this = self.revision_text(sid, n)[0]
        if mode == "current":
            a, b, fa, fb = this, self.current_text(sid), f"r{n}", "file on disk"
        else:
            older = [x for x in nums if x < int(n)]
            a = self.revision_text(sid, older[-1])[0] if older else ""
            b, fa, fb = this, (f"r{older[-1]}" if older else "(empty)"), f"r{n}"
        return "\n".join(difflib.unified_diff(a.split("\n"), b.split("\n"), fa, fb, lineterm="", n=3))

    # ── stars / notes ──
    def _mutate(self, sid, fn):
        with self.mu:
            root = _read_xml(self._script_file(sid))
            if root is None:
                raise ApiError("History not found.", 404)
            fn(root)
            _write_xml(root, self._script_file(sid))
            return root

    def star_script(self, sid, flag):
        root = self._mutate(sid, lambda r: r.set("starred", "1" if flag else "0"))
        with self.mu:
            idx = self._load_index()
            if sid in idx:
                idx[sid]["starred"] = bool(flag)
                self._save_index(idx)
        return root.get("starred") == "1"

    def star_revision(self, sid, n, flag):
        def f(root):
            for r in root.findall("revision"):
                if int(r.get("n", "0")) == int(n):
                    r.set("starred", "1" if flag else "0")
                    return
            raise ApiError("That revision no longer exists.", 404)
        self._mutate(sid, f)

    def set_note(self, sid, n, note):
        def f(root):
            for r in root.findall("revision"):
                if int(r.get("n", "0")) == int(n):
                    el = r.find("note")
                    if el is None:
                        el = ET.Element("note")
                        r.insert(0, el)
                    el.text = str(note).strip()[:300]
                    return
            raise ApiError("That revision no longer exists.", 404)
        self._mutate(sid, f)

    # ── restore / delete ──
    def restore(self, sid, n, user="unknown"):
        e = self._load_index().get(sid)
        if not e:
            raise ApiError("Script not tracked.", 404)
        text, enc, bom, eol = self.revision_text(sid, n)
        path = Path(e["path"])
        updates = {}
        try:
            if path.is_file():       # keep what is on disk now, so a restore can be undone
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != e["hash"]:
                    updates = self._snapshot(path, raw, user, f"Before restoring r{n}")
            data = encode(text, enc, bom, eol)
            fd, tmp = tempfile.mkstemp(prefix=".restore_", dir=str(path.parent))
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            updates = self._snapshot(path, data, user, f"Restored from r{n}")
        except OSError as exc:
            raise ApiError(f"Could not write the script: {exc}", 500)
        with self.mu:
            idx = self._load_index()
            cur = idx.get(sid)
            idx[sid] = dict(updates, starred=cur["starred"] if cur else False)
            self._save_index(idx)

    def delete_script(self, sid):
        with self.mu:
            idx = self._load_index()
            idx.pop(sid, None)
            self._save_index(idx)
            try:
                self._script_file(sid).unlink()
            except OSError:
                pass
