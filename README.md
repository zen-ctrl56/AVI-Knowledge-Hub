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
| **Script Timeline** *(experimental)* | version history for watched scripts, stored as XML — newest 10 revisions per script, star to keep, diff, restore |
| **Users & Activity** | user base (sign in with your own name) + activity log of who changed what |

## Get the .exe (no Python needed)
1. Push this repo to GitHub.
2. **Actions** tab → **Build Windows EXE** → latest run → download **AVI_Knowledge_Hub_Windows**.
3. Unzip. Keep `AVI_Knowledge_Hub.exe` next to your `Database` folder.

Permanent download: `git tag v1.0.0 && git push origin v1.0.0` — the zip is attached to the GitHub Release.
The same run uploads **ui-screenshots** (every page, dark + light) so you can preview the UI without installing anything.

## Data files (all inside `Database/`, all git-ignored except the template)
`AVI_Database.csv` · `ZENTREK_Floorplan.json` · `Wizard_Flows.json` · `Attachments.json` + `Attachments/` · `Heartbeats/<ID>.json` ·
`Tools_Launcher.json` · `Remote_Fleet.json` · `Telemetry/YYYY-MM-DD.jsonl` · `Users.json` · `Activity/` · `Script_Timeline/` · `ZENTREK_Editor.json`

Remote Fleet stores **no passwords** — Windows asks once and can remember them.

## Users
Sign in with your own user name. **Default** (first run): a single owner user, `ZENTREK`.
The editor password and the **owner passkey** both start at well-known defaults — change them in *Users & Activity* right after the first launch.
Adding / resetting / disabling / removing users and changing the owner passkey all need the current **owner passkey**.
Everything a signed-in user changes is written to `Database/Activity/YYYY-MM.jsonl`.

## Run from source
```
pip install -r requirements.txt
python avi_hub_qt.py
```

## Layout
`avi_hub_qt.py` interface · `avi_core.py` data rules and heartbeat reader · `avi_extras.py` launcher / fleet / telemetry / flow-chart logic · `avi_users.py` user base + activity log · `avi_scripts.py` script timeline · `scripts/SmartVision-Heartbeat.ps1` heartbeat collector · `assets/` Z icon

### Heartbeat status contract

`scripts/SmartVision-Heartbeat.ps1` writes `Database/Heartbeats/<MACHINE_ID>.json`; the desktop app reads it and shows **Unknown** when the heartbeat is missing, stale or invalid:

```json
{
  "machine_id": "AVI-01",
  "timestamp_utc": "2026-12-23T00:00:00Z",
  "smartvision_running": true,
  "attention_detected": true,
  "attention_reason": "Login Name:",
  "process_name": "SmartVision"
}
```

- `smartvision_running` (required, bool) → **Running** / **Stopped**.
- `attention_detected` (bool, or string `true`/`1`/`yes`/`attention`) → **Attention** automatically; `smartvision_attention` and `attention` are accepted as aliases.
- Manual floor-plan overrides are limited to **Maintenance**; legacy saved manual `Attention` values are ignored when loading and dropped when saving.
- SmartVision attention detection is published in heartbeat telemetry, so Attention only appears when the heartbeat reports it.
