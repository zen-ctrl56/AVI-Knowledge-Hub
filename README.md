# ZENTREK · AVI Knowledge Hub

Native Windows desktop app (Qt / PySide6) — black, orange and white, with a light variant.

| Page | What it does |
|---|---|
| Dashboard | KPIs, fleet status, pinboard, today's shift |
| Machine Registry | floor planner with SmartVision heartbeats |
| Troubleshooting | guided wizard · **flow-chart designer** (drag nodes, connect YES / NO) |
| Knowledge Base | CSV articles + attachments |
| Shift Calendar | 2026 Flex roster |
| **Telemetry** | samples machine states every minute, logs a state-change timeline, shows the day's **peak hours** (CSV export) |
| **Tools Launcher** | point it at folders of `.ps1` scripts and launch them (optional admin / arguments / keep-open) |
| **Remote Fleet** | categories → machines (IP + user) → one-click Remote Desktop (`mstsc`) |

## Get the .exe (no Python needed)
1. Push this repo to GitHub.
2. **Actions** tab → **Build Windows EXE** → latest run → download **AVI_Knowledge_Hub_Windows**.
3. Unzip. Keep `AVI_Knowledge_Hub.exe` next to your `Database` folder.

Permanent download: `git tag v1.0.0 && git push origin v1.0.0` — the zip is attached to the GitHub Release.
The same run uploads **ui-screenshots** (every page, dark + light) so you can preview the UI without installing anything.

## Data files (all inside `Database/`, all git-ignored except the template)
`AVI_Database.csv` · `ZENTREK_Floorplan.json` · `Wizard_Flows.json` · `Attachments.json` + `Attachments/` · `Heartbeats/<ID>.json` ·
`Tools_Launcher.json` · `Remote_Fleet.json` · `Telemetry/YYYY-MM-DD.jsonl` · `ZENTREK_Editor.json`

Remote Fleet stores **no passwords** — Windows asks once and can remember them.

## Run from source
```
pip install -r requirements.txt
python avi_hub_qt.py
```

## Layout
`avi_hub_qt.py` interface · `avi_core.py` original data rules (unchanged) · `avi_extras.py` launcher / fleet / telemetry / flow-chart logic · `assets/` Z icon
