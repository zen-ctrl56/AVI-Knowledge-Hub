# ZENTREK · AVI Knowledge Hub — v4.2.7

**Version 4.2.7** · Native Windows desktop application built with Qt / PySide6.

Includes the dashboard, 26-machine registry and floor planner, SmartVision heartbeat display, troubleshooting wizard, searchable knowledge base, and shift calendar.

## Download the Windows application

Every successful build uploads an artifact named **AVI_Knowledge_Hub_Windows**:

1. Open the repository's **Actions** tab.
2. Open the latest **Build ZENTREK Windows EXE** run.
3. Download the **AVI_Knowledge_Hub_Windows** artifact.
4. Extract the ZIP and run `AVI_Knowledge_Hub.exe`.

The package includes a blank database template. Copy it to `Database/AVI_Database.csv` for a new database, or place your approved existing database there. Do not replace a populated production database with the blank template.

## Build from source

Requires Python 3.11+ on Windows:

```powershell
python -m pip install -r requirements.txt
python avi_hub_qt.py
```

Or run `Build_EXE.bat` to install the dependencies and build locally.

## Project files

- `avi_hub_qt.py` — native Qt desktop interface.
- `avi_core.py` — backend, CSV data rules, floor plan, attachments, troubleshooting flows, editor authentication, and heartbeat handling.
- `Database/AVI_Database_TEMPLATE.csv` — blank CSV template only.
- `scripts/SmartVision-Heartbeat.ps1` — read-only heartbeat collector for approved deployment.
- `tests/smoke_ui.py` — offscreen UI smoke test used by GitHub Actions.
- `.github/workflows/windows-build.yml` — Windows EXE build workflow.

## Production and security notes

Keep populated production databases, machine serial numbers, customer data, credentials, heartbeat files, and internal network paths out of this public repository. Use an IT-approved deployment location and validate the executable with site IT before production use.
