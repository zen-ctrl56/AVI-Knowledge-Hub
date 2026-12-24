# Sentryx · AVI Knowledge Hub 7.0.0

**Release candidate:** `v7.0.0` — build and test status is tracked by GitHub Actions.

Native Windows desktop app (Qt / PySide6) — black obsidian glass with neon corner accents, plus a light Pearl variant.

| Page | What it does |
|---|---|
| Dashboard | KPIs, fleet status, pinboard, today's shift |
| Machine Registry | floor planner with SmartVision heartbeats |
| Troubleshooting | guided wizard · **flow-chart designer** (drag nodes, connect YES / NO) |
| Knowledge Base | CSV articles + attachments |
| Shift Calendar | Flex shift calendar and roster view |
| **Telemetry** | samples machine states every minute, logs a state-change timeline, shows the day's **peak hours** (CSV export) |
| **Tools Launcher** | point it at folders of `.ps1` scripts and launch them (optional admin / arguments / keep-open) |
| **Remote Fleet** | categories → machines (IP + user) → one-click Remote Desktop (`mstsc`) |
| **Script Timeline** *(experimental)* | version history for watched scripts, stored as XML — newest 10 revisions per script, star to keep, diff, restore |
| **Users & Activity** | user base (sign in with your own name) + activity log of who changed what |

## Ease of access
- **Ctrl+K** opens the command palette: jump to any page, start a new article or note, copy the fleet status summary, switch theme.
- **Ctrl+1 … Ctrl+0** jump straight to each page in sidebar order.
- **Ctrl+F** focuses the search box, **Ctrl+S** saves the open editor, **Ctrl+Shift+L** switches theme, **F1** lists every shortcut.
- Knowledge articles and wizard outcomes have a **Copy** button (plain text for tickets and emails).
- The topbar has a palette button next to the theme switch; every page stays available on the sidebar.

## Early Warning System (EWS)
A dedicated **EWS** page watches storage and monitoring scripts before a machine goes down, and the dashboard board (To do / Doing / Done) plus its "Sentryx EWS" panel summarise it next to a greeting for whoever is signed in.

- **Storage tracking** — add a monitor for any folder or drive (`disk_free_pct`, `disk_used_pct`, `disk_free_gb` or `folder_gb`). Every check records a sample in `EWS/Storage/<id>.jsonl` and the page draws a trend line; warn/crit thresholds colour the result.
- **Custom monitoring scripts, no app update** — drop any `.ps1` into `EWS/Scripts/` (or click **Add .ps1**) and it appears as an EWS monitor automatically. It prints a number, `value=N`, or JSON `{"value": N, "status": "ok|warn|crit", "message": "..."}`. Header comments set its label and limits:
  ```powershell
  # EWS-NAME: Queue backlog
  # EWS-UNIT: jobs
  # EWS-WARN: 50
  # EWS-CRIT: 100
  # EWS-DIR: above   # or below when a low value is bad
  ```
  **New script…** writes this template into `EWS/Scripts/` ready to edit. `scripts/EWS-Example-DiskFree.ps1` is a copyable example.
- EWS files live next to `Database/`: `Monitors.json` (custom monitors), `Scripts/`, `Storage/`, `Results.json`.
- On a computer without PowerShell, script monitors show "No data" with a clear message instead of failing.

## Get the .exe (no Python needed)
1. Push this repo to GitHub.
2. **Actions** tab → **Build Windows EXE** → latest run → download **AVI_Knowledge_Hub_Windows**.
3. Unzip. Keep `AVI_Knowledge_Hub.exe` next to your `Database` folder.

Permanent download: create and push the release tag `v7.0.0` after the release-candidate workflow passes — the ZIP is attached to the GitHub Release.
The same run uploads **ui-screenshots** (every page, dark + light) so you can preview the UI without installing anything.

## Data files (all inside `Database/`, all git-ignored except the template)
`AVI_Database.csv` · `ZENTREK_Floorplan.json` · `Wizard_Flows.json` · `Attachments.json` + `Attachments/` · `Heartbeats/<ID>.json` ·
`Tools_Launcher.json` · `Remote_Fleet.json` · `Telemetry/YYYY-MM-DD.jsonl` · `Users.json` · `Activity/` · `Script_Timeline/` · `ZENTREK_Editor.json`

EWS files sit beside `Database/` in `EWS/`: `Monitors.json` · `Scripts/*.ps1` · `Storage/*.jsonl` · `Results.json`.

Remote Fleet stores **no passwords** — Windows asks once and can remember them.

## Users
Sign in with your own user name. **Default** (first run): a single owner user, `ZENTREK` (the original internal account ID is kept so existing logins and data files keep working after the Sentryx rename).
The editor password and the **owner passkey** both start at well-known defaults — change them in *Users & Activity* right after the first launch.
Adding / resetting / disabling / removing users and changing the owner passkey all need the current **owner passkey**.
Everything a signed-in user changes is written to `Database/Activity/YYYY-MM.jsonl`.

## Run from source
```
pip install -r requirements.txt
python avi_hub_qt.py
```

## Develop & test
The backend modules need no Qt window and are covered by unit tests; the interface is checked by an offscreen smoke test that builds every page in both themes.
```
python -m unittest discover -s tests -p "test_*.py" -v     # backend rules (heartbeat, users, telemetry, scripts, flows…)
python tests/smoke_ui.py                                    # UI smoke test; writes screenshots/
```
Both commands run against a throw-away `Database/` folder, so they never read or change real data. Set `ZENTREK_SMOKE_SHOTS` to choose where the smoke-test screenshots go (default: `screenshots/`).
CI (`.github/workflows/windows-build.yml`) runs the compile check, backend unit tests and UI smoke test before building the EXE. The workflow uses the Sentryx icon consistently for both local and CI builds.

## Layout
`avi_hub_qt.py` interface · `avi_core.py` data rules and heartbeat reader · `avi_extras.py` launcher / fleet / telemetry / flow-chart / EWS logic · `avi_users.py` user base + activity log · `avi_scripts.py` script timeline · `scripts/SmartVision-Heartbeat.ps1` heartbeat collector · `scripts/EWS-Example-DiskFree.ps1` example EWS monitor · `assets/` Sentryx icon · `tests/` unit tests and UI smoke test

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
