# -*- coding: utf-8 -*-
"""
Sentryx / AVI Knowledge Hub  -  native desktop edition (PySide6 / Qt)
No Tkinter, no browser, no web server.  Backend rules live in avi_core.py (unchanged data logic).
Run:  pip install PySide6   then   python avi_hub_qt.py
"""
import base64, copy, html, math, os, queue, secrets, sys, threading, uuid
import html
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, QRectF, QPointF, QUrl, QByteArray, QSettings, Signal, QEvent
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QFont, QFontMetrics, QDesktopServices,
                           QShortcut, QKeySequence, QPainterPath, QLinearGradient, QRadialGradient, QPolygonF,
                           QGuiApplication)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout,
                               QHBoxLayout, QGridLayout, QScrollArea, QLineEdit, QTextEdit, QComboBox, QDialog,
                               QMessageBox, QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QAbstractButton, QStackedWidget, QTextBrowser, QListWidget, QListWidgetItem,
                               QGraphicsView, QGraphicsScene, QGraphicsItem, QInputDialog, QSizePolicy,
                               QProgressBar, QSplitter, QCheckBox, QToolTip, QGraphicsPathItem, QGraphicsPolygonItem,
                               QGraphicsEllipseItem, QToolButton, QMenu, QPlainTextEdit)

from avi_core import Backend, ApiError, FIELDS, EDITOR_USER, VERSION
from avi_extras import Extras, FleetStore, auto_layout, new_graph, legacy_to_graph, is_graph
from avi_users import describe_call
from avi_scripts import encode as script_encode

# ───────────────────────── icons (24px stroke set, rendered through QtSvg) ─────────────────────────
ICONS = {
"logo": '<path d="M12 2 3 7v10l9 5 9-5V7z"/><path d="m3 7 9 5 9-5M12 12v10"/>',
"dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.6"/><rect x="14" y="3" width="7" height="5" rx="1.6"/><rect x="14" y="12" width="7" height="9" rx="1.6"/><rect x="3" y="16" width="7" height="5" rx="1.6"/>',
"cpu": '<rect x="5" y="5" width="14" height="14" rx="2.5"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
"route": '<circle cx="6" cy="19" r="2.6"/><circle cx="18" cy="5" r="2.6"/><path d="M8.6 19H15a3.5 3.5 0 0 0 0-7H9a3.5 3.5 0 0 1 0-7h6.4"/>',
"book": '<path d="M4 19.5V5a2 2 0 0 1 2-2h13v16H6.5A2.5 2.5 0 0 0 4 21.5"/><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H19M9 7h6M9 11h4"/>',
"calendar": '<rect x="3" y="4.5" width="18" height="17" rx="2.5"/><path d="M16 2.5v4M8 2.5v4M3 10h18"/><path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01"/>',
"search": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
"lock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
"unlock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 7.6-1.7"/>',
"key": '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 9.3-9.3M16 7l3 3M13.5 9.5 16 12"/>',
"save": '<path d="M5 3h11l4 4v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M8 3v5h7V3M8 21v-7h8v7"/>',
"refresh": '<path d="M21 12a9 9 0 0 0-15.5-6.2L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 15.5 6.2L21 16"/><path d="M16 16h5v5"/>',
"folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
"db": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
"plus": '<path d="M12 5v14M5 12h14"/>',
"pencil": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
"trash": '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
"clip": '<path d="m21.4 11.1-9.2 9.2a5.5 5.5 0 0 1-7.8-7.8l9.2-9.2a3.7 3.7 0 0 1 5.2 5.2l-9.2 9.2a1.8 1.8 0 0 1-2.6-2.6l8.5-8.5"/>',
"x": '<path d="M18 6 6 18M6 6l12 12"/>',
"check": '<path d="M20 6 9 17l-5-5"/>',
"alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
"wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
"pin": '<path d="M12 17v5M9 3h6l-1 7 3.5 3.5V16h-11v-2.5L10 10z"/>',
"left": '<path d="m15 18-6-6 6-6"/>', "right": '<path d="m9 18 6-6-6-6"/>',
"zin": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3M11 8v6M8 11h6"/>',
"zout": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3M8 11h6"/>',
"move": '<path d="m5 9-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/>',
"sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
"moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
"file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
"image": '<rect x="3" y="3" width="18" height="18" rx="2.5"/><circle cx="9" cy="9" r="1.8"/><path d="m21 15-4.5-4.5L5 21"/>',
"clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
"list": '<path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01"/>',
"grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
"layers": '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 12 10 5 10-5M2 17l10 5 10-5"/>',
"zone": '<rect x="3" y="5" width="18" height="14" rx="2.5" stroke-dasharray="3 3"/>',
"type": '<path d="M4 7V4h16v3M9 20h6M12 4v16"/>',
"wall": '<path d="M3 12h18"/><path d="M3 8v8M21 8v8"/>',
"power": '<path d="M12 2v10"/><path d="M18.4 6.6a9 9 0 1 1-12.8 0"/>',
"play": '<circle cx="12" cy="12" r="9"/><path d="m10 8.5 5 3.5-5 3.5z"/>',
"help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 0 1 5 1c0 1.8-2.5 2.2-2.5 3.8M12 17.5h.01"/>',
"ok": '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/>',
"info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
"undo": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
"activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
"terminal": '<path d="m4 17 6-6-6-6M12 19h8"/>',
"monitor": '<rect x="2" y="3" width="20" height="14" rx="2.5"/><path d="M8 21h8M12 17v4"/>',
"download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
"workflow": '<rect x="3" y="3" width="8" height="8" rx="2"/><path d="M7 11v4a2 2 0 0 0 2 2h4"/><rect x="13" y="13" width="8" height="8" rx="2"/>',
"folderplus": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M12 11v6M9 14h6"/>',
"eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
"cat": '<path d="M3 6h7l2 2h9v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
"link": '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
"target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/>',
"fit": '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>',
"wand": '<path d="m15 4 1.5 3L20 8.5 16.5 10 15 13l-1.5-3L10 8.5 13.5 7zM5 14l.8 1.7L7.5 16.5l-1.7.8L5 19l-.8-1.7L2.5 16.5l1.7-.8z"/>',
"history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
"users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14a6.5 6.5 0 0 1 3.5 6"/>',
"star": '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
"command": '<path d="M9 6a3 3 0 1 0-3 3h12a3 3 0 1 0-3-3v12a3 3 0 1 0 3-3H6a3 3 0 1 0 3 3z"/>',
"copy": '<rect x="9" y="9" width="12" height="12" rx="2.5"/><path d="M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1"/>',
"keyboard": '<rect x="2" y="6" width="20" height="12" rx="2.5"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>',
"handover": '<path d="M4 7h13M14 4l3 3-3 3M20 17H7M10 14l-3 3 3 3"/>',
"shield": '<path d="M12 3 4.5 6v5.5c0 4.5 3.2 7.6 7.5 9.5 4.3-1.9 7.5-5 7.5-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
"disk": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h5M11 16.5h5"/>',
"spark": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>',
}
_icon_cache = {}


def pix(name, color="#000000", size=20, stroke=1.8):
    key = (name, color, size, stroke)
    if key not in _icon_cache:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
               f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{ICONS.get(name, "")}</svg>')
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        dpr = 2
        p = QPixmap(size * dpr, size * dpr)
        p.fill(Qt.GlobalColor.transparent)
        painter = QPainter(p)
        r.render(painter)
        painter.end()
        p.setDevicePixelRatio(dpr)
        _icon_cache[key] = p
    return _icon_cache[key]


def icon(name, color="#000000", size=18):
    return QIcon(pix(name, color, size))


def asset_path(name):
    for base in (Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)), Path(__file__).resolve().parent):
        p = base / "assets" / name
        if p.exists():
            return p
    return None


def app_icon():
    p = asset_path("sentryx.png")
    return QIcon(str(p)) if p else QIcon()


# ───────────────────────── themes ─────────────────────────
THEMES = {
    # "dark" = GLASS LEDGER: obsidian frosted sheet, one mint accent, neon only at the live edge
    "dark": dict(bg="#0B0E12", surface="#12171D", surface2="#181F27", line="#2A3541", line2="#1B242D",
                 ink="#E8EDF4", ink2="#A9B6C4", ink3="#7F8F9F", brand="#4FE3C1", brand2="#2BB89B",
                 brand_soft="#10312C", brand_ink="#8BF2DB", ok_soft="#103029", bad_soft="#361B21",
                 att_soft="#392B15", maint_soft="#322E14", unk_soft="#1A232D", side1="#090C11", side2="#070A0E",
                 on_brand="#04201A", warn_ink="#F3C664",
                 bg_grad1="#0E1D1D", bg_grad2="#0B0E12", bg_grad3="#0D1519", glass="rgba(255,255,255,0.038)",
                 glass2="rgba(255,255,255,0.065)", glass_border="rgba(255,255,255,0.08)",
                 glass_border2="rgba(255,255,255,0.055)", btn_bg="rgba(255,255,255,0.055)",
                 btn_hover="rgba(255,255,255,0.095)", input_bg="rgba(255,255,255,0.045)",
                 topbar_bg="rgba(11,14,18,0.80)", dialog_bg="#11161C", sidebar_line="rgba(79,227,193,0.16)",
                 nav_active="rgba(79,227,193,0.12)", nav_hover="rgba(255,255,255,0.055)",
                 side_ink="#ABB8C8", side_muted="#7F8EA1", side_accent="#4FE3C1", side_active="rgba(255,255,255,0.10)",
                 side_on_accent="#04201A", side_hover="rgba(255,255,255,0.065)", side_badge="#F6BE62",
                 side_badge_bg="rgba(246,190,98,0.16)", side_kbd_bg="rgba(255,255,255,0.075)",
                 side_search_bg="rgba(255,255,255,0.055)", side_line="rgba(255,255,255,0.07)",
                 corner="#4FE3C1", corner_glow="#384FE3C1", glow_a="#244FE3C1", glow_b="#1A2BB89B",
                 st_run="#5CE6B9", st_stop="#FF8A8A", st_unk="#A9B9C9", st_att="#F6BE62", st_maint="#EBD86B"),
    # "light" = PEARL: white frosted sheet, deep rail, forest-mint accent
    "light": dict(bg="#EEF2F3", surface="#FFFFFF", surface2="#F5F8F8", line="#D5DEE2", line2="#E6ECEE",
                  ink="#0B1518", ink2="#40525B", ink3="#64747C", brand="#0B7F69", brand2="#086B59",
                  brand_soft="#DDF2ED", brand_ink="#075D4F", ok_soft="#E2F5EE", bad_soft="#FBE9EB",
                  att_soft="#FEF1E1", maint_soft="#F7F0D6", unk_soft="#E9EEF1", side1="#0A0E13", side2="#070A0E",
                  on_brand="#FFFFFF", warn_ink="#875200",
                  bg_grad1="#F8FBFA", bg_grad2="#EEF2F3", bg_grad3="#E6F0EF", glass="rgba(255,255,255,0.70)",
                  glass2="rgba(255,255,255,0.88)", glass_border="rgba(11,21,24,0.10)",
                  glass_border2="rgba(11,21,24,0.06)", btn_bg="rgba(255,255,255,0.78)", btn_hover="#FFFFFF",
                  input_bg="rgba(255,255,255,0.82)", topbar_bg="rgba(248,251,251,0.82)", dialog_bg="#FFFFFF",
                  sidebar_line="rgba(79,227,193,0.16)", nav_active="rgba(79,227,193,0.14)",
                  nav_hover="rgba(255,255,255,0.06)",
                  side_ink="#ABB8C8", side_muted="#7F8EA1", side_accent="#4FE3C1", side_active="rgba(255,255,255,0.10)",
                  side_on_accent="#04201A", side_hover="rgba(255,255,255,0.065)", side_badge="#F6BE62",
                  side_badge_bg="rgba(246,190,98,0.16)", side_kbd_bg="rgba(255,255,255,0.075)",
                  side_search_bg="rgba(255,255,255,0.055)", side_line="rgba(255,255,255,0.07)",
                  corner="#0B7F69", corner_glow="#330B7F69",
                  glow_a="#1F2BB89B", glow_b="#1467A99A",
                  st_run="#087A5C", st_stop="#B4232C", st_unk="#465966", st_att="#8A4D00", st_maint="#756200"),
}
ST = {"Running": ("#2FC295", "play", "ok_soft"), "Stopped": ("#EF5B5B", "power", "bad_soft"),
      "Unknown": ("#8FA1B3", "help", "unk_soft"), "Attention": ("#F2A93B", "alert", "att_soft"),
      "Maintenance": ("#E5CB55", "wrench", "maint_soft")}
STATUS_TOKENS = {"Running": "st_run", "Stopped": "st_stop", "Unknown": "st_unk", "Attention": "st_att", "Maintenance": "st_maint"}


def status_ink(status):
    return T[STATUS_TOKENS.get(status, "st_unk")]
ORDER = ["Running", "Stopped", "Unknown", "Attention", "Maintenance"]
SYMBOLS = ["▣", "◆", "●", "▲", "■", "⬢", "✚", "⚙", "▤", "◉"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
T = dict(THEMES["dark"])


def build_qss(t):
    return f"""
* {{ font-family: "Segoe UI Variable Text","Segoe UI","Inter","Helvetica Neue",sans-serif; font-size: 13px; color: {t['ink']}; }}
QMainWindow {{ background: {t['bg']}; }}
QWidget#root {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t['bg_grad1']}, stop:0.46 {t['bg_grad2']}, stop:1 {t['bg_grad3']}); }}
QScrollArea {{ background: transparent; border: 0; }}
QScrollArea > QWidget > QWidget, QWidget#pagebody, QWidget#pageinner {{ background: transparent; }}
QDialog {{ background: {t['dialog_bg']}; }}
QToolTip {{ background: {t['ink']}; color: {t['surface']}; border: 0; padding: 6px 8px; }}
#rail {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {t['side1']}, stop:1 {t['side2']}); border-right: 1px solid {t['sidebar_line']}; }}
#rail QLabel, #sidecontent {{ background: transparent; }}
QLabel#brandmark {{ background: {t['side_accent']}; border-radius: 11px; }}
QLabel[cls="brand"] {{ color: #FFFFFF; font-size: 13px; font-weight: 800; letter-spacing: 1.1px; }}
QLabel[cls="brandsub"] {{ color: {t['side_muted']}; font-size: 9px; font-weight: 700; letter-spacing: 1.5px; }}
QLabel[cls="sidesect"] {{ color: {t['side_muted']}; font-size: 10.5px; font-weight: 600; padding: 0 10px; }}
QLabel[cls="sideempty"] {{ color: {t['side_muted']}; font-size: 12px; padding: 14px 10px; }}
QFrame#sidesearchbox {{ background: {t['side_search_bg']}; border: 1px solid {t['side_line']}; border-radius: 11px; }}
QFrame#sidesearchbox[focused="true"] {{ border: 1px solid {t['side_accent']}; }}
QLineEdit#sidesearch {{ background: transparent; border: 0; border-radius: 0; padding: 7px 2px; color: #FFFFFF; font-size: 12.5px; }}
QLineEdit#sidesearch:focus {{ background: transparent; border: 0; }}
QLabel[cls="sidekbd"] {{ color: {t['side_muted']}; background: {t['side_kbd_bg']}; border-radius: 6px; padding: 3px 6px; font-size: 10px; font-weight: 600; }}
QToolButton#sidecollapse {{ border: 1px solid transparent; border-radius: 8px; background: transparent; padding: 0; }}
QToolButton#sidecollapse:hover {{ background: {t['side_hover']}; }}
QToolButton#sidecollapse:focus {{ border: 1px solid {t['side_accent']}; }}
QFrame#sidefootsep {{ background: {t['side_line']}; border: 0; }}
QScrollArea#sidescroll {{ background: transparent; border: 0; }}
QScrollArea#sidescroll QScrollBar:vertical {{ background: transparent; width: 6px; margin: 2px 0; }}
QScrollArea#sidescroll QScrollBar::handle:vertical {{ background: {t['side_line']}; border-radius: 3px; min-height: 28px; }}
QScrollArea#sidescroll QScrollBar::add-line:vertical, QScrollArea#sidescroll QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollArea#sidescroll QScrollBar::add-page:vertical, QScrollArea#sidescroll QScrollBar::sub-page:vertical {{ background: transparent; }}
#editorcard {{ background: rgba(255,255,255,0.045); border: 1px solid rgba(255,255,255,0.09); border-radius: 13px; }}
#editorcard:hover {{ background: rgba(255,255,255,0.075); border-color: rgba(255,255,255,0.13); }}
#editorcard QLabel[cls="edt"] {{ color: #FFFFFF; font-weight: 600; font-size: 12px; }}
#editorcard QLabel[cls="eds"] {{ color: {t['side_muted']}; font-size: 10.5px; }}
#topbar {{ background: {t['topbar_bg']}; border-bottom: 1px solid {t['glass_border']}; }}
QLabel[cls="crumbs"] {{ color: {t['brand']}; font-size: 9.5px; font-weight: 700; letter-spacing: 1.8px; }}
QLabel[cls="crumbt"] {{ font-size: 19px; font-weight: 700; letter-spacing: -0.2px; }}
QLabel[cls="clock"] {{ color: {t['ink3']}; font-family: Consolas,"Cascadia Mono",monospace; font-size: 12px; font-weight: 600; }}
QPushButton#dbpill {{ border: 1px solid {t['glass_border']}; border-radius: 16px; background: transparent; min-height: 32px; padding: 0 14px; font-size: 11.5px; font-weight: 600; }}
QPushButton#dbpill:hover {{ background: {t['btn_hover']}; border-color: {t['brand']}; }}
QPushButton#dbpill[state="ok"] {{ color: {t['st_run']}; }}
QPushButton#dbpill[state="bad"] {{ color: {t['st_stop']}; }}
QPushButton#dbpill::menu-indicator {{ image: none; width: 0; }}
QMenu {{ background: {t['dialog_bg']}; border: 1px solid {t['glass_border']}; padding: 6px; }}
QMenu::item {{ padding: 8px 14px; border-radius: 8px; color: {t['ink']}; }}
QMenu::item:selected {{ background: {t['nav_active']}; color: {t['brand_ink']}; }}
#card {{ background: {t['glass']}; border: 1px solid {t['glass_border']}; border-radius: 16px; }}
#cardflat {{ background: {t['glass2']}; border: 1px solid {t['glass_border2']}; border-radius: 10px; }}
QFrame#hero {{ border: 1px solid rgba(79,227,193,0.24); border-radius: 16px; background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(79,227,193,0.10), stop:0.38 {t['glass']}, stop:1 {t['glass']}); }}
QFrame#statband {{ background: {t['glass']}; border: 1px solid {t['glass_border']}; border-radius: 16px; }}
QFrame#statband QLabel[cls="statsep"] {{ background: {t['glass_border']}; max-width: 1px; min-width: 1px; }}
QFrame#hero QLabel[cls="eyebrow"] {{ color: {t['brand']}; }}
QLabel {{ background: transparent; }}
QLabel[cls="eyebrow"] {{ color: {t['brand']}; font-size: 10px; font-weight: 700; letter-spacing: 1.9px; }}
QLabel[cls="hero"] {{ font-size: 43px; font-weight: 800; color: {t['ink']}; letter-spacing: -1.6px; }}
QLabel[cls="herobody"] {{ font-size: 14px; color: {t['ink2']}; }}
QLabel[cls="h1"] {{ font-size: 30px; font-weight: 800; letter-spacing: -0.8px; }}
QLabel[cls="h2"] {{ font-size: 22px; font-weight: 700; letter-spacing: -0.4px; }}
QLabel[cls="h3"] {{ font-size: 14.5px; font-weight: 700; letter-spacing: -0.1px; }}
QLabel[cls="h4"] {{ font-size: 13px; font-weight: 700; }}
QLabel[cls="muted"] {{ color: {t['ink2']}; }}
QLabel[cls="faint"] {{ color: {t['ink3']}; font-size: 12px; }}
QLabel[cls="kpiv"] {{ font-size: 30px; font-weight: 800; color: {t['ink']}; letter-spacing: -0.8px; }}
QLabel[cls="kpin"] {{ font-size: 11px; font-weight: 600; color: {t['ink3']}; letter-spacing: 0.4px; }}
QLabel[cls="sect"] {{ color: {t['brand']}; font-size: 10.5px; font-weight: 700; letter-spacing: 1.4px; }}
QLabel[cls="q"] {{ font-size: 24px; font-weight: 700; }}
QLabel[cls="mono"] {{ font-family: Consolas,"Cascadia Mono",monospace; font-size: 11.5px; color: {t['ink2']}; }}
QLabel[cls="tag"] {{ background: {t['glass2']}; border: 1px solid {t['glass_border']}; border-radius: 8px; padding: 2px 9px; color: {t['ink2']}; font-size: 11px; }}
QLabel[cls="pill"] {{ border: 1px solid {t['glass_border']}; border-radius: 15px; padding: 6px 12px; font-size: 12px; font-weight: 600; color: {t['ink2']}; background: {t['glass']}; }}
QLabel[cls="guide"] {{ background: {t['brand_soft']}; color: {t['brand_ink']}; border-radius: 10px; padding: 14px 16px; }}
QLabel[cls="warn"] {{ background: {t['maint_soft']}; color: {t['warn_ink']}; border-radius: 10px; padding: 12px 16px; font-weight: 500; }}
QPushButton {{ border: 1px solid {t['glass_border']}; background: {t['btn_bg']}; border-radius: 10px; padding: 0 14px; min-height: 38px; font-weight: 600; }}
QPushButton:hover {{ border-color: {t['brand']}; background: {t['btn_hover']}; }}
QPushButton:pressed {{ background: {t['nav_active']}; }}
QPushButton:focus {{ border: 1px solid {t['brand']}; }}
QPushButton:disabled {{ color: {t['ink3']}; background: transparent; }}
QPushButton[kind="pri"] {{ border: 0; color: {t['on_brand']}; background: {t['brand']}; padding: 0 20px; }}
QPushButton[kind="pri"]:hover {{ background: {t['brand2']}; color: #FFFFFF; }}
QPushButton[kind="pri"]:pressed {{ background: {t['brand2']}; }}
QPushButton[kind="pri"]:focus {{ border: 2px solid {t['ink']}; }}
QPushButton[kind="dng"] {{ color: {t['st_stop']}; }}
QPushButton[kind="dng"]:hover {{ background: {t['bad_soft']}; border-color: {t['st_stop']}; }}
QPushButton[kind="gh"] {{ border: 0; background: transparent; color: {t['ink2']}; }}
QPushButton[kind="gh"]:hover {{ background: {t['btn_hover']}; color: {t['ink']}; }}
QPushButton[kind="row"] {{ border: 0; background: transparent; color: {t['ink2']}; text-align: left; padding: 0 10px; min-height: 40px; border-radius: 10px; font-weight: 600; }}
QPushButton[kind="row"]:hover {{ background: {t['btn_hover']}; color: {t['ink']}; }}
QPushButton[kind="sm"] {{ min-height: 32px; font-size: 12px; padding: 0 10px; border-radius: 8px; }}
QPushButton[kind="chip"] {{ border-radius: 15px; min-height: 30px; padding: 0 12px; font-size: 12px; }}
QPushButton[kind="chip"][on="true"] {{ border-color: {t['brand']}; background: {t['brand_soft']}; color: {t['brand_ink']}; }}
QPushButton[kind="seg"] {{ border: 0; background: transparent; border-radius: 8px; min-height: 30px; color: {t['ink2']}; padding: 0 10px; }}
QPushButton[kind="seg"][on="true"] {{ background: {t['brand_soft']}; color: {t['brand_ink']}; }}
#seg {{ background: {t['glass2']}; border: 1px solid {t['glass_border']}; border-radius: 10px; }}
QLineEdit, QTextEdit, QComboBox, QPlainTextEdit {{ border: 1px solid {t['glass_border']}; border-radius: 10px; background: {t['input_bg']}; padding: 8px 10px; selection-background-color: {t['brand']}; selection-color: {t['on_brand']}; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border: 1px solid {t['brand']}; }}
QLineEdit#gsearch {{ background: {t['input_bg']}; border-radius: 13px; padding: 9px 14px; min-width: 300px; max-width: 380px; }}
QComboBox::drop-down {{ border: 0; width: 26px; }}
QComboBox QAbstractItemView {{ background: {t['dialog_bg']}; border: 1px solid {t['glass_border']}; selection-background-color: {t['brand']}; selection-color: {t['on_brand']}; outline: 0; }}
QTableWidget {{ background: transparent; border: 0; gridline-color: transparent; outline: 0; alternate-background-color: transparent; }}
QTableWidget::item {{ padding: 10px 12px; border-bottom: 1px solid {t['line2']}; }}
QTableWidget::item:hover {{ background: {t['btn_hover']}; }}
QTableWidget::item:selected {{ background: {t['brand_soft']}; color: {t['brand_ink']}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {t['ink3']}; border: 0; border-bottom: 1px solid {t['glass_border']}; padding: 10px 12px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.8px; }}
QListWidget {{ border: 0; background: transparent; outline: 0; }}
QListWidget::item {{ border: 1px solid {t['glass_border']}; border-radius: 10px; padding: 10px; margin-bottom: 6px; }}
QListWidget::item:selected {{ background: {t['brand_soft']}; border-color: {t['brand']}; color: {t['brand_ink']}; }}
QTextBrowser {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['glass_border']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t['ink3']}; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['glass_border']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QProgressBar {{ background: {t['line2']}; border: 0; border-radius: 3px; max-height: 6px; min-height: 6px; text-align: center; }}
QFrame#day {{ background: {t['glass']}; border: 1px solid {t['glass_border']}; border-radius: 10px; }}
QFrame#day[sel="true"] {{ border: 2px solid {t['brand']}; }}
QFrame#day[out="true"] {{ background: {t['glass2']}; }}
QFrame#day[dim="true"] {{ background: {t['glass2']}; border: 1px dashed {t['glass_border']}; }}
QCheckBox {{ spacing: 9px; padding: 3px 0; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {t['glass_border']}; border-radius: 5px; background: {t['input_bg']}; }}
QCheckBox::indicator:checked {{ background: {t['brand']}; border-color: {t['brand']}; }}
QFrame#toast {{ background: {t['dialog_bg']}; border: 1px solid {t['brand']}; border-radius: 12px; }}
QFrame#toast[err="true"] {{ background: {t['bad_soft']}; border-color: {t['st_stop']}; }}
QFrame#toast QLabel {{ color: {t['ink']}; font-weight: 500; }}
QDialog#palette {{ background: {t['dialog_bg']}; border: 1px solid {t['glass_border']}; border-radius: 16px; }}
QLineEdit#palette_edit {{ background: transparent; border: 0; border-bottom: 1px solid {t['glass_border']}; border-radius: 0; padding: 12px 8px; font-size: 15px; }}
QListWidget#palette_list::item {{ border: 0; border-radius: 10px; padding: 10px 12px; margin: 0 0 2px 0; color: {t['ink']}; }}
QListWidget#palette_list::item:selected {{ background: {t['nav_active']}; color: {t['brand_ink']}; }}
QPlainTextEdit#handovertext {{ font-family: Consolas,"Cascadia Mono",monospace; font-size: 12px; background: {t['input_bg']}; border-radius: 10px; padding: 12px; }}
"""


class GlassCard(QFrame):
    """Frosted surface. Only the live hero (property live=true) carries the thin mint corner edge."""

    def paintEvent(self, e):
        super().paintEvent(e)
        corner = T.get("corner")
        if not corner or not self.property("live"):
            return
        w, h = self.width(), self.height()
        if w < 56 or h < 56:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        glow, bright = QColor(T["corner_glow"]), QColor(corner)
        length, rad, inset = 20, 16, 1.2
        for sx, sy in ((1, 1), (-1, -1)):
            p.save()
            p.translate(inset if sx > 0 else w - inset, inset if sy > 0 else h - inset)
            p.scale(sx, sy)
            path = QPainterPath()
            path.moveTo(length, 0)
            path.lineTo(rad, 0)
            path.arcTo(QRectF(0, 0, rad * 2, rad * 2), 90, 90)
            path.lineTo(0, length)
            p.setPen(QPen(glow, 5))
            p.drawPath(path)
            p.setPen(QPen(bright, 1.4))
            p.drawPath(path)
            p.restore()


class AuroraRoot(QWidget):
    """Root canvas: obsidian gradient, two quiet mint glows and a faint ledger dot grid."""

    def paintEvent(self, e):
        super().paintEvent(e)
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            w, h = self.width(), self.height()
            span = max(w, h, 1)
            for cx, cy, rad, col in ((w, 0, int(span * 0.58), T["glow_a"]), (0, h, int(span * 0.46), T["glow_b"])):
                c, fade = QColor(col), QColor(col)
                fade.setAlpha(0)
                g = QRadialGradient(QPointF(cx, cy), rad)
                g.setColorAt(0.0, c)
                g.setColorAt(1.0, fade)
                p.fillRect(self.rect(), QBrush(g))
            dot = QColor(T["ink3"])
            dot.setAlpha(20)
            p.setPen(QPen(dot, 1))
            for x in range(40, w, 44):
                for y in range(40, h, 44):
                    p.drawPoint(x, y)
        except Exception:
            pass


class PulseStrip(QWidget):
    """One bar per machine, coloured by live status. Click a bar to open that machine's record."""

    picked = Signal(str)

    def __init__(self, machines=(), statuses=None, parent=None):
        super().__init__(parent)
        self.statuses = statuses or {}
        self.items = [(m["id"], self.statuses.get(m["id"], "Unknown"), m.get("reason", "")) for m in machines]
        self.hover = -1
        self.setMouseTracking(True)
        self.setFixedHeight(30)
        self.setMinimumWidth(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Live heartbeat · click a machine bar")

    def _geom(self):
        n = len(self.items)
        if n <= 0:
            return [], 0
        gap = 5
        bw = max(5.0, min(18.0, (self.width() - 4 - gap * (n - 1)) / n))
        total = n * bw + (n - 1) * gap
        start = max(2.0, (self.width() - total) / 2)
        return [(start + i * (bw + gap), bw) for i in range(n)], bw

    def reveal(self, pos):
        geoms, _ = self._geom()
        idx = -1
        for i, (x, bw) in enumerate(geoms):
            if x - 2 <= pos <= x + bw + 2:
                idx = i
                break
        if idx != self.hover:
            self.hover = idx
            self.update()
        if idx >= 0:
            mid, st, why = self.items[idx]
            tip = f"{mid} · {st}" + (f"\n{why}" if why else "")
            QToolTip.showText(self.mapToGlobal(QPointF(pos, 26).toPoint()), tip, self)
        else:
            QToolTip.hideText()

    def mouseMoveEvent(self, e):
        self.reveal(e.position().x())

    def leaveEvent(self, e):
        self.hover = -1
        QToolTip.hideText()
        self.update()

    def mousePressEvent(self, e):
        geoms, _ = self._geom()
        x = e.position().x()
        for i, (bx, bw) in enumerate(geoms):
            if bx <= x <= bx + bw:
                self.picked.emit(self.items[i][0])
                return

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        geoms, _ = self._geom()
        if not geoms:
            pen = QPen(QColor(T["line"]), 2)
            p.setPen(pen)
            p.setBrush(QBrush(QColor(T["line"])))
            p.drawRoundedRect(QRectF(0, 12, self.width(), 6), 3, 3)
            return
        h = 22
        y = (self.height() - h) / 2
        for i, ((x, bw), (mid, st, _)) in enumerate(zip(geoms, self.items)):
            col = QColor(ST.get(st, ST["Unknown"])[0])
            if st == "Unknown":
                col.setAlpha(110)
            if i == self.hover:
                col = QColor(ST.get(st, ST["Unknown"])[0])
                p.setPen(QPen(QColor(T["ink"]), 1.5))
                p.setBrush(QBrush(col))
                p.drawRoundedRect(QRectF(x - 1, y - 3, bw + 2, h + 6), 4, 4)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(col))
                p.drawRoundedRect(QRectF(x, y, bw, h), 3, 3)


class PaletteDialog(QDialog):
    """Command palette (Ctrl+K): jump to any page or run a quick action from the keyboard."""

    def __init__(self, parent, commands):
        super().__init__(parent)
        self.setObjectName("palette")
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setModal(True)
        self.resize(600, 430)
        self.commands = commands
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 14)
        v.setSpacing(8)
        self.edit = QLineEdit()
        self.edit.setObjectName("palette_edit")
        self.edit.setPlaceholderText("Type a page or action…  (Esc to close)")
        v.addWidget(self.edit)
        self.list = QListWidget()
        self.list.setObjectName("palette_list")
        v.addWidget(self.list, 1)
        self.edit.textChanged.connect(self.filter)
        self.edit.returnPressed.connect(self._run_current)
        self.list.itemActivated.connect(self._run)
        self.filter("")

    def visible_commands(self, text):
        words = text.strip().lower().split()
        if not words:
            return list(self.commands)
        return [c for c in self.commands if all(w in (c[0] + " " + c[1]).lower() for w in words)]

    def filter(self, text=""):
        self.list.clear()
        for title, group, ic, cb in self.visible_commands(text):
            it = QListWidgetItem(icon(ic, T["ink2"], 17), f"{title}    ·  {group}")
            it.setData(Qt.ItemDataRole.UserRole, cb)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _run_current(self):
        it = self.list.currentItem()
        if it is not None:
            self._run(it)

    def _run(self, item):
        cb = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if cb:
            QTimer.singleShot(0, cb)


