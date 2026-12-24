# -*- coding: utf-8 -*-
"""
Extra backend features for the AVI Knowledge Hub.
Kept in its own module so the original data rules in avi_core.py stay untouched.

  ToolsStore      PowerShell tools launcher (folders of .ps1 scripts + per-script settings)
  FleetStore      Remote Desktop fleet (categories -> machines -> one-click mstsc)
  TelemetryStore  samples machine states every minute, logs an event timeline, computes the day's peak hours
  FlowStore       flow-chart (graph) troubleshooting flows, stored beside the legacy list flows
"""
import csv, json, os, re, shutil, socket, subprocess, sys, tempfile, uuid
from datetime import datetime, timedelta
from pathlib import Path

from avi_core import ApiError, atomic_write_json

PS_SCRIPT_SUFFIXES = (".ps1",)


def _load_json(path, default):
    try:
        if Path(path).exists():
            return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        pass
    return default


def _clip(v, n):
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(v if v is not None else "")).strip()[:n]


def _key(p):
    return os.path.normcase(str(p))


# ═════════════════════════════ tools launcher ═════════════════════════════
class ToolsStore:
    MAX_SCRIPTS = 400

    def __init__(self, be):
        self.be = be

    def file(self):
        return self.be.path.parent / "Tools_Launcher.json"

    def load(self):
        d = _load_json(self.file(), {})
        if not isinstance(d, dict):
            d = {}
        d["folders"] = [f for f in d.get("folders", []) if isinstance(f, dict) and f.get("path")]
        d["extra"] = [str(p) for p in d.get("extra", []) if p]
        d["overrides"] = d["overrides"] if isinstance(d.get("overrides"), dict) else {}
        return d

    def save(self, d):
        try:
            atomic_write_json(self.file(), d)
        except OSError as exc:
            raise ApiError(f"Could not save tool settings: {exc}", 500)

    def add_folder(self, path, recursive=False, label=""):
        p = Path(str(path).strip().strip('"'))
        if not p.is_dir():
            raise ApiError("Folder not found.")
        d = self.load()
        if any(_key(f["path"]) == _key(p) for f in d["folders"]):
            raise ApiError("That folder is already added.")
        d["folders"].append({"path": str(p), "recursive": bool(recursive), "label": _clip(label, 60) or p.name})
        self.save(d)

    def remove_folder(self, path):
        d = self.load()
        d["folders"] = [f for f in d["folders"] if _key(f["path"]) != _key(path)]
        self.save(d)

    def add_script(self, path):
        p = Path(str(path).strip().strip('"'))
        if p.suffix.lower() not in PS_SCRIPT_SUFFIXES or not p.is_file():
            raise ApiError("Choose an existing .ps1 file.")
        d = self.load()
        if any(_key(x) == _key(p) for x in d["extra"]):
            raise ApiError("That script is already added.")
        d["extra"].append(str(p))
        self.save(d)

    def remove_script(self, path):
        d = self.load()
        d["extra"] = [x for x in d["extra"] if _key(x) != _key(path)]
        self.save(d)

    def set_override(self, path, **fields):
        d = self.load()
        o = d["overrides"].setdefault(_key(path), {})
        for k in ("name", "args"):                  # (descriptions are read from the script itself, never edited here)
            if k in fields:
                o[k] = _clip(fields[k], 400 if k != "name" else 80)
        o.pop("desc", None)
        for k in ("admin", "keep_open", "hidden"):
            if k in fields:
                o[k] = bool(fields[k])
        self.save(d)

    @staticmethod
    def describe(path):
        """Description = .SYNOPSIS line, else the first '#' comment line."""
        try:
            with open(path, "rb") as f:
                txt = f.read(4096).decode("utf-8-sig", errors="replace")
        except OSError:
            return ""
        lines = [l.strip() for l in txt.splitlines()]
        for i, l in enumerate(lines):
            if l.upper().startswith(".SYNOPSIS"):
                for nxt in lines[i + 1:i + 4]:
                    if nxt and not nxt.startswith("."):
                        return _clip(nxt, 200)
        for i, l in enumerate(lines):
            if l.startswith("<#"):                       # block comment: first real line inside it
                first = l[2:].strip()
                if first and not first.startswith("."):
                    return _clip(first.rstrip("#>").strip(), 200)
                for nxt in lines[i + 1:i + 8]:
                    if nxt.startswith("#>"):
                        break
                    if nxt and not nxt.startswith("."):
                        return _clip(nxt, 200)
                continue
            if l.startswith("#") and not l.lower().startswith(("#requires", "#region", "#endregion", "#!")):
                t = l.lstrip("#<> ").strip()
                if t:
                    return _clip(t, 200)
        return ""

    def scan(self, include_hidden=False):
        d = self.load()
        seen, tools = set(), []

        def add(path, group):
            k = _key(path)
            if k in seen or len(tools) >= self.MAX_SCRIPTS:
                return
            seen.add(k)
            o = d["overrides"].get(k, {})
            tool = {"path": str(path), "key": k, "group": group, "name": o.get("name") or Path(path).stem.replace("_", " ").replace("-", " "),
                    "desc": self.describe(path),
                    "args": o.get("args", ""), "admin": bool(o.get("admin", False)), "keep_open": bool(o.get("keep_open", True)),
                    "hidden": bool(o.get("hidden", False)), "exists": Path(path).is_file()}
            if include_hidden or not tool["hidden"]:
                tools.append(tool)
        for f in d["folders"]:
            root = Path(f["path"])
            if not root.is_dir():
                continue
            it = root.rglob("*.ps1") if f.get("recursive") else root.glob("*.ps1")
            try:
                for p in sorted(it, key=lambda x: str(x).lower()):
                    if p.is_file():
                        add(p, f.get("label") or root.name)
            except OSError:
                continue
        for p in d["extra"]:
            add(Path(p), "Added scripts")
        tools.sort(key=lambda t: (t["group"].lower(), t["name"].lower()))
        return tools

    @staticmethod
    def command_line(tool):
        p = Path(tool["path"])
        parts = ["-NoProfile", "-ExecutionPolicy", "Bypass"]
        if tool.get("keep_open", True):
            parts.append("-NoExit")
        parts += ["-File", f'"{p}"']
        extra = _clip(tool.get("args", ""), 400)
        if extra:
            parts.append(extra)
        return " ".join(parts)

    def launch(self, tool):
        if sys.platform != "win32":
            raise ApiError("PowerShell launching is available on Windows only.")
        p = Path(tool["path"])
        if p.suffix.lower() not in PS_SCRIPT_SUFFIXES or not p.is_file():
            raise ApiError(f"Script not found: {p}")
        cmd = self.command_line(tool)
        try:
            if tool.get("admin"):
                import ctypes
                rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe", cmd, str(p.parent), 1)
                if rc <= 32:
                    raise ApiError("Administrator launch was cancelled or failed.")
            else:
                subprocess.Popen("powershell.exe " + cmd, cwd=str(p.parent), creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError as exc:
            raise ApiError(f"Could not start PowerShell: {exc}", 500)


# ═════════════════════════════ remote desktop fleet ═════════════════════════════
HOST_RE = re.compile(r"^[A-Za-z0-9_.\-:\[\]]{1,253}$")


class FleetStore:
    def __init__(self, be):
        self.be = be

    def file(self):
        return self.be.path.parent / "Remote_Fleet.json"

    @staticmethod
    def clean_machine(m):
        host = _clip(m.get("host", ""), 253)
        if not HOST_RE.match(host):
            raise ApiError("Enter a valid IP address or host name.")
        try:
            port = int(m.get("port") or 3389)
        except (TypeError, ValueError):
            raise ApiError("Port must be a number.")
        if not (1 <= port <= 65535):
            raise ApiError("Port must be between 1 and 65535.")
        name = _clip(m.get("name", ""), 80) or host
        return {"id": _clip(m.get("id", ""), 40) or uuid.uuid4().hex[:10], "name": name, "host": host, "user": _clip(m.get("user", ""), 128),
                "domain": _clip(m.get("domain", ""), 64), "port": port, "admin": bool(m.get("admin")), "fullscreen": bool(m.get("fullscreen", False)),
                "note": _clip(m.get("note", ""), 200)}

    def load(self):
        d = _load_json(self.file(), {})
        cats = []
        for c in (d.get("categories", []) if isinstance(d, dict) else []):
            if not isinstance(c, dict):
                continue
            ms = []
            machines = c.get("machines")
            for m in machines if isinstance(machines, list) else []:
                try:
                    ms.append(self.clean_machine(m))
                except ApiError:
                    continue
            cats.append({"id": _clip(c.get("id", ""), 40) or uuid.uuid4().hex[:10], "name": _clip(c.get("name", ""), 60) or "Category", "machines": ms})
        return {"categories": cats}

    def save(self, d):
        try:
            atomic_write_json(self.file(), d)
        except OSError as exc:
            raise ApiError(f"Could not save the fleet list: {exc}", 500)

    def add_category(self, name):
        name = _clip(name, 60)
        if not name:
            raise ApiError("Enter a category name.")
        d = self.load()
        if any(c["name"].lower() == name.lower() for c in d["categories"]):
            raise ApiError("A category with that name already exists.")
        cid = uuid.uuid4().hex[:10]
        d["categories"].append({"id": cid, "name": name, "machines": []})
        self.save(d)
        return cid

    def rename_category(self, cid, name):
        name = _clip(name, 60)
        if not name:
            raise ApiError("Enter a category name.")
        d = self.load()
        for c in d["categories"]:
            if c["id"] == cid:
                c["name"] = name
        self.save(d)

    def delete_category(self, cid):
        d = self.load()
        d["categories"] = [c for c in d["categories"] if c["id"] != cid]
        self.save(d)

    def upsert_machine(self, cid, machine):
        m = self.clean_machine(machine)
        d = self.load()
        cat = next((c for c in d["categories"] if c["id"] == cid), None)
        if not cat:
            raise ApiError("Category not found.", 404)
        for i, x in enumerate(cat["machines"]):
            if x["id"] == m["id"]:
                cat["machines"][i] = m
                break
        else:
            cat["machines"].append(m)
        self.save(d)
        return m["id"]

    def delete_machine(self, cid, mid):
        d = self.load()
        for c in d["categories"]:
            if c["id"] == cid:
                c["machines"] = [m for m in c["machines"] if m["id"] != mid]
        self.save(d)

    @staticmethod
    def rdp_text(m):
        m = FleetStore.clean_machine(m)
        user = (m["domain"] + "\\" + m["user"]) if (m["domain"] and m["user"]) else m["user"]
        lines = [f"full address:s:{m['host']}"]
        if m["port"] != 3389:
            lines.append(f"server port:i:{m['port']}")
        if user:
            lines.append(f"username:s:{user}")
        lines += ["prompt for credentials:i:0", "authentication level:i:2", "enablecredsspsupport:i:1",
                  f"administrative session:i:{1 if m['admin'] else 0}", f"screen mode id:i:{2 if m['fullscreen'] else 1}",
                  "desktopwidth:i:1600", "desktopheight:i:900", "smart sizing:i:1", "dynamic resolution:i:1",
                  "redirectclipboard:i:1", "audiomode:i:0", "compression:i:1"]
        return "\r\n".join(lines) + "\r\n"

    def connect(self, m):
        if sys.platform != "win32":
            raise ApiError("Remote Desktop launching is available on Windows only.")
        text = self.rdp_text(m)
        try:
            d = Path(tempfile.gettempdir()) / "avi_rdp"
            d.mkdir(parents=True, exist_ok=True)
            f = d / (re.sub(r"[^A-Za-z0-9_.-]", "_", m.get("id") or m["host"]) + ".rdp")
            f.write_text(text, encoding="utf-8")
            subprocess.Popen(["mstsc.exe", str(f)])
        except OSError as exc:
            raise ApiError(f"Could not start Remote Desktop: {exc}", 500)

    @staticmethod
    def ping(host, port=3389, timeout=1.2):
        try:
            with socket.create_connection((host.strip("[]"), int(port)), timeout=timeout):
                return True
        except (OSError, ValueError):
            return False


# ═════════════════════════════ telemetry: samples, timeline, peak hours ═════════════════════════════
STATE_KEYS = {"Running": "run", "Stopped": "stop", "Unknown": "unk", "Attention": "att", "Maintenance": "mnt"}
DOWN_STATES = ("Stopped", "Attention", "Maintenance")


class TelemetryStore:
    SAMPLE_EVERY = 60  # seconds between logged samples

    def __init__(self, be):
        self.be = be
        self.prev = None
        self.enabled = True

    def dir(self):
        return self.be.path.parent / "Telemetry"

    def day_file(self, day):
        return self.dir() / f"{day:%Y-%m-%d}.jsonl"

    @staticmethod
    def _tail_records(path, nbytes=16384):
        try:
            with open(path, "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - nbytes))
                data = f.read().decode("utf-8", errors="ignore")
        except OSError:
            return []
        out = []
        for line in data.splitlines()[1 if size > nbytes else 0:]:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
        return out

    def tick(self, status_map, now=None):
        """Call every ~30 s. Writes at most one sample per minute (even with several PCs open) and every state change."""
        if not self.enabled:
            return False
        now = now or datetime.now()
        states = {mid: (v or {}).get("display", "Unknown") for mid, v in status_map.items()}
        prev, self.prev = self.prev, states
        if not states:
            return False
        f = self.day_file(now.date())
        recent = self._tail_records(f)
        lines = []
        last_s = next((datetime.fromisoformat(r["t"]) for r in reversed(recent) if r.get("k") == "s"), None)
        if last_s is None or (now - last_s).total_seconds() >= self.SAMPLE_EVERY * 0.75 or (now - last_s).total_seconds() < 0:
            counts = {k: 0 for k in STATE_KEYS.values()}
            for s in states.values():
                counts[STATE_KEYS.get(s, "unk")] += 1
            lines.append({"k": "s", "t": now.isoformat(timespec="seconds"), "n": len(states), **counts})
        if prev is not None:
            seen = {(r.get("id"), r.get("to")) for r in recent
                    if r.get("k") == "e" and 0 <= (now - datetime.fromisoformat(r["t"])).total_seconds() < 90}
            for mid, s in states.items():
                p = prev.get(mid)
                if p is not None and p != s and (mid, s) not in seen:
                    lines.append({"k": "e", "t": now.isoformat(timespec="seconds"), "id": mid, "from": p, "to": s})
        if not lines:
            return False
        try:
            self.dir().mkdir(parents=True, exist_ok=True)
            with open(f, "a", encoding="utf-8", newline="\n") as fh:
                for r in lines:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        except OSError:
            return False
        return True

    def read_day(self, day):
        samples, events = [], []
        try:
            with open(self.day_file(day), "r", encoding="utf-8") as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                        r["dt"] = datetime.fromisoformat(r["t"])
                    except (ValueError, KeyError, TypeError):
                        continue
                    if r.get("k") == "s":
                        samples.append(r)
                    elif r.get("k") == "e":
                        events.append(r)
        except OSError:
            pass
        return samples, events

    def summary(self, day):
        samples, events = self.read_day(day)
        hours = [{"hour": h, "samples": 0, "run": 0.0, "down": 0.0, "unk": 0.0, "n": 0, "util": None, "stops": 0, "events": 0} for h in range(24)]
        for s in samples:
            h = hours[s["dt"].hour]
            h["samples"] += 1
            h["run"] += s.get("run", 0)
            h["down"] += s.get("stop", 0) + s.get("att", 0) + s.get("mnt", 0)
            h["unk"] += s.get("unk", 0)
            h["n"] = max(h["n"], s.get("n", 0))
        for h in hours:
            if h["samples"]:
                for k in ("run", "down", "unk"):
                    h[k] = round(h[k] / h["samples"], 2)
                h["util"] = round(h["run"] / h["n"] * 100, 1) if h["n"] else None
        for e in events:
            hh = hours[e["dt"].hour]
            hh["events"] += 1
            if e.get("to") == "Stopped":
                hh["stops"] += 1
        active = [h for h in hours if h["samples"]]
        peak = max(active, key=lambda h: (h["run"], -h["hour"])) if active else None
        quiet = min(active, key=lambda h: (h["run"], h["hour"])) if active else None
        worst = max([h for h in active if h["down"] > 0], key=lambda h: (h["down"], -h["hour"]), default=None)
        busiest_stops = max([h for h in hours if h["stops"]], key=lambda h: (h["stops"], -h["hour"]), default=None)
        top = sorted(active, key=lambda h: (-h["run"], h["hour"]))[:3]
        tot_run = sum(s.get("run", 0) for s in samples)
        tot_n = sum(s.get("n", 0) for s in samples)
        # timeline with durations
        events.sort(key=lambda e: e["dt"])
        timeline = []
        last_end = samples[-1]["dt"] if samples else None
        for i, e in enumerate(events):
            end = next((x["dt"] for x in events[i + 1:] if x.get("id") == e.get("id")), None)
            ongoing = end is None
            end = end or last_end or e["dt"]
            timeline.append({"t": e["dt"], "id": e.get("id", ""), "from": e.get("from", ""), "to": e.get("to", ""),
                             "kind": "down" if e.get("to") in DOWN_STATES else "up" if e.get("to") == "Running" else "info",
                             "seconds": max(0, int((end - e["dt"]).total_seconds())), "ongoing": ongoing})
        return {"date": day, "samples": len(samples), "first": samples[0]["dt"] if samples else None, "last": samples[-1]["dt"] if samples else None,
                "hours": hours, "peak": peak, "quiet": quiet, "top": top, "worst_down": worst, "busiest_stops": busiest_stops,
                "uptime_pct": round(tot_run / tot_n * 100, 1) if tot_n else None,
                "stop_events": sum(1 for e in events if e.get("to") == "Stopped"),
                "recoveries": sum(1 for e in events if e.get("to") == "Running"), "timeline": timeline}

    def export_csv(self, day, path):
        s = self.summary(day)
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow([f"Telemetry for {day:%Y-%m-%d}"])
                w.writerow(["Peak hour", f"{s['peak']['hour']:02d}:00" if s["peak"] else "", "Uptime %", s["uptime_pct"] if s["uptime_pct"] is not None else ""])
                w.writerow([])
                w.writerow(["Hour", "Samples", "Avg running", "Avg down", "Avg unknown", "Fleet size", "Utilisation %", "Stop events", "All events"])
                for h in s["hours"]:
                    w.writerow([f"{h['hour']:02d}:00", h["samples"], h["run"], h["down"], h["unk"], h["n"], h["util"] if h["util"] is not None else "", h["stops"], h["events"]])
                w.writerow([])
                w.writerow(["Time", "Machine", "From", "To", "Duration (s)", "Ongoing"])
                for e in s["timeline"]:
                    w.writerow([e["t"].strftime("%H:%M:%S"), e["id"], e["from"], e["to"], e["seconds"], "yes" if e["ongoing"] else ""])
        except OSError as exc:
            raise ApiError(f"Export failed: {exc}", 500)


# ═════════════════════════════ flow-chart troubleshooting ═════════════════════════════
def is_graph(flow):
    return isinstance(flow, dict) and isinstance(flow.get("nodes"), dict)


def auto_layout(g, dx=290, dy=180):
    nodes, start = g["nodes"], g.get("start")
    level, order = {}, []
    if start in nodes:
        level[start] = 0
        q = [start]
        while q:
            cur = q.pop(0)
            order.append(cur)
            for k in ("yes", "no"):
                t = nodes[cur].get(k)
                if t in nodes and t not in level:
                    level[t] = level[cur] + 1
                    q.append(t)
    extra = [n for n in nodes if n not in level]
    base = (max(level.values()) + 1) if level else 0
    for n in extra:
        level[n] = base
    rows = {}
    for n in list(order) + extra:
        rows.setdefault(level[n], []).append(n)
    for lv, ids in rows.items():
        for i, n in enumerate(ids):
            nodes[n]["x"] = round((i - (len(ids) - 1) / 2) * dx, 1)
            nodes[n]["y"] = round(lv * dy, 1)
    return g


def new_graph(first_question="Is the problem visible right now?"):
    g = {"type": "graph", "start": "n1", "nodes": {
        "n1": {"type": "question", "text": first_question, "guidance": "", "yes": "n2", "no": "n3"},
        "n2": {"type": "outcome", "text": "Follow the approved procedure", "guidance": "Describe what to do next."},
        "n3": {"type": "outcome", "text": "Escalate to the process owner", "guidance": "Record your observations first."}}}
    return auto_layout(g)


def legacy_to_graph(steps):
    nodes, ids = {}, [f"q{i + 1}" for i in range(len(steps))]
    for i, s in enumerate(steps):
        nid, nxt = ids[i], (ids[i + 1] if i + 1 < len(ids) else None)
        node = {"type": "question", "text": _clip(s.get("question", ""), 300), "guidance": _clip(s.get("guidance", ""), 2000), "yes": nxt, "no": nxt}
        for ans in ("yes", "no"):
            out = (s.get(ans) or "").strip()
            if out:
                oid = f"o_{nid}_{ans}"
                nodes[oid] = {"type": "outcome", "text": "Outcome", "guidance": _clip(out, 2000)}
                node[ans] = oid
        nodes[nid] = node
    g = {"type": "graph", "start": ids[0] if ids else None, "nodes": nodes}
    return auto_layout(g) if nodes else new_graph()


def validate_graph(g):
    if not is_graph(g) or not g["nodes"]:
        raise ApiError("The flow chart needs at least one node.")
    nodes = {}
    for nid, n in g["nodes"].items():
        nid = _clip(nid, 40)
        if not nid or not isinstance(n, dict):
            continue
        t = n.get("type") if n.get("type") in ("question", "outcome") else "question"
        nodes[nid] = {"type": t, "text": _clip(n.get("text", ""), 300), "guidance": str(n.get("guidance", ""))[:2000].strip(),
                      "yes": n.get("yes") if t == "question" else None, "no": n.get("no") if t == "question" else None,
                      "x": float(n.get("x", 0) or 0), "y": float(n.get("y", 0) or 0)}
    if not nodes:
        raise ApiError("The flow chart needs at least one node.")
    for n in nodes.values():
        for k in ("yes", "no"):
            if n[k] not in nodes:
                n[k] = None
        if n["type"] == "outcome":
            n.pop("yes"), n.pop("no")
    start = g.get("start") if g.get("start") in nodes else next((i for i, n in nodes.items() if n["type"] == "question"), next(iter(nodes)))
    return {"type": "graph", "start": start, "nodes": nodes}


class FlowStore:
    def __init__(self, be):
        self.be = be

    def save_graph(self, name, graph):
        name = _clip(name, 80)
        if not name:
            raise ApiError("Give the flow a name.")
        clean = validate_graph(graph)
        flows = self.be.load_wizard_flows()
        flows[name] = clean
        try:
            atomic_write_json(self.be.wizard_file(), flows)
        except OSError as exc:
            raise ApiError(f"Wizard save failed: {exc}", 500)

    def delete(self, name):
        flows = self.be.load_wizard_flows()
        if name not in flows:
            raise ApiError("Flow not found.", 404)
        flows.pop(name)
        try:
            atomic_write_json(self.be.wizard_file(), flows)
        except OSError as exc:
            raise ApiError(f"Wizard save failed: {exc}", 500)


# ═════════════════════════════ early warning system (EWS) ═════════════════════════════
class EwsStore:
    """Early Warning System: tracks storage over time and runs monitoring scripts.

    Everything is data-driven, so new monitors need no app update:
      * EWS/Monitors.json          custom monitor definitions (storage paths or .ps1 scripts)
      * EWS/Scripts/*.ps1          dropped-in scripts are discovered automatically as monitors
      * EWS/Storage/<id>.jsonl     storage samples over time
      * EWS/Results.json           latest check result for every monitor

    A monitoring script prints a number (optionally "value=NN" or JSON {"value": 42, "message": "..."})
    and may declare its own thresholds in header comments:
      .SYNOPSIS ...        name shown in the UI
      # EWS-NAME: ...      explicit name
      # EWS-UNIT: %         unit shown next to the value
      # EWS-WARN: 80        warning threshold
      # EWS-CRIT: 90        critical threshold
      # EWS-DIR: above      "above" (default: high is bad) or "below" (low is bad)
    """
    MEASURES = {
        "disk_free_pct": ("Disk free %", "%", "below", 20, 10),
        "disk_used_pct": ("Disk used %", "%", "above", 80, 90),
        "disk_free_gb": ("Disk free GB", "GB", "below", 50, 20),
        "folder_gb": ("Folder size GB", "GB", "above", 20, 40),
    }
    SEVERITY = {"crit": 0, "error": 1, "warn": 2, "unknown": 3, "ok": 4}
    SCRIPT_META = {"EWS-NAME": "name", "EWS-UNIT": "unit", "EWS-WARN": "warn", "EWS-CRIT": "crit", "EWS-DIR": "direction"}

    def __init__(self, be):
        self.be = be
        self._ps1_runner = None          # tests can inject a fake runner(cmd, **kw) -> CompletedProcess

    def root(self):
        return self.be.path.parent / "EWS"

    def monitors_file(self):
        return self.root() / "Monitors.json"

    def scripts_dir(self):
        return self.root() / "Scripts"

    def storage_dir(self):
        return self.root() / "Storage"

    def results_file(self):
        return self.root() / "Results.json"

    @staticmethod
    def _slug(v, fallback="monitor"):
        s = re.sub(r"[^a-z0-9]+", "-", str(v).strip().lower()).strip("-")
        return s[:60] or fallback

    @staticmethod
    def _num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    def _saved(self):
        d = _load_json(self.monitors_file(), {})
        items = d.get("monitors") if isinstance(d, dict) else None
        out = []
        for m in items or []:
            if isinstance(m, dict):
                try:
                    c = self._clean(m)
                except ApiError:
                    continue
                c["id"] = str(m.get("id") or ("m-" + self._slug(c["name"])))
                out.append(c)
        return out

    def _save(self, monitors):
        try:
            atomic_write_json(self.monitors_file(), {"monitors": monitors})
        except OSError as exc:
            raise ApiError(f"Could not save EWS monitors: {exc}", 500)

    def _clean(self, m, existing=None):
        kind = "ps1" if str(m.get("kind", "")).lower() in ("ps1", "script", "powershell") else "storage"
        name = _clip(m.get("name", ""), 80)
        if not name:
            raise ApiError("Give the monitor a name.")
        out = {"kind": kind, "name": name, "enabled": bool(m.get("enabled", True)), "note": _clip(m.get("note", ""), 300)}
        if kind == "storage":
            path = _clip(m.get("path", ""), 400)
            if not path:
                raise ApiError("Choose the folder or drive path to watch.")
            measure = str(m.get("measure", "disk_free_pct"))
            if measure not in self.MEASURES:
                measure = "disk_free_pct"
            label, unit, direction, warn, crit = self.MEASURES[measure]
            out.update(path=path, measure=measure, unit=unit, direction=direction)
            for k, default in (("warn", warn), ("crit", crit)):
                v = self._num(m.get(k))
                out[k] = default if v is None else v
        else:
            script = _clip(m.get("script", ""), 400)
            if not script:
                raise ApiError("Choose the .ps1 script to run.")
            out.update(script=script, unit=_clip(m.get("unit", ""), 12),
                       direction="below" if str(m.get("direction", "")).lower() == "below" else "above",
                       warn=self._num(m.get("warn")), crit=self._num(m.get("crit")))
        return out

    def _meta_from_script(self, path):
        """Read the EWS-* header comments of a .ps1 script."""
        meta = {"name": "", "unit": "", "warn": None, "crit": None, "direction": "above", "note": ""}
        try:
            with open(path, "rb") as f:
                txt = f.read(8192).decode("utf-8-sig", errors="replace")
        except OSError:
            return meta
        lines = [l.strip() for l in txt.splitlines()]
        inserted = False
        for i, l in enumerate(lines):
            if not inserted and l.upper().startswith(".SYNOPSIS"):
                for nxt in lines[i + 1:i + 5]:
                    if nxt and not nxt.startswith("."):
                        meta["note"] = _clip(nxt, 200)
                        break
                inserted = True
            if l.startswith("#") and "EWS-" in l.upper():
                body = l.lstrip("#").strip()
                key, _, val = body.partition(":")
                field = self.SCRIPT_META.get(key.strip().upper())
                if not field:
                    continue
                val = val.strip()
                if field in ("warn", "crit"):
                    meta[field] = self._num(val)
                elif field == "direction":
                    meta[field] = "below" if val.lower() == "below" else "above"
                else:
                    meta[field] = _clip(val, 200 if field == "note" else 80)
        if not meta["note"]:
            for l in lines:
                if l.startswith("#") and not l.startswith("#!") and "EWS-" not in l.upper():
                    first = l.lstrip("#").strip()
                    if first and not first.startswith("."):
                        meta["note"] = _clip(first, 200)
                        break
        return meta

    def _discovered(self, saved_ids):
        """Every .ps1 in EWS/Scripts that is not already a saved monitor becomes a monitor automatically."""
        out = []
        d = self.scripts_dir()
        if not d.is_dir():
            return out
        for p in sorted(d.glob("*.ps1")):
            mid = "script-" + self._slug(p.stem, "script")
            if mid in saved_ids:
                continue
            meta = self._meta_from_script(p)
            out.append({"id": mid, "kind": "ps1", "name": meta["name"] or p.stem.replace("_", " "),
                        "script": str(p), "unit": meta["unit"] or "", "direction": meta["direction"],
                        "warn": meta["warn"], "crit": meta["crit"], "enabled": True, "note": meta["note"] or p.name,
                        "discovered": True})
        return out

    def monitors(self):
        """All monitors: saved definitions first (with stable ids), then auto-discovered scripts."""
        saved = self._saved()
        seen = set()
        out = []
        for m in saved:
            mid = m.get("id") or "m-" + self._slug(m["name"])
            base, n = mid, 2
            while mid in seen:
                mid, n = f"{base}-{n}", n + 1
            seen.add(mid)
            m = dict(m, id=mid, discovered=False)
            out.append(m)
        out.extend(self._discovered(seen))
        return out

    def get_monitor(self, mid):
        for m in self.monitors():
            if m["id"] == mid:
                return m
        return None

    def add_monitor(self, fields):
        saved = self._saved()
        m = self._clean(fields)
        existing = {("m-" + self._slug(x["name"])) for x in saved}
        base = "m-" + self._slug(m["name"])
        mid, n = base, 2
        while mid in existing or self.get_monitor(mid) is not None:
            mid, n = f"{base}-{n}", n + 1
        m["id"] = mid
        saved.append(m)
        self._save(saved)
        return mid

    def update_monitor(self, mid, fields):
        saved = self._saved()
        idx = next((i for i, x in enumerate(saved) if (x.get("id") or ("m-" + self._slug(x["name"]))) == mid), None)
        if idx is None:
            raise ApiError("Built-in script monitors are edited by changing their .ps1 header comments.", 404)
        cur = dict(saved[idx], id=mid)
        cur.update(fields)
        clean = self._clean(cur)
        clean["id"] = mid
        saved[idx] = clean
        self._save(saved)

    def remove_monitor(self, mid):
        saved = self._saved()
        keep = [x for x in saved if (x.get("id") or ("m-" + self._slug(x["name"]))) != mid]
        if len(keep) == len(saved):
            raise ApiError("This monitor comes from a script in EWS/Scripts — delete the .ps1 file to remove it.", 404)
        self._save(keep)

    def add_script(self, src):
        p = Path(str(src).strip().strip('"'))
        if p.suffix.lower() not in PS_SCRIPT_SUFFIXES or not p.is_file():
            raise ApiError("Choose an existing .ps1 file.")
        d = self.scripts_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
            dest = d / re.sub(r"[^A-Za-z0-9_.-]+", "_", p.name)
            if dest.exists():
                dest = d / f"{p.stem}_{datetime.now():%H%M%S}{p.suffix}"
            shutil.copyfile(p, dest)
        except OSError as exc:
            raise ApiError(f"Could not copy the script: {exc}", 500)
        return str(dest)

    def create_script(self, name, synopsis=""):
        """Write a ready-to-edit monitoring script template into EWS/Scripts; no app update needed."""
        clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name).strip()).strip("_")
        if not clean:
            raise ApiError("Give the new script a name.")
        if not clean.lower().endswith(".ps1"):
            clean += ".ps1"
        d = self.scripts_dir()
        dest = d / clean
        if dest.exists():
            raise ApiError("A script with that name already exists.")
        text = ("<#\n.SYNOPSIS\n" + (_clip(synopsis, 200) or "Custom EWS monitor") + "\n#>\n"
                "# EWS-NAME: " + (clean[:-4].replace("_", " ")) + "\n"
                "# EWS-UNIT: %\n# EWS-WARN: 80\n# EWS-CRIT: 90\n# EWS-DIR: above\n"
                "# Print the measured value (a number, value=N or JSON {\"value\": N, \"message\": \"...\"}).\n"
                "$value = 0\nWrite-Output \"value=$value\"\n")
        try:
            d.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        except OSError as exc:
            raise ApiError(f"Could not create the script: {exc}", 500)
        return str(dest)

    # ── storage tracking ──
    def measure_storage(self, monitor):
        raw = str(monitor.get("path", "")).strip()
        if not raw:
            raise ApiError("Storage monitor has no path.")
        p = Path(raw)
        target = p if p.exists() else p.parent
        if not target.exists():
            raise ApiError(f"Path not found: {raw}")
        measure = monitor.get("measure", "disk_free_pct")
        if measure == "folder_gb":
            total = 0
            for root, _, files in os.walk(target):
                for fn in files:
                    try:
                        total += os.path.getsize(os.path.join(root, fn))
                    except OSError:
                        pass
            return round(total / (1024 ** 3), 3)
        use = shutil.disk_usage(str(target))
        if measure == "disk_free_pct":
            return round(use.free / use.total * 100, 1) if use.total else 0.0
        if measure == "disk_used_pct":
            return round(use.used / use.total * 100, 1) if use.total else 0.0
        return round(use.free / (1024 ** 3), 1)

    def history(self, mid, limit=60):
        f = self.storage_dir() / f"{self._slug(mid, 'monitor')}.jsonl"
        rows = []
        try:
            with open(f, "r", encoding="utf-8") as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                        rows.append({"t": r["t"], "v": float(r["v"])})
                    except (ValueError, KeyError, TypeError):
                        continue
        except OSError:
            pass
        return rows[-limit:]

    def _log_sample(self, mid, value, now=None):
        now = now or datetime.now()
        f = self.storage_dir() / f"{self._slug(mid, 'monitor')}.jsonl"
        try:
            self.storage_dir().mkdir(parents=True, exist_ok=True)
            rows = self.history(mid, limit=100000)
            if len(rows) > 2000:
                cut = rows[-1500:]
                with open(f, "w", encoding="utf-8") as fh:
                    for r in cut:
                        fh.write(json.dumps(r) + "\n")
            with open(f, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"t": now.isoformat(timespec="seconds"), "v": value}) + "\n")
        except OSError:
            pass

    @staticmethod
    def evaluate(value, warn, crit, direction="above"):
        if value is None:
            return "unknown"
        w, c = EwsStore._num(warn), EwsStore._num(crit)
        if direction == "below":
            if c is not None and value <= c:
                return "crit"
            if w is not None and value <= w:
                return "warn"
        else:
            if c is not None and value >= c:
                return "crit"
            if w is not None and value >= w:
                return "warn"
        return "ok"

    # ── monitoring scripts ──
    @staticmethod
    def parse_output(text, monitor):
        out = {"value": None, "state": "", "message": ""}
        txt = (text or "").strip()
        for line in reversed(txt.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    d = json.loads(line)
                    if isinstance(d, dict):
                        out["value"] = EwsStore._num(d.get("value"))
                        st = str(d.get("status") or d.get("state") or "").lower()
                        if st in ("ok", "warn", "warning", "crit", "critical", "error", "unknown"):
                            out["state"] = {"warning": "warn", "critical": "crit"}.get(st, st)
                        out["message"] = _clip(d.get("message", ""), 300)
                        return out
                except ValueError:
                    pass
            m = re.search(r"value\s*[=:]\s*(-?\d+(?:\.\d+)?)", line, re.I)
            if m:
                out["value"] = float(m.group(1))
                rest = line[m.end():].strip(" ,;-—")
                out["message"] = _clip(rest, 300)
                return out
        m = re.search(r"-?\d+(?:\.\d+)?", txt)
        if m:
            out["value"] = float(m.group(0))
            return out
        if txt:
            out["message"] = _clip(txt.splitlines()[-1], 300)
        return out

    def _ps_exe(self):
        names = ("powershell.exe", "pwsh.exe", "powershell", "pwsh") if os.name == "nt" else ("pwsh",)
        for n in names:
            exe = shutil.which(n)
            if exe:
                return exe
        return None

    def run_ps1(self, monitor, timeout=30):
        raw = str(monitor.get("script", "")).strip()
        p = Path(raw)
        if not p.is_absolute():
            p = self.scripts_dir() / p
        if not p.is_file():
            return {"state": "error", "value": None, "message": f"Script not found: {p.name}"}
        exe = self._ps_exe()
        if exe is None and self._ps1_runner is None:
            return {"state": "unknown", "value": None, "message": "PowerShell is not installed on this computer"}
        cmd = [exe or "pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(p)]
        try:
            runner = self._ps1_runner or subprocess.run
            res = runner(cmd, capture_output=True, text=True, timeout=timeout)
            text = (getattr(res, "stdout", "") or "")
            if getattr(res, "returncode", 0) not in (0, None):
                err = _clip((getattr(res, "stderr", "") or text).strip().splitlines()[-1] if (getattr(res, "stderr", "") or text).strip() else "Script failed", 300)
                return {"state": "error", "value": None, "message": err}
        except subprocess.TimeoutExpired:
            return {"state": "error", "value": None, "message": f"Script timed out after {timeout}s"}
        except OSError as exc:
            return {"state": "unknown", "value": None, "message": f"Could not start PowerShell: {exc}"}
        parsed = self.parse_output(text, monitor)
        state = parsed["state"] or self.evaluate(parsed["value"], monitor.get("warn"), monitor.get("crit"), monitor.get("direction", "above"))
        return {"state": state, "value": parsed["value"], "message": parsed["message"]}

    def run_monitor(self, mid, now=None, log_storage=True):
        m = self.get_monitor(mid)
        if m is None:
            raise ApiError("Monitor not found.", 404)
        now = now or datetime.now()
        if m["kind"] == "storage":
            try:
                value = self.measure_storage(m)
                state = self.evaluate(value, m.get("warn"), m.get("crit"), m.get("direction", "above"))
                msg = f"{self.MEASURES.get(m.get('measure'), ('',))[0]} · warn {m.get('warn')} / crit {m.get('crit')}"
                if log_storage:
                    self._log_sample(mid, value, now)
            except ApiError as exc:
                value, state, msg = None, "error", exc.message
        else:
            r = self.run_ps1(m)
            value, state, msg = r["value"], r["state"], r["message"]
        return {"id": mid, "name": m["name"], "kind": m["kind"], "state": state, "value": value,
                "unit": m.get("unit", ""), "message": msg, "at": now.isoformat(timespec="seconds"),
                "warn": m.get("warn"), "crit": m.get("crit"), "direction": m.get("direction", "above")}

    def check_all(self, now=None, only_enabled=True):
        results = {}
        for m in self.monitors():
            if only_enabled and not m.get("enabled", True):
                continue
            try:
                results[m["id"]] = self.run_monitor(m["id"], now=now)
            except ApiError as exc:
                results[m["id"]] = {"id": m["id"], "name": m["name"], "kind": m["kind"], "state": "error",
                                    "value": None, "unit": m.get("unit", ""), "message": exc.message,
                                    "at": (now or datetime.now()).isoformat(timespec="seconds"),
                                    "warn": m.get("warn"), "crit": m.get("crit"), "direction": m.get("direction", "above")}
        try:
            atomic_write_json(self.results_file(), results)
        except OSError:
            pass
        return self.sorted_results(results)

    def last_results(self):
        d = _load_json(self.results_file(), {})
        return d if isinstance(d, dict) else {}

    def sorted_results(self, results=None):
        results = self.last_results() if results is None else results
        rows = [r for r in results.values() if isinstance(r, dict)]
        rows.sort(key=lambda r: (self.SEVERITY.get(r.get("state"), 9), str(r.get("name") or "")))
        return rows

    @staticmethod
    def format_value(result):
        v = result.get("value")
        if v is None:
            return "—"
        unit = result.get("unit") or ""
        try:
            num = float(v)
        except (TypeError, ValueError):
            return f"{v}{unit}"
        if unit == "GB":
            return f"{num:.1f} GB"
        return f"{num:g}{unit}"


class Extras:
    def __init__(self, be):
        from avi_users import UserStore, ActivityLog
        from avi_scripts import ScriptTimeline
        self.tools, self.fleet, self.telemetry, self.flows = ToolsStore(be), FleetStore(be), TelemetryStore(be), FlowStore(be)
        self.users, self.activity, self.scripts = UserStore(be), ActivityLog(be), ScriptTimeline(be)
        self.ews = EwsStore(be)