# ───────────────────────── small widget helpers ─────────────────────────
def setprop(w, name, value):
    w.setProperty(name, value)
    w.style().unpolish(w)
    w.style().polish(w)


def lab(text="", cls=None, wrap=False, align=None):
    l = QLabel(text)
    if cls:
        l.setProperty("cls", cls)
    l.setWordWrap(wrap)
    l.setTextFormat(Qt.TextFormat.PlainText)
    if align:
        l.setAlignment(align)
    if cls in ("tag", "pill"):
        l.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return l


def btn(text="", ic=None, kind=None, cb=None, tip=None, color=None):
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    if ic:
        col = color or (T["on_brand"] if kind == "pri" else (T["ink2"] if kind in ("gh", "seg") else ("#EF4444" if kind == "dng" else T["ink"])))
        b.setIcon(icon(ic, col, 17))
        b.setIconSize(QSize(17, 17))
    if cb:
        b.clicked.connect(lambda _=False: cb())
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def iconbtn(ic, cb, kind="gh", tip=None, small=True, color=None):
    b = btn("", ic, kind, cb, tip, color)
    b.setFixedSize(32 if small else 38, 32 if small else 38)
    b.setStyleSheet("padding:0;min-height:0;min-width:0;")
    return b


SHORTCUTS = [
    ("Ctrl+K", "Command palette — jump to a page or run an action"),
    ("Ctrl+Shift+H", "Open shift overview and handover"),
    ("Ctrl+1 … Ctrl+0", "Switch between the ten pages"),
    ("Ctrl+F", "Search the knowledge base"),
    ("Ctrl+S", "Save the database"),
    ("Ctrl+Shift+L", "Switch Glass Ledger / Pearl theme"),
    ("F1", "Show this shortcut list"),
]


class CardLayout(QVBoxLayout):
    """Vertical layout that keeps content packed at the top: any extra height goes to a hidden spacer,
    so rows never spread apart when a neighbouring card is taller."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.insertStretch(0, 0)

    def _at(self):
        return max(self.count() - 1, 0)

    def addWidget(self, w, *a):
        self.insertWidget(self._at(), w, *a)

    def addLayout(self, l, *a):
        self.insertLayout(self._at(), l, *a)

    def addStretch(self, n=0):
        self.insertStretch(self._at(), n)

    def addSpacing(self, n):
        self.insertSpacing(self._at(), n)


def card(spacing=12, margins=(20, 18, 20, 20), flat=False, fill=False):
    f = GlassCard()
    f.setObjectName("cardflat" if flat else "card")
    lay = QVBoxLayout(f) if fill else CardLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def card_header(lay, title, sub="", right=None):
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(lab(title, "h3"))
    if sub:
        col.addWidget(lab(sub, "faint"))
    row.addLayout(col)
    row.addStretch(1)
    if right is not None:
        row.addWidget(right)
    lay.addLayout(row)


def bubble(name, color, bg, size=40, isz=20):
    l = QLabel()
    l.setFixedSize(size, size)
    l.setAlignment(Qt.AlignmentFlag.AlignCenter)
    l.setPixmap(pix(name, color, isz))
    l.setStyleSheet(f"background:{bg};border-radius:{size // 3}px;")
    return l


def chip(status):
    c = ST.get(status, ST["Unknown"])[0]
    softk = ST.get(status, ST["Unknown"])[2]
    l = QLabel("●  " + status)
    l.setStyleSheet(f"background:{T[softk]};color:{status_ink(status)};border-radius:11px;padding:3px 10px;font-weight:600;font-size:12px;")
    l.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return l


def field(text, widget):
    box = QVBoxLayout()
    box.setSpacing(5)
    l = lab(text.upper(), "faint")
    l.setStyleSheet(f"font-weight:700;font-size:10.5px;color:{T['ink2']};")
    box.addWidget(l)
    box.addWidget(widget)
    return box


class ClickFrame(QFrame):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class SidebarRowButton(QAbstractButton):
    """Flat navigation row: icon + label, optional count/meta pill, rounded active state and a compact icon-only mode."""

    def __init__(self, icon_name, label, meta="", height=40, parent=None):
        super().__init__(parent)
        self._icon = icon_name
        self._label = label
        self._meta = meta
        self._tip = ""
        self._badge = 0
        self._active = False
        self._collapsed = False
        self._hover = False
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAccessibleName(label)
        self._sync_tip()

    def _sync_tip(self):
        self.setToolTip(self._tip or self._label)

    def set_label(self, text):
        self._label = text
        self.setAccessibleName(text)
        self._sync_tip()
        self.updateGeometry()
        self.update()

    def set_tooltip(self, text):
        self._tip = text
        self._sync_tip()

    def set_icon_name(self, name):
        self._icon = name
        self.update()

    def set_meta(self, text):
        self._meta = text
        self.update()

    def set_badge(self, count):
        count = max(0, int(count or 0))
        if count != self._badge:
            self._badge = count
            self.update()

    def set_active(self, on):
        on = bool(on)
        if on != self._active:
            self._active = on
            self.update()

    def set_collapsed(self, on):
        on = bool(on)
        if on != self._collapsed:
            self._collapsed = on
            self.updateGeometry()
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self):
        return QSize(64 if self._collapsed else 220, self.height())

    def paintEvent(self, event):
        if not T:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        if self._active:
            p.setPen(QPen(QColor(T["side_line"]), 1))
            p.setBrush(QColor(T["side_active"]))
            p.drawRoundedRect(rect, 10, 10)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T["side_hover"]))
            p.drawRoundedRect(rect, 10, 10)
        if self._active:
            bar = QRectF((w - 14) / 2, h - 6.5, 14, 3) if self._collapsed else QRectF(5, (h - 16) / 2, 3, 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T["side_accent"]))
            p.drawRoundedRect(bar, 1.5, 1.5)
        icon_size = 20
        icon_y = (h - icon_size) / 2
        icon_x = (w - icon_size) / 2 if self._collapsed else 18
        ink = T["side_accent"] if self._active else ("#FFFFFF" if self._hover else T["side_ink"])
        p.drawPixmap(int(round(icon_x)), int(round(icon_y)), pix(self._icon, ink, icon_size, 1.8))
        if not self._collapsed and self._label:
            font = QFont(self.font())
            font.setPixelSize(13)
            font.setWeight(QFont.Weight.DemiBold if self._active else QFont.Weight.Medium)
            p.setFont(font)
            fm = QFontMetrics(font)
            reserve = 10.0
            if self._badge > 0:
                bt = str(self._badge)
                bw = max(22.0, fm.horizontalAdvance(bt) + 14.0)
                br = QRectF(w - 12 - bw, (h - 18) / 2, bw, 18)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(T["side_badge_bg"]))
                p.drawRoundedRect(br, 9, 9)
                p.setPen(QColor(T["side_badge"]))
                p.drawText(br, int(Qt.AlignmentFlag.AlignCenter), bt)
                reserve = bw + 8
            elif self._meta:
                mw = max(24.0, fm.horizontalAdvance(self._meta) + 12.0)
                mr = QRectF(w - 12 - mw, (h - 18) / 2, mw, 18)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(T["side_kbd_bg"]))
                p.drawRoundedRect(mr, 7, 7)
                mf = QFont(font)
                mf.setPixelSize(10)
                mf.setWeight(QFont.Weight.DemiBold)
                p.setFont(mf)
                p.setPen(QColor(T["side_muted"]))
                p.drawText(mr, int(Qt.AlignmentFlag.AlignCenter), self._meta)
                reserve = mw + 8
            p.setFont(font)
            tw = max(12.0, w - 48 - reserve)
            text = fm.elidedText(self._label, Qt.TextElideMode.ElideRight, int(tw))
            p.setPen(QColor("#FFFFFF" if self._active else T["side_ink"]))
            p.drawText(QRectF(48, 0, tw, h), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)
        if self._collapsed and self._badge > 0:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T["side_badge"]))
            p.drawEllipse(QPointF(icon_x + icon_size - 2, icon_y + 2), 3.4, 3.4)
        if self.hasFocus():
            p.setPen(QPen(QColor(T["side_accent"]), 1.3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 8, 8)


def row_item(ic, ic_color, ic_bg, title, sub, trailing=None, cb=None):
    f = ClickFrame()
    f.setCursor(Qt.CursorShape.PointingHandCursor)
    f.setStyleSheet(f"ClickFrame{{border-radius:12px;}} ClickFrame:hover{{background:{T['surface2']};}}")
    h = QHBoxLayout(f)
    h.setContentsMargins(10, 8, 10, 8)
    h.setSpacing(12)
    h.addWidget(bubble(ic, ic_color, ic_bg, 36, 19))
    col = QVBoxLayout()
    col.setSpacing(1)
    t = lab(title)
    t.setStyleSheet("font-weight:600;")
    col.addWidget(t)
    col.addWidget(lab(sub, "faint"))
    h.addLayout(col, 1)
    if trailing is not None:
        h.addWidget(trailing)
    ch = QLabel()
    ch.setPixmap(pix("right", T["ink3"], 16))
    h.addWidget(ch)
    if cb:
        f.clicked.connect(cb)
    return f


def clear_layout(lay):
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w:
            w.deleteLater()
        elif it.layout():
            clear_layout(it.layout())


class Page(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def reset(self):
        body = QWidget()
        body.setObjectName("pagebody")
        outer = QHBoxLayout(body)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        inner = QWidget()
        inner.setObjectName("pageinner")
        inner.setMaximumWidth(1560)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(32, 28, 36, 44)
        lay.setSpacing(18)
        outer.addStretch(1)
        outer.addWidget(inner, 1000)
        outer.addStretch(1)
        self.setWidget(body)
        return lay


def page_header(lay, title, subtitle, widgets=()):
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(3)
    col.addWidget(lab("SENTRYX · OPERATIONS", "eyebrow"))
    col.addWidget(lab(title, "h1"))
    col.addWidget(lab(subtitle, "muted"))
    row.addLayout(col, 1)
    for w in widgets:
        row.addWidget(w, 0, Qt.AlignmentFlag.AlignBottom)
    lay.addLayout(row)


def segment(options, current, cb):
    f = QFrame()
    f.setObjectName("seg")
    h = QHBoxLayout(f)
    h.setContentsMargins(3, 3, 3, 3)
    h.setSpacing(2)
    for key, text, ic in options:
        b = btn(text, ic, "seg", (lambda k=key: cb(k)))
        setprop(b, "on", "true" if key == current else "false")
        h.addWidget(b)
    return f


class Donut(QWidget):
    def __init__(self, counts, total):
        super().__init__()
        self.counts, self.total = counts, total
        self.setFixedSize(176, 176)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(17, 17, 142, 142)
        pen = QPen(QColor(T["line2"]), 14)
        p.setPen(pen)
        p.drawEllipse(r)
        start = 90 * 16
        for k in ORDER:
            v = self.counts.get(k, 0)
            if not v or not self.total:
                continue
            span = int(-360 * 16 * v / self.total)
            pen = QPen(QColor(ST[k][0]), 14)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            p.setPen(pen)
            p.drawArc(r, start, span)
            start += span
        p.setPen(QColor(T["ink"]))
        f = QFont(self.font())
        f.setPointSize(24)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 62, 176, 36), Qt.AlignmentFlag.AlignCenter, str(self.total))
        f.setPointSize(8)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(T["ink3"]))
        p.drawText(QRectF(0, 98, 176, 18), Qt.AlignmentFlag.AlignCenter, "MACHINES")
        p.end()


class Sparkline(QWidget):
    """Tiny trend line for an EWS storage monitor's recorded samples."""

    def __init__(self, values, color):
        super().__init__()
        self.values, self.color = list(values), color
        self.setFixedHeight(34)
        self.setMinimumWidth(110)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        vs = self.values
        w, h = self.width(), self.height()
        if len(vs) < 2:
            p.setPen(QColor(T["ink3"]))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "collecting samples…")
            p.end()
            return
        lo, hi = min(vs), max(vs)
        span = (hi - lo) or 1.0
        pts = [QPointF(2 + i * (w - 4) / (len(vs) - 1), h - 4 - (v - lo) / span * (h - 10)) for i, v in enumerate(vs)]
        pen = QPen(QColor(self.color), 2)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(QPolygonF(pts))
        p.setBrush(QColor(self.color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(pts[-1], 3, 3)
        p.end()


# ───────────────────────── floor planner graphics ─────────────────────────
SCENE_W, SCENE_H = 1400, 760


class FloorItemMixin:
    def _init_item(self, owner, kind, ident, model):
        self.owner, self.kind, self.ident, self.model = owner, kind, ident, model
        self._press = None
        self.setPos(model["x"] * SCENE_W, model["y"] * SCENE_H)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        if owner.floor["edit"]:
            self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            x = max(0.04 * SCENE_W, min(0.96 * SCENE_W, value.x()))
            y = max(0.07 * SCENE_H, min(0.95 * SCENE_H, value.y()))
            return QPointF(x, y)
        return super().itemChange(change, value)

    def mousePressEvent(self, e):
        self._press = e.scenePos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        moved = self._press is not None and (e.scenePos() - self._press).manhattanLength() > 5
        self._press = None
        if moved and self.owner.floor["edit"]:
            self.model["x"], self.model["y"] = self.pos().x() / SCENE_W, self.pos().y() / SCENE_H
            self.owner.layout_dirty = True
            self.owner.refresh_chrome()
        elif not moved:
            QTimer.singleShot(0, lambda: self.owner.floor_click(self.kind, self.ident))


class MachineItem(FloorItemMixin, QGraphicsItem):
    def __init__(self, owner, m):
        QGraphicsItem.__init__(self)
        self._init_item(owner, "machine", m["id"], m)
        self.status = owner.dstat(m["id"])
        self.mode = owner.floor["mode"]
        self.selected_ = owner.floor["sel"] == m["id"]
        flt = owner.floor["filter"]
        self.setOpacity(0.25 if flt and flt != self.status else 1.0)
        self.setToolTip(f"{m['name']}  ·  {self.status}")

    def _size(self):
        z = self.owner.floor_scale_hint
        return (104, 86) if self.mode == "visual" else (96, 54)

    def boundingRect(self):
        w, h = self._size()
        return QRectF(-w / 2 - 8, -h / 2 - 8, w + 16, h + 16)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self._size()
        c = QColor(ST[self.status][0])
        r = QRectF(-w / 2, -h / 2, w, h)
        if self.selected_:
            glow = QColor(T["brand"])
            glow.setAlpha(70)
            p.setPen(QPen(glow, 8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 16, 16)
        p.setBrush(QColor(T["surface"]))
        if self.mode == "visual":
            p.setPen(QPen(c, 2.2))
            p.drawRoundedRect(r, 14, 14)
            f = QFont("Segoe UI Symbol", 20)
            p.setFont(f)
            p.setPen(c)
            p.drawText(QRectF(r.x(), r.y() + 8, w, 32), Qt.AlignmentFlag.AlignCenter, self.model.get("symbol", "▣"))
            f = QFont(self.owner.font())
            f.setPointSize(9)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(T["ink"]))
            p.drawText(QRectF(r.x(), r.y() + 42, w, 18), Qt.AlignmentFlag.AlignCenter, str(self.model["name"]))
            f.setBold(False)
            f.setPointSize(7)
            p.setFont(f)
            p.setPen(QColor(T["ink3"]))
            p.drawText(QRectF(r.x(), r.y() + 60, w, 16), Qt.AlignmentFlag.AlignCenter, self.status)
        else:
            p.setPen(QPen(QColor(T["line"]), 1.2))
            p.drawRoundedRect(r, 10, 10)
            path = QPainterPath()
            path.addRoundedRect(QRectF(r.x(), r.y(), 8, h), 4, 4)
            p.fillPath(path, c)
            p.setFont(QFont("Segoe UI Symbol", 14))
            p.setPen(c)
            p.drawText(QRectF(r.x() + 14, r.y(), 28, h), Qt.AlignmentFlag.AlignCenter, self.model.get("symbol", "▣"))
            f = QFont(self.owner.font())
            f.setPointSize(8)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(T["ink"]))
            p.drawText(QRectF(r.x() + 44, r.y(), w - 48, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, str(self.model["name"]))
        p.setPen(QPen(QColor(T["surface"]), 2))
        p.setBrush(c)
        p.drawEllipse(QPointF(r.right() - 4, r.top() + 4), 6, 6)


class ShapeItem(FloorItemMixin, QGraphicsItem):
    def __init__(self, owner, s):
        QGraphicsItem.__init__(self)
        self._init_item(owner, "shape", s["id"], s)
        self.setZValue(-1)

    def _size(self):
        t = self.model["type"]
        if t == "zone":
            return 200, 90
        if t == "wall":
            return 190, 14
        return 150, 28

    def boundingRect(self):
        w, h = self._size()
        return QRectF(-w / 2 - 4, -h / 2 - 22, w + 8, h + 30)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self._size()
        r = QRectF(-w / 2, -h / 2, w, h)
        t, label = self.model["type"], str(self.model.get("label", ""))
        f = QFont(self.owner.font())
        if t == "zone":
            pen = QPen(QColor(T["ink3"]), 2, Qt.PenStyle.DashLine)
            p.setPen(pen)
            fill = QColor(T["brand"])
            fill.setAlpha(18)
            p.setBrush(fill)
            p.drawRoundedRect(r, 14, 14)
            f.setPointSize(10)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(T["ink2"]))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value, label)
        elif t == "wall":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(T["ink"]))
            p.drawRoundedRect(r, 6, 6)
            if label:
                f.setPointSize(8)
                p.setFont(f)
                p.setPen(QColor(T["ink3"]))
                p.drawText(QRectF(r.x(), r.y() - 20, w, 16), Qt.AlignmentFlag.AlignLeft, label)
        else:
            f.setPointSize(12)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(T["ink"]))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)


class FloorView(QGraphicsView):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"border:1px solid {T['line']};border-radius:16px;")
        self.setScene(QGraphicsScene(0, 0, SCENE_W, SCENE_H))
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)

    def drawBackground(self, p, rect):
        p.fillRect(rect, QColor(T["surface"]))
        p.setPen(QPen(QColor(T["line"]), 2))
        step = 40 if rect.width() * rect.height() < 4_000_000 else 160      # never draw tens of thousands of dots
        x0, y0 = int(rect.left() // step) * step, int(rect.top() // step) * step
        pts = [QPointF(x, y) for x in range(x0, int(rect.right()) + step, step) for y in range(y0, int(rect.bottom()) + step, step)]
        p.drawPoints(pts)
        f = QFont(self.owner.font())
        f.setPointSize(8)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(T["ink3"]))
        p.drawText(QRectF(16, 10, 400, 20), "PRODUCTION FLOOR  ·  CUSTOM LAYOUT")

    def fit(self):
        self.resetTransform()
        vw, vh = max(self.viewport().width(), 100), max(self.viewport().height(), 100)
        s = min(vw / SCENE_W, vh / SCENE_H) * self.owner.floor["zoom"]
        self.scale(s, s)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()


# ───────────────────────── telemetry chart ─────────────────────────
class HourChart(QWidget):
    """24 bars: average machines running per hour (orange) with machines-down stacked on top (red)."""

    def __init__(self, hours, peak_hour):
        super().__init__()
        self.hours, self.peak = hours, peak_hour
        self.setMinimumHeight(250)
        self.setMouseTracking(True)
        self.geo = (40, 12, 14, 32)

    def _slot(self, x):
        l, r, t, b = self.geo
        bw = (self.width() - l - r) / 24
        i = int((x - l) // bw) if bw > 0 else -1
        return i if 0 <= i < 24 else None

    def mouseMoveEvent(self, e):
        i = self._slot(e.position().x())
        if i is None:
            QToolTip.hideText()
            return
        h = self.hours[i]
        if not h["samples"]:
            txt = f"{i:02d}:00 – no data"
        else:
            txt = (f"{i:02d}:00–{(i + 1) % 24:02d}:00\nRunning (avg): {h['run']:.1f} of {h['n']}\nDown (avg): {h['down']:.1f}\n"
                   f"Utilisation: {h['util']}%\nStop events: {h['stops']}")
        QToolTip.showText(e.globalPosition().toPoint(), txt, self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        l, r, t, b = self.geo
        W, H = self.width(), self.height()
        cw, ch = W - l - r, H - t - b
        n = max([h["n"] for h in self.hours] + [1])
        f = QFont(self.font())
        f.setPointSize(8)
        p.setFont(f)
        for i in range(5):
            y = t + ch * (1 - i / 4)
            p.setPen(QPen(QColor(T["line2"]), 1))
            p.drawLine(QPointF(l, y), QPointF(W - r, y))
            p.setPen(QColor(T["ink3"]))
            p.drawText(QRectF(0, y - 8, l - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(round(n * i / 4)))
        bw = cw / 24
        label_step = max(1, len(self.hours) // 8)
        for h in self.hours:
            x = l + h["hour"] * bw + bw * 0.16
            w = bw * 0.68
            if h["samples"]:
                rh, dh = ch * h["run"] / n, ch * h["down"] / n
                is_peak = h["hour"] == self.peak
                c = QColor(T["brand"])
                if not is_peak:
                    c.setAlpha(150)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(c)
                p.drawRoundedRect(QRectF(x, t + ch - rh, w, max(rh, 2)), 4, 4)
                if dh > 0:
                    red = QColor("#EF4444")
                    red.setAlpha(190)
                    p.setBrush(red)
                    p.drawRoundedRect(QRectF(x, t + ch - rh - dh, w, dh), 4, 4)
                if is_peak:
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(T["ink"]), 2))
                    p.drawRoundedRect(QRectF(x - 1, t + ch - rh - dh - 1, w + 2, rh + dh + 2), 5, 5)
            else:
                p.setPen(QPen(QColor(T["line"]), 2))
                p.drawLine(QPointF(x + w * 0.2, t + ch - 1), QPointF(x + w * 0.8, t + ch - 1))
            if h["hour"] % label_step == 0:
                p.setPen(QColor(T["ink3"]))
                p.drawText(QRectF(x - 10, t + ch + 8, w + 20, 16), Qt.AlignmentFlag.AlignCenter, f"{h['hour']:02d}")
        p.end()


# ───────────────────────── flow-chart designer ─────────────────────────
FLOW_W, FLOW_QH, FLOW_OH = 244, 100, 88


class FlowPortItem(QGraphicsEllipseItem):
    def __init__(self, node, kind):
        super().__init__(-9, -9, 18, 18, node)
        self.node, self.kind = node, kind
        self.setPos(-60 if kind == "yes" else 60, FLOW_QH / 2)
        self.setBrush(QBrush(QColor("#10B981" if kind == "yes" else "#EF4444")))
        self.setPen(QPen(QColor(T["surface"]), 2.5))
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip(f"Drag from here onto another node to set the {kind.upper()} path")
        self.setZValue(3)


class FlowNodeItem(QGraphicsItem):
    def __init__(self, ed, nid):
        super().__init__()
        self.ed, self.nid = ed, nid
        n = self.node
        self.setPos(float(n.get("x", 0)), float(n.get("y", 0)))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.ports = {"yes": FlowPortItem(self, "yes"), "no": FlowPortItem(self, "no")}
        self.sync()

    @property
    def node(self):
        return self.ed.graph["nodes"][self.nid]

    def height(self):
        return FLOW_QH if self.node["type"] == "question" else FLOW_OH

    def sync(self):
        q = self.node["type"] == "question"
        for k, p in self.ports.items():
            p.setVisible(q)
            p.setPos(-60 if k == "yes" else 60, self.height() / 2)
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self):
        h = self.height()
        return QRectF(-FLOW_W / 2 - 10, -h / 2 - 28, FLOW_W + 20, h + 66)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.node["x"], self.node["y"] = value.x(), value.y()
            self.ed.on_node_moved()
        return super().itemChange(change, value)

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        n = self.node
        q = n["type"] == "question"
        h = self.height()
        r = QRectF(-FLOW_W / 2, -h / 2, FLOW_W, h)
        accent = QColor(T["brand"] if q else "#10B981")
        sel = self.isSelected()
        if sel:
            glow = QColor(accent)
            glow.setAlpha(60)
            p.setPen(QPen(glow, 10))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, 16, 16)
        p.setBrush(QColor(T["surface"]))
        p.setPen(QPen(accent if not sel else QColor(T["ink"]), 2.2 if not sel else 2.6))
        p.drawRoundedRect(r, 14, 14)
        badge = QRectF(r.x() + 12, r.y() + 12, 28, 28)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawRoundedRect(badge, 9, 9)
        f = QFont(self.ed.owner.font())
        f.setPointSize(11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#0A0A0A"))
        p.drawText(badge, Qt.AlignmentFlag.AlignCenter, "?" if q else "✓")
        f.setPointSize(9)
        p.setFont(f)
        p.setPen(QColor(T["ink"]))
        txt = n.get("text") or ("(empty question)" if q else "(empty outcome)")
        if len(txt) > 86:
            txt = txt[:85] + "…"
        flags = Qt.AlignmentFlag.AlignLeft.value | Qt.AlignmentFlag.AlignVCenter.value | Qt.TextFlag.TextWordWrap.value
        p.drawText(QRectF(r.x() + 50, r.y() + 8, FLOW_W - 62, h - 16 - (10 if q else 0)), flags, txt)
        if self.nid == self.ed.graph.get("start"):
            tag = QRectF(r.x() + 2, r.y() - 22, 52, 17)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#10B981"))
            p.drawRoundedRect(tag, 8, 8)
            f.setPointSize(7)
            p.setFont(f)
            p.setPen(QColor("#04130D"))
            p.drawText(tag, Qt.AlignmentFlag.AlignCenter, "START")
        if q:
            f.setPointSize(7)
            p.setFont(f)
            p.setPen(QColor("#10B981"))
            p.drawText(QRectF(-60 - 22, h / 2 + 11, 44, 14), Qt.AlignmentFlag.AlignCenter, "YES")
            p.setPen(QColor("#EF4444"))
            p.drawText(QRectF(60 - 22, h / 2 + 11, 44, 14), Qt.AlignmentFlag.AlignCenter, "NO")


class FlowScene(QGraphicsScene):
    def __init__(self, ed):
        super().__init__()
        self.ed = ed
        self.conn = None
        self.temp = None

    def _pick(self, pos):
        for it in self.items(pos):
            if isinstance(it, (FlowPortItem, FlowNodeItem)):
                return it
        return None

    def _temp_path(self, pos):
        node, kind = self.conn
        src = self.ed.node_items[node].ports[kind].scenePos()
        path = QPainterPath(src)
        path.cubicTo(QPointF(src.x(), src.y() + 70), QPointF(pos.x(), pos.y() - 70), pos)
        self.temp.setPath(path)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            it = self._pick(e.scenePos())
            if isinstance(it, FlowPortItem):
                self.conn = (it.node.nid, it.kind)
                self.temp = QGraphicsPathItem()
                self.temp.setPen(QPen(QColor("#10B981" if it.kind == "yes" else "#EF4444"), 2.6, Qt.PenStyle.DashLine))
                self.temp.setZValue(5)
                self.addItem(self.temp)
                self._temp_path(e.scenePos())
                e.accept()
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.conn:
            self._temp_path(e.scenePos())
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.conn:
            src, kind = self.conn
            tgt = self._pick(e.scenePos())
            tn = tgt if isinstance(tgt, FlowNodeItem) else (tgt.node if isinstance(tgt, FlowPortItem) else None)
            self.conn = None
            if self.temp is not None:
                self.removeItem(self.temp)
                self.temp = None
            if tn is not None and tn.nid != src:
                self.ed.set_link(src, kind, tn.nid)
            e.accept()
            return
        super().mouseReleaseEvent(e)


class FlowView(QGraphicsView):
    def __init__(self, scene, ed):
        super().__init__(scene)
        self.ed = ed
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"border:1px solid {T['line']};border-radius:16px;")
        self.setMinimumHeight(560)

    def drawBackground(self, p, rect):
        p.fillRect(rect, QColor(T["surface"]))
        p.setPen(QPen(QColor(T["line"]), 2))
        step = 40 if rect.width() * rect.height() < 4_000_000 else 160      # never draw tens of thousands of dots
        x0, y0 = int(rect.left() // step) * step, int(rect.top() // step) * step
        p.drawPoints([QPointF(x, y) for x in range(x0, int(rect.right()) + step, step) for y in range(y0, int(rect.bottom()) + step, step)])

    def wheelEvent(self, e):
        s = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        cur = self.transform().m11()
        if 0.25 < cur * s < 2.5:
            self.scale(s, s)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and not e.isAutoRepeat():
            self.ed.delete_selected()
            return
        super().keyPressEvent(e)

    def fit_all(self):
        rect = self.scene().itemsBoundingRect()
        if rect.isEmpty():
            return
        self.fitInView(rect.adjusted(-90, -70, 90, 90), Qt.AspectRatioMode.KeepAspectRatio)
        s = self.transform().m11()
        if s > 1.05:
            self.scale(1.05 / s, 1.05 / s)


class FlowEditor(QWidget):
    """Visual process-flow editor. Works directly on owner.flow_state['graph'] so a rebuild never loses edits."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.graph = owner.flow_state["graph"]
        self.node_items, self.edge_items = {}, []
        self.sel = None
        self._building = False
        self.scene = FlowScene(self)
        self.scene.setSceneRect(-2600, -900, 5200, 3400)
        self.view = FlowView(self.scene, self)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(btn("Question", "plus", "sm", lambda: self.add_node("question"), color=T["brand"]))
        bar.addWidget(btn("Outcome", "plus", "sm", lambda: self.add_node("outcome"), color="#10B981"))
        bar.addWidget(btn("Auto-arrange", "wand", "sm", self.auto_arrange))
        bar.addWidget(btn("Fit to screen", "fit", "sm", self.view.fit_all))
        bar.addWidget(btn("Delete selected", "trash", "sm", self.delete_selected))
        bar.addStretch(1)
        bar.addWidget(lab("Drag nodes · drag a green YES / red NO dot onto another node to connect · scroll to zoom · drag empty space to pan", "faint"))
        root.addLayout(bar)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(self.view, 1)
        self.insp_card, self.insp = card(10, (20, 18, 20, 18), fill=True)
        self.insp_card.setFixedWidth(350)
        row.addWidget(self.insp_card)
        root.addLayout(row, 1)
        self.rebuild()
        self.scene.selectionChanged.connect(self.on_select)
        QTimer.singleShot(60, self.view.fit_all)

    # ── model → scene ──
    def rebuild(self):
        self._building = True
        self.scene.clear()
        self.node_items, self.edge_items = {}, []
        for nid in self.graph["nodes"]:
            it = FlowNodeItem(self, nid)
            self.scene.addItem(it)
            self.node_items[nid] = it
        self.redraw_edges()
        self._building = False
        self.build_inspector()

    def redraw_edges(self):
        for it in self.edge_items:
            if it.scene() is not None:
                self.scene.removeItem(it)
        self.edge_items = []
        for nid, ni in self.node_items.items():
            node = self.graph["nodes"][nid]
            if node["type"] != "question":
                continue
            for kind in ("yes", "no"):
                tid = node.get(kind)
                ti = self.node_items.get(tid)
                if ti is None:
                    continue
                p0 = ni.ports[kind].scenePos()
                p1 = ti.mapToScene(QPointF(0, -ti.height() / 2))
                dy = max(70.0, abs(p1.y() - p0.y()) * 0.5)
                c1, c2 = QPointF(p0.x(), p0.y() + dy), QPointF(p1.x(), p1.y() - dy)
                path = QPainterPath(p0)
                path.cubicTo(c1, c2, p1)
                col = QColor("#10B981" if kind == "yes" else "#EF4444")
                curve = QGraphicsPathItem(path)
                curve.setPen(QPen(col, 2.6))
                curve.setZValue(-1)
                curve.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.scene.addItem(curve)
                ang = math.atan2(p1.y() - c2.y(), p1.x() - c2.x())
                a1 = QPointF(p1.x() - 13 * math.cos(ang - 0.42), p1.y() - 13 * math.sin(ang - 0.42))
                a2 = QPointF(p1.x() - 13 * math.cos(ang + 0.42), p1.y() - 13 * math.sin(ang + 0.42))
                head = QGraphicsPolygonItem(QPolygonF([p1, a1, a2]))
                head.setBrush(QBrush(col))
                head.setPen(QPen(Qt.PenStyle.NoPen))
                head.setZValue(-1)
                head.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.scene.addItem(head)
                self.edge_items += [curve, head]

    def mark_dirty(self):
        self.owner.flow_state["dirty"] = True

    def on_node_moved(self):
        if not self._building:
            self.mark_dirty()
            self.redraw_edges()

    def label_of(self, nid):
        n = self.graph["nodes"][nid]
        t = (n.get("text") or "(empty)").replace("\n", " ")
        t = t[:38] + "…" if len(t) > 38 else t
        idx = list(self.graph["nodes"]).index(nid) + 1
        return f"{idx}. {'Q' if n['type'] == 'question' else '✓'}  {t}"

    # ── editing operations ──
    def add_node(self, kind):
        nodes = self.graph["nodes"]
        k = 1
        while f"{'n' if kind == 'question' else 'o'}{k}" in nodes:
            k += 1
        nid = f"{'n' if kind == 'question' else 'o'}{k}"
        c = self.view.mapToScene(self.view.viewport().rect().center())
        nodes[nid] = {"type": kind, "text": "New question?" if kind == "question" else "New outcome", "guidance": "",
                      "x": c.x() + 20 * len(nodes) % 120, "y": c.y() + 20 * len(nodes) % 120}
        if kind == "question":
            nodes[nid]["yes"] = nodes[nid]["no"] = None
        if not self.graph.get("start") or self.graph["start"] not in nodes:
            self.graph["start"] = nid
        self.mark_dirty()
        self.rebuild()
        self.node_items[nid].setSelected(True)

    def delete_selected(self):
        if not self.sel or self.sel not in self.graph["nodes"]:
            return
        nid = self.sel
        if len(self.graph["nodes"]) <= 1:
            self.owner.toast("A flow needs at least one node.", True)
            return
        self.graph["nodes"].pop(nid)
        for n in self.graph["nodes"].values():
            for k in ("yes", "no"):
                if n.get(k) == nid:
                    n[k] = None
        if self.graph.get("start") == nid:
            self.graph["start"] = next((i for i, n in self.graph["nodes"].items() if n["type"] == "question"), next(iter(self.graph["nodes"])))
        self.sel = None
        self.mark_dirty()
        self.rebuild()

    def set_link(self, src, kind, tgt):
        self.graph["nodes"][src][kind] = tgt
        self.mark_dirty()
        self.redraw_edges()
        if self.sel == src:
            self.build_inspector()

    def set_start(self, nid):
        self.graph["start"] = nid
        self.mark_dirty()
        for it in self.node_items.values():
            it.update()
        self.build_inspector()

    def auto_arrange(self):
        auto_layout(self.graph)
        self._building = True
        for nid, it in self.node_items.items():
            n = self.graph["nodes"][nid]
            it.setPos(n["x"], n["y"])
        self._building = False
        self.mark_dirty()
        self.redraw_edges()
        self.view.fit_all()

    # ── inspector ──
    def on_select(self):
        if self._building:
            return
        try:
            items = [i for i in self.scene.selectedItems() if isinstance(i, FlowNodeItem)]
        except RuntimeError:
            return
        self.sel = items[0].nid if items else None
        self.build_inspector()

    def build_inspector(self):
        clear_layout(self.insp)
        v = self.insp
        nodes = self.graph["nodes"]
        if not self.sel or self.sel not in nodes:
            v.addWidget(lab("Flow chart", "h3"))
            v.addWidget(lab("Click a node to edit its text, guidance and where YES / NO lead.", "muted", True))
            for t in ("1.  Add a Question or Outcome with the buttons above.",
                      "2.  Drag the green YES and red NO dots onto the next node.",
                      "3.  Outcomes are the end of a path — put the fix in the guidance.",
                      "4.  Mark one question as START, then press Save flow."):
                v.addWidget(lab(t, "faint", True))
            v.addStretch(1)
            return
        n, nid = nodes[self.sel], self.sel
        item = self.node_items[nid]
        v.addWidget(lab("Edit node", "h3"))
        tc = QComboBox()
        tc.addItem("Question  (YES / NO)", "question")
        tc.addItem("Outcome  (end of path)", "outcome")
        tc.setCurrentIndex(0 if n["type"] == "question" else 1)
        v.addLayout(field("Node type", tc))
        te = QTextEdit()
        te.setPlainText(n.get("text", ""))
        te.setFixedHeight(84)
        v.addLayout(field("Question" if n["type"] == "question" else "Result title", te))
        ge = QTextEdit()
        ge.setPlainText(n.get("guidance", ""))
        ge.setFixedHeight(110)
        v.addLayout(field("Guidance / instructions", ge))

        def on_text():
            n["text"] = te.toPlainText()[:300]
            item.update()
            self.mark_dirty()

        def on_guid():
            n["guidance"] = ge.toPlainText()[:2000]
            self.mark_dirty()

        def on_type(_):
            n["type"] = tc.currentData()
            if n["type"] == "question":
                n.setdefault("yes", None)
                n.setdefault("no", None)
            item.sync()
            self.mark_dirty()
            self.redraw_edges()
            QTimer.singleShot(0, self.build_inspector)
        te.textChanged.connect(on_text)
        ge.textChanged.connect(on_guid)
        tc.currentIndexChanged.connect(on_type)
        if n["type"] == "question":
            for kind, caption in (("yes", "If YES, go to"), ("no", "If NO, go to")):
                cb = QComboBox()
                cb.addItem("— end of checklist —", None)
                cur = 0
                for i, other in enumerate([o for o in nodes if o != nid]):
                    cb.addItem(self.label_of(other), other)
                    if n.get(kind) == other:
                        cur = i + 1
                cb.setCurrentIndex(cur)
                cb.currentIndexChanged.connect(lambda _=0, kd=kind, c=cb: self.set_link(nid, kd, c.currentData()))
                v.addLayout(field(caption, cb))
        row = QHBoxLayout()
        if self.graph.get("start") != nid and n["type"] == "question":
            row.addWidget(btn("Make START", "play", "sm", lambda: self.set_start(nid)))
        row.addWidget(btn("Delete", "trash", "dng", self.delete_selected))
        row.addStretch(1)
        v.addLayout(row)
        v.addStretch(1)


# ───────────────────────── main window ─────────────────────────
class MainWindow(QMainWindow):
    NAV = [("dashboard", "Dashboard", "dashboard"), ("registry", "Machine Registry", "cpu"),
           ("wizard", "Troubleshooting", "route"), ("knowledge", "Knowledge Base", "book"), ("shift", "Shift Calendar", "calendar"),
           ("telemetry", "Telemetry", "activity"), ("ews", "Early Warning", "shield"), ("tools", "Tools Launcher", "terminal"), ("remote", "Remote Fleet", "monitor"),
           ("scripts", "Script Timeline", "history"), ("users", "Users & Activity", "users")]

    def __init__(self):
        super().__init__()
        self.settings = QSettings("Sentryx", "AVIKnowledgeHub")
        self.theme = self.settings.value("theme", "dark")
        if self.theme not in THEMES:
            self.theme = "dark"
        T.update(THEMES[self.theme])
        self.be = Backend()
        self.ex = Extras(self.be)
        self.token = None
        self.view = "dashboard"
        self.status = {}
        self.layout_dirty = False
        self.lay = {}
        self.floor = dict(mode="visual", zoom=1.0, edit=False, sel=None, filter=None, list=False)
        self.floor_scale_hint = 1.0
        self.kb = dict(q="", cat="all", sel=None)
        self.wiz = dict(issue=None, machine="", step=0, answers=[], done=None, node=None, mode="run")
        self.flow_state = dict(name=None, graph=None, dirty=False)
        self.flow_editor = None
        self.tele = dict(day=date.today())
        self.dash_view = "overview"
        self.ews_state = dict(view="all")
        self.tools_state = dict(q="", hidden=False)
        self.tools_grid = None
        self._tools_all = []
        self.remote = dict(cat=None, q="", online={})
        self.remote_box = None
        self.user = None                                     # signed-in user name (None = viewer)
        self.users_state = dict(month=date.today().replace(day=1))
        self.sc = dict(q="", starred=False, sid=None, rev=None, mode="prev")
        self._sc_scripts = []
        self.scan_q, self.scan_running, self.scan_manual = queue.Queue(), False, False
        self.ping_q, self.ping_pending = queue.Queue(), 0
        today = date.today()
        self.shift = dict(y=today.year if today.year == 2026 else 2026, m=today.month if today.year == 2026 else 11,
                          d=today.day if today.year == 2026 else 20, g="all", s="all")
        self.toast_frame = None
        self.setWindowTitle("Sentryx  /  AVI Knowledge Hub")
        scr = QApplication.primaryScreen().availableGeometry()
        ww, wh = min(1480, int(scr.width() * 0.94)), min(920, int(scr.height() * 0.90))
        self.resize(ww, wh)
        self.move(scr.left() + (scr.width() - ww) // 2, scr.top() + (scr.height() - wh) // 2)
        self.setMinimumSize(min(1100, scr.width() - 40), min(700, scr.height() - 80))
        self.pages = {}
        self._build_shell()
        self.sync_layout()
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_db)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.open_palette)
        QShortcut(QKeySequence("Ctrl+Shift+H"), self, activated=self.open_handover)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.focus_search)
        QShortcut(QKeySequence("Ctrl+Shift+L"), self, activated=self.toggle_theme)
        QShortcut(QKeySequence("F1"), self, activated=self.show_shortcuts)
        for idx, (key, _, _) in enumerate(self.NAV):
            QShortcut(QKeySequence("Ctrl+" + (str(idx + 1) if idx < 9 else "0")), self,
                      activated=lambda k=key: self.go(k))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_status)
        self.timer.start(15000)
        self.tele_timer = QTimer(self)
        self.tele_timer.timeout.connect(self.telemetry_tick)
        self.tele_timer.start(30000)
        QTimer.singleShot(4000, self.telemetry_tick)
        self.ping_timer = QTimer(self)
        self.ping_timer.setInterval(250)
        self.ping_timer.timeout.connect(self._drain_ping)
        self.scan_poll = QTimer(self)
        self.scan_poll.setInterval(400)
        self.scan_poll.timeout.connect(self._scan_poll_tick)
        self.scan_timer = QTimer(self)
        self.scan_timer.setInterval(120000)
        self.scan_timer.timeout.connect(self.scripts_auto_scan)
        self.scan_timer.start()
        QTimer.singleShot(8000, self.scripts_auto_scan)
        self.floor_timer = QTimer(self)
        self.floor_timer.setSingleShot(True)
        self.floor_timer.timeout.connect(self._apply_floor_height)
        self.apply_theme()
        self.go("dashboard")

    # ── state helpers ──
    @property
    def is_editor(self):
        return bool(self.token) and self.be.editor_token == self.token

    def dstat(self, mid):
        return (self.status.get(mid) or {}).get("display", "Unknown")

    def sync_layout(self):
        self.lay = copy.deepcopy({"machines": self.be.machines, "notes": self.be.notes, "shapes": self.be.shapes})
        self.layout_dirty = False
        self.status = self.be.status_map()

    def machine(self, mid):
        return next((m for m in self.lay["machines"] if m["id"] == mid), None)

    def run(self, fn, *a, editor=False, ok_msg=None, audit=None, detail=None, **kw):
        """Call a backend function. editor=True needs a signed-in user and is written to the activity log;
        audit=True logs a non-editor action too, audit=False never logs.  Extra keyword args go to `fn`."""
        try:
            if editor:
                self.be.require_editor(self.token)
            r = fn(*a, **kw)
            if audit is not False and (editor or audit):
                act, det = describe_call(fn, a, kw)
                self.audit(audit if isinstance(audit, str) else act, det if detail is None else detail)
            if ok_msg:
                self.toast(ok_msg)
            return True, r
        except ApiError as e:
            if e.status == 403:
                self.token = None
                self.user = None
            self.toast(e.message, True)
        except Exception as e:  # noqa
            self.toast(str(e), True)
        return False, None

    def need_editor(self):
        if self.is_editor:
            return True
        self.toast("Viewer mode – unlock the editor first.", True)
        self.login_dialog()
        return False

    def ask(self, title, text, ok="Confirm", danger=False):
        m = QMessageBox(self)
        m.setWindowTitle(title)
        m.setText(text)
        m.setIcon(QMessageBox.Icon.Warning if danger else QMessageBox.Icon.Question)
        yes = m.addButton(ok, QMessageBox.ButtonRole.AcceptRole)
        m.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        m.exec()
        return m.clickedButton() is yes

    def toast(self, text, err=False):
        """Never let a notification break the action that triggered it."""
        try:
            old, self.toast_frame = self.toast_frame, None
            if old is not None:
                try:
                    old.hide()
                    old.deleteLater()
                except RuntimeError:        # already deleted by its own timer
                    pass
            f = QFrame(self)
            f.setObjectName("toast")
            f.setProperty("err", "true" if err else "false")
            h = QHBoxLayout(f)
            h.setContentsMargins(16, 12, 18, 12)
            ic = QLabel()
            ic.setPixmap(pix("alert" if err else "ok", "#FCA5A5" if err else "#34D399", 18))
            h.addWidget(ic)
            l = QLabel(str(text))
            l.setWordWrap(True)
            l.setMaximumWidth(380)
            h.addWidget(l)
            f.adjustSize()
            f.move(self.width() - f.width() - 24, 84)
            f.show()
            f.raise_()
            self.toast_frame = f

            def expire():
                if self.toast_frame is f:     # still the current toast
                    self.toast_frame = None
                    try:
                        f.deleteLater()
                    except RuntimeError:
                        pass
            QTimer.singleShot(5200 if err else 3000, expire)
        except Exception:
            pass

    # ── shell ──
    def _build_shell(self):
        root = AuroraRoot()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        # ── grouped navigation sidebar: brand, page search, sectioned rows and profile footer ──
        self.SIDEBAR_SECTIONS = [
            ("Operations", ("dashboard", "registry", "wizard", "knowledge", "shift")),
            ("Monitoring", ("telemetry", "ews")),
            ("Workspace", ("tools", "remote", "scripts")),
            ("Admin", ("users",)),
        ]
        self.SIDEBAR_LABELS = {
            "dashboard": "Overview", "registry": "Machine floor", "wizard": "Troubleshooting",
            "knowledge": "Knowledge base", "shift": "Shift calendar", "telemetry": "Signals",
            "ews": "Early warnings", "tools": "Tools", "remote": "Remote fleet",
            "scripts": "Script history", "users": "People & activity",
        }
        nav_meta = {key: (i, full, ic) for i, (key, full, ic) in enumerate(self.NAV)}
        self._nav_titles = {key: full for key, full, _ in self.NAV}
        self.sidebar_collapsed = str(self.settings.value("sidebar_collapsed", "false")).lower() == "true"
        self.rail = rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(252)
        rv = QVBoxLayout(rail)
        rv.setContentsMargins(14, 14, 14, 12)
        rv.setSpacing(8)
        self._side_root_layout = rv
        header = QHBoxLayout()
        header.setContentsMargins(2, 0, 0, 0)
        header.setSpacing(9)
        self._side_header_layout = header
        self.brandmark = QLabel()
        self.brandmark.setObjectName("brandmark")
        self.brandmark.setFixedSize(36, 36)
        self.brandmark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.brandmark, 0, Qt.AlignmentFlag.AlignVCenter)
        self.brand_text = QWidget()
        bt = QVBoxLayout(self.brand_text)
        bt.setContentsMargins(0, 0, 0, 0)
        bt.setSpacing(0)
        bt.addWidget(lab("SENTRYX", "brand"))
        bt.addWidget(lab("SHIFT DESK", "brandsub"))
        header.addWidget(self.brand_text, 1, Qt.AlignmentFlag.AlignVCenter)
        self.collapse_btn = QToolButton()
        self.collapse_btn.setObjectName("sidecollapse")
        self.collapse_btn.setFixedSize(28, 28)
        self.collapse_btn.setIconSize(QSize(16, 16))
        self.collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_btn.clicked.connect(self.toggle_sidebar)
        header.addWidget(self.collapse_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        rv.addLayout(header)
        self.side_search_box = QFrame()
        self.side_search_box.setObjectName("sidesearchbox")
        self.side_search_box.setFixedHeight(38)
        sh = QHBoxLayout(self.side_search_box)
        sh.setContentsMargins(10, 0, 8, 0)
        sh.setSpacing(6)
        self.side_search = QLineEdit()
        self.side_search.setObjectName("sidesearch")
        self.side_search.setPlaceholderText("Search pages…")
        self.side_search.setClearButtonEnabled(True)
        self.side_search.setAccessibleName("Search pages in sidebar")
        self.side_search.addAction(icon("search", T["side_muted"], 16), QLineEdit.ActionPosition.LeadingPosition)
        self.side_search.textChanged.connect(self._filter_sidebar)
        self.side_search.installEventFilter(self)
        esc = QShortcut(QKeySequence("Escape"), self.side_search)
        esc.setContext(Qt.ShortcutContext.WidgetShortcut)
        esc.activated.connect(self.side_search.clear)
        sh.addWidget(self.side_search, 1)
        kbd = lab("Ctrl K", "sidekbd")
        kbd.setToolTip("Ctrl+K opens the command palette from anywhere")
        sh.addWidget(kbd)
        rv.addWidget(self.side_search_box)
        self.side_scroll = QScrollArea()
        self.side_scroll.setObjectName("sidescroll")
        self.side_scroll.setWidgetResizable(True)
        self.side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.side_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.side_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        content = QWidget()
        content.setObjectName("sidecontent")
        cv = QVBoxLayout(content)
        cv.setContentsMargins(0, 0, 2, 0)
        cv.setSpacing(2)
        self.nav_btns = {}
        self._side_sections = []
        self._nav_tooltips = {}
        for si, (section, keys) in enumerate(self.SIDEBAR_SECTIONS):
            head = lab(section, "sidesect")
            cv.addSpacing(2 if si == 0 else 9)
            cv.addWidget(head)
            cv.addSpacing(1)
            rows = []
            for key in keys:
                idx, full, ic = nav_meta[key]
                tip = f"{full}  ·  Ctrl+{(idx + 1) % 10}"
                b = SidebarRowButton(ic, self.SIDEBAR_LABELS.get(key, full), height=42)
                b.set_tooltip(tip)
                b.clicked.connect(lambda _=False, k=key: self.go(k))
                cv.addWidget(b)
                self.nav_btns[key] = b
                self._nav_tooltips[key] = tip
                rows.append((key, b))
            self._side_sections.append((head, rows))
        self.side_empty = lab("No pages found.\nTry another word, or press Esc to clear.", "sideempty")
        self.side_empty.setWordWrap(True)
        self.side_empty.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.side_empty.setVisible(False)
        cv.addWidget(self.side_empty)
        cv.addStretch(1)
        self.side_scroll.setWidget(content)
        self.side_scroll.viewport().setStyleSheet("background: transparent;")
        rv.addWidget(self.side_scroll, 1)
        self.side_footsep = QFrame()
        self.side_footsep.setObjectName("sidefootsep")
        self.side_footsep.setFixedHeight(1)
        rv.addWidget(self.side_footsep)
        self.support_btn = SidebarRowButton("help", "Support & shortcuts", meta="F1", height=38)
        self.support_btn.set_tooltip("Support & keyboard shortcuts  ·  F1")
        self.support_btn.clicked.connect(self.show_shortcuts)
        rv.addWidget(self.support_btn)
        self.appearance_btn = SidebarRowButton("sun", "Appearance", meta="Dark", height=38)
        self.appearance_btn.clicked.connect(self.toggle_theme)
        rv.addWidget(self.appearance_btn)
        ec = ClickFrame()
        ec.setObjectName("editorcard")
        ec.setCursor(Qt.CursorShape.PointingHandCursor)
        ec.setToolTip("People, sign-in and activity log")
        ec.clicked.connect(lambda: self.go("users"))
        self.profile_card = ec
        ev = QHBoxLayout(ec)
        ev.setContentsMargins(8, 8, 8, 8)
        ev.setSpacing(10)
        self._side_profile_layout = ev
        self.avatar = QLabel()
        self.avatar.setFixedSize(34, 34)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ev.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignVCenter)
        self.profile_text = QWidget()
        pt = QVBoxLayout(self.profile_text)
        pt.setContentsMargins(0, 0, 0, 0)
        pt.setSpacing(1)
        self.ed_title = lab("Viewer", "edt")
        self.ed_sub = lab("Read-only", "eds")
        pt.addWidget(self.ed_title)
        pt.addWidget(self.ed_sub)
        ev.addWidget(self.profile_text, 1, Qt.AlignmentFlag.AlignVCenter)
        self.profile_arrow = QLabel()
        self.profile_arrow.setFixedSize(16, 16)
        self.profile_arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ev.addWidget(self.profile_arrow, 0, Qt.AlignmentFlag.AlignVCenter)
        rv.addWidget(ec)
        self.ed_btn = SidebarRowButton("key", "Sign in", height=36)
        self.ed_btn.clicked.connect(self.toggle_editor)
        rv.addWidget(self.ed_btn)
        h.addWidget(rail)
        self.set_sidebar_collapsed(self.sidebar_collapsed, save=False)
        # ── right: one quiet topbar over the single scrolling sheet ──
        right = QVBoxLayout()
        right.setSpacing(0)
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(72)
        th = QHBoxLayout(top)
        th.setContentsMargins(28, 0, 24, 0)
        th.setSpacing(12)
        cb = QVBoxLayout()
        cb.setSpacing(1)
        self.crumb_s = lab("SENTRYX · SHIFT DESK", "crumbs")
        self.crumb_t = lab("Shift overview", "crumbt")
        cb.addStretch(1)
        cb.addWidget(self.crumb_s)
        cb.addWidget(self.crumb_t)
        cb.addStretch(1)
        th.addLayout(cb)
        th.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("gsearch")
        self.search.setPlaceholderText("Search machines, symptoms, articles…")
        self.search.returnPressed.connect(self.global_search)
        self.search_action = self.search.addAction(icon("search", T["ink3"], 17), QLineEdit.ActionPosition.LeadingPosition)
        th.addWidget(self.search)
        self.clock_lab = lab("", "clock")
        self.clock_lab.setToolTip("Local time")
        th.addWidget(self.clock_lab)
        self.dirty_pill = lab("●  Unsaved", "pill")
        self.db_pill = QPushButton("●  Database")
        self.db_pill.setObjectName("dbpill")
        self.db_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        dbm = QMenu(self.db_pill)
        dbm.addAction(icon("refresh", T["ink2"], 16), "Reconnect database", self.reconnect)
        dbm.addAction(icon("folder", T["ink2"], 16), "Open another CSV…", self.open_csv)
        dbm.addAction(icon("save", T["ink2"], 16), "Save database", self.save_db)
        self.db_pill.setMenu(dbm)
        self.handover_btn = QPushButton()
        self.handover_btn.setProperty("kind", "gh")
        self.handover_btn.setFixedSize(38, 38)
        self.handover_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.handover_btn.setToolTip("Shift overview & handover  ·  Ctrl+Shift+H")
        self.handover_btn.clicked.connect(self.open_handover)
        self.palette_btn = QPushButton()
        self.palette_btn.setProperty("kind", "gh")
        self.palette_btn.setFixedSize(38, 38)
        self.palette_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.palette_btn.setToolTip("Command palette  ·  Ctrl+K")
        self.palette_btn.clicked.connect(self.open_palette)
        self.theme_btn = QPushButton()
        self.theme_btn.setProperty("kind", "gh")
        self.theme_btn.setFixedSize(38, 38)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setToolTip("Switch Glass Ledger / Pearl theme  ·  Ctrl+Shift+L")
        self.theme_btn.clicked.connect(self.toggle_theme)
        for w in (self.clock_lab, self.dirty_pill, self.db_pill, self.handover_btn, self.palette_btn, self.theme_btn):
            th.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        right.addWidget(top)
        self.stack = QStackedWidget()
        for key, _, _ in self.NAV:
            pg = Page()
            self.pages[key] = pg
            self.stack.addWidget(pg)
        right.addWidget(self.stack, 1)
        wrap = QWidget()
        wrap.setLayout(right)
        h.addWidget(wrap, 1)

    def eventFilter(self, obj, event):
        if obj is self.side_search and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            focused = event.type() == QEvent.Type.FocusIn
            if self.side_search_box.property("focused") != focused:
                self.side_search_box.setProperty("focused", focused)
                self.side_search_box.style().unpolish(self.side_search_box)
                self.side_search_box.style().polish(self.side_search_box)
                self.side_search_box.update()
        return super().eventFilter(obj, event)

    def toggle_sidebar(self):
        self.set_sidebar_collapsed(not self.sidebar_collapsed)

    def set_sidebar_collapsed(self, collapsed, save=True):
        collapsed = bool(collapsed)
        self.sidebar_collapsed = collapsed
        if save:
            self.settings.setValue("sidebar_collapsed", "true" if collapsed else "false")
        self.rail.setFixedWidth(78 if collapsed else 252)
        self._side_root_layout.setContentsMargins(*(8, 14, 8, 12) if collapsed else (14, 14, 14, 12))
        self._side_root_layout.setSpacing(6 if collapsed else 8)
        self._side_header_layout.setContentsMargins(0, 0, 0, 0) if collapsed else (2, 0, 0, 0)
        self._side_header_layout.setSpacing(4 if collapsed else 9)
        self.brandmark.setFixedSize(34, 34) if collapsed else self.brandmark.setFixedSize(36, 36)
        self.collapse_btn.setFixedSize(24, 24) if collapsed else self.collapse_btn.setFixedSize(28, 28)
        self.brand_text.setVisible(not collapsed)
        self.side_search_box.setVisible(not collapsed)
        self._side_profile_layout.setContentsMargins(*(14, 6, 14, 6) if collapsed else (8, 8, 8, 8))
        self.profile_text.setVisible(not collapsed)
        self.profile_arrow.setVisible(not collapsed)
        self.profile_card.setFixedHeight(46 if collapsed else 54)
        for b in self.nav_btns.values():
            b.set_collapsed(collapsed)
        for b in (self.support_btn, self.appearance_btn, self.ed_btn):
            b.set_collapsed(collapsed)
        if collapsed and self.side_search.text():
            self.side_search.blockSignals(True)
            self.side_search.clear()
            self.side_search.blockSignals(False)
        self._filter_sidebar(self.side_search.text())
        self.collapse_btn.setIcon(icon("right" if collapsed else "left", T["side_ink"], 16))
        self.collapse_btn.setToolTip("Expand sidebar" if collapsed else "Collapse sidebar")
        self.collapse_btn.setAccessibleName("Expand sidebar" if collapsed else "Collapse sidebar")

    def _filter_sidebar(self, text):
        q = (text or "").strip().lower()
        any_match = False
        for head, rows in self._side_sections:
            group_match = False
            for key, b in rows:
                full = self._nav_titles.get(key, "")
                short = self.SIDEBAR_LABELS.get(key, full)
                match = not q or q in short.lower() or q in full.lower()
                b.setVisible(match)
                group_match = group_match or match
            head.setVisible(group_match and not self.sidebar_collapsed)
            any_match = any_match or group_match
        self.side_empty.setVisible((not any_match) and not self.sidebar_collapsed)

    def apply_theme(self):
        T.clear()
        T.update(THEMES[self.theme])
        QApplication.instance().setStyleSheet(build_qss(T))
        self.search_action.setIcon(icon("search", T["ink3"], 17))
        self.dirty_pill.setStyleSheet(f"background:{T['att_soft']};color:{T['warn_ink']};border-radius:15px;padding:6px 12px;font-weight:600;border:1px solid {T['glass_border']};")
        self.refresh_chrome()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.settings.setValue("theme", self.theme)
        self.apply_theme()
        self.refresh()

    # ── command palette, shortcuts, quick copy ──
    def palette_commands(self):
        cmds = [(text, "Page", ic, lambda k=key: self.go(k)) for key, text, ic in self.NAV]
        cmds += [
            ("New article", "Knowledge", "plus", lambda: self.article_dialog(None)),
            ("Pin a note", "Shift desk", "pin", lambda: self.note_dialog(None)),
            ("Open shift overview & handover", "Shift desk", "handover", self.open_handover),
            ("Focus knowledge search", "Search", "search", self.focus_search),
            ("Run EWS checks now", "Early warning", "shield", self.ews_run_all),
            ("Add EWS monitor", "Early warning", "plus", lambda: self.ews_monitor_dialog(None)),
            ("Open EWS early warnings", "Early warning", "shield", lambda: self.go("ews")),
            ("Copy fleet status summary", "System", "copy", self.copy_fleet_summary),
            ("Refresh status now", "System", "refresh", self.refresh_status),
            ("Toggle theme (Glass Ledger / Pearl)", "Appearance", "sun", self.toggle_theme),
            ("Sign out" if self.is_editor else "Sign in", "Account", "lock", self.toggle_editor),
            ("Keyboard shortcuts", "Help", "keyboard", self.show_shortcuts),
        ]
        return cmds

    def open_palette(self):
        self.palette_dialog = PaletteDialog(self, self.palette_commands())
        self.palette_dialog.exec()

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def show_shortcuts(self):
        d = QDialog(self)
        d.setWindowTitle("Sentryx shortcuts")
        d.setMinimumWidth(450)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Keyboard shortcuts", "h3"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(9)
        for row, (keys, desc) in enumerate(SHORTCUTS):
            k = lab(keys, "tag")
            k.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(k, row, 0)
            grid.addWidget(lab(desc, "muted"), row, 1)
        v.addLayout(grid)
        v.addWidget(lab("Everything stays on this computer — Sentryx makes no network calls of its own.", "faint"))
        row = QHBoxLayout()
        row.addStretch(1)
        b = btn("Close", None, "pri", d.accept)
        b.setDefault(True)
        row.addWidget(b)
        v.addLayout(row)
        d.exec()

    def copy_text(self, text, ok_msg="Copied to clipboard"):
        QGuiApplication.clipboard().setText(text)
        self.toast(ok_msg)

    def copy_fleet_summary(self):
        lines = [f"Sentryx fleet status — {datetime.now().strftime('%Y-%m-%d %H:%M')}"]
        for m in self.lay.get("machines", []):
            lines.append(f"{m['name']} ({m['id']}) · {self.dstat(m['id'])}")
        self.copy_text("\n".join(lines), "Fleet status copied to clipboard")

    def copy_article(self):
        i = self.kb["sel"]
        if i is None or i >= len(self.be.rows):
            return
        r = self.be.rows[i]
        self.copy_text(f"{r['title']}\n\nSymptoms:\n{r['symptoms']}\n\nSolution:\n{r['solution']}",
                       "Article copied to clipboard")

    def wiz_copy(self):
        W = self.wiz
        lines = [f"Troubleshooting: {W.get('issue') or ''}"]
        if W.get("machine"):
            lines.append(f"Machine: {W['machine']}")
        for a in W.get("answers", []):
            lines.append(f"Q: {a.get('q', '')}\nA: {a.get('v', a.get('a', ''))}")
        if W.get("done"):
            lines += ["", f"Outcome: {W['done']['title']}", W["done"]["text"]]
        self.copy_text("\n".join(lines), "Outcome copied to clipboard")

    def refresh_status(self):
        self.poll_status()
        self.refresh()
        self.toast("Status refreshed")

    def refresh_chrome(self):
        for key, b in self.nav_btns.items():
            b.set_active(key == self.view)
            if key == "registry":
                n = self.attention_count()
                b.set_badge(n)
                tip = self._nav_tooltips.get(key, "")
                b.set_tooltip(f"{self._nav_titles.get(key, 'Machine Registry')} · {n} need attention  ·  {tip.rsplit('  ·  ', 1)[-1]}" if n else tip)
            else:
                b.set_badge(0)
                b.set_tooltip(self._nav_tooltips.get(key, ""))
        self.brandmark.setPixmap(pix("logo", T["side_on_accent"], 20))
        self.profile_arrow.setPixmap(pix("right", T["side_muted"], 15))
        ed = self.is_editor
        self.avatar.setPixmap(pix("unlock" if ed else "lock", T["side_on_accent"] if ed else "#C7D2DF", 17))
        self.avatar.setStyleSheet(f"background:{T['side_accent']};border-radius:9px;" if ed else "background:rgba(255,255,255,0.09);border-radius:9px;")
        self.ed_title.setText("Editor" if ed else "Viewer")
        self.ed_sub.setText((self.user or EDITOR_USER) if ed else "Read-only")
        self.ed_btn.set_label("Sign out" if ed else "Sign in")
        self.ed_btn.set_icon_name("lock" if ed else "key")
        self.ed_btn.set_tooltip("Sign out of editor mode" if ed else "Sign in as editor")
        self.appearance_btn.set_icon_name("sun" if self.theme == "dark" else "moon")
        self.appearance_btn.set_meta("Dark" if self.theme == "dark" else "Light")
        self.appearance_btn.set_tooltip(f"Appearance: {self.theme.title()} theme  ·  Ctrl+Shift+L")
        self.collapse_btn.setIcon(icon("right" if self.sidebar_collapsed else "left", T["side_ink"], 16))
        titles = {k: t for k, t, _ in self.NAV}
        self.crumb_t.setText("Shift overview" if self.view == "dashboard" else titles.get(self.view, ""))
        self.clock_lab.setText(datetime.now().strftime("%H:%M"))
        self.theme_btn.setIcon(icon("sun" if self.theme == "dark" else "moon", T["ink2"], 19))
        self.theme_btn.setIconSize(QSize(19, 19))
        self.handover_btn.setIcon(icon("handover", T["ink2"], 19))
        self.handover_btn.setIconSize(QSize(19, 19))
        self.palette_btn.setIcon(icon("command", T["ink2"], 19))
        self.palette_btn.setIconSize(QSize(19, 19))
        ok = self.be.path.exists()
        setprop(self.db_pill, "state", "ok" if ok else "bad")
        self.db_pill.setText("Database live" if ok else "Database missing")
        self.db_pill.setIcon(icon("database", T["st_run"] if ok else T["st_stop"], 15))
        self.db_pill.setIconSize(QSize(15, 15))
        self.db_pill.setToolTip(f"{self.be.path}\nClick for reconnect, open CSV or save")
        self.dirty_pill.setVisible(self.be.dirty or self.layout_dirty)

    def attention_count(self):
        return sum(1 for m in self.lay.get("machines", []) if self.dstat(m["id"]) in ("Stopped", "Attention", "Maintenance"))

    def go(self, view):
        self.view = view
        if view != "registry":
            self.floor["edit"] = False
        self.stack.setCurrentWidget(self.pages[view])
        self.refresh()

    def refresh(self):
        QTimer.singleShot(0, self._refresh_now)

    def _refresh_now(self):
        self.refresh_chrome()
        {"dashboard": self.build_dashboard, "registry": self.build_registry, "wizard": self.build_wizard,
         "knowledge": self.build_knowledge, "shift": self.build_shift, "telemetry": self.build_telemetry,
         "ews": self.build_ews, "tools": self.build_tools, "remote": self.build_remote, "scripts": self.build_scripts, "users": self.build_users}[self.view]()

    def poll_status(self):
        if QApplication.activeModalWidget() is not None or QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return
        new = self.be.status_map()
        if new != self.status:
            self.status = new
            if self.view in ("dashboard", "registry"):
                self.refresh()

    def global_search(self):
        self.kb.update(q=self.search.text(), cat="all")
        self.search.clear()
        self.go("knowledge")

    # ═════════════════════════ editor / db actions ═════════════════════════
    def toggle_editor(self):
        if self.is_editor:
            self.audit("Signed out", "")
            self.be.logout()
            self.token = None
            self.user = None
            self.floor["edit"] = False
            self.refresh()
            self.toast("Signed out — viewer mode")
        else:
            self.login_dialog()

    def login_dialog(self):
        d = QDialog(self)
        d.setWindowTitle("Sign in to Sentryx")
        d.setMinimumWidth(430)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(14)
        v.addWidget(lab("Sign in to Sentryx", "h3"))
        v.addWidget(lab("Sign in to unlock editing. Everything you change is recorded in the activity log under your name.", "muted", True))
        u = QLineEdit(str(self.settings.value("last_user", EDITOR_USER)))
        p = QLineEdit()
        p.setEchoMode(QLineEdit.EchoMode.Password)
        v.addLayout(field("User name", u))
        v.addLayout(field("Password", p))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Sign in", "unlock", "pri")
        go.setDefault(True)
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            try:
                rec = self.ex.users.authenticate(u.text(), p.text())
            except ApiError as e:
                p.clear()
                self.ex.activity.log("viewer", "Failed sign-in", u.text()[:40])
                self.toast(e.message, True)
                return
            self.be.editor_token = secrets.token_urlsafe(24)      # same gate the core backend already uses
            self.token = self.be.editor_token
            self.user = rec["username"]
            self.settings.setValue("last_user", self.user)
            self.audit("Signed in", "")
            d.accept()
            self.refresh()
            self.toast(f"Signed in as {self.user}")
        go.clicked.connect(submit)
        p.returnPressed.connect(submit)
        p.setFocus()
        d.exec()

    def password_dialog(self):
        d = QDialog(self)
        d.setWindowTitle("Change editor password")
        d.setMinimumWidth(440)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Change editor password", "h3"))
        v.addWidget(lab("Owner authorization required. Minimum 8 characters.", "muted", True))
        es = []
        for t in ("Owner passkey", "New editor password", "Confirm new password"):
            e = QLineEdit()
            e.setEchoMode(QLineEdit.EchoMode.Password)
            v.addLayout(field(t, e))
            es.append(e)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Authorize & change", "key", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            ok, _ = self.run(self.be.change_password, es[0].text(), es[1].text(), es[2].text())
            if ok:
                self.token = None
                d.accept()
                self.refresh()
                self.toast("Password updated – sign in again")
        go.clicked.connect(submit)
        d.exec()

    def reconnect(self):
        if (self.be.dirty or self.layout_dirty) and not self.ask("Unsaved edits", "Reconnecting will discard unsaved changes. Continue?", "Discard & reconnect", True):
            return
        ok, _ = self.run(self.be.reconnect, ok_msg="Database reconnected")
        if ok:
            self.sync_layout()
            self.refresh()

    def open_csv(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open CSV database", str(self.be.path.parent), "CSV database (*.csv)")
        if p:
            ok, _ = self.run(self.be.load, Path(p), ok_msg="Database connected")
            if ok:
                self.sync_layout()
                self.refresh()

    def save_db(self):
        if not self.need_editor():
            return
        ok, _ = self.run(self.be.save_db, editor=True, ok_msg="Database saved and backup created")
        if ok:
            self.refresh()

    def create_template(self):
        if not self.need_editor():
            return
        ok, _ = self.run(self.be.create_from_template, editor=True, ok_msg="Database created from template")
        if ok:
            self.sync_layout()
            self.refresh()

    def persist_layout(self, msg=None):
        ok, _ = self.run(self.be.save_layout, self.lay, editor=True)
        if ok:
            self.sync_layout()
            if msg:
                self.toast(msg)
        return ok

    # ═════════════════════════ SHIFT DESK / DASHBOARD ═════════════════════════
    def _dash_counts(self, ms=None):
        ms = self.lay["machines"] if ms is None else ms
        counts = {k: 0 for k in ORDER}
        for m in ms:
            st = self.dstat(m["id"])
            counts[st] = counts.get(st, 0) + 1
        return counts

    @staticmethod
    def _fleet_health(counts, total):
        return round(counts.get("Running", 0) * 100 / total) if total else 0

    def _recent_activity(self, limit=6):
        try:
            return list(self.ex.activity.read(date.today(), max(limit * 3, 20)))[:limit]
        except Exception:
            return []

    def _last_handover(self):
        folder = self.be.path.parent / "Handovers"
        if not folder.exists():
            return None
        try:
            files = sorted(folder.glob("handover_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            return None
        return files[0].name if files else None

    def handover_text(self):
        now = datetime.now()
        ms = list(self.lay.get("machines", []))
        counts = self._dash_counts(ms)
        total = len(ms)
        health = self._fleet_health(counts, total)
        flagged = sorted([m for m in ms if self.dstat(m["id"]) in ("Stopped", "Attention", "Maintenance")],
                         key=lambda m: (self.dstat(m["id"]) != "Stopped", self.dstat(m["id"]) != "Attention", m.get("name", "")))
        lines = ["SENTRYX · SHIFT HANDOVER",
                 f"Generated {now.strftime('%Y-%m-%d %H:%M')} by {self.user or 'viewer'}", "",
                 f"SHIFT · {now.strftime('%A, %d %B %Y')}"]
        a = self.be.shift_assignment(now.date())
        if a is None:
            lines.append("Roster has no entry for this date.")
        elif a[0] == "RD":
            lines.append("Rest day — all groups are off.")
        else:
            lines.append(" · ".join(f"{n.title()} Group {g}" for n, g in zip(("Morning", "Night", "Off"), a)))
        lines += ["", "FLEET",
                  f"{total} machines · {counts['Running']} running · {counts['Stopped']} stopped · "
                  f"{counts['Attention']} attention · {counts['Maintenance']} maintenance · {counts['Unknown']} unknown",
                  f"Fleet health: {health}%"]
        if flagged:
            lines.append("Needs a look:")
            for m in flagged:
                st = self.dstat(m["id"])
                why = self.be.machines.get(m["id"], {}).get("reason", "") if hasattr(self.be, "machines") else ""
                lines.append(f"  - {m.get('name', m['id'])} ({m['id']}) · {st}" + (f" — {why}" if why else ""))
        else:
            lines.append("Needs a look: none — no stopped, attention or maintenance flags.")
        lines += ["", "SERVICE NOTES / PINBOARD"]
        notes = self.lay.get("notes", [])
        if notes:
            for n in notes[:8]:
                title = str(n.get("title", "")).strip() or "Untitled note"
                body = str(n.get("body", "")).strip().replace("\n", " ")
                lines.append(f"  - {title}" + (f": {body[:140]}" if body else ""))
        else:
            lines.append("  No pinned notes.")
        lines += ["", "TODAY'S ACTIVITY"]
        acts = self._recent_activity(8)
        if acts:
            for e in acts:
                t = str(e.get("t", ""))
                detail = str(e.get("detail", "")).strip()
                lines.append(f"  - {t[11:16] or t} {e.get('user', 'viewer')} · {e.get('action', '')}" + (f" — {detail[:100]}" if detail else ""))
        else:
            lines.append("  No activity recorded today.")
        lines += ["", "LATEST KNOWLEDGE"]
        rows = list(self.be.rows or [])
        if rows:
            for r in rows[-3:][::-1]:
                lines.append(f"  - {r.get('title') or 'Untitled'} ({r.get('machine') or 'Any machine'} · {r.get('category') or 'General'})")
        else:
            lines.append("  No articles indexed yet.")
        return "\n".join(lines)

    def save_handover(self, text):
        folder = self.be.path.parent / "Handovers"
        folder.mkdir(parents=True, exist_ok=True)
        base = "handover_" + datetime.now().strftime("%Y-%m-%d_%H%M")
        p = folder / f"{base}.txt"
        n = 2
        while p.exists():
            p = folder / f"{base}_{n}.txt"
            n += 1
        p.write_text(text.rstrip() + "\n", encoding="utf-8")
        try:
            self.ex.activity.log(self.user or "viewer", "Saved shift handover", p.name)
        except Exception:
            pass
        return p

    def copy_handover(self):
        self.copy_text(self.handover_text(), "Shift handover copied to clipboard")

    def open_handover(self):
        text = self.handover_text()
        ms = list(self.lay.get("machines", []))
        counts = self._dash_counts(ms)
        total = len(ms)
        health = self._fleet_health(counts, total)
        flagged = counts["Stopped"] + counts["Attention"] + counts["Maintenance"]
        d = QDialog(self)
        d.setObjectName("handover")
        d.setWindowTitle("Shift overview & handover")
        d.resize(760, 720)
        v = QVBoxLayout(d)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        v.addWidget(lab("SENTRYX · SHIFT OVERVIEW", "eyebrow"))
        v.addWidget(lab("Hand the floor over clearly", "h1"))
        v.addWidget(lab("One snapshot for the next operator: fleet heartbeat, today's roster, open notes and the activity trail. Copy it into a chat or save it with the database.", "muted", True))
        pills = QHBoxLayout()
        pills.setSpacing(8)
        for t in (f"FLEET HEALTH {health}%", f"RUNNING {counts['Running']} / {total}", f"NEEDS A LOOK {flagged}",
                  f"PINNED NOTES {len(self.lay.get('notes', []))}"):
            pills.addWidget(lab(t, "pill"))
        pills.addStretch(1)
        v.addLayout(pills)
        edit = QPlainTextEdit()
        edit.setObjectName("handovertext")
        edit.setReadOnly(True)
        edit.setPlainText(text)
        edit.setMinimumHeight(340)
        v.addWidget(edit, 1)
        self.handover_status = lab("", "faint")
        v.addWidget(self.handover_status)

        def do_copy():
            QApplication.clipboard().setText(edit.toPlainText())
            self.handover_status.setText("Copied to clipboard.")
            self.toast("Shift handover copied to clipboard")

        def do_save():
            try:
                p = self.save_handover(edit.toPlainText())
            except OSError as e:
                self.handover_status.setText(f"Could not save: {e}")
                self.toast("Could not save handover", True)
                return
            self.handover_status.setText(f"Saved {p}")
            self.toast(f"Handover saved · {p.name}")

        row = QHBoxLayout()
        row.addWidget(btn("Copy text", "copy", "gh", do_copy))
        row.addStretch(1)
        row.addWidget(btn("Close", None, None, d.reject))
        row.addWidget(btn("Save handover", "save", "pri", do_save))
        v.addLayout(row)
        d.exec()

    def kpi(self, ic, col, soft, label, value, sub):
        f, v = card(10, (20, 18, 20, 18))
        top = QHBoxLayout()
        top.addWidget(lab(label, "muted"))
        top.addStretch(1)
        top.addWidget(bubble(ic, col, soft, 42, 21))
        v.addLayout(top)
        v.addWidget(lab(str(value), "kpiv"))
        v.addWidget(lab(sub, "faint"))
        return f

    def _stat_cell(self, label, value, sub, value_color=None):
        w = QWidget()
        h = QVBoxLayout(w)
        h.setContentsMargins(24, 2, 22, 2)
        h.setSpacing(2)
        h.addWidget(lab(label, "kpin"))
        val = lab(value, "kpiv")
        if value_color:
            val.setStyleSheet(f"color:{value_color};")
        h.addWidget(val)
        h.addWidget(lab(sub, "faint"))
        return w

    def _quick_jump(self, text, ic, cb):
        b = btn(text, ic, "row", cb)
        b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return b

    EWS_META = {"ok": ("OK", "#2FC295", "ok_soft"), "warn": ("Warning", "#F2A93B", "att_soft"),
                "crit": ("Critical", "#EF5B5B", "bad_soft"), "error": ("Error", "#EF5B5B", "bad_soft"),
                "unknown": ("No data", "#8FA1B3", "unk_soft")}

    def dash_greeting(self):
        hour = datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        return f"{greet}, {(self.user or 'guest').strip()}"

    def set_dash_view(self, key):
        self.dash_view = key
        self.refresh()

    def _board_card(self, ic, col, soft, title, sub, chip_text="", cb=None, value=None, chip_col=None, chip_soft=None):
        f = ClickFrame()
        f.setObjectName("cardflat")
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(9)
        top.addWidget(bubble(ic, col, soft, 30, 15), 0, Qt.AlignmentFlag.AlignTop)
        tl = QVBoxLayout()
        tl.setSpacing(1)
        t = lab(title, None, True)
        t.setStyleSheet("font-weight:700;")
        tl.addWidget(t)
        if sub:
            tl.addWidget(lab(sub, "faint", True))
        top.addLayout(tl, 1)
        v.addLayout(top)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        if value is not None:
            foot.addWidget(lab(str(value), None))
        foot.addStretch(1)
        if chip_text:
            cc, cs = chip_col or col, chip_soft or soft
            cs = T.get(cs, cs)
            pill = QLabel(chip_text)
            pill.setStyleSheet(f"background:{cs};color:{cc};border-radius:10px;padding:2px 9px;font-weight:600;font-size:11px;")
            pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            foot.addWidget(pill)
        v.addLayout(foot)
        if cb:
            f.clicked.connect(lambda _=False: cb())
        return f

    def build_dashboard(self):
        if self.dash_view == "overview":
            self.build_dashboard_overview()
        else:
            self.build_dashboard_board()

    def build_dashboard_board(self):
        page = self.pages["dashboard"]
        lay = page.reset()
        be, ms = self.be, self.lay["machines"]
        results = [r for r in self.ex.ews.sorted_results() if isinstance(r, dict)]
        for w in be.warnings:
            lay.addWidget(lab("⚠  " + w, "warn", True))
        acts = []
        if not be.path.exists() and (be.path.parent / "AVI_Database_TEMPLATE.csv").exists():
            acts.append(btn("Create database from template", "db", "pri", self.create_template))
        acts.append(segment([("board", "Board", "dashboard"), ("overview", "Overview", "layers")], self.dash_view, self.set_dash_view))
        acts.append(btn("Run EWS checks", "play", None, self.ews_run_all))
        page_header(lay, self.dash_greeting(), "Here’s what is happening on the production floor right now.", acts)

        body = QHBoxLayout()
        body.setSpacing(16)
        lay.addLayout(body)
        cols = QHBoxLayout()
        cols.setSpacing(12)
        todo, doing, done = [], [], []
        for m in ms:
            st = self.dstat(m["id"])
            c, ic, softk = ST.get(st, ST["Unknown"])
            reason = (self.status.get(m["id"]) or {}).get("reason", "")
            item = dict(ic=ic, col=c, soft=T[softk], title=m["name"], sub=f"{m['id']} · {reason or st}",
                        chip_text=st, chip_col=status_ink(st), chip_soft=softk, cb=lambda mid=m["id"]: self.machine_dialog(mid))
            if st in ("Stopped", "Attention"):
                todo.append(item)
            elif st == "Maintenance":
                doing.append(item)
            elif st == "Running":
                done.append(item)
        for r in results:
            label, c, softk = self.EWS_META.get(r.get("state"), self.EWS_META["unknown"])
            item = dict(ic="disk" if r.get("kind") == "storage" else "shield", col=c, soft=T[softk],
                        title=str(r.get("name") or "Monitor"), sub=str(r.get("message") or "Early warning monitor")[:70],
                        value=self.ex.ews.format_value(r), chip_text=f"EWS {label}", chip_col=c, chip_soft=softk,
                        cb=lambda: self.go("ews"))
            if r.get("state") in ("crit", "error"):
                todo.insert(0, item)
            elif r.get("state") == "warn":
                doing.append(item)
            elif r.get("state") == "ok":
                done.append(item)
        for n in self.lay["notes"][:3]:
            todo.append(dict(ic="pin", col=T["brand"], soft=T["brand_soft"], title=n.get("title") or "Pinned note",
                             sub=(n.get("body") or "Pinned note for the production team")[:72], chip_text="Pinned",
                             chip_col=T["brand"], chip_soft=T["brand_soft"], cb=self.notes_dialog))

        def column(title, items, add_cb=None):
            f = QFrame()
            f.setObjectName("card")
            v = QVBoxLayout(f)
            v.setContentsMargins(12, 12, 12, 12)
            v.setSpacing(8)
            head = QHBoxLayout()
            head.setSpacing(8)
            ht = lab(title, None)
            ht.setStyleSheet("font-weight:700;font-size:13px;")
            head.addWidget(ht)
            cnt = lab(str(len(items)), None)
            cnt.setStyleSheet(f"background:{T['surface2']};color:{T['ink2']};border-radius:9px;padding:1px 8px;font-weight:700;font-size:11px;")
            head.addWidget(cnt)
            head.addStretch(1)
            v.addLayout(head)
            for it in items[:5]:
                v.addWidget(self._board_card(**it))
            if len(items) > 5:
                v.addWidget(lab(f"+ {len(items) - 5} more", "faint"))
            if add_cb is not None:
                v.addWidget(btn("Add task", "plus", "gh", add_cb))
            v.addStretch(1)
            return f

        cols.addWidget(column("To do", todo, lambda: self.note_dialog(None)), 1)
        cols.addWidget(column("Doing", doing), 1)
        cols.addWidget(column("Done", done), 1)
        body.addLayout(cols, 3)

        # right panel: EWS early-warning feed styled like the reference assistant panel
        ew = QFrame()
        ew.setObjectName("card")
        ew.setMinimumWidth(330)
        ew.setMaximumWidth(400)
        ev = QVBoxLayout(ew)
        ev.setContentsMargins(16, 14, 16, 14)
        ev.setSpacing(10)
        eh = QHBoxLayout()
        eh.addWidget(bubble("shield", T["brand"], T["brand_soft"], 32, 16))
        tl = QVBoxLayout()
        tl.setSpacing(0)
        h = lab("Sentryx EWS", None)
        h.setStyleSheet("font-weight:700;font-size:14px;")
        tl.addWidget(h)
        tl.addWidget(lab("Early warning · storage & scripts", "faint"))
        eh.addLayout(tl, 1)
        ev.addLayout(eh)
        ev.addWidget(lab("EWS AGENT", "eyebrow"))
        greet = QLabel(f"{self.dash_greeting()} — here is your early-warning brief.")
        greet.setWordWrap(True)
        greet.setStyleSheet(f"background:{T['brand']};color:{T['on_brand']};border-radius:12px;padding:9px 12px;font-weight:600;")
        ev.addWidget(greet, 0, Qt.AlignmentFlag.AlignRight)
        counts = {k: 0 for k in ORDER}
        for m in ms:
            st = self.dstat(m["id"])
            counts[st] = counts.get(st, 0) + 1
        bad = sum(1 for r in results if r.get("state") in ("crit", "warn", "error"))
        storage_n = sum(1 for r in results if r.get("kind") == "storage")
        open_w = [r for r in results if r.get("state") in ("crit", "warn", "error")]
        warn_lines = "<br>".join(
            f"• {html.escape(str(r.get('name') or 'Monitor'))} — {self.EWS_META.get(r.get('state'), ('?',))[0]} ({html.escape(self.ex.ews.format_value(r))})"
            for r in open_w[:5])
        brief = QLabel(
            f"<p style='margin:0 0 6px 0'>{len(ms)} machines tracked · {counts['Running']} running · "
            f"{counts['Stopped'] + counts['Attention'] + counts['Maintenance']} need attention.</p>"
            f"<p style='margin:0 0 6px 0'>{len(results)} EWS monitors — {storage_n} storage, "
            f"{len(results) - storage_n} script — with <b>{bad}</b> open warning{'s' if bad != 1 else ''}.</p>"
            + (f"<p style='margin:0'>Top warnings:<br>{warn_lines}</p>" if open_w else
               "<p style='margin:0'>All monitors are clear. Nothing needs your eye right now.</p>"))
        brief.setWordWrap(True)
        brief.setTextFormat(Qt.TextFormat.RichText)
        brief.setStyleSheet(f"background:{T['surface2']};color:{T['ink']};border-radius:12px;padding:10px 12px;font-size:12.5px;")
        ev.addWidget(brief)
        if not results:
            ev.addWidget(lab("No EWS checks recorded yet. Add a storage monitor or drop a .ps1 into EWS/Scripts, then run checks — no app update needed.", "faint", True))
        ev.addStretch(1)
        ev.addWidget(btn("Open EWS", "shield", "gh", lambda: self.go("ews")))
        ev.addWidget(btn("Run EWS checks", "play", "pri", self.ews_run_all))
        body.addWidget(ew, 1)

    def build_dashboard_overview(self):
        page = self.pages["dashboard"]
        lay = page.reset()
        be, ms = self.be, self.lay["machines"]
        counts = {k: 0 for k in ORDER}
        for m in ms:
            counts[self.dstat(m["id"])] += 1
        att = counts["Stopped"] + counts["Attention"] + counts["Maintenance"]
        greet = self.dash_greeting()
        for w in be.warnings:
            lay.addWidget(lab("⚠  " + w, "warn", True))
        acts = []
        if not be.path.exists() and (be.path.parent / "AVI_Database_TEMPLATE.csv").exists():
            acts.append(btn("Create database from template", "db", "pri", self.create_template))
        acts.append(segment([("board", "Board", "dashboard"), ("overview", "Overview", "layers")], self.dash_view, self.set_dash_view))
        acts.append(btn("Open floor planner", "cpu", None, lambda: self.go("registry")))
        page_header(lay, greet, "Here’s what is happening on the production floor right now.", acts)
        k = QHBoxLayout()
        k.setSpacing(18)
        run = counts["Running"]
        k.addWidget(self.kpi("cpu", T["brand"], T["brand_soft"], "Registered machines", len(ms), "Production assets on the floor"))
        k.addWidget(self.kpi("ok", "#10B981", T["ok_soft"], "Running now", run, (f"{round(run / len(ms) * 100)}% of fleet reporting healthy" if ms else "—")))
        k.addWidget(self.kpi("alert", "#F97316" if att else "#10B981", T["att_soft"] if att else T["ok_soft"], "Need attention", att, "Stopped · attention · maintenance"))
        k.addWidget(self.kpi("book", T["brand"], T["brand_soft"], "Knowledge articles", len(be.rows), "Indexed troubleshooting records" if be.path.exists() else "Database not connected"))
        lay.addLayout(k)
        colL, colR = QVBoxLayout(), QVBoxLayout()      # independent columns: no card waits for its neighbour's height
        colL.setSpacing(18)
        colR.setSpacing(18)
        # fleet status
        f, v = card()
        card_header(v, "Fleet status", "Heartbeat-derived production state", btn("View floor", "right", "gh", lambda: self.go("registry")))
        row = QHBoxLayout()
        row.setSpacing(28)
        row.addWidget(Donut(counts, len(ms)), 0, Qt.AlignmentFlag.AlignTop)
        leg = QVBoxLayout()
        leg.setSpacing(10)
        for key in ORDER:
            r = QHBoxLayout()
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(f"background:{ST[key][0]};border-radius:3px;")
            r.addWidget(dot)
            r.addWidget(lab(key))
            r.addStretch(1)
            pb = QProgressBar()
            pb.setTextVisible(False)
            pb.setFixedWidth(100)
            pb.setRange(0, max(len(ms), 1))
            pb.setValue(counts[key])
            pb.setStyleSheet(f"QProgressBar::chunk{{background:{ST[key][0]};border-radius:3px;}}")
            r.addWidget(pb)
            n = lab(str(counts[key]))
            n.setStyleSheet("font-weight:700;")
            n.setMinimumWidth(26)
            n.setAlignment(Qt.AlignmentFlag.AlignRight)
            r.addWidget(n)
            leg.addLayout(r)
        leg.addStretch(1)
        row.addLayout(leg, 1)
        v.addLayout(row)
        colL.addWidget(f)
        # pinboard
        f, v = card()
        card_header(v, "Pinboard", "Priority notes for the production team", btn("Pin note", "plus", "pri", lambda: self.note_dialog(None)))
        notes = self.lay["notes"]
        MAXN = 4                                  # a fixed number of visible notes keeps the card height predictable
        if not notes:
            v.addWidget(self.empty("pin", "No active notes", "Pin a production reminder or action item here."))
        for i, n in enumerate(notes[:MAXN]):
            nf = QFrame()
            nf.setObjectName("cardflat")
            nf.setStyleSheet(f"#cardflat{{border-left:3px solid {T['brand']};}}")
            nf.setToolTip(n.get("body") or n["title"])
            nh = QHBoxLayout(nf)
            nh.setContentsMargins(14, 10, 8, 10)
            col = QVBoxLayout()
            col.setSpacing(2)
            t = lab(n["title"])
            t.setStyleSheet("font-weight:700;")
            col.addWidget(t)
            body = (n.get("body") or "").strip()
            if len(body) > 110:
                body = body[:109].rstrip() + "…"
            if body:
                col.addWidget(lab(body, "muted", True))
            nh.addLayout(col, 1)
            nh.addWidget(iconbtn("pencil", lambda i=i: self.note_dialog(i), "gh", "Edit", color=T["ink3"]))
            nh.addWidget(iconbtn("trash", lambda i=i: self.note_delete(i), "gh", "Remove", color=T["ink3"]))
            v.addWidget(nf)
        if len(notes) > MAXN:
            v.addWidget(btn(f"View all {len(notes)} notes", "right", "gh", self.notes_dialog))
        colR.addWidget(f)
        # needs attention
        f, v = card()
        card_header(v, "Needs attention", (f"{att} machine{'s' if att != 1 else ''} require a look" if att else "Everything is running smoothly"))
        lst = sorted([m for m in ms if self.dstat(m["id"]) in ("Stopped", "Attention", "Maintenance")], key=lambda m: ORDER.index(self.dstat(m["id"])))
        if not lst:
            v.addWidget(self.empty("ok", "All clear", "No machines are stopped or flagged.", "#10B981"))
        for m in lst[:6]:
            s = self.dstat(m["id"])
            c, ic, softk = ST[s]
            reason = (self.status.get(m["id"]) or {}).get("reason", "")
            v.addWidget(row_item(ic, c, T[softk], m["name"], f"{m['id']} · {reason}", chip(s), lambda mid=m["id"]: self.machine_dialog(mid)))
        v.addStretch(1)
        colL.addWidget(f)
        # today's shift
        f, v = card()
        card_header(v, "Today’s shift", date.today().strftime("%A, %d %B %Y"))
        v.addWidget(self.shift_cards(be.shift_assignment(date.today())))
        v.addStretch(1)
        colR.addWidget(f)
        # recent knowledge
        f, v = card()
        card_header(v, "Recent knowledge", "Latest troubleshooting articles", btn("Open library", "right", "gh", lambda: self.go("knowledge")))
        recent = list(enumerate(be.rows))[::-1][:5]
        if not recent:
            v.addWidget(self.empty("book", "No articles yet", "Connect a database or add your first article."))
        for i, r in recent:
            v.addWidget(row_item("file", T["brand"], T["brand_soft"], r["title"] or "Untitled", f"{r['machine'] or 'Any machine'} · {r['category'] or 'Uncategorized'}", None, lambda i=i: self.open_article_in_kb(i)))
        v.addStretch(1)
        colL.addWidget(f)
        # quick actions
        f, v = card()
        card_header(v, "Quick actions", "Jump straight into your workflow")
        g = QGridLayout()
        g.setSpacing(10)
        for n, (t, ic, key) in enumerate((("Machine registry", "cpu", "registry"), ("Troubleshoot", "route", "wizard"), ("Knowledge base", "book", "knowledge"), ("Shift calendar", "calendar", "shift"))):
            b = btn("  " + t, ic, None, lambda k=key: self.go(k), color=T["brand"])
            b.setMinimumHeight(52)
            b.setStyleSheet(f"text-align:left;padding-left:14px;background:{T['surface2']};")
            g.addWidget(b, n // 2, n % 2)
        v.addLayout(g)
        p = lab(str(be.path), "mono", True)
        p.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(p)
        v.addStretch(1)
        colR.addWidget(f)
        for col_ in (colL, colR):                  # cards keep their own height
            for k_ in range(col_.count()):
                w_ = col_.itemAt(k_).widget()
                if w_ is not None:
                    w_.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        colL.addStretch(1)
        colR.addStretch(1)
        cols = QHBoxLayout()
        cols.setSpacing(18)
        cols.addLayout(colL, 7)
        cols.addLayout(colR, 5)
        lay.addLayout(cols)
        lay.addStretch(1)

    def empty(self, ic, title, sub, color=None):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 14, 0, 14)
        v.setSpacing(6)
        b = bubble(ic, color or T["ink3"], T["surface2"], 56, 26)
        v.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
        t = lab(title, None, False, Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("font-weight:700;")
        v.addWidget(t)
        v.addWidget(lab(sub, "faint", True, Qt.AlignmentFlag.AlignCenter))
        return w

    def note_dialog(self, i):
        if not self.need_editor():
            return
        cur = self.lay["notes"][i] if i is not None else {"title": "", "body": ""}
        d = QDialog(self)
        d.setWindowTitle("Pinboard note")
        d.setMinimumWidth(500)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Edit pin" if i is not None else "Pin a note", "h3"))
        v.addWidget(lab("Shown on the dashboard pinboard for the whole team.", "muted"))
        t = QLineEdit(cur["title"])
        b = QTextEdit()
        b.setPlainText(cur.get("body", ""))
        b.setMinimumHeight(120)
        v.addLayout(field("Pin title", t))
        v.addLayout(field("Note / action", b))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save pin", "pin", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            if not t.text().strip():
                self.toast("Enter a title.", True)
                return
            item = {"title": t.text().strip(), "body": b.toPlainText().strip()}
            if i is not None:
                self.lay["notes"][i] = item
            else:
                self.lay["notes"].insert(0, item)
            if self.persist_layout("Pinboard updated"):
                d.accept()
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    def note_delete(self, i):
        if not self.need_editor():
            return
        if self.ask("Remove pin", "Remove this immediate-attention note?", "Remove", True):
            self.lay["notes"].pop(i)
            if self.persist_layout("Note removed"):
                self.refresh()

    def open_article_in_kb(self, i):
        self.kb["sel"] = i
        self.go("knowledge")

    # ═════════════════════════ MACHINE REGISTRY ═════════════════════════
    def build_registry(self):
        page = self.pages["registry"]
        lay = page.reset()
        F, ms, ed = self.floor, self.lay["machines"], self.is_editor
        counts = {k: 0 for k in ORDER}
        for m in ms:
            counts[self.dstat(m["id"])] += 1
        acts = [segment([("floor", "Floor", "layers"), ("list", "List", "list")], "list" if F["list"] else "floor", self.set_floor_view)]
        if not F["list"]:
            acts.append(segment([("visual", "Visual", "grid"), ("schematic", "Schematic", "cpu")], F["mode"], self.set_floor_mode))
            z = QFrame()
            z.setObjectName("seg")
            zh = QHBoxLayout(z)
            zh.setContentsMargins(3, 3, 3, 3)
            zh.setSpacing(2)
            zh.addWidget(btn("", "zout", "seg", lambda: self.zoom(1 / 1.2), "Zoom out"))
            zh.addWidget(btn("", "zin", "seg", lambda: self.zoom(1.2), "Zoom in"))
            acts.append(z)
        acts.append(btn("Finish editing" if F["edit"] else "Edit layout", "check" if F["edit"] else "move", "pri" if F["edit"] else None, self.toggle_edit_floor))
        page_header(lay, "Production floor planner", "SmartVision heartbeat monitoring · click a machine to view its knowledge", acts)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        for k in ORDER:
            b = btn(f"●  {k}   {counts[k]}", None, "chip", lambda k=k: self.set_filter(k))
            setprop(b, "on", "true" if F["filter"] == k else "false")
            b.setStyleSheet(f"QPushButton{{color:{T['ink']};}}")
            chips.addWidget(b)
        if F["filter"]:
            chips.addWidget(btn("Clear filter", "x", "gh", lambda: self.set_filter(None)))
        chips.addStretch(1)
        lay.addLayout(chips)
        if F["edit"]:
            tf, th = card(0, (14, 10, 14, 10))
            tf.setStyleSheet(f"#card{{border:1px solid {T['brand']};}}")
            r = QHBoxLayout()
            r.addWidget(lab("EDIT TOOLS", "sect"))
            for text, ic, cb in (("Machine", "plus", self.add_machine), ("Zone", "zone", lambda: self.add_shape("zone")), ("Label", "type", lambda: self.add_shape("label")), ("Wall", "wall", lambda: self.add_shape("wall"))):
                r.addWidget(btn(text, ic, "sm", cb))
            r.addStretch(1)
            r.addWidget(lab("Drag to move · click a machine to edit · click a shape to delete", "faint"))
            r.addWidget(btn("Save floor plan", "save", "pri", self.save_floor))
            th.addLayout(r)
            lay.addWidget(tf)
        if F["list"]:
            lay.addWidget(self.machine_table())
        else:
            self.view_floor = FloorView(self)
            self.view_floor.setFixedHeight(self.floor_height())
            sc = self.view_floor.scene()
            for s in self.lay["shapes"]:
                sc.addItem(ShapeItem(self, s))
            for m in ms:
                sc.addItem(MachineItem(self, m))
            lay.addWidget(self.view_floor, 1)
            self.view_floor.fit()
            sel = self.machine(F["sel"])
            f, h = card(0, (18, 12, 18, 12))
            r = QHBoxLayout()
            if sel:
                r.addWidget(chip(self.dstat(sel["id"])))
                n = lab(sel["name"])
                n.setStyleSheet("font-weight:700;")
                r.addWidget(n)
                r.addWidget(lab(sel["id"], "mono"))
                r.addStretch(1)
                r.addWidget(btn("View details", "info", "pri", lambda: self.machine_dialog(sel["id"])))
                if ed:
                    r.addWidget(btn("Edit machine", "pencil", None, lambda: self.machine_edit(sel["id"])))
                    r.addWidget(btn("Add knowledge", "plus", None, lambda: self.article_dialog(None, machine=sel["id"])))
            else:
                r.addWidget(lab("Select a machine on the floor to see its status and linked knowledge.", "faint"))
            h.addLayout(r)
            lay.addWidget(f)
        if F["list"]:
            lay.addStretch(1)

    def machine_table(self):
        rows = [m for m in self.lay["machines"] if not self.floor["filter"] or self.dstat(m["id"]) == self.floor["filter"]]
        t = QTableWidget(len(rows), 5)
        t.setHorizontalHeaderLabels(["MACHINE", "STATUS", "SMARTVISION", "MANUAL OVERRIDE", "ARTICLES"])
        t.verticalHeader().setVisible(False)
        t.setShowGrid(False)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, m in enumerate(rows):
            h = self.status.get(m["id"]) or {}
            n = sum(1 for r in self.be.rows if self.link_match(r, m))
            vals = [f"{m['symbol']}  {m['name']}   ({m['id']})", self.dstat(m["id"]), f"{h.get('state', 'Unknown')} — {h.get('reason', '')}",
                    m["status"] if m.get("status") == "Maintenance" else "None", str(n)]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c == 1:
                    it.setForeground(QColor(ST[val][0]))
                t.setItem(i, c, it)
            t.setRowHeight(i, 46)
        t.cellClicked.connect(lambda r, c: self.machine_dialog(rows[r]["id"]))
        t.setMinimumHeight(min(640, 60 + 46 * max(len(rows), 1)))
        f, v = card(0, (0, 0, 0, 0), fill=True)
        v.addWidget(t)
        return f

    @staticmethod
    def link_match(r, m):
        x = str(r.get("machine", "")).strip().lower()
        return bool(x) and x in (m["id"].lower(), str(m["name"]).lower())

    def set_floor_view(self, k):
        self.floor["list"] = k == "list"
        self.refresh()

    def set_floor_mode(self, k):
        self.floor["mode"] = k
        self.refresh()

    def set_filter(self, k):
        self.floor["filter"] = k
        self.refresh()

    def zoom(self, f):
        self.floor["zoom"] = max(0.7, min(1.8, self.floor["zoom"] * f))
        if getattr(self, "view_floor", None) is not None:
            try:
                self.view_floor.fit()
            except RuntimeError:
                pass

    def toggle_edit_floor(self):
        if not self.need_editor():
            return
        self.floor["edit"] = not self.floor["edit"]
        self.refresh()

    def save_floor(self):
        if self.persist_layout("Floor plan, machine statuses and pinboard saved"):
            self.refresh()

    def floor_click(self, kind, ident):
        if kind == "shape":
            if self.floor["edit"] and self.ask("Remove shape", "Remove the selected floor shape?", "Remove", True):
                self.lay["shapes"] = [s for s in self.lay["shapes"] if s["id"] != ident]
                self.layout_dirty = True
                self.refresh()
            return
        self.floor["sel"] = ident
        if self.floor["edit"]:
            self.machine_edit(ident)
        else:
            self.refresh()
            self.machine_dialog(ident)

    def add_machine(self):
        if not self.need_editor():
            return
        used = {m["id"] for m in self.lay["machines"]}
        n = 1
        while f"AVI-{n:02d}" in used:
            n += 1
        m = {"id": f"AVI-{n:02d}", "name": f"AVI {n:02d}", "status": "Idle", "symbol": "▣", "x": 0.5, "y": 0.5}
        self.lay["machines"].append(m)
        self.layout_dirty = True
        self.floor["sel"] = m["id"]
        self.refresh()
        QTimer.singleShot(50, lambda: self.machine_edit(m["id"]))

    def add_shape(self, kind):
        if not self.need_editor():
            return
        text, ok = QInputDialog.getText(self, "Floor object", f"Enter a label for the {kind}:")
        if not ok:
            return
        self.lay["shapes"].append({"id": uuid.uuid4().hex[:12], "type": kind, "label": text.strip(), "x": 0.5, "y": 0.5})
        self.layout_dirty = True
        self.refresh()

    def machine_edit(self, mid):
        if not self.need_editor():
            return
        m = self.machine(mid)
        if not m:
            return
        d = QDialog(self)
        d.setWindowTitle("Machine properties")
        d.setMinimumWidth(460)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Machine properties", "h3"))
        v.addWidget(lab(f"ID {mid} — the stable ID stays unchanged to preserve knowledge links.", "muted", True))
        name = QLineEdit(m["name"])
        st = QComboBox()
        st.addItems(["None", "Maintenance"])
        st.setCurrentText("Maintenance" if m.get("status") == "Maintenance" else "None")
        sym = QComboBox()
        sym.setEditable(True)
        sym.addItems(SYMBOLS)
        sym.setCurrentText(m.get("symbol", "▣"))
        v.addLayout(field("Display name", name))
        v.addLayout(field("Manual override (maintenance only)", st))
        v.addLayout(field("Floor symbol (pick or type your own)", sym))
        row = QHBoxLayout()
        rm = btn("Remove machine", "trash", "dng")
        row.addWidget(rm)
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save changes", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            n, s = name.text().strip(), sym.currentText().strip()
            if not n or not s:
                self.toast("Name and symbol are required.", True)
                return
            m.update(name=n, symbol=s[:4], status="" if st.currentText() == "None" else st.currentText())
            if self.persist_layout("Machine saved"):
                d.accept()
                self.refresh()

        def remove():
            if self.ask("Remove machine", "Remove this machine from the floor registry? Knowledge records remain.", "Remove", True):
                self.lay["machines"] = [x for x in self.lay["machines"] if x["id"] != mid]
                if self.floor["sel"] == mid:
                    self.floor["sel"] = None
                if self.persist_layout("Machine removed"):
                    d.accept()
                    self.refresh()
        go.clicked.connect(submit)
        rm.clicked.connect(remove)
        d.exec()

    def machine_dialog(self, mid):
        m = self.machine(mid)
        if not m:
            return
        d = QDialog(self)
        d.setWindowTitle(f"{m['name']}  ·  {mid}")
        d.resize(560, 700)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 20)
        v.setSpacing(14)
        s = self.dstat(mid)
        h = self.status.get(mid) or {}
        top = QHBoxLayout()
        sy = QLabel(m["symbol"])
        sy.setFixedSize(52, 52)
        sy.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sy.setStyleSheet(f"background:{T[ST[s][2]]};color:{ST[s][0]};border-radius:14px;font-size:24px;")
        top.addWidget(sy)
        col = QVBoxLayout()
        col.setSpacing(0)
        nm = lab(m["name"])
        nm.setStyleSheet("font-size:19px;font-weight:700;")
        col.addWidget(nm)
        col.addWidget(lab(mid, "mono"))
        top.addLayout(col, 1)
        top.addWidget(chip(s))
        v.addLayout(top)
        info = QHBoxLayout()
        for cap, val, sub in (("SMARTVISION", h.get("state", "Unknown"), h.get("reason", "")),
                              ("MANUAL OVERRIDE", m["status"] if m.get("status") == "Maintenance" else "None", "Operator-controlled maintenance only")):
            f, fv = card(2, (14, 12, 14, 12), flat=True)
            fv.addWidget(lab(cap, "sect"))
            t = lab(val)
            t.setStyleSheet("font-size:16px;font-weight:700;")
            fv.addWidget(t)
            fv.addWidget(lab(sub, "faint", True))
            info.addWidget(f)
        v.addLayout(info)
        linked = [r for r in self.be.rows if self.link_match(r, m)]
        v.addWidget(lab(f"MACHINE KNOWLEDGE · {len(linked)}", "sect"))
        lst = QListWidget()
        for r in linked:
            lst.addItem(QListWidgetItem(f"{r['title'] or 'Untitled'}   ·   {r['category'] or 'Uncategorized'}"))
        lst.setMaximumHeight(150)
        prev = QTextBrowser()
        prev.setHtml(f"<p style='color:{T['ink3']}'>{'Select an article to read it.' if linked else 'No linked articles yet. Add articles using this machine ID.'}</p>")

        def pick():
            i = lst.currentRow()
            if 0 <= i < len(linked):
                r = linked[i]
                prev.setHtml(self.article_html(r, False))
        lst.currentRowChanged.connect(lambda _: pick())
        v.addWidget(lst)
        v.addWidget(prev, 1)
        row = QHBoxLayout()
        if self.is_editor:
            row.addWidget(btn("Edit", "pencil", None, lambda: (d.accept(), self.machine_edit(mid))))
            row.addWidget(btn("Add knowledge", "plus", None, lambda: (d.accept(), self.article_dialog(None, machine=mid))))
        row.addStretch(1)
        row.addWidget(btn("Refresh SmartVision status", "refresh", None, lambda: (d.accept(), self.refresh_and_reopen(mid))))
        row.addWidget(btn("Close", None, "pri", d.accept))
        v.addLayout(row)
        d.exec()

    def refresh_and_reopen(self, mid):
        self.status = self.be.status_map()
        self.refresh()
        self.toast("SmartVision status refreshed")
        QTimer.singleShot(80, lambda: self.machine_dialog(mid))

    # ═════════════════════════ WIZARD ═════════════════════════
    def build_wizard(self):
        if self.wiz.get("mode") == "design":
            self.build_flow_designer()
            return
        page = self.pages["wizard"]
        lay = page.reset()
        W = self.wiz
        flows = self.be.load_wizard_flows()
        names = list(flows)
        if not W["issue"] or W["issue"] not in flows:
            W["issue"] = names[0] if names else None
        if not W["machine"] and self.lay["machines"]:
            W["machine"] = self.lay["machines"][0]["id"]
        flow = flows.get(W["issue"])
        graph = is_graph(flow)
        steps = flow if isinstance(flow, list) else []
        page_header(lay, "Guided troubleshooting", "Interactive decision paths and site-approved guidance",
                    [btn("Quick edit", "pencil", None, self.flow_dialog), btn("Design flow chart", "workflow", "pri", self.flow_open)])
        row = QHBoxLayout()
        row.setSpacing(18)
        # left
        f, v = card(10)
        f.setFixedWidth(360)
        card_header(v, "Session setup", "Choose the symptom and machine")
        cb = QComboBox()
        cb.addItems(names)
        if W["issue"]:
            cb.setCurrentText(W["issue"])
        cb.currentTextChanged.connect(self.wiz_set_issue)
        v.addLayout(field("Select symptom", cb))
        mc = QComboBox()
        mc.setEditable(True)
        mc.addItems([m["id"] for m in self.lay["machines"]])
        mc.setCurrentText(W["machine"])
        mc.currentTextChanged.connect(lambda t: W.__setitem__("machine", t))
        v.addLayout(field("Machine ID", mc))
        v.addWidget(lab("ANSWERS SO FAR", "sect"))
        if not W["answers"]:
            v.addWidget(lab("No answers recorded yet.", "faint"))
        for a in W["answers"]:
            r = QFrame()
            r.setObjectName("cardflat")
            rh = QHBoxLayout(r)
            rh.setContentsMargins(10, 8, 10, 8)
            tag = lab(a["v"])
            tag.setStyleSheet(f"font-weight:700;font-size:11px;color:{'#059669' if a['v'] == 'YES' else '#DC2626'};")
            rh.addWidget(tag)
            rh.addWidget(lab(a["q"], None, True), 1)
            v.addWidget(r)
        v.addStretch(1)
        row.addWidget(f)
        # right
        f, v = card(14, (30, 28, 30, 30))
        f.setMinimumHeight(380)
        if W["done"]:
            v.addStretch(1)
            v.addWidget(bubble("ok", "#10B981", T["ok_soft"], 72, 38), 0, Qt.AlignmentFlag.AlignCenter)
            t = lab(W["done"]["title"], "q", True, Qt.AlignmentFlag.AlignCenter)
            v.addWidget(t)
            v.addWidget(lab(W["done"]["text"], "muted", True, Qt.AlignmentFlag.AlignCenter))
            br = QHBoxLayout()
            br.addStretch(1)
            br.addWidget(btn("Copy outcome", "copy", None, self.wiz_copy))
            br.addWidget(btn("Start over", "undo", None, self.wiz_restart))
            br.addWidget(btn("Save as knowledge record", "save", "pri", self.wiz_save))
            br.addStretch(1)
            v.addLayout(br)
            v.addStretch(1)
        elif graph:
            self._wiz_graph_question(v, flow)
        elif steps:
            i = min(W["step"], len(steps) - 1)
            s = steps[i]
            v.addWidget(lab(f"STEP {W['step'] + 1} OF {len(steps)}", "sect"))
            bar = QHBoxLayout()
            bar.setSpacing(6)
            for j in range(len(steps)):
                seg = QFrame()
                seg.setFixedHeight(6)
                seg.setStyleSheet(f"background:{T['brand'] if j <= W['step'] else T['line']};border-radius:3px;")
                bar.addWidget(seg)
            v.addLayout(bar)
            v.addSpacing(10)
            v.addWidget(lab(s.get("question", ""), "q", True))
            if s.get("guidance"):
                v.addWidget(lab("ⓘ   " + s["guidance"], "guide", True))
            v.addSpacing(10)
            ar = QHBoxLayout()
            y = btn("  Yes", "check", "pri", lambda: self.wiz_answer("YES"))
            n = btn("  No", "x", None, lambda: self.wiz_answer("NO"))
            for b in (y, n):
                b.setMinimumSize(150, 52)
                b.setStyleSheet("font-size:15px;")
            ar.addWidget(y)
            ar.addWidget(n)
            ar.addStretch(1)
            v.addLayout(ar)
            v.addStretch(1)
        else:
            v.addWidget(self.empty("route", "No diagnostic steps configured.", ""))
        row.addWidget(f, 1)
        lay.addLayout(row)
        lay.addStretch(1)

    def wiz_set_issue(self, name):
        self.wiz.update(issue=name, step=0, answers=[], done=None, node=None)
        self.refresh()

    def wiz_restart(self):
        self.wiz.update(step=0, answers=[], done=None, node=None)
        self.refresh()

    def wiz_answer(self, val):
        W = self.wiz
        flow = self.be.load_wizard_flows().get(W["issue"], [])
        if is_graph(flow):
            self._wiz_graph_answer(flow, val)
            return
        steps = flow
        if W["done"] or not steps or W["step"] >= len(steps):
            return
        s = steps[W["step"]]
        W["answers"].append({"q": s.get("question", ""), "v": val})
        out = s.get(val.lower())
        W["step"] += 1
        if out:
            W["done"] = {"title": "Outcome", "text": out + "\n\nRecord your observations and follow approved procedures."}
        elif W["step"] >= len(steps):
            W["done"] = {"title": "Checklist complete", "text": "Record observations or escalate as required."}
        self.refresh()

    def wiz_save(self):
        W = self.wiz
        self.article_dialog(None, machine=W["machine"], title=W["issue"] or "", symptoms="; ".join(f"{a['q']} = {a['v']}" for a in W["answers"]))

    def flow_dialog(self):
        if not self.need_editor():
            return
        d = QDialog(self)
        d.setWindowTitle("Wizard editor")
        d.setMinimumWidth(560)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Wizard editor", "h3"))
        v.addWidget(lab("Creates a flow, or replaces an existing flow with the same name.", "muted"))
        n, q = QLineEdit(), QLineEdit()
        y, no = QTextEdit(), QTextEdit()
        y.setFixedHeight(80)
        no.setFixedHeight(80)
        v.addLayout(field("Symptom / flow name", n))
        v.addLayout(field("Diagnostic question", q))
        v.addLayout(field("Approved guidance when YES", y))
        v.addLayout(field("Approved guidance when NO", no))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save flow", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            ok, _ = self.run(self.be.save_wizard_flow, n.text(), q.text(), y.toPlainText(), no.toPlainText(), editor=True, ok_msg="Wizard flow saved")
            if ok:
                d.accept()
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    # ═════════════════════════ KNOWLEDGE ═════════════════════════
    def kb_rows(self):
        q = self.kb["q"].strip().lower()
        out = []
        for i, r in enumerate(self.be.rows):
            if self.kb["cat"] != "all" and (r["category"] or "Uncategorized") != self.kb["cat"]:
                continue
            if q and q not in " ".join(str(r.get(k, "")) for k in FIELDS).lower():
                continue
            out.append((i, r))
        return out

    def article_html(self, r, with_meta=True):
        def esc(s):
            return (str(s or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        sec = f"color:{T['brand']};font-size:11px;font-weight:700;letter-spacing:1px;"
        h = f"<div style='color:{T['ink']};font-size:13px;line-height:150%'>"
        if with_meta:
            h += f"<p style='color:{T['ink3']};font-size:12px'>ID {esc(r['id'])}  ·  {esc(r['machine'] or 'Any machine')}  ·  {esc(r['category'] or 'Uncategorized')}</p>"
            h += f"<h2 style='margin:0 0 6px 0;font-size:20px'>{esc(r['title'] or 'Untitled')}</h2>"
        h += f"<p style='{sec}'>SYMPTOMS</p><p>{esc((r['symptoms'] or '').strip() or 'No information recorded.')}</p>"
        h += f"<p style='{sec}'>RECOMMENDED SOLUTION</p><p>{esc((r['solution'] or '').strip() or 'No information recorded.')}</p>"
        files = self.be.load_attachments().get(str(r.get("id", "")), []) if with_meta else []
        if files:
            h += f"<p style='{sec}'>ATTACHMENTS (click to open)</p>"
            for f in files:
                h += f"<p><a style='color:{T['brand']}' href='att:{esc(f)}'>📎 {esc(f.split('_', 1)[-1])}</a></p>"
        return h + "</div>"

    def build_knowledge(self):
        page = self.pages["knowledge"]
        lay = page.reset()
        acts = [btn("New article", "plus", "pri", lambda: self.article_dialog(None))] if self.is_editor else []
        page_header(lay, "Knowledge library", "Select an article to preview it instantly. Editing is a separate action.", acts)
        sf, sv = card(0, (14, 10, 14, 10))
        self.kb_search = QLineEdit(self.kb["q"])
        self.kb_search.setPlaceholderText("Search title, symptom, machine, solution…")
        self.kb_search.addAction(icon("search", T["ink3"], 17), QLineEdit.ActionPosition.LeadingPosition)
        self.kb_count = lab("", "faint")
        r = QHBoxLayout()
        r.addWidget(self.kb_search, 1)
        r.addWidget(self.kb_count)
        sv.addLayout(r)
        lay.addWidget(sf)
        cats = sorted({r["category"] or "Uncategorized" for r in self.be.rows})
        cr = QHBoxLayout()
        cr.setSpacing(8)
        for key, text in [("all", f"All   {len(self.be.rows)}")] + [(c, c) for c in cats]:
            b = btn(text, None, "chip", lambda k=key: self.kb_set_cat(k))
            setprop(b, "on", "true" if self.kb["cat"] == key else "false")
            cr.addWidget(b)
        cr.addStretch(1)
        lay.addLayout(cr)
        split = QHBoxLayout()
        split.setSpacing(18)
        lf, lv = card(0, (0, 0, 0, 0), fill=True)
        self.kb_table = QTableWidget(0, 4)
        self.kb_table.setHorizontalHeaderLabels(["ID", "ARTICLE", "MACHINE", "CATEGORY"])
        self.kb_table.verticalHeader().setVisible(False)
        self.kb_table.setShowGrid(False)
        self.kb_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.kb_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.kb_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        hh = self.kb_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.kb_table.setMinimumHeight(460)
        lv.addWidget(self.kb_table)
        split.addWidget(lf, 1)
        pf, pv = card(10, (22, 20, 22, 20))
        pf.setFixedWidth(440)
        self.kb_prev = QTextBrowser()
        self.kb_prev.setOpenLinks(False)
        self.kb_prev.anchorClicked.connect(self.kb_anchor)
        pv.addWidget(self.kb_prev, 1)
        self.kb_actions = QHBoxLayout()
        pv.addLayout(self.kb_actions)
        split.addWidget(pf)
        lay.addLayout(split, 1)
        self.kb_search.textChanged.connect(self.kb_on_search)
        self.kb_table.itemSelectionChanged.connect(self.kb_on_select)
        self.kb_table.doubleClicked.connect(lambda _: self.kb_edit())
        self.kb_fill()

    def kb_set_cat(self, k):
        self.kb["cat"] = k
        self.refresh()

    def kb_on_search(self, t):
        self.kb["q"] = t
        self.kb_fill()

    def kb_fill(self):
        rows = self.kb_rows()
        t = self.kb_table
        t.blockSignals(True)
        t.setRowCount(len(rows))
        sel_row = -1
        for n, (i, r) in enumerate(rows):
            for c, val in enumerate((r["id"], r["title"] or "Untitled", r["machine"] or "—", r["category"] or "—")):
                it = QTableWidgetItem(val)
                it.setData(Qt.ItemDataRole.UserRole, i)
                if c == 1:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(n, c, it)
            t.setRowHeight(n, 44)
            if i == self.kb["sel"]:
                sel_row = n
        if sel_row >= 0:
            t.selectRow(sel_row)
        t.blockSignals(False)
        self.kb_count.setText(f"{len(rows)} of {len(self.be.rows)}")
        self.kb_paint()

    def kb_on_select(self):
        items = self.kb_table.selectedItems()
        self.kb["sel"] = items[0].data(Qt.ItemDataRole.UserRole) if items else None
        self.kb_paint()

    def kb_paint(self):
        clear_layout(self.kb_actions)
        i = self.kb["sel"]
        if i is None or i >= len(self.be.rows):
            self.kb_prev.setHtml(f"<div style='color:{T['ink3']};text-align:center;margin-top:80px'><h3>Select an article</h3>Click a row to read its symptoms and recommended solution.</div>")
            return
        self.kb_prev.setHtml(self.article_html(self.be.rows[i]))
        self.kb_actions.addWidget(btn("Copy", "copy", None, self.copy_article))
        if self.is_editor:
            self.kb_actions.addWidget(btn("Edit", "pencil", "pri", self.kb_edit))
            self.kb_actions.addWidget(btn("Attachment", "clip", None, lambda: self.attach_add(self.be.rows[i]["id"])))
            self.kb_actions.addStretch(1)
            self.kb_actions.addWidget(btn("Delete", "trash", "dng", self.kb_delete))

    def kb_edit(self):
        if self.kb["sel"] is not None:
            self.article_dialog(self.kb["sel"])

    def kb_delete(self):
        i = self.kb["sel"]
        if i is None or not self.need_editor():
            return
        if self.ask("Delete article", "Delete the selected record?", "Delete", True):
            ok, _ = self.run(self.be.delete_row, i, editor=True, ok_msg="Article deleted – remember to save the database")
            if ok:
                self.kb["sel"] = None
                self.refresh()

    def kb_anchor(self, url):
        s = url.toString()
        if s.startswith("att:"):
            self.attach_open(s[4:])

    def article_dialog(self, i, machine="", title="", symptoms=""):
        if not self.need_editor():
            return
        r = self.be.rows[i] if i is not None and i < len(self.be.rows) else None
        v0 = r or {"machine": machine, "title": title, "category": "", "symptoms": symptoms, "solution": ""}
        d = QDialog(self)
        d.setWindowTitle("Knowledge record")
        d.resize(700, 700)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Edit article" if r else "New article", "h3"))
        v.addWidget(lab("Knowledge records are stored in the shared CSV database. Remember to save the database.", "muted", True))
        m = QComboBox()
        m.setEditable(True)
        m.addItems([x["id"] for x in self.lay["machines"]])
        m.setCurrentText(v0["machine"])
        c = QLineEdit(v0["category"])
        t = QLineEdit(v0["title"])
        s = QTextEdit()
        s.setPlainText(v0["symptoms"])
        o = QTextEdit()
        o.setPlainText(v0["solution"])
        two = QHBoxLayout()
        two.setSpacing(14)
        two.addLayout(field("Machine", m))
        two.addLayout(field("Category", c))
        v.addLayout(two)
        v.addLayout(field("Title", t))
        v.addLayout(field("Symptoms", s))
        v.addLayout(field("Solution", o))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save article", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            fields = dict(machine=m.currentText(), category=c.text(), title=t.text(), symptoms=s.toPlainText(), solution=o.toPlainText())
            ok, _ = self.run(self.be.upsert_row, i if r else None, fields, editor=True, ok_msg="Article stored – remember to save the database")
            if ok:
                d.accept()
                if self.view not in ("knowledge", "registry"):
                    self.view = "knowledge"
                    self.stack.setCurrentWidget(self.pages["knowledge"])
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    def attach_add(self, article_id):
        if not self.need_editor():
            return
        p, _ = QFileDialog.getOpenFileName(self, "Add attachment", "", "Approved media (*.png *.jpg *.jpeg *.gif *.pdf)")
        if not p:
            return
        try:
            data = base64.b64encode(Path(p).read_bytes()).decode("ascii")
        except OSError as e:
            self.toast(str(e), True)
            return
        ok, _ = self.run(self.be.add_attachment, article_id, Path(p).name, data, editor=True, ok_msg="Attachment added")
        if ok:
            self.refresh()

    def attach_open(self, name):
        p = self.be.attachment_path(name)
        if not p:
            self.toast("Attachment not found.", True)
            return
        if p.suffix.lower() == ".pdf":
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
            return
        d = QDialog(self)
        d.setWindowTitle(name.split("_", 1)[-1])
        d.resize(900, 700)
        v = QVBoxLayout(d)
        pm = QPixmap(str(p))
        l = QLabel()
        l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if pm.isNull():
            l.setText("Image format not supported by this build.")
        else:
            l.setPixmap(pm.scaled(860, 620, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        v.addWidget(l, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Open externally", "file", None, lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))))
        row.addWidget(btn("Close", None, "pri", d.accept))
        v.addLayout(row)
        d.exec()

    # ═════════════════════════ SHIFT CALENDAR ═════════════════════════
    def _shift_parts(self, a, g, s):
        if not a:
            return [] if (g == "all" and s == "all") else None
        if a[0] == "RD":
            return [("RD", None, None)] if s in ("all", "rd") else None
        if s == "rd":
            return None
        parts = (("M", "#F59E0B", f"Group {a[0]}", "M"), ("N", "#FAFAFA", f"Group {a[1]}", "N"), ("–", "#94A3B8", f"Off {a[2]}", "off"))
        if g == "all":
            if s == "all":
                return parts
            return [p for p in parts if p[3] == s]
        for i, p in enumerate(parts):
            if str(a[i]) == g:
                return [p] if s in ("all", p[3]) else None
        return None

    def shift_cards(self, a, g="all", s="all"):
        w = QWidget()
        if not a:
            v = QVBoxLayout(w)
            v.addWidget(self.empty("calendar", "No roster", "Only the supplied 2026 roster is supported."))
            return w
        matched = self._shift_parts(a, g, s)
        if not matched:
            v = QVBoxLayout(w)
            v.addWidget(self.empty("calendar", "No groups match", "Clear the filter or pick another day."))
            return w
        if a[0] == "RD":
            v = QVBoxLayout(w)
            v.addWidget(self.empty("sun", "Rest day", "All three groups (1, 2, 3) are off.", "#10B981"))
            return w
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        slots = ("M", "N", "off")
        keep = [slots.index(p[3]) for p in matched]
        for (name, ic), idx in zip((("MORNING", "sun"), ("NIGHT", "moon"), ("OFF", "clock")), keep):
            g_ = a[idx]
            f, v = card(4, (14, 12, 14, 12), flat=True)
            r = QHBoxLayout()
            i = QLabel()
            i.setPixmap(pix(ic, T["ink3"], 14))
            r.addWidget(i)
            r.addWidget(lab(name, "faint"))
            r.addStretch(1)
            v.addLayout(r)
            gl = lab(f"Group {g_}")
            gl.setStyleSheet("font-size:20px;font-weight:700;")
            v.addWidget(gl)
            h.addWidget(f)
        return w

    def shift_filter_changed(self, key, value):
        self.shift[key] = value
        self.refresh()

    def shift_clear_filters(self):
        self.shift.update(g="all", s="all")
        self.refresh()

    def build_shift(self):
        page = self.pages["shift"]
        lay = page.reset()
        S = self.shift
        fg, fs = S.get("g", "all"), S.get("s", "all")
        mt = lab(f"{MONTHS[S['m'] - 1]} {S['y']}", None, False, Qt.AlignmentFlag.AlignCenter)
        mt.setStyleSheet("font-size:16px;font-weight:700;")
        mt.setMinimumWidth(170)
        acts = [btn("", "left", None, lambda: self.shift_move(-1)), mt, btn("", "right", None, lambda: self.shift_move(1)), btn("Today", None, "pri", self.shift_today)]
        page_header(lay, "Shift calendar", "2026 shift roster · all groups shown equally · M = Morning · N = Night (graveyard)", acts)
        data = self.be.shift_month(S["y"], S["m"])
        cells = [c for wk in data["weeks"] for c in wk]
        matches = [c for c in cells if c["inMonth"] and self._shift_parts(c["assignment"], fg, fs)]
        fb, fv = card(6, (14, 10, 14, 10))
        fr = QHBoxLayout()
        fr.setSpacing(10)
        fr.addWidget(lab("FILTERS", "sect"))
        gb = QComboBox()
        for label, val in (("All groups", "all"), ("Group 1", "1"), ("Group 2", "2"), ("Group 3", "3")):
            gb.addItem(label, val)
        gb.setCurrentIndex(max(0, gb.findData(fg)))
        gb.currentIndexChanged.connect(lambda _: self.shift_filter_changed("g", gb.currentData()))
        fr.addWidget(lab("Group", "muted"))
        fr.addWidget(gb)
        sb = QComboBox()
        for label, val in (("All shifts", "all"), ("Morning", "M"), ("Night", "N"), ("Off", "off"), ("Rest day", "rd")):
            sb.addItem(label, val)
        sb.setCurrentIndex(max(0, sb.findData(fs)))
        sb.currentIndexChanged.connect(lambda _: self.shift_filter_changed("s", sb.currentData()))
        fr.addWidget(lab("Shift", "muted"))
        fr.addWidget(sb)
        fr.addStretch(1)
        if fg != "all" or fs != "all":
            fr.addWidget(lab(f"{len(matches)} matching day{'s' if len(matches) != 1 else ''} this month", "muted"))
            fr.addWidget(btn("Clear filters", None, None, self.shift_clear_filters))
        fv.addLayout(fr)
        lay.addWidget(fb)
        sel_iso = f"{S['y']:04d}-{S['m']:02d}-{S['d']:02d}"
        sc = next((c for c in cells if c["date"] == sel_iso), None)
        f, v = card(8)
        r = QHBoxLayout()
        col = QVBoxLayout()
        col.addWidget(lab("SELECTED DAY", "sect"))
        dl = lab(date(S["y"], S["m"], S["d"]).strftime("%A, %d %B %Y"))
        dl.setStyleSheet("font-size:19px;font-weight:700;")
        col.addWidget(dl)
        r.addLayout(col)
        r.addWidget(self.shift_cards(sc["assignment"] if sc else None, fg, fs), 1)
        v.addLayout(r)
        lay.addWidget(f)
        g = QGridLayout()
        g.setSpacing(8)
        for c, n in enumerate(("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")):
            g.addWidget(lab(n, "faint", False, Qt.AlignmentFlag.AlignCenter), 0, c)
            g.setColumnStretch(c, 1)
        today_iso = date.today().isoformat()
        for n, c in enumerate(cells):
            a = c["assignment"]
            parts = self._shift_parts(a, fg, fs)
            hidden = parts is None
            cell = ClickFrame()
            cell.setObjectName("day")
            cell.setProperty("sel", "true" if c["date"] == sel_iso else "false")
            cell.setProperty("out", "false" if c["inMonth"] else "true")
            cell.setProperty("dim", "true" if hidden else "false")
            cell.setCursor(Qt.CursorShape.PointingHandCursor)
            cell.setMinimumHeight(104)
            cv = QVBoxLayout(cell)
            cv.setContentsMargins(10, 8, 10, 8)
            cv.setSpacing(4)
            num = QLabel(str(c["day"]))
            num.setFixedSize(26, 26)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if c["date"] == today_iso:
                num.setStyleSheet(f"background:{T['brand']};color:#0A0A0A;border-radius:8px;font-weight:700;")
            else:
                num.setStyleSheet(f"font-weight:700;color:{T['ink'] if c['inMonth'] else T['ink3']};")
            cv.addWidget(num)
            if hidden:
                cv.addWidget(lab("—", "faint"))
            elif not a:
                cv.addWidget(lab("No roster", "faint"))
            elif a[0] == "RD":
                rd = lab("REST DAY", None, False, Qt.AlignmentFlag.AlignCenter)
                rd.setStyleSheet(f"background:{T['ok_soft']};color:#10B981;font-weight:700;font-size:11px;border-radius:7px;padding:4px;")
                cv.addStretch(1)
                cv.addWidget(rd)
            else:
                for badge, col, txt, _slot in parts:
                    rr = QHBoxLayout()
                    rr.setSpacing(6)
                    b = QLabel(badge)
                    b.setFixedSize(18, 18)
                    b.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    b.setStyleSheet(f"background:{col};color:#0A0A0A;border-radius:6px;font-size:10px;font-weight:700;")
                    rr.addWidget(b)
                    tl = lab(txt, "muted")
                    tl.setStyleSheet("font-size:11.5px;font-weight:600;")
                    rr.addWidget(tl)
                    rr.addStretch(1)
                    cv.addLayout(rr)
            cell.clicked.connect(lambda d=c["date"]: self.shift_pick(d))
            g.addWidget(cell, 1 + n // 7, n % 7)
        lay.addLayout(g)
        lay.addWidget(lab("Source: supplied 2026 Flex shift calendar cards. Sundays = RD for all · OFF = scheduled off-group · public holidays not included.", "faint", True))
        lay.addStretch(1)

    def shift_move(self, k):
        S = self.shift
        m, y = S["m"] + k, S["y"]
        if m < 1:
            m, y = 12, y - 1
        if m > 12:
            m, y = 1, y + 1
        import calendar as _c
        S.update(y=y, m=m, d=min(S["d"], _c.monthrange(y, m)[1]))
        self.refresh()

    def shift_today(self):
        t = date.today()
        self.shift.update(y=t.year, m=t.month, d=t.day)
        self.refresh()

    def shift_pick(self, iso):
        y, m, d = (int(x) for x in iso.split("-"))
        self.shift.update(y=y, m=m, d=d)
        self.refresh()

    # ═════════════════════════ FLOW-CHART WIZARD ═════════════════════════
    def _wiz_graph_question(self, v, flow):
        W = self.wiz
        nodes = flow["nodes"]
        cur = W.get("node") if W.get("node") in nodes else flow.get("start")
        node = nodes.get(cur)
        if not node:
            v.addWidget(self.empty("route", "This flow chart has no start node.", "Open the designer to fix it."))
            return
        if node["type"] == "outcome":
            W["done"] = {"title": node["text"] or "Outcome", "text": (node.get("guidance") or "Follow site procedures.") + "\n\nRecord your observations and follow approved procedures."}
            self.refresh()
            return
        v.addWidget(lab(f"QUESTION {len(W['answers']) + 1}", "sect"))
        trail = QHBoxLayout()
        trail.setSpacing(6)
        for j in range(len(W["answers"]) + 1):
            seg = QFrame()
            seg.setFixedHeight(6)
            seg.setStyleSheet(f"background:{T['brand']};border-radius:3px;" if j <= len(W["answers"]) else f"background:{T['line']};border-radius:3px;")
            trail.addWidget(seg)
        trail.addStretch(max(1, 6 - len(W["answers"])))
        v.addLayout(trail)
        v.addSpacing(10)
        v.addWidget(lab(node["text"] or "(empty question)", "q", True))
        if node.get("guidance"):
            v.addWidget(lab("ⓘ   " + node["guidance"], "guide", True))
        v.addSpacing(10)
        ar = QHBoxLayout()
        y = btn("  Yes", "check", "pri", lambda: self.wiz_answer("YES"))
        n = btn("  No", "x", None, lambda: self.wiz_answer("NO"))
        for b in (y, n):
            b.setMinimumSize(150, 52)
            b.setStyleSheet("font-size:15px;")
        ar.addWidget(y)
        ar.addWidget(n)
        ar.addStretch(1)
        v.addLayout(ar)
        v.addStretch(1)

    def _wiz_graph_answer(self, flow, val):
        W = self.wiz
        nodes = flow["nodes"]
        cur = W.get("node") if W.get("node") in nodes else flow.get("start")
        node = nodes.get(cur)
        if W["done"] or not node or node["type"] != "question":
            return
        W["answers"].append({"q": node["text"], "v": val})
        nxt = node.get(val.lower())
        tail = "\n\nRecord your observations and follow approved procedures."
        if len(W["answers"]) > 60:
            W["done"] = {"title": "Loop detected", "text": "This flow chart loops back on itself. Ask an editor to check the connections."}
        elif nxt in nodes:
            nn = nodes[nxt]
            if nn["type"] == "outcome":
                W["done"] = {"title": nn["text"] or "Outcome", "text": (nn.get("guidance") or "Follow site procedures.") + tail}
            else:
                W["node"] = nxt
        else:
            W["done"] = {"title": "Checklist complete", "text": "Record observations or escalate as required."}
        self.refresh()

    def flow_open(self):
        if not self.need_editor():
            return
        self.wiz["mode"] = "design"
        self.flow_state.update(graph=None, dirty=False)
        self.refresh()

    def flow_load(self, name):
        flows = self.be.load_wizard_flows()
        FS = self.flow_state
        if name in flows:
            fl = flows[name]
            if is_graph(fl):
                FS.update(name=name, graph=copy.deepcopy(fl), dirty=False)
            else:
                FS.update(name=name, graph=legacy_to_graph(fl if isinstance(fl, list) else []), dirty=True)
        else:
            FS.update(name=name or "New flow", graph=new_graph(), dirty=True)

    def flow_close(self):
        if self.flow_state["dirty"] and not self.ask("Unsaved flow", "Leave the designer and discard unsaved flow changes?", "Discard", True):
            return
        self.flow_state.update(graph=None, dirty=False)
        self.wiz["mode"] = "run"
        self.refresh()

    def flow_save(self):
        FS = self.flow_state
        ok, _ = self.run(self.ex.flows.save_graph, FS["name"], FS["graph"], editor=True, ok_msg="Flow chart saved")
        if ok:
            FS["dirty"] = False
            self.wiz.update(issue=FS["name"].strip(), node=None, step=0, answers=[], done=None)
            self.refresh()

    def flow_new(self):
        name, ok = QInputDialog.getText(self, "New flow", "Name of the new flow (the symptom):")
        name = name.strip()
        if not ok or not name:
            return
        if name in self.be.load_wizard_flows():
            self.toast("A flow with that name already exists.", True)
            return
        if self.flow_state["dirty"] and not self.ask("Unsaved flow", "Discard unsaved changes to the current flow?", "Discard", True):
            return
        self.flow_state.update(name=name, graph=new_graph(), dirty=True)
        self.refresh()

    def flow_delete(self):
        name = self.flow_state["name"]
        if name not in self.be.load_wizard_flows():
            self.toast("This flow has not been saved yet.", True)
            return
        if not self.ask("Delete flow", f"Delete the flow “{name}” permanently?", "Delete", True):
            return
        ok, _ = self.run(self.ex.flows.delete, name, editor=True, ok_msg="Flow deleted")
        if ok:
            self.flow_state.update(graph=None, name=None, dirty=False)
            self.wiz.update(issue=None, node=None, step=0, answers=[], done=None)
            self.refresh()

    def flow_switch(self, name):
        if name == self.flow_state["name"]:
            return
        if self.flow_state["dirty"] and not self.ask("Unsaved flow", "Discard unsaved changes to the current flow?", "Discard", True):
            self.refresh()
            return
        self.flow_load(name)
        self.refresh()

    def build_flow_designer(self):
        page = self.pages["wizard"]
        lay = page.reset()
        FS = self.flow_state
        flows = self.be.load_wizard_flows()
        names = list(flows)
        if FS["graph"] is None:
            self.flow_load(self.wiz.get("issue") or (names[0] if names else "New flow"))
        page_header(lay, "Flow chart designer", "Build the troubleshooting path like a process flow chart",
                    [btn("Back to wizard", "left", None, self.flow_close), btn("Save flow", "save", "pri", self.flow_save)])
        f, v = card(0, (16, 12, 16, 12))
        r = QHBoxLayout()
        r.setSpacing(10)
        r.addWidget(lab("FLOW", "sect"))
        cb = QComboBox()
        shown = list(names)
        if FS["name"] and FS["name"] not in shown:
            shown.append(FS["name"])
        cb.addItems(shown)
        cb.setCurrentText(FS["name"] or "")
        cb.setMinimumWidth(260)
        cb.currentTextChanged.connect(self.flow_switch)
        r.addWidget(cb)
        r.addWidget(btn("New flow", "plus", "sm", self.flow_new))
        r.addWidget(btn("Delete flow", "trash", "dng", self.flow_delete))
        r.addStretch(1)
        st = lab("● Unsaved changes" if FS["dirty"] else "✓ Saved")
        st.setStyleSheet(f"font-weight:600;color:{'#FF9F1C' if FS['dirty'] else '#10B981'};")
        r.addWidget(st)
        v.addLayout(r)
        lay.addWidget(f)
        self.flow_editor = FlowEditor(self)
        lay.addWidget(self.flow_editor, 1)

    # ═════════════════════════ TELEMETRY ═════════════════════════
    def tele_enabled(self):
        return str(self.settings.value("telemetry_on", True)).lower() in ("true", "1", "yes")

    def telemetry_tick(self):
        try:
            self.ex.telemetry.enabled = self.tele_enabled()
            wrote = self.ex.telemetry.tick(self.be.status_map())
            if wrote and self.view == "telemetry" and self.tele["day"] == date.today() and QApplication.activeModalWidget() is None:
                self.refresh()
        except Exception:
            pass

    @staticmethod
    def fmt_dur(sec):
        sec = int(sec)
        if sec < 60:
            return f"{sec}s"
        m, s = divmod(sec, 60)
        if m < 60:
            return f"{m}m {s:02d}s"
        h, m = divmod(m, 60)
        return f"{h}h {m:02d}m"

    def tele_move(self, k):
        from datetime import timedelta
        self.tele["day"] += timedelta(days=k)
        self.refresh()

    def tele_today(self):
        self.tele["day"] = date.today()
        self.refresh()

    def tele_toggle(self):
        self.settings.setValue("telemetry_on", not self.tele_enabled())
        self.refresh()

    def tele_export(self):
        day = self.tele["day"]
        p, _ = QFileDialog.getSaveFileName(self, "Export telemetry", f"Telemetry_{day:%Y-%m-%d}.csv", "CSV (*.csv)")
        if p:
            self.run(self.ex.telemetry.export_csv, day, p, ok_msg="Telemetry exported", audit=True)

    def build_telemetry(self):
        page = self.pages["telemetry"]
        lay = page.reset()
        day = self.tele["day"]
        S = self.ex.telemetry.summary(day)
        mt = lab(day.strftime("%a %d %b %Y"), None, False, Qt.AlignmentFlag.AlignCenter)
        mt.setStyleSheet("font-size:15px;font-weight:700;")
        mt.setMinimumWidth(150)
        page_header(lay, "Telemetry", "Peak hours and event timeline, built from the SmartVision heartbeats",
                    [btn("", "left", None, lambda: self.tele_move(-1)), mt, btn("", "right", None, lambda: self.tele_move(1)),
                     btn("Today", None, None, self.tele_today), btn("Export CSV", "download", "pri", self.tele_export)])
        pk, qt_, up = S["peak"], S["quiet"], S["uptime_pct"]
        rng = lambda h: f"{h['hour']:02d}:00–{(h['hour'] + 1) % 24:02d}:00"
        k = QHBoxLayout()
        k.setSpacing(18)
        k.addWidget(self.kpi("activity", T["brand"], T["brand_soft"], "Peak hour", rng(pk) if pk else "—",
                             f"{pk['run']:.1f} of {pk['n']} machines running" if pk else "No samples logged yet"))
        k.addWidget(self.kpi("clock", "#94A3B8", T["unk_soft"], "Quietest hour", rng(qt_) if qt_ else "—",
                             f"{qt_['run']:.1f} machines running on average" if qt_ else "—"))
        k.addWidget(self.kpi("ok", "#10B981", T["ok_soft"], "Fleet uptime", f"{up:.1f}%" if up is not None else "—", f"{S['samples']} samples logged"))
        k.addWidget(self.kpi("alert", "#EF4444" if S["stop_events"] else "#10B981", T["bad_soft"] if S["stop_events"] else T["ok_soft"],
                             "Stop events", S["stop_events"], f"{S['recoveries']} recoveries"))
        lay.addLayout(k)
        # chart
        f, v = card()
        card_header(v, "Machines running by hour", "Orange = average running · red on top = machines down · white outline = peak hour")
        v.addWidget(HourChart(S["hours"], pk["hour"] if pk else None))
        lay.addWidget(f)
        row = QHBoxLayout()
        row.setSpacing(18)
        f, v = card()
        card_header(v, "Peak hours", "Top three hours by machines running")
        if not S["top"]:
            v.addWidget(self.empty("activity", "Nothing logged for this day", "Leave the app open and samples appear here every minute."))
        for i, h in enumerate(S["top"]):
            r = QHBoxLayout()
            n = QLabel(str(i + 1))
            n.setFixedSize(30, 30)
            n.setAlignment(Qt.AlignmentFlag.AlignCenter)
            n.setStyleSheet(f"background:{T['brand'] if i == 0 else T['surface2']};color:{T['on_brand'] if i == 0 else T['ink2']};border-radius:9px;font-weight:700;")
            r.addWidget(n)
            col = QVBoxLayout()
            col.setSpacing(0)
            t = lab(rng(h))
            t.setStyleSheet("font-weight:700;")
            col.addWidget(t)
            col.addWidget(lab(f"{h['run']:.1f} of {h['n']} machines · {h['util']}% utilisation", "faint"))
            r.addLayout(col, 1)
            v.addLayout(r)
        if S["worst_down"]:
            v.addWidget(lab(f"Most machines down: {rng(S['worst_down'])} ({S['worst_down']['down']:.1f} on average)", "muted", True))
        if S["busiest_stops"]:
            v.addWidget(lab(f"Most stop events: {rng(S['busiest_stops'])} ({S['busiest_stops']['stops']})", "muted", True))
        v.addStretch(1)
        row.addWidget(f, 1)
        f, v = card()
        on = self.tele_enabled()
        card_header(v, "Logging", "Where the timeline is stored")
        v.addWidget(lab(("● Logging is ON" if on else "○ Logging is OFF on this PC"), None))
        v.addWidget(lab("One sample per minute plus every machine state change, while this app is open. If several PCs run the app, only one writes at a time.", "faint", True))
        p = lab(str(self.ex.telemetry.day_file(day)), "mono", True)
        p.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(p)
        v.addWidget(btn("Turn logging off" if on else "Turn logging on", "power", None, self.tele_toggle))
        v.addStretch(1)
        row.addWidget(f, 1)
        lay.addLayout(row)
        # timeline
        f, v = card()
        tl = S["timeline"]
        search = QLineEdit()
        search.setPlaceholderText("Filter timeline…")
        search.setFixedWidth(240)
        card_header(v, "Event timeline", f"{len(tl)} state changes on {day:%d %b %Y}", search)
        if not tl:
            v.addWidget(self.empty("clock", "No state changes logged", "Stops, recoveries and maintenance flags appear here."))
        else:
            names = {m["id"]: m["name"] for m in self.lay["machines"]}
            t = QTableWidget(len(tl), 4)
            t.setHorizontalHeaderLabels(["TIME", "MACHINE", "CHANGE", "DURATION"])
            t.verticalHeader().setVisible(False)
            t.setShowGrid(False)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            for i, e in enumerate(tl):
                vals = [e["t"].strftime("%H:%M:%S"), f"{names.get(e['id'], e['id'])}  ({e['id']})", f"{e['from']}  →  {e['to']}",
                        ("ongoing · " if e["ongoing"] else "") + self.fmt_dur(e["seconds"])]
                for c, val in enumerate(vals):
                    it = QTableWidgetItem(val)
                    if c == 2:
                        it.setForeground(QColor(ST.get(e["to"], ST["Unknown"])[0]))
                    t.setItem(i, c, it)
                t.setRowHeight(i, 40)
            t.setMinimumHeight(min(520, 56 + 40 * len(tl)))

            def filt(txt):
                q = txt.lower()
                for i in range(t.rowCount()):
                    t.setRowHidden(i, bool(q) and not any(q in (t.item(i, c).text().lower()) for c in range(4)))
            search.textChanged.connect(filt)
            v.addWidget(t)
        lay.addWidget(f)
        lay.addStretch(1)

    # ═════════════════════════ TOOLS LAUNCHER ═════════════════════════
    # ═════════════════════════ EARLY WARNING SYSTEM ═════════════════════════
    def ews_run_all(self):
        ok, rows = self.run(self.ex.ews.check_all, audit=False)
        if ok:
            rows = rows or []
            bad = sum(1 for r in rows if r.get("state") in ("crit", "warn", "error"))
            self.audit("EWS checks run", f"{len(rows)} monitors · {bad} warning(s)")
            self.toast(f"EWS checks complete — {bad} warning{'s' if bad != 1 else ''}")
            self.refresh()

    def ews_run_one(self, mid):
        ok, r = self.run(self.ex.ews.run_monitor, mid, audit=False)
        if ok:
            self.audit("EWS monitor run", f"{r.get('name', mid)} · {r.get('state')}")
            self.toast(f"{r.get('name', mid)}: {r.get('state')}")
            self.refresh()

    def ews_open_scripts(self):
        d = self.ex.ews.scripts_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))
        except OSError as exc:
            self.toast(str(exc), True)

    def ews_monitor_dialog(self, existing=None):
        if not self.need_editor():
            return
        ews = self.ex.ews
        if existing and existing.get("discovered"):
            QMessageBox.information(self, "Script monitor",
                                    f"“{existing['name']}” is defined by {Path(existing['script']).name} in EWS/Scripts.\n\n"
                                    "Edit the # EWS-NAME, EWS-UNIT, EWS-WARN, EWS-CRIT and EWS-DIR header comments in that "
                                    "script to change it, or remove the .ps1 file to remove the monitor.")
            return
        ex = existing or {}
        d = QDialog(self)
        d.setWindowTitle("Edit EWS monitor" if existing else "Add EWS monitor")
        d.setMinimumWidth(520)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(11)
        v.addWidget(lab("Edit EWS monitor" if existing else "Add EWS monitor", "h3"))
        v.addWidget(lab("Saved in EWS/Monitors.json and picked up immediately — no app update needed.", "faint", True))
        name = QLineEdit(ex.get("name", ""))
        v.addLayout(field("Monitor name", name))
        kind = QComboBox()
        kind.addItem("Storage path (disk or folder usage over time)", "storage")
        kind.addItem("PowerShell script (.ps1)", "ps1")
        if ex.get("kind") == "ps1":
            kind.setCurrentIndex(1)
        v.addLayout(field("Type", kind))
        def row_field(text, widget):
            box = QWidget()
            bv = QVBoxLayout(box)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(5)
            bv.addLayout(field(text, widget))
            return box

        path = QLineEdit(ex.get("path", ""))
        path_btn = btn("Browse", "folder", "gh", lambda: self._ews_pick_dir(path))
        path_wrap = QWidget()
        pw = QHBoxLayout(path_wrap)
        pw.setContentsMargins(0, 0, 0, 0)
        pw.addWidget(path, 1)
        pw.addWidget(path_btn)
        path_box = row_field("Folder or drive to track", path_wrap)
        v.addWidget(path_box)
        measure = QComboBox()
        for k, (lbl, unit, direction_, warn, crit) in ews.MEASURES.items():
            measure.addItem(f"{lbl} ({unit})", k)
        if ex.get("measure"):
            i = measure.findData(ex["measure"])
            if i >= 0:
                measure.setCurrentIndex(i)
        measure_box = row_field("Storage measure", measure)
        v.addWidget(measure_box)
        scr = QLineEdit(ex.get("script", ""))
        scr_btn = btn("Browse", "file", "gh", lambda: self._ews_pick_script(scr))
        scr_wrap = QWidget()
        sw = QHBoxLayout(scr_wrap)
        sw.setContentsMargins(0, 0, 0, 0)
        sw.addWidget(scr, 1)
        sw.addWidget(scr_btn)
        scr_box = row_field("PowerShell monitoring script", scr_wrap)
        v.addWidget(scr_box)
        th = QHBoxLayout()
        th.setSpacing(10)
        warn, crit = QLineEdit("" if ex.get("warn") is None else f"{ex['warn']:g}"), QLineEdit("" if ex.get("crit") is None else f"{ex['crit']:g}")
        th.addLayout(field("Warn when value reaches", warn), 1)
        th.addLayout(field("Critical when value reaches", crit), 1)
        v.addLayout(th)
        direction = QComboBox()
        direction.addItem("Higher is worse (usage, folder size)", "above")
        direction.addItem("Lower is worse (free space, free %)", "below")
        if ex.get("direction") == "below":
            direction.setCurrentIndex(1)
        direction_box = row_field("Script threshold direction (ignored by storage measures)", direction)
        v.addWidget(direction_box)
        note = QLineEdit(ex.get("note", ""))
        v.addLayout(field("Note (optional)", note))
        enabled = QCheckBox("Monitor is enabled")
        enabled.setChecked(bool(ex.get("enabled", True)))
        v.addWidget(enabled)

        def sync_kind():
            is_storage = kind.currentData() == "storage"
            path_box.setVisible(is_storage)
            measure_box.setVisible(is_storage)
            scr_box.setVisible(not is_storage)
            direction_box.setVisible(not is_storage)
        kind.currentIndexChanged.connect(sync_kind)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save monitor", "check", "pri")
        go.setDefault(True)
        row.addWidget(go)
        v.addLayout(row)

        def accept():
            data = dict(name=name.text(), kind=kind.currentData(), path=path.text(), measure=measure.currentData(),
                        script=scr.text(), warn=warn.text(), crit=crit.text(), direction=direction.currentData(),
                        note=note.text(), enabled=enabled.isChecked())
            if existing:
                ok, _ = self.run(ews.update_monitor, existing["id"], data, audit=False)
            else:
                ok, _ = self.run(ews.add_monitor, data, audit=False)
            if ok:
                self.audit("EWS monitor " + ("updated" if existing else "added"), data["name"])
                self.toast("EWS monitor saved")
                d.accept()
                self.refresh()
        go.clicked.connect(accept)
        sync_kind()
        name.setFocus()
        d.exec()

    def _ews_pick_dir(self, edit):
        p = QFileDialog.getExistingDirectory(self, "Choose a folder or drive to track")
        if p:
            edit.setText(p)

    def _ews_pick_script(self, edit):
        start = str(self.ex.ews.scripts_dir() if self.ex.ews.scripts_dir().exists() else Path.home())
        p, _ = QFileDialog.getOpenFileName(self, "Choose a PowerShell monitoring script", start, "PowerShell scripts (*.ps1)")
        if p:
            edit.setText(p)

    def ews_remove_monitor(self, m):
        if not self.need_editor():
            return
        if QMessageBox.question(self, "Remove monitor", f"Remove EWS monitor “{m['name']}”?\n\nIts stored history stays in EWS/Storage.") != QMessageBox.StandardButton.Yes:
            return
        ok, _ = self.run(self.ex.ews.remove_monitor, m["id"], audit=False)
        if ok:
            self.audit("EWS monitor removed", m["name"])
            self.toast("EWS monitor removed")
            self.refresh()

    def ews_add_script_file(self):
        if not self.need_editor():
            return
        start = str(self.ex.ews.scripts_dir() if self.ex.ews.scripts_dir().exists() else Path.home())
        p, _ = QFileDialog.getOpenFileName(self, "Add a .ps1 monitoring script", start, "PowerShell scripts (*.ps1);;All files (*.*)")
        if not p:
            return
        ok, dest = self.run(self.ex.ews.add_script, p, audit=False)
        if ok:
            self.audit("EWS script added", Path(dest).name)
            self.toast(f"Script added — {Path(dest).name} is now an EWS monitor")
            self.refresh()

    def ews_new_script_dialog(self):
        if not self.need_editor():
            return
        v = self.form_dialog("New EWS monitoring script",
                             "Writes a ready-to-edit .ps1 into EWS/Scripts. It shows up as an EWS monitor automatically — no app update needed.",
                             [("name", "Script name (no .ps1 needed)", False, ""), ("synopsis", "What should it measure?", False, "")],
                             "Create script", "plus")
        if v:
            ok, dest = self.run(self.ex.ews.create_script, v["name"], v["synopsis"], audit=False)
            if ok:
                self.audit("EWS script created", Path(dest).name)
                self.toast(f"Created {Path(dest).name} in EWS/Scripts")
                self.ews_open_scripts()
                self.refresh()

    def build_ews(self):
        page = self.pages["ews"]
        lay = page.reset()
        ews = self.ex.ews
        monitors = ews.monitors()
        results = ews.last_results()
        rows = ews.sorted_results(results)
        bad = sum(1 for r in rows if r.get("state") in ("crit", "warn", "error"))
        crit = sum(1 for r in rows if r.get("state") == "crit")
        storage_n = sum(1 for m in monitors if m["kind"] == "storage")
        acts = [btn("Run all checks", "play", "pri", self.ews_run_all),
                btn("Add monitor", "plus", None, lambda: self.ews_monitor_dialog(None)),
                btn("Add .ps1", "terminal", "gh", self.ews_add_script_file),
                btn("New script", "file", "gh", self.ews_new_script_dialog)]
        page_header(lay, "Early Warning System",
                    "Storage tracking and monitoring scripts that warn you before a machine goes down.", acts)
        kg = QHBoxLayout()
        kg.setSpacing(14)
        kg.addWidget(self.kpi("shield", T["brand"], T["brand_soft"], "EWS monitors", len(monitors), f"{storage_n} storage · {len(monitors) - storage_n} script"), 1)
        kg.addWidget(self.kpi("alert", "#EF5B5B" if bad else T["brand"], T["bad_soft"] if bad else T["brand_soft"], "Open warnings", bad, f"{crit} critical"), 1)
        kg.addWidget(self.kpi("disk", "#F2A93B", T["att_soft"], "Storage samples", sum(len(ews.history(m["id"], 500)) for m in monitors if m["kind"] == "storage"), "Recorded over time in EWS/Storage"), 1)
        lay.addLayout(kg)
        if not monitors:
            f, v = card()
            v.addWidget(self.empty("shield", "No EWS monitors yet", "Add a storage path or drop a .ps1 script into EWS/Scripts — both appear here automatically."))
            v.addWidget(btn("Add storage monitor", "plus", "pri", lambda: self.ews_monitor_dialog(None)), 0, Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(f)
        for m in monitors:
            r = results.get(m["id"], {})
            state = r.get("state", "unknown")
            label, c, softk = self.EWS_META.get(state, self.EWS_META["unknown"])
            f, v = card(10, (16, 12, 16, 12))
            top = QHBoxLayout()
            top.setSpacing(12)
            top.addWidget(bubble("disk" if m["kind"] == "storage" else "shield", c, T[softk], 40, 20))
            tl = QVBoxLayout()
            tl.setSpacing(2)
            t = lab(m["name"], None, True)
            t.setStyleSheet("font-weight:700;font-size:13.5px;")
            tl.addWidget(t)
            if m["kind"] == "storage":
                ml = ews.MEASURES.get(m.get("measure"), ("",))
                desc = f"Storage · {m.get('path')} · {ml[0]} · warn {m.get('warn')} / crit {m.get('crit')}"
            else:
                desc = f"PowerShell script · {Path(m.get('script', '')).name}"
                if m.get("warn") is not None or m.get("crit") is not None:
                    desc += f" · warn {m.get('warn') if m.get('warn') is not None else '—'} / crit {m.get('crit') if m.get('crit') is not None else '—'} ({m.get('direction', 'above')})"
            tl.addWidget(lab(desc, "faint", True))
            if r.get("message"):
                tl.addWidget(lab(r["message"], "muted", True))
            top.addLayout(tl, 1)
            if m["kind"] == "storage":
                hist = [h["v"] for h in ews.history(m["id"], 30)]
                top.addWidget(Sparkline(hist, c), 0, Qt.AlignmentFlag.AlignVCenter)
            vv = QVBoxLayout()
            vv.setSpacing(2)
            val = lab(ews.format_value(r) if r else "—", None, False, Qt.AlignmentFlag.AlignRight)
            val.setStyleSheet(f"font-weight:800;font-size:20px;color:{c};")
            vv.addWidget(val)
            pill = QLabel(f"●  {label}")
            pill.setStyleSheet(f"background:{T[softk]};color:{c};border-radius:11px;padding:3px 10px;font-weight:600;font-size:12px;")
            pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            vv.addWidget(pill, 0, Qt.AlignmentFlag.AlignRight)
            top.addLayout(vv)
            top.addWidget(iconbtn("play", lambda mid=m["id"]: self.ews_run_one(mid), "gh", "Run this monitor now"))
            if not m.get("discovered"):
                top.addWidget(iconbtn("pencil", lambda mm=m: self.ews_monitor_dialog(mm), "gh", "Edit monitor"))
                top.addWidget(iconbtn("trash", lambda mm=m: self.ews_remove_monitor(mm), "gh", "Remove monitor", color=T["ink3"]))
            v.addLayout(top)
            if state in ("crit", "warn", "error"):
                bar = QFrame()
                bar.setFixedHeight(4)
                bar.setStyleSheet(f"background:{c};border-radius:2px;")
                v.addWidget(bar)
            lay.addWidget(f)
        f, v = card()
        h = lab("Make your own monitor — no app update", None)
        h.setStyleSheet("font-weight:700;")
        v.addWidget(h)
        v.addWidget(lab(f"Storage: click Add monitor and pick any folder or drive; samples are recorded in EWS/Storage.", "muted", True))
        v.addWidget(lab(f"Scripts: drop any .ps1 into {ews.scripts_dir()} (or click Add .ps1). It prints a number or value=N; "
                        "# EWS-NAME / EWS-UNIT / EWS-WARN / EWS-CRIT / EWS-DIR header comments set its label and thresholds.", "muted", True))
        hb = QHBoxLayout()
        hb.addWidget(btn("Open scripts folder", "folder", "gh", self.ews_open_scripts))
        hb.addWidget(btn("New script…", "plus", "gh", self.ews_new_script_dialog))
        hb.addStretch(1)
        v.addLayout(hb)
        lay.addWidget(f)
        if rows:
            lay.addWidget(lab("Latest check results", "eyebrow"))
            f, v = card(8)
            for r in rows:
                label, c, softk = self.EWS_META.get(r.get("state"), self.EWS_META["unknown"])
                at = r.get("at", "")
                try:
                    at = datetime.fromisoformat(at).strftime("%d %b %H:%M")
                except ValueError:
                    pass
                row_w = row_item("disk" if r.get("kind") == "storage" else "shield", c, T[softk],
                                 f"{r.get('name', 'Monitor')} — {label}", f"{ews.format_value(r)} · {at}",
                                 trailing=lab(label, "faint"), cb=lambda: None)
                v.addWidget(row_w)
            lay.addWidget(f)

    def build_tools(self):
        page = self.pages["tools"]
        lay = page.reset()
        TS = self.ex.tools
        data = TS.load()
        tools = TS.scan(include_hidden=self.tools_state["hidden"])
        acts = [btn("Rescan", "refresh", None, self.refresh)]
        if self.is_editor:
            acts += [btn("Add script", "plus", None, self.tools_add_script), btn("Add folder", "folderplus", "pri", self.tools_add_folder)]
        page_header(lay, "Tools launcher", "Run your PowerShell tools in one click — point it at any folder of .ps1 scripts", acts)
        if data["folders"] or data["extra"]:
            f, v = card(8, (18, 14, 18, 14))
            v.addWidget(lab("TOOL FOLDERS", "sect"))
            for fo in data["folders"]:
                r = QHBoxLayout()
                ic = QLabel()
                ic.setPixmap(pix("folder", T["brand"], 18))
                r.addWidget(ic)
                n = lab(fo.get("label") or Path(fo["path"]).name)
                n.setStyleSheet("font-weight:600;")
                r.addWidget(n)
                r.addWidget(lab(fo["path"] + ("   (+ sub-folders)" if fo.get("recursive") else ""), "mono"))
                r.addStretch(1)
                if not Path(fo["path"]).is_dir():
                    r.addWidget(lab("folder not found", "faint"))
                if self.is_editor:
                    r.addWidget(iconbtn("x", lambda p=fo["path"]: self.tools_remove_folder(p), "gh", "Remove this folder", color=T["ink3"]))
                v.addLayout(r)
            if data["extra"]:
                v.addWidget(lab(f"{len(data['extra'])} individually added script(s)", "faint"))
            lay.addWidget(f)
        sf = QLineEdit(self.tools_state["q"])
        sf.setPlaceholderText("Search tools…")
        sf.addAction(icon("search", T["ink3"], 17), QLineEdit.ActionPosition.LeadingPosition)
        sf.setMaximumWidth(420)
        lay.addWidget(sf)
        host = QWidget()
        host.setObjectName("pageinner")
        self.tools_grid = QGridLayout(host)
        self.tools_grid.setContentsMargins(0, 0, 0, 0)
        self.tools_grid.setSpacing(16)
        for c in range(3):
            self.tools_grid.setColumnStretch(c, 1)
        lay.addWidget(host)
        self._tools_all = tools
        sf.textChanged.connect(self.tools_filter)
        self.tools_fill()
        if not tools:
            lay.addWidget(self.empty("terminal", "No tools yet", "Unlock the editor, press “Add folder” and pick a folder that contains your .ps1 scripts."))
        lay.addStretch(1)

    def tools_filter(self, txt):
        self.tools_state["q"] = txt
        self.tools_fill()

    def tools_fill(self):
        clear_layout(self.tools_grid)
        q = self.tools_state["q"].strip().lower()
        shown = [t for t in self._tools_all if not q or q in (t["name"] + " " + t["desc"] + " " + t["group"] + " " + t["path"]).lower()]
        cols = 3 if self.width() > 1500 else 2
        for i, tool in enumerate(shown):
            self.tools_grid.addWidget(self.tool_card(tool), i // cols, i % cols, Qt.AlignmentFlag.AlignTop)

    def tool_card(self, tool):
        f, v = card(8, (18, 16, 18, 16))
        f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(bubble("terminal", T["brand"], T["brand_soft"], 42, 21))
        col = QVBoxLayout()
        col.setSpacing(1)
        n = lab(tool["name"], None, True)
        n.setStyleSheet("font-size:14px;font-weight:700;")
        col.addWidget(n)
        col.addWidget(lab(tool["group"], "faint"))
        top.addLayout(col, 1)
        v.addLayout(top)
        d = lab(tool["desc"] or "No comment found at the top of this script.", "muted", True)
        v.addWidget(d)
        badges = QHBoxLayout()
        for txt, on in (("ADMIN", tool["admin"]), ("KEEPS WINDOW OPEN", tool["keep_open"]), ("HIDDEN", tool["hidden"]), ("FILE MISSING", not tool["exists"])):
            if on:
                b = lab(txt, "tag")
                badges.addWidget(b)
        badges.addStretch(1)
        v.addLayout(badges)
        pl = lab(tool["path"], "mono", True)
        pl.setStyleSheet(f"color:{T['ink3']};font-size:11px;")
        v.addWidget(pl)
        row = QHBoxLayout()
        go = btn("Launch", "play", "pri", lambda t=tool: self.tools_launch(t))
        go.setEnabled(tool["exists"])
        row.addWidget(go)
        row.addStretch(1)
        if self.is_editor:
            row.addWidget(iconbtn("pencil", lambda t=tool: self.tools_edit(t), "gh", "Settings for this tool", color=T["ink3"]))
        v.addLayout(row)
        return f

    def tools_launch(self, tool):
        extra = "\nRuns as administrator." if tool["admin"] else ""
        if not self.ask("Launch tool", f"Run “{tool['name']}”?\n\n{tool['path']}{extra}", "Launch"):
            return
        self.run(self.ex.tools.launch, tool, ok_msg=f"Launched {tool['name']}", audit=True, detail=tool["name"])

    def tools_add_folder(self):
        if not self.need_editor():
            return
        d = QDialog(self)
        d.setWindowTitle("Add tools folder")
        d.setMinimumWidth(560)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Add a tools folder", "h3"))
        v.addWidget(lab("Every .ps1 script inside it becomes a tool you can launch.", "muted", True))
        path = QLineEdit()
        path.setPlaceholderText(r"C:\Tools\AVI")
        br = btn("Browse…", "folder", "sm")
        pr = QHBoxLayout()
        pr.addWidget(path, 1)
        pr.addWidget(br)
        box = QVBoxLayout()
        box.addWidget(lab("FOLDER", "faint"))
        box.addLayout(pr)
        v.addLayout(box)
        label = QLineEdit()
        label.setPlaceholderText("Optional group name, e.g. Vision tools")
        v.addLayout(field("Group name", label))
        rec = QCheckBox("Include sub-folders")
        v.addWidget(rec)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Add folder", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def browse():
            p = QFileDialog.getExistingDirectory(self, "Choose the folder that holds your .ps1 tools", path.text() or str(Path.home()))
            if p:
                path.setText(p)
        br.clicked.connect(lambda _=False: browse())

        def submit():
            ok, _ = self.run(self.ex.tools.add_folder, path.text(), rec.isChecked(), label.text(), editor=True, ok_msg="Folder added")
            if ok:
                d.accept()
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    def tools_add_script(self):
        if not self.need_editor():
            return
        p, _ = QFileDialog.getOpenFileName(self, "Add a PowerShell script", str(Path.home()), "PowerShell scripts (*.ps1)")
        if p:
            ok, _ = self.run(self.ex.tools.add_script, p, editor=True, ok_msg="Script added")
            if ok:
                self.refresh()

    def tools_remove_folder(self, path):
        if self.ask("Remove folder", f"Stop listing tools from this folder?\n\n{path}\n\nThe scripts themselves are not deleted.", "Remove", True):
            ok, _ = self.run(self.ex.tools.remove_folder, path, editor=True, ok_msg="Folder removed")
            if ok:
                self.refresh()

    def tools_edit(self, tool):
        if not self.need_editor():
            return
        d = QDialog(self)
        d.setWindowTitle("Tool settings")
        d.setMinimumWidth(560)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Tool settings", "h3"))
        v.addWidget(lab(tool["path"], "mono", True))
        v.addWidget(lab("The description shown on the card is read from the first # comment in the script itself.", "faint", True))
        name, args = QLineEdit(tool["name"]), QLineEdit(tool["args"])
        args.setPlaceholderText("Optional arguments passed to the script, e.g. -Force")
        v.addLayout(field("Display name", name))
        v.addLayout(field("Arguments", args))
        adm, keep, hid = QCheckBox("Run as administrator (Windows will ask for permission)"), QCheckBox("Keep the PowerShell window open after it finishes"), QCheckBox("Hide this tool from the launcher")
        adm.setChecked(tool["admin"])
        keep.setChecked(tool["keep_open"])
        hid.setChecked(tool["hidden"])
        for c in (adm, keep, hid):
            v.addWidget(c)
        row = QHBoxLayout()
        extra = any(os.path.normcase(x) == tool["key"] for x in map(os.path.normcase, self.ex.tools.load()["extra"]))
        if extra:
            rm = btn("Remove from list", "trash", "dng")
            row.addWidget(rm)

            def remove():
                ok, _ = self.run(self.ex.tools.remove_script, tool["path"], editor=True, ok_msg="Script removed")
                if ok:
                    d.accept()
                    self.refresh()
            rm.clicked.connect(remove)
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            ok, _ = self.run(self.ex.tools.set_override, tool["path"], editor=True, ok_msg="Tool saved", name=name.text(),
                             args=args.text(), admin=adm.isChecked(), keep_open=keep.isChecked(), hidden=hid.isChecked())
            if ok:
                d.accept()
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    # ═════════════════════════ REMOTE DESKTOP FLEET ═════════════════════════
    def build_remote(self):
        page = self.pages["remote"]
        lay = page.reset()
        data = self.ex.fleet.load()
        cats = data["categories"]
        R = self.remote
        if cats and R["cat"] not in [c["id"] for c in cats]:
            R["cat"] = cats[0]["id"]
        acts = [btn("Check all", "refresh", None, self.remote_check_all)]
        if self.is_editor:
            acts.append(btn("Add category", "folderplus", "pri", self.remote_add_category))
        page_header(lay, "Remote fleet", "Group your machines into categories and open Remote Desktop with one click", acts)
        row = QHBoxLayout()
        row.setSpacing(18)
        # categories
        f, v = card(6, (14, 16, 14, 16))
        f.setFixedWidth(300)
        v.addWidget(lab("CATEGORIES", "sect"))
        if not cats:
            v.addWidget(lab("No categories yet.", "faint"))
        for c in cats:
            on = c["id"] == R["cat"]
            cf = ClickFrame()
            cf.setCursor(Qt.CursorShape.PointingHandCursor)
            cf.setStyleSheet(f"ClickFrame{{border-radius:12px;background:{T['brand_soft'] if on else 'transparent'};}} ClickFrame:hover{{background:{T['brand_soft'] if on else T['surface2']};}}")
            ch = QHBoxLayout(cf)
            ch.setContentsMargins(12, 10, 10, 10)
            ic = QLabel()
            ic.setPixmap(pix("cat", T["brand"] if on else T["ink3"], 19))
            ch.addWidget(ic)
            nm = lab(c["name"])
            nm.setStyleSheet(f"font-weight:{'700' if on else '500'};color:{T['brand_ink'] if on else T['ink']};")
            ch.addWidget(nm, 1)
            cnt = lab(str(len(c["machines"])), "tag")
            ch.addWidget(cnt)
            cf.clicked.connect(lambda cid=c["id"]: self.remote_select(cid))
            v.addWidget(cf)
        v.addStretch(1)
        if self.is_editor and R["cat"]:
            v.addWidget(btn("Rename category", "pencil", "sm", self.remote_rename_category))
            v.addWidget(btn("Delete category", "trash", "dng", self.remote_delete_category))
        row.addWidget(f)
        # machines
        cat = next((c for c in cats if c["id"] == R["cat"]), None)
        f, v = card()
        if not cat:
            v.addWidget(self.empty("monitor", "No machines yet", "Unlock the editor, add a category (for example “Line 1”), then add its machines."))
        else:
            sf = QLineEdit(R["q"])
            sf.setPlaceholderText("Search this category…")
            sf.setFixedWidth(240)
            right = QWidget()
            rl = QHBoxLayout(right)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.addWidget(sf)
            if self.is_editor:
                rl.addWidget(btn("Add machine", "plus", "pri", self.remote_machine_dialog))
            card_header(v, cat["name"], f"{len(cat['machines'])} machine(s)", right)
            host = QWidget()
            self.remote_box = QVBoxLayout(host)
            self.remote_box.setContentsMargins(0, 0, 0, 0)
            self.remote_box.setSpacing(8)
            v.addWidget(host)
            self._remote_cat = cat
            sf.textChanged.connect(self.remote_filter)
            self.remote_fill()
            v.addStretch(1)
        row.addWidget(f, 1)
        lay.addLayout(row)
        lay.addStretch(1)

    def remote_select(self, cid):
        self.remote["cat"] = cid
        self.refresh()

    def remote_filter(self, txt):
        self.remote["q"] = txt
        self.remote_fill()

    def remote_fill(self):
        if self.view != "remote" or getattr(self, "remote_box", None) is None:
            return
        try:
            clear_layout(self.remote_box)
        except RuntimeError:
            return
        cat = getattr(self, "_remote_cat", None)
        if not cat:
            return
        q = self.remote["q"].strip().lower()
        ms = [m for m in cat["machines"] if not q or q in (m["name"] + m["host"] + m["user"] + m["note"]).lower()]
        if not ms:
            self.remote_box.addWidget(self.empty("monitor", "No machines here", "Add a machine with its IP address and user." if self.is_editor else "Ask an editor to add machines."))
        for m in ms:
            r = QFrame()
            r.setObjectName("cardflat")
            h = QHBoxLayout(r)
            h.setContentsMargins(14, 10, 10, 10)
            h.setSpacing(12)
            st = self.remote["online"].get(m["id"])
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{'#10B981' if st else '#EF4444' if st is False else T['ink3']};font-size:16px;")
            dot.setToolTip("Reachable on the RDP port" if st else "Not reachable" if st is False else "Not checked yet — press “Check all”")
            h.addWidget(dot)
            col = QVBoxLayout()
            col.setSpacing(0)
            n = lab(m["name"])
            n.setStyleSheet("font-weight:700;font-size:14px;")
            col.addWidget(n)
            if m["note"]:
                col.addWidget(lab(m["note"], "faint"))
            h.addLayout(col, 2)
            h.addWidget(lab(m["host"] + (f":{m['port']}" if m["port"] != 3389 else ""), "mono"), 2)
            user = (m["domain"] + "\\" if m["domain"] else "") + m["user"]
            h.addWidget(lab(user or "—", "tag"), 1)
            go = btn("Connect", "monitor", "pri", lambda mm=m: self.remote_connect(mm))
            h.addWidget(go)
            if self.is_editor:
                h.addWidget(iconbtn("pencil", lambda mm=m: self.remote_machine_dialog(mm), "gh", "Edit", color=T["ink3"]))
                h.addWidget(iconbtn("trash", lambda mm=m: self.remote_delete_machine(mm), "gh", "Delete", color=T["ink3"]))
            self.remote_box.addWidget(r)

    def remote_connect(self, m):
        self.run(self.ex.fleet.connect, m, ok_msg=f"Opening Remote Desktop to {m['name']}", audit=True, detail=f"{m['name']} ({m['host']})")

    def remote_add_category(self):
        if not self.need_editor():
            return
        name, ok = QInputDialog.getText(self, "New category", "Category name (for example Line 1):")
        if ok and name.strip():
            ok2, cid = self.run(self.ex.fleet.add_category, name, editor=True, ok_msg="Category added")
            if ok2:
                self.remote["cat"] = cid
                self.refresh()

    def remote_rename_category(self):
        if not self.need_editor():
            return
        cat = getattr(self, "_remote_cat", None)
        if not cat:
            return
        name, ok = QInputDialog.getText(self, "Rename category", "New name:", text=cat["name"])
        if ok and name.strip():
            ok2, _ = self.run(self.ex.fleet.rename_category, cat["id"], name, editor=True, ok_msg="Category renamed")
            if ok2:
                self.refresh()

    def remote_delete_category(self):
        cat = getattr(self, "_remote_cat", None)
        if not cat or not self.need_editor():
            return
        if self.ask("Delete category", f"Delete “{cat['name']}” and its {len(cat['machines'])} machine(s)?", "Delete", True):
            ok, _ = self.run(self.ex.fleet.delete_category, cat["id"], editor=True, ok_msg="Category deleted")
            if ok:
                self.remote["cat"] = None
                self.refresh()

    def remote_delete_machine(self, m):
        if not self.need_editor():
            return
        if self.ask("Delete machine", f"Remove “{m['name']}” from this category?", "Delete", True):
            ok, _ = self.run(self.ex.fleet.delete_machine, self.remote["cat"], m["id"], editor=True, ok_msg="Machine removed")
            if ok:
                self.refresh()

    def remote_machine_dialog(self, m=None):
        if not self.need_editor() or not self.remote["cat"]:
            return
        m = m or {}
        d = QDialog(self)
        d.setWindowTitle("Remote machine")
        d.setMinimumWidth(520)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Edit machine" if m else "Add machine", "h3"))
        v.addWidget(lab("No passwords are stored. Windows asks once and can remember it.", "muted", True))
        name, host, user, domain, port, note = QLineEdit(m.get("name", "")), QLineEdit(m.get("host", "")), QLineEdit(m.get("user", "")), QLineEdit(m.get("domain", "")), QLineEdit(str(m.get("port", 3389))), QLineEdit(m.get("note", ""))
        host.setPlaceholderText("192.168.1.21  or  PC-AVI-01")
        two = QHBoxLayout()
        two.setSpacing(14)
        two.addLayout(field("Display name", name))
        two.addLayout(field("IP address / host", host))
        v.addLayout(two)
        two = QHBoxLayout()
        two.setSpacing(14)
        two.addLayout(field("User name", user))
        two.addLayout(field("Domain (optional)", domain))
        v.addLayout(two)
        two = QHBoxLayout()
        two.setSpacing(14)
        two.addLayout(field("Port", port))
        two.addLayout(field("Note", note))
        v.addLayout(two)
        adm, full = QCheckBox("Connect to the admin (console) session"), QCheckBox("Open full screen")
        adm.setChecked(bool(m.get("admin")))
        full.setChecked(bool(m.get("fullscreen")))
        v.addWidget(adm)
        v.addWidget(full)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save machine", "check", "pri")
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            rec = dict(id=m.get("id", ""), name=name.text(), host=host.text(), user=user.text(), domain=domain.text(), port=port.text(),
                       admin=adm.isChecked(), fullscreen=full.isChecked(), note=note.text())
            ok, _ = self.run(self.ex.fleet.upsert_machine, self.remote["cat"], rec, editor=True, ok_msg="Machine saved")
            if ok:
                d.accept()
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    def remote_check_all(self):
        cats = self.ex.fleet.load()["categories"]
        items = [(m["id"], m["host"], m["port"]) for c in cats for m in c["machines"]]
        if not items:
            self.toast("No machines to check yet.", True)
            return
        self.ping_q = queue.Queue()
        self.ping_pending = len(items)
        chunks = [items[i::8] for i in range(8) if items[i::8]]

        def work(chunk):
            for mid, host, port in chunk:
                self.ping_q.put((mid, FleetStore.ping(host, port)))
        for ch in chunks:
            threading.Thread(target=work, args=(ch,), daemon=True).start()
        self.ping_timer.start()
        self.toast(f"Checking {len(items)} machine(s)…")

    def _drain_ping(self):
        got = 0
        try:
            while True:
                mid, ok = self.ping_q.get_nowait()
                self.remote["online"][mid] = ok
                self.ping_pending -= 1
                got += 1
        except queue.Empty:
            pass
        if got and self.view == "remote":
            self.remote_fill()
        if self.ping_pending <= 0:
            self.ping_timer.stop()
            online = sum(1 for v in self.remote["online"].values() if v)
            self.toast(f"Check complete — {online} reachable")

    # ═════════════════════════ USERS & ACTIVITY ═════════════════════════
    def audit(self, action, detail=""):
        """Write one line to the activity log as the currently signed-in user."""
        try:
            self.ex.activity.log(self.user or "viewer", action, detail)
        except Exception:
            pass

    def form_dialog(self, title, sub, fields, ok="Save", ok_icon="check"):
        """fields: [(key, label, secret?, default)] -> dict of values, or None if cancelled."""
        d = QDialog(self)
        d.setWindowTitle(title)
        d.setMinimumWidth(470)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab(title, "h3"))
        if sub:
            v.addWidget(lab(sub, "muted", True))
        edits = {}
        for key, label, secret, default in fields:
            e = QLineEdit(default)
            if secret:
                e.setEchoMode(QLineEdit.EchoMode.Password)
            v.addLayout(field(label, e))
            edits[key] = e
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn(ok, ok_icon, "pri")
        go.setDefault(True)
        row.addWidget(go)
        v.addLayout(row)
        out = {}

        def accept():
            out["vals"] = {k: e.text() for k, e in edits.items()}
            d.accept()
        go.clicked.connect(accept)
        if edits:
            next(iter(edits.values())).setFocus()
        d.exec()
        return out.get("vals")

    def users_move(self, k):
        m = self.users_state["month"]
        y, mo = (m.year + (m.month - 1 + k) // 12, (m.month - 1 + k) % 12 + 1)
        self.users_state["month"] = m.replace(year=y, month=mo, day=1)
        self.refresh()

    def user_add(self):
        v = self.form_dialog("Add user", "The owner passkey is required to add a user.",
                             [("passkey", "Owner passkey", True, ""), ("username", "User name", False, ""), ("name", "Display name", False, ""),
                              ("pw", "Password (8+ characters)", True, ""), ("pw2", "Confirm password", True, "")], "Add user", "plus")
        if v:
            ok, _ = self.run(self.ex.users.add_user, v["passkey"], v["username"], v["name"], v["pw"], v["pw2"], audit=False)
            if ok:
                self.audit("User added", v["username"])
                self.toast("User added")
                self.refresh()

    def user_reset(self, username):
        v = self.form_dialog(f"Reset password · {username}", "The owner passkey is required.",
                             [("passkey", "Owner passkey", True, ""), ("pw", "New password (8+ characters)", True, ""), ("pw2", "Confirm password", True, "")], "Reset password", "key")
        if v:
            ok, _ = self.run(self.ex.users.set_password, v["passkey"], username, v["pw"], v["pw2"], audit=False)
            if ok:
                self.audit("User password reset", username)
                self.toast("Password reset")

    def user_toggle(self, u):
        verb = "Disable" if u["active"] else "Enable"
        v = self.form_dialog(f"{verb} user · {u['username']}", "The owner passkey is required.", [("passkey", "Owner passkey", True, "")], verb, "power")
        if v:
            ok, _ = self.run(self.ex.users.set_active, v["passkey"], u["username"], not u["active"], audit=False)
            if ok:
                self.audit("User " + verb.lower() + "d", u["username"])
                self.toast(f"User {verb.lower()}d")
                self.refresh()

    def user_remove(self, u):
        if not self.ask("Remove user", f"Remove “{u['username']}” permanently?", "Remove", True):
            return
        v = self.form_dialog(f"Remove user · {u['username']}", "The owner passkey is required.", [("passkey", "Owner passkey", True, "")], "Remove", "trash")
        if v:
            ok, _ = self.run(self.ex.users.remove_user, v["passkey"], u["username"], audit=False)
            if ok:
                self.audit("User removed", u["username"])
                self.toast("User removed")
                self.refresh()

    def user_my_password(self):
        v = self.form_dialog("Change my password", f"Signed in as {self.user}.",
                             [("cur", "Current password", True, ""), ("pw", "New password (8+ characters)", True, ""), ("pw2", "Confirm new password", True, "")], "Change password", "key")
        if v:
            ok, _ = self.run(self.ex.users.change_own_password, self.user, v["cur"], v["pw"], v["pw2"], audit=False)
            if ok:
                self.audit("Changed own password", "")
                self.toast("Password changed")

    def owner_passkey_dialog(self):
        v = self.form_dialog("Change owner passkey", "The owner passkey protects user management. Keep it private.",
                             [("cur", "Current owner passkey", True, ""), ("new", "New owner passkey (6+ characters)", True, ""), ("new2", "Confirm new passkey", True, "")], "Change passkey", "lock")
        if v:
            ok, _ = self.run(self.ex.users.change_owner_passkey, v["cur"], v["new"], v["new2"], audit=False)
            if ok:
                self.audit("Owner passkey changed", "")
                self.toast("Owner passkey changed")

    def users_export(self):
        m = self.users_state["month"]
        p, _ = QFileDialog.getSaveFileName(self, "Export activity log", f"Activity_{m:%Y-%m}.csv", "CSV (*.csv)")
        if p:
            self.run(self.ex.activity.export_csv, m, p, ok_msg="Activity log exported", audit=True)

    def build_users(self):
        page = self.pages["users"]
        lay = page.reset()
        U = self.users_state
        page_header(lay, "Users & activity", "Who can sign in — and who changed what", [])
        if not self.is_editor:
            f, v = card()
            v.addWidget(self.empty("lock", "Sign in to see users and activity", "The user list and the activity log are only visible to signed-in users."))
            v.addWidget(btn("Sign in", "unlock", "pri", self.login_dialog), 0, Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(f)
            lay.addStretch(1)
            return
        users = self.ex.users.list_users()
        row = QHBoxLayout()
        row.setSpacing(18)
        f, v = card()
        f.setFixedWidth(520)
        card_header(v, "Users", "Adding or changing users needs the owner passkey", btn("Add user", "plus", "pri", self.user_add))
        for u in users:
            r = QFrame()
            r.setObjectName("cardflat")
            h = QHBoxLayout(r)
            h.setContentsMargins(12, 10, 8, 10)
            h.setSpacing(12)
            av = QLabel((u["name"] or u["username"])[:1].upper())
            av.setFixedSize(38, 38)
            av.setAlignment(Qt.AlignmentFlag.AlignCenter)
            av.setStyleSheet(f"background:{T['brand'] if u['active'] else T['line']};color:{T['on_brand'] if u['active'] else T['ink3']};border-radius:12px;font-weight:700;font-size:15px;")
            h.addWidget(av)
            col = QVBoxLayout()
            col.setSpacing(0)
            nm = lab(u["name"] or u["username"])
            nm.setStyleSheet("font-weight:700;")
            col.addWidget(nm)
            last = u["last_login"].replace("T", " ")[:16] if u["last_login"] else "never"
            col.addWidget(lab(f"{u['username']} · last sign-in {last}", "faint"))
            h.addLayout(col, 1)
            h.addWidget(lab("Active" if u["active"] else "Disabled", "tag"))
            h.addWidget(iconbtn("key", lambda uu=u: self.user_reset(uu["username"]), "gh", "Reset password", color=T["ink3"]))
            h.addWidget(iconbtn("power", lambda uu=u: self.user_toggle(uu), "gh", "Disable / enable", color=T["ink3"]))
            h.addWidget(iconbtn("trash", lambda uu=u: self.user_remove(uu), "gh", "Remove user", color=T["ink3"]))
            v.addWidget(r)
        v.addSpacing(6)
        v.addWidget(btn("Change my password", "key", None, self.user_my_password))
        v.addWidget(btn("Change owner passkey", "lock", None, self.owner_passkey_dialog))
        row.addWidget(f)
        # activity
        f, v = card()
        m = U["month"]
        mt = lab(m.strftime("%B %Y"), None, False, Qt.AlignmentFlag.AlignCenter)
        mt.setStyleSheet("font-weight:700;")
        mt.setMinimumWidth(120)
        right = QWidget()
        rl = QHBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(btn("", "left", "sm", lambda: self.users_move(-1)))
        rl.addWidget(mt)
        rl.addWidget(btn("", "right", "sm", lambda: self.users_move(1)))
        rl.addWidget(btn("Export", "download", "sm", self.users_export))
        events = self.ex.activity.read(m, 1500)
        card_header(v, "Activity log", f"{len(events)} events · every action is recorded with the signed-in user", right)
        who = QComboBox()
        who.addItems(["All users"] + sorted({e.get("user", "") for e in events}))
        search = QLineEdit()
        search.setPlaceholderText("Filter activity…")
        fr = QHBoxLayout()
        fr.addWidget(search, 1)
        fr.addWidget(who)
        v.addLayout(fr)
        if not events:
            v.addWidget(self.empty("clock", "No activity logged this month", "Sign-ins, saves and changes appear here."))
        else:
            shown = events[:1000]
            t = QTableWidget(len(shown), 4)
            t.setHorizontalHeaderLabels(["TIME", "USER", "ACTION", "DETAIL"])
            t.verticalHeader().setVisible(False)
            t.setShowGrid(False)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            hh = t.horizontalHeader()
            hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
            for i, e in enumerate(shown):
                try:
                    ts = datetime.fromisoformat(e.get("t", "")).strftime("%d %b  %H:%M:%S")
                except ValueError:
                    ts = e.get("t", "")
                for c, val in enumerate((ts, e.get("user", ""), e.get("action", ""), e.get("detail", ""))):
                    t.setItem(i, c, QTableWidgetItem(val))
                t.setRowHeight(i, 38)
            t.setMinimumHeight(min(560, 56 + 38 * len(shown)))

            def filt(_=None):
                q, w = search.text().lower(), who.currentText()
                for i in range(t.rowCount()):
                    row_user = t.item(i, 1).text()
                    txt = " ".join(t.item(i, c).text().lower() for c in range(4))
                    t.setRowHidden(i, (w != "All users" and row_user != w) or (bool(q) and q not in txt))
            search.textChanged.connect(filt)
            who.currentTextChanged.connect(filt)
            v.addWidget(t)
        row.addWidget(f, 1)
        lay.addLayout(row)
        lay.addStretch(1)

    def notes_dialog(self):
        d = QDialog(self)
        d.setWindowTitle("All pinned notes")
        d.resize(560, 560)
        v = QVBoxLayout(d)
        v.setContentsMargins(22, 20, 22, 18)
        v.addWidget(lab(f"All pinned notes ({len(self.lay['notes'])})", "h3"))
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        host.setObjectName("pageinner")
        hv = QVBoxLayout(host)
        hv.setSpacing(8)
        for i, n in enumerate(self.lay["notes"]):
            nf = QFrame()
            nf.setObjectName("cardflat")
            nh = QHBoxLayout(nf)
            col = QVBoxLayout()
            t = lab(n["title"])
            t.setStyleSheet("font-weight:700;")
            col.addWidget(t)
            if n.get("body"):
                col.addWidget(lab(n["body"], "muted", True))
            nh.addLayout(col, 1)
            nh.addWidget(iconbtn("pencil", lambda i=i: (d.accept(), self.note_dialog(i)), "gh", "Edit", color=T["ink3"]))
            nh.addWidget(iconbtn("trash", lambda i=i: (d.accept(), self.note_delete(i)), "gh", "Remove", color=T["ink3"]))
            hv.addWidget(nf)
        hv.addStretch(1)
        sa.setWidget(host)
        v.addWidget(sa, 1)
        v.addWidget(btn("Close", None, "pri", d.accept), 0, Qt.AlignmentFlag.AlignRight)
        d.exec()

    # ═════════════════════════ SCRIPT TIMELINE (experimental) ═════════════════════════
    @staticmethod
    def _ago(iso):
        try:
            sec = (datetime.now() - datetime.fromisoformat(iso)).total_seconds()
        except ValueError:
            return iso or "—"
        if sec < 90:
            return "just now"
        if sec < 3600:
            return f"{int(sec // 60)} min ago"
        if sec < 86400:
            return f"{int(sec // 3600)} h ago"
        return iso.replace("T", " ")[:16]

    def scripts_scan_async(self, manual=False):
        if self.scan_running:
            if manual:
                self.toast("A scan is already running…")
            return
        self.scan_running, self.scan_manual = True, manual
        user = self.user or "system"

        def work():
            try:
                res = self.ex.scripts.scan(user)
            except Exception as exc:  # noqa
                res = {"error": str(exc)}
            self.scan_q.put(res)
        threading.Thread(target=work, daemon=True).start()
        self.scan_poll.start()
        if manual:
            self.toast("Scanning watched folders…")

    def _scan_poll_tick(self):
        try:
            res = self.scan_q.get_nowait()
        except queue.Empty:
            return
        self.scan_poll.stop()
        self.scan_running = False
        if "error" in res:
            if self.scan_manual:
                self.toast(res["error"], True)
            return
        changed = res["new"] + res["changed"]
        if self.scan_manual:
            self.toast(f"Scan complete — {res['checked']} scripts checked, {res['new']} new, {res['changed']} changed")
        if (changed or self.scan_manual or res["missing"]) and self.view == "scripts" and QApplication.activeModalWidget() is None:
            self.refresh()

    def scripts_auto_scan(self):
        try:
            st = self.ex.scripts.settings()
            self.scan_timer.setInterval(max(1, st["minutes"]) * 60000)
            if st["auto"] and st["folders"]:
                self.scripts_scan_async(False)
        except Exception:
            pass

    def build_scripts(self):
        page = self.pages["scripts"]
        lay = page.reset()
        SC = self.sc
        TL = self.ex.scripts
        scripts = TL.list_scripts()
        st = TL.settings()
        page_header(lay, "Script timeline", "Version history for your scripts — the newest 10 changes of every watched script are kept",
                    [btn("Scan now", "refresh", None, lambda: self.scripts_scan_async(True)), btn("Watch folders", "folder", "pri", self.scripts_folders_dialog)])
        lay.addWidget(lab("⚗  EXPERIMENTAL  ·  Records a revision whenever a watched script changes. Starred revisions are never deleted. "
                          "Restoring writes the old version back to the script file (the current one is saved first).", "warn", True))
        total = sum(s["revisions"] for s in scripts)
        lay.addWidget(lab(f"{len(scripts)} scripts tracked · {total} revisions stored · " +
                          (f"auto-scan every {st['minutes']} min" if st["auto"] else "auto-scan off") + f" · {len(st['folders'])} watched folder(s)", "faint"))
        split = QHBoxLayout()
        split.setSpacing(18)
        # ── left: scripts ──
        lf, lv = card(10, (16, 16, 16, 16))
        lf.setFixedWidth(520)
        self.sc_search = QLineEdit(SC["q"])
        self.sc_search.setPlaceholderText("Search scripts…")
        self.sc_search.addAction(icon("search", T["ink3"], 17), QLineEdit.ActionPosition.LeadingPosition)
        sb = btn("★  Starred only", None, "chip", self.scripts_toggle_starred_filter)
        setprop(sb, "on", "true" if SC["starred"] else "false")
        top = QHBoxLayout()
        top.addWidget(self.sc_search, 1)
        top.addWidget(sb)
        lv.addLayout(top)
        self.sc_table = QTableWidget(0, 5)
        self.sc_table.setHorizontalHeaderLabels(["★", "SCRIPT", "REV", "CHANGED", "BY"])
        self.sc_table.verticalHeader().setVisible(False)
        self.sc_table.setShowGrid(False)
        self.sc_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sc_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sc_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hh = self.sc_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.sc_table.setColumnWidth(0, 38)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in (2, 3, 4):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.sc_table.setMinimumHeight(420)
        lv.addWidget(self.sc_table, 1)
        split.addWidget(lf)
        # ── right: detail ──
        rf, rv = card(10, (20, 18, 20, 18))
        self.sc_detail = QVBoxLayout()
        self.sc_detail.setSpacing(10)
        rv.addLayout(self.sc_detail)
        split.addWidget(rf, 1)
        lay.addLayout(split)
        lay.addStretch(1)
        self._sc_scripts = scripts
        self.sc_search.textChanged.connect(self.scripts_on_search)
        self.sc_table.itemSelectionChanged.connect(self.scripts_on_select)
        self.sc_table.cellClicked.connect(self.scripts_cell_clicked)
        self.scripts_fill_list()
        self.scripts_paint_detail()

    def scripts_toggle_starred_filter(self):
        self.sc["starred"] = not self.sc["starred"]
        self.refresh()

    def scripts_on_search(self, txt):
        self.sc["q"] = txt
        self.scripts_fill_list()

    def scripts_fill_list(self):
        SC = self.sc
        q = SC["q"].strip().lower()
        rows = [s for s in self._sc_scripts if (not SC["starred"] or s["starred"]) and (not q or q in (s["name"] + " " + s["path"]).lower())]
        t = self.sc_table
        t.blockSignals(True)
        t.setRowCount(len(rows))
        sel = -1
        for i, s in enumerate(rows):
            star = QTableWidgetItem("★" if s["starred"] else "☆")
            star.setForeground(QColor("#FFB020" if s["starred"] else T["ink3"]))
            star.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            star.setData(Qt.ItemDataRole.UserRole, s["id"])
            name = QTableWidgetItem(s["name"] + ("   (missing)" if s["missing"] else ""))
            f = name.font()
            f.setBold(True)
            name.setFont(f)
            name.setToolTip(s["path"])
            name.setData(Qt.ItemDataRole.UserRole, s["id"])
            items = [star, name, QTableWidgetItem(f"r{s['latest']}  ·  {s['revisions']}"), QTableWidgetItem(self._ago(s["last_change"])), QTableWidgetItem(s["last_user"])]
            for c, it in enumerate(items):
                it.setData(Qt.ItemDataRole.UserRole, s["id"])
                t.setItem(i, c, it)
            t.setRowHeight(i, 40)
            if s["id"] == SC["sid"]:
                sel = i
        if sel >= 0:
            t.selectRow(sel)
        t.blockSignals(False)
        if not rows:
            pass

    def scripts_on_select(self):
        items = self.sc_table.selectedItems()
        sid = items[0].data(Qt.ItemDataRole.UserRole) if items else None
        if sid != self.sc["sid"]:
            self.sc.update(sid=sid, rev=None)
        self.scripts_paint_detail()

    def scripts_cell_clicked(self, r, c):
        if c != 0:
            return
        it = self.sc_table.item(r, 0)
        sid = it.data(Qt.ItemDataRole.UserRole) if it else None
        if not sid or not self.need_editor():
            return
        cur = next((s for s in self._sc_scripts if s["id"] == sid), None)
        ok, _ = self.run(self.ex.scripts.star_script, sid, not (cur and cur["starred"]), editor=True)
        if ok:
            self.sc["sid"] = sid
            self.refresh()

    def diff_html(self, text):
        dark = self.theme == "dark"
        pal = {"+": ("#0C2A1E", "#7CF0B8") if dark else ("#E3F8EE", "#047857"), "-": ("#34151B", "#FF8A9A") if dark else ("#FDECEC", "#B91C1C"),
               "@": (T["brand_soft"], T["brand_ink"])}
        out = []
        for ln in text.split("\n"):
            if ln.startswith(("+++", "---")):
                bg, fg = "transparent", T["ink3"]
            elif ln[:1] in pal:
                bg, fg = pal[ln[:1]]
            else:
                bg, fg = "transparent", T["ink2"]
            out.append(f'<div style="background-color:{bg};color:{fg};white-space:pre-wrap;">{html.escape(ln) or "&nbsp;"}</div>')
        return "<div style='font-family:Consolas,monospace;font-size:12px;'>" + "".join(out) + "</div>"

    def scripts_paint_detail(self):
        if self.view != "scripts":
            return
        clear_layout(self.sc_detail)
        v, SC, TL = self.sc_detail, self.sc, self.ex.scripts
        e = next((x for x in self._sc_scripts if x["id"] == SC["sid"]), None)
        if not e:
            v.addWidget(self.empty("clock", "Select a script", "Pick a script on the left to see its timeline, compare versions and restore an older one."))
            return
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(2)
        n = lab(("★ " if e["starred"] else "") + e["name"])
        n.setStyleSheet("font-size:19px;font-weight:700;")
        col.addWidget(n)
        p = lab(e["path"], "mono", True)
        p.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        col.addWidget(p)
        head.addLayout(col, 1)
        if e["missing"]:
            head.addWidget(lab("FILE MISSING", "tag"))
        head.addWidget(btn("Open file", "file", "sm", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(e["path"]))))
        if self.is_editor:
            head.addWidget(btn("Stop tracking", "trash", "dng", lambda: self.scripts_delete(e)))
        v.addLayout(head)
        revs = TL.revisions(e["id"])
        if not revs:
            v.addWidget(self.empty("clock", "No revisions stored", "Press “Scan now”."))
            return
        if SC["rev"] not in [r["n"] for r in revs]:
            SC["rev"] = revs[0]["n"]
        v.addWidget(lab(f"TIMELINE · {len(revs)} revisions (newest 10 + starred)", "sect"))
        t = QTableWidget(len(revs), 6)
        t.setHorizontalHeaderLabels(["★", "REV", "WHEN", "BY", "CHANGES", "NOTE"])
        t.verticalHeader().setVisible(False)
        t.setShowGrid(False)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        t.setColumnWidth(0, 38)
        for c in (1, 2, 3, 4):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        sel = 0
        for i, r in enumerate(revs):
            vals = ["★" if r["starred"] else "☆", f"r{r['n']}", r["time"].replace("T", " ")[:16], r["user"], f"+{r['added']}  −{r['removed']}", r["note"]]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setData(Qt.ItemDataRole.UserRole, r["n"])
                if r["starred"]:
                    it.setBackground(QColor(T["brand_soft"]))
                if c == 0:
                    it.setForeground(QColor("#FFB020" if r["starred"] else T["ink3"]))
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 4:
                    it.setForeground(QColor("#10B981" if r["added"] >= r["removed"] else "#EF4444"))
                t.setItem(i, c, it)
            t.setRowHeight(i, 36)
            if r["n"] == SC["rev"]:
                sel = i
        t.setFixedHeight(min(330, 42 + 36 * len(revs)))
        v.addWidget(t)
        # actions
        cur = next(r for r in revs if r["n"] == SC["rev"])
        acts = QHBoxLayout()
        acts.addWidget(segment([("prev", "vs previous", "undo"), ("current", "vs file on disk", "file")], SC["mode"], self.scripts_set_mode))
        acts.addStretch(1)
        if self.is_editor:
            acts.addWidget(btn("Unstar" if cur["starred"] else "Star", "ok", "sm", lambda: self.scripts_star_rev(e["id"], cur)))
            acts.addWidget(btn("Note", "pencil", "sm", lambda: self.scripts_note(e["id"], cur)))
            acts.addWidget(btn("Restore this version", "undo", "sm", lambda: self.scripts_restore(e, cur)))
        acts.addWidget(btn("Export…", "download", "sm", lambda: self.scripts_export(e, cur)))
        v.addLayout(acts)
        diff = QTextBrowser()
        diff.setMinimumHeight(300)
        diff.setStyleSheet(f"QTextBrowser{{background:{T['surface2']};border:1px solid {T['line']};border-radius:12px;padding:8px;}}")
        try:
            text = TL.diff(e["id"], cur["n"], SC["mode"])
            diff.setHtml(self.diff_html(text) if text.strip() else f"<p style='color:{T['ink3']}'>No differences.</p>")
        except ApiError as exc:
            diff.setHtml(f"<p style='color:{T['ink3']}'>{html.escape(exc.message)}</p>")
        v.addWidget(diff, 1)

        def pick():
            items = t.selectedItems()
            if items:
                n_ = items[0].data(Qt.ItemDataRole.UserRole)
                if n_ != SC["rev"]:
                    SC["rev"] = n_
                    QTimer.singleShot(0, self.scripts_paint_detail)
        t.selectRow(sel)
        t.itemSelectionChanged.connect(pick)

    def scripts_set_mode(self, mode):
        self.sc["mode"] = mode
        QTimer.singleShot(0, self.scripts_paint_detail)

    def scripts_star_rev(self, sid, rev):
        ok, _ = self.run(self.ex.scripts.star_revision, sid, rev["n"], not rev["starred"], editor=True, ok_msg="Revision starred" if not rev["starred"] else "Star removed")
        if ok:
            QTimer.singleShot(0, self.scripts_paint_detail)

    def scripts_note(self, sid, rev):
        text, ok = QInputDialog.getText(self, "Revision note", f"Note for r{rev['n']}:", text=rev["note"])
        if ok:
            r_, _ = self.run(self.ex.scripts.set_note, sid, rev["n"], text, editor=True, ok_msg="Note saved")
            if r_:
                QTimer.singleShot(0, self.scripts_paint_detail)

    def scripts_restore(self, e, rev):
        if not self.ask("Restore version", f"Write r{rev['n']} back to\n{e['path']}?\n\nThe file as it is now is saved as a new revision first, so this can be undone.", "Restore", True):
            return
        ok, _ = self.run(self.ex.scripts.restore, e["id"], rev["n"], self.user or "unknown", editor=True, ok_msg=f"Restored r{rev['n']}", detail=f"{e['name']} ← r{rev['n']}")
        if ok:
            self.refresh()

    def scripts_export(self, e, rev):
        try:
            text, enc, bom, eol = self.ex.scripts.revision_text(e["id"], rev["n"])
        except ApiError as exc:
            self.toast(exc.message, True)
            return
        stem, suf = Path(e["name"]).stem, Path(e["name"]).suffix
        p, _ = QFileDialog.getSaveFileName(self, "Export revision", f"{stem}_r{rev['n']}{suf}", f"*{suf};;All files (*)")
        if p:
            try:
                Path(p).write_bytes(script_encode(text, enc, bom, eol))
                self.toast("Revision exported")
            except OSError as exc:
                self.toast(str(exc), True)

    def scripts_delete(self, e):
        if self.ask("Stop tracking", f"Delete the stored history of “{e['name']}”?\nThe script file itself is not touched. It will be tracked again at the next scan if its folder is still watched.", "Delete history", True):
            ok, _ = self.run(self.ex.scripts.delete_script, e["id"], editor=True, ok_msg="History deleted", detail=e["name"])
            if ok:
                self.sc["sid"] = None
                self.refresh()

    def scripts_folders_dialog(self):
        if not self.need_editor():
            return
        work = copy.deepcopy(self.ex.scripts.settings())
        d = QDialog(self)
        d.setWindowTitle("Watched folders")
        d.setMinimumWidth(640)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(12)
        v.addWidget(lab("Watched folders", "h3"))
        v.addWidget(lab("Every script with a watched extension in these folders gets a version timeline.", "muted", True))
        lw = QListWidget()
        lw.setMinimumHeight(150)
        v.addWidget(lw)

        def fill():
            lw.clear()
            for f in work["folders"]:
                lw.addItem(QListWidgetItem(f["path"] + ("    (+ sub-folders)" if f["recursive"] else "")))
        fill()
        row = QHBoxLayout()

        def add():
            p = QFileDialog.getExistingDirectory(self, "Folder that holds your scripts", str(Path.home()))
            if p:
                work["folders"].append({"path": p, "recursive": self.ask("Sub-folders", "Include sub-folders too?", "Include")})
                fill()

        def remove():
            i = lw.currentRow()
            if 0 <= i < len(work["folders"]):
                work["folders"].pop(i)
                fill()

        def imp():
            have = {os.path.normcase(f["path"]) for f in work["folders"]}
            for f in self.ex.tools.load()["folders"]:
                if os.path.normcase(f["path"]) not in have:
                    work["folders"].append({"path": f["path"], "recursive": bool(f.get("recursive"))})
            fill()
        row.addWidget(btn("Add folder", "folderplus", "sm", add))
        row.addWidget(btn("Remove selected", "trash", "sm", remove))
        row.addWidget(btn("Import from Tools Launcher", "terminal", "sm", imp))
        row.addStretch(1)
        v.addLayout(row)
        ex = QLineEdit(", ".join(work["extensions"]))
        v.addLayout(field("File extensions to track (comma separated)", ex))
        ar = QHBoxLayout()
        auto = QCheckBox("Scan automatically every")
        auto.setChecked(work["auto"])
        mins = QLineEdit(str(work["minutes"]))
        mins.setFixedWidth(60)
        ar.addWidget(auto)
        ar.addWidget(mins)
        ar.addWidget(lab("minutes"))
        ar.addStretch(1)
        v.addLayout(ar)
        r2 = QHBoxLayout()
        r2.addStretch(1)
        r2.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Save", "check", "pri")
        r2.addWidget(go)
        v.addLayout(r2)

        def submit():
            try:
                m = int(mins.text())
            except ValueError:
                m = 2
            work.update(extensions=[x.strip() for x in ex.text().split(",") if x.strip()], auto=auto.isChecked(), minutes=m)
            ok, _ = self.run(self.ex.scripts.save_settings, work, editor=True, ok_msg="Settings saved")
            if ok:
                d.accept()
                self.scripts_auto_scan()
                self.scripts_scan_async(True)
                self.refresh()
        go.clicked.connect(submit)
        d.exec()

    def floor_height(self):
        """Depends on the WINDOW height only (never on the view's own width) so a scrollbar appearing can't start a resize loop."""
        return int(max(430, min(900, self.height() - 380)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        t = getattr(self, "floor_timer", None)
        if t is not None and getattr(self, "view", None) == "registry":
            t.start(120)

    def _apply_floor_height(self):
        v = getattr(self, "view_floor", None)
        if v is None or self.view != "registry":
            return
        try:
            h = self.floor_height()
            if v.height() != h:
                v.setFixedHeight(h)
        except RuntimeError:
            pass

    def closeEvent(self, e):
        if (self.be.dirty or self.layout_dirty) and not self.ask("Unsaved edits", "Discard unsaved changes?", "Discard", True):
            e.ignore()
            return
        e.accept()


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Sentryx.AVIKnowledgeHub")
        except Exception:
            pass
    try:   # avoids blurry / oddly stretched widgets on 125 % and 150 % Windows scaling
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName("Sentryx - AVI Knowledge Hub")
    app.setWindowIcon(app_icon())
    w = MainWindow()
    w.setWindowIcon(app_icon())
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
