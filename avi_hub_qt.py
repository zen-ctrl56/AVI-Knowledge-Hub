# -*- coding: utf-8 -*-
"""
ZENTREK / AVI Knowledge Hub  -  native desktop edition (PySide6 / Qt)
No Tkinter, no browser, no web server.  Backend rules live in avi_core.py (unchanged data logic).
Run:  pip install PySide6   then   python avi_hub_qt.py
"""
import base64, copy, sys, uuid
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, QRectF, QPointF, QUrl, QByteArray, QSettings, Signal
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QFont, QDesktopServices,
                           QShortcut, QKeySequence, QPainterPath, QLinearGradient)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout,
                               QHBoxLayout, QGridLayout, QScrollArea, QLineEdit, QTextEdit, QComboBox, QDialog,
                               QMessageBox, QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QStackedWidget, QTextBrowser, QListWidget, QListWidgetItem,
                               QGraphicsView, QGraphicsScene, QGraphicsItem, QInputDialog, QSizePolicy,
                               QProgressBar, QSplitter)

from avi_core import Backend, ApiError, FIELDS, EDITOR_USER, VERSION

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


# ───────────────────────── themes ─────────────────────────
THEMES = {
    # "dark" = NOIR: pure black, neon-orange accent, white text   (default)
    "dark": dict(bg="#050505", surface="#0F0F0F", surface2="#171717", line="#2A2A2A", line2="#1C1C1C",
                 ink="#FAFAFA", ink2="#B5B5B5", ink3="#737373", brand="#FF6A00", brand2="#FF9A3D",
                 brand_soft="#2B1707", brand_ink="#FFB46B", ok_soft="#0C2A22", bad_soft="#34151B",
                 att_soft="#33200F", maint_soft="#332B0A", unk_soft="#1F1F1F", side1="#000000", side2="#0C0C0C",
                 on_brand="#0A0A0A"),
    # "light" = PAPER: white surfaces, black sidebar, orange accent
    "light": dict(bg="#F4F4F3", surface="#FFFFFF", surface2="#FAFAF9", line="#E6E4E2", line2="#F0EEEC",
                  ink="#0A0A0A", ink2="#52525B", ink3="#A1A1AA", brand="#F26000", brand2="#FF8A2B",
                  brand_soft="#FFF0E3", brand_ink="#A64000", ok_soft="#E6F8F1", bad_soft="#FDECEC",
                  att_soft="#FFF1E6", maint_soft="#FEF4DC", unk_soft="#EEEDEB", side1="#000000", side2="#0C0C0C",
                  on_brand="#0A0A0A"),
}
ST = {"Running": ("#10B981", "play", "ok_soft"), "Stopped": ("#EF4444", "power", "bad_soft"),
      "Unknown": ("#94A3B8", "help", "unk_soft"), "Attention": ("#FF9F1C", "alert", "att_soft"),
      "Maintenance": ("#FACC15", "wrench", "maint_soft")}
ORDER = ["Running", "Stopped", "Unknown", "Attention", "Maintenance"]
SYMBOLS = ["▣", "◆", "●", "▲", "■", "⬢", "✚", "⚙", "▤", "◉"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
T = dict(THEMES["dark"])


def build_qss(t):
    return f"""
* {{ font-family: "Segoe UI Variable Text","Segoe UI","Inter","Helvetica Neue",sans-serif; font-size: 13px; color: {t['ink']}; }}
QMainWindow, QWidget#root, QWidget#pagebody, QScrollArea {{ background: {t['bg']}; border: 0; }}
QDialog {{ background: {t['surface']}; }}
QToolTip {{ background: {t['ink']}; color: {t['surface']}; border: 0; padding: 6px 8px; }}
#sidebar {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {t['side1']}, stop:1 {t['side2']}); }}
#sidebar QLabel {{ color: #D6D6D6; background: transparent; }}
QLabel[cls="brand"] {{ color: #FFFFFF; font-size: 16px; font-weight: 700; }}
QLabel[cls="brandsub"] {{ color: #FF8A2B; font-size: 10px; font-weight: 600; letter-spacing: 1px; }}
QLabel[cls="navh"] {{ color: #707070; font-size: 10px; font-weight: 700; letter-spacing: 1px; padding: 14px 12px 6px 12px; }}
QPushButton#nav {{ color: #BDBDBD; text-align: left; padding: 10px 14px; border: 0; border-radius: 10px; background: transparent; font-weight: 500; }}
QPushButton#nav:hover {{ background: rgba(255,255,255,0.07); color: #FFFFFF; }}
QPushButton#nav[active="true"] {{ background: rgba(255,106,0,0.20); color: #FFFFFF; font-weight: 600; border-left: 3px solid #FF6A00; border-top-left-radius: 2px; border-bottom-left-radius: 2px; }}
#editorcard {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10); border-radius: 14px; }}
#editorcard QLabel[cls="edt"] {{ color: #FFFFFF; font-weight: 600; }}
#editorcard QLabel[cls="eds"] {{ color: #8C8C8C; font-size: 11px; }}
#topbar {{ background: {t['surface']}; border-bottom: 1px solid {t['line']}; }}
QLabel[cls="crumbs"] {{ color: {t['ink3']}; font-size: 11px; }}
QLabel[cls="crumbt"] {{ font-size: 18px; font-weight: 700; }}
#card {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 16px; }}
#cardflat {{ background: {t['surface2']}; border: 1px solid {t['line2']}; border-radius: 12px; }}
QLabel {{ background: transparent; }}
QLabel[cls="h1"] {{ font-size: 26px; font-weight: 700; }}
QLabel[cls="h3"] {{ font-size: 15px; font-weight: 700; }}
QLabel[cls="muted"] {{ color: {t['ink2']}; }}
QLabel[cls="faint"] {{ color: {t['ink3']}; font-size: 12px; }}
QLabel[cls="kpiv"] {{ font-size: 32px; font-weight: 800; color: {t["ink"]}; }}
QLabel[cls="sect"] {{ color: {t['brand']}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
QLabel[cls="q"] {{ font-size: 24px; font-weight: 700; }}
QLabel[cls="mono"] {{ font-family: Consolas,"Cascadia Mono",monospace; font-size: 12px; color: {t['ink2']}; }}
QLabel[cls="tag"] {{ background: {t['surface2']}; border: 1px solid {t['line']}; border-radius: 7px; padding: 2px 9px; color: {t['ink2']}; font-size: 12px; }}
QLabel[cls="pill"] {{ border: 1px solid {t['line']}; border-radius: 15px; padding: 6px 12px; font-size: 12px; font-weight: 600; color: {t['ink2']}; background: {t['surface']}; }}
QLabel[cls="guide"] {{ background: {t['brand_soft']}; color: {t['brand_ink']}; border-radius: 12px; padding: 14px 16px; }}
QLabel[cls="warn"] {{ background: {t['maint_soft']}; color: #92400E; border-radius: 12px; padding: 12px 16px; font-weight: 500; }}
QPushButton {{ border: 1px solid {t['line']}; background: {t['surface']}; border-radius: 10px; padding: 0 14px; min-height: 36px; font-weight: 600; }}
QPushButton:hover {{ border-color: {t['ink3']}; background: {t['surface2']}; }}
QPushButton:disabled {{ color: {t['ink3']}; }}
QPushButton[kind="pri"] {{ border: 0; color: {t["on_brand"]}; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['brand']}, stop:1 {t['brand2']}); }}
QPushButton[kind="pri"]:hover {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['brand2']}, stop:1 {t['brand']}); }}
QPushButton[kind="dng"] {{ color: #EF4444; }}
QPushButton[kind="dng"]:hover {{ background: {t['bad_soft']}; border-color: #EF4444; }}
QPushButton[kind="gh"] {{ border: 0; background: transparent; color: {t['ink2']}; }}
QPushButton[kind="gh"]:hover {{ background: {t['surface2']}; }}
QPushButton[kind="sm"] {{ min-height: 30px; font-size: 12px; padding: 0 10px; border-radius: 8px; }}
QPushButton[kind="chip"] {{ border-radius: 15px; min-height: 28px; padding: 0 12px; font-size: 12px; }}
QPushButton[kind="chip"][on="true"] {{ border-color: {t['brand']}; background: {t['brand_soft']}; color: {t['brand_ink']}; }}
QPushButton[kind="seg"] {{ border: 0; background: transparent; border-radius: 7px; min-height: 28px; color: {t['ink2']}; }}
QPushButton[kind="seg"][on="true"] {{ background: {t['surface']}; color: {t['brand_ink']}; }}
#seg {{ background: {t['surface2']}; border: 1px solid {t['line']}; border-radius: 10px; }}
QLineEdit, QTextEdit, QComboBox, QPlainTextEdit {{ border: 1px solid {t['line']}; border-radius: 10px; background: {t['surface']}; padding: 8px 10px; selection-background-color: {t['brand']}; selection-color: #0A0A0A; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{ border: 1px solid {t['brand']}; }}
QLineEdit#gsearch {{ background: {t['surface2']}; border-radius: 12px; padding: 10px 14px; min-width: 380px; }}
QComboBox::drop-down {{ border: 0; width: 26px; }}
QComboBox QAbstractItemView {{ background: {t['surface']}; border: 1px solid {t['line']}; selection-background-color: {t['brand']}; selection-color: #0A0A0A; outline: 0; }}
QTableWidget {{ background: {t['surface']}; border: 0; gridline-color: transparent; outline: 0; alternate-background-color: {t['surface']}; }}
QTableWidget::item {{ padding: 10px 12px; border-bottom: 1px solid {t['line2']}; }}
QTableWidget::item:selected {{ background: {t['brand_soft']}; color: {t['brand_ink']}; }}
QHeaderView::section {{ background: {t['surface2']}; color: {t['ink3']}; border: 0; border-bottom: 1px solid {t['line']}; padding: 10px 12px; font-size: 11px; font-weight: 700; }}
QListWidget {{ border: 0; background: transparent; outline: 0; }}
QListWidget::item {{ border: 1px solid {t['line']}; border-radius: 12px; padding: 10px; margin-bottom: 6px; }}
QListWidget::item:selected {{ background: {t['brand_soft']}; border-color: {t['brand']}; color: {t['brand_ink']}; }}
QTextBrowser {{ background: transparent; border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['line']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t['ink3']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t['line']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QProgressBar {{ background: {t['line2']}; border: 0; border-radius: 3px; max-height: 6px; min-height: 6px; text-align: center; }}
QFrame#day {{ background: {t['surface']}; border: 1px solid {t['line']}; border-radius: 12px; }}
QFrame#day[sel="true"] {{ border: 2px solid {t['brand']}; }}
QFrame#day[out="true"] {{ background: {t['surface2']}; }}
QFrame#toast {{ background: #151515; border: 1px solid #FF6A00; border-radius: 12px; }}
QFrame#toast[err="true"] {{ background: #7F1D1D; }}
QFrame#toast QLabel {{ color: #FFFFFF; font-weight: 500; }}
"""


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


def card(spacing=12, margins=(20, 18, 20, 20), flat=False):
    f = QFrame()
    f.setObjectName("cardflat" if flat else "card")
    lay = QVBoxLayout(f)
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
    c, _, softk = ST.get(status, ST["Unknown"])
    l = QLabel("●  " + status)
    l.setStyleSheet(f"background:{T[softk]};color:{c};border-radius:11px;padding:3px 10px;font-weight:600;font-size:12px;")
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
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def reset(self):
        body = QWidget()
        body.setObjectName("pagebody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 26, 28, 36)
        lay.setSpacing(18)
        self.setWidget(body)
        return lay


def page_header(lay, title, subtitle, widgets=()):
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(4)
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
        r = QRectF(15, 15, 146, 146)
        pen = QPen(QColor(T["line2"]), 18)
        p.setPen(pen)
        p.drawEllipse(r)
        start = 90 * 16
        for k in ORDER:
            v = self.counts.get(k, 0)
            if not v or not self.total:
                continue
            span = int(-360 * 16 * v / self.total)
            pen = QPen(QColor(ST[k][0]), 18)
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
        step = 40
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


# ───────────────────────── main window ─────────────────────────
class MainWindow(QMainWindow):
    NAV = [("dashboard", "Dashboard", "dashboard"), ("registry", "Machine Registry", "cpu"),
           ("wizard", "Troubleshooting", "route"), ("knowledge", "Knowledge Base", "book"), ("shift", "Shift Calendar", "calendar")]

    def __init__(self):
        super().__init__()
        self.settings = QSettings("ZENTREK", "AVIKnowledgeHub")
        self.theme = self.settings.value("theme", "dark")
        if self.theme not in THEMES:
            self.theme = "dark"
        T.update(THEMES[self.theme])
        self.be = Backend()
        self.token = None
        self.view = "dashboard"
        self.status = {}
        self.layout_dirty = False
        self.lay = {}
        self.floor = dict(mode="visual", zoom=1.0, edit=False, sel=None, filter=None, list=False)
        self.floor_scale_hint = 1.0
        self.kb = dict(q="", cat="all", sel=None)
        self.wiz = dict(issue=None, machine="", step=0, answers=[], done=None)
        today = date.today()
        self.shift = dict(y=today.year if today.year == 2026 else 2026, m=today.month if today.year == 2026 else 11,
                          d=today.day if today.year == 2026 else 20)
        self.toast_frame = None
        self.setWindowTitle("ZENTREK  /  AVI Knowledge Hub")
        self.resize(1480, 920)
        self.setMinimumSize(1080, 680)
        self.pages = {}
        self._build_shell()
        self.sync_layout()
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_db)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: self.search.setFocus())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_status)
        self.timer.start(15000)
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

    def run(self, fn, *a, editor=False, ok_msg=None):
        try:
            if editor:
                self.be.require_editor(self.token)
            r = fn(*a)
            if ok_msg:
                self.toast(ok_msg)
            return True, r
        except ApiError as e:
            if e.status == 403:
                self.token = None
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
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        # sidebar
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(260)
        sl = QVBoxLayout(sb)
        sl.setContentsMargins(14, 22, 14, 14)
        sl.setSpacing(2)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(pix("logo", "#FFFFFF", 22))
        logo.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #FF6A00,stop:1 #FFB347);border-radius:12px;")
        brand.addWidget(logo)
        bc = QVBoxLayout()
        bc.setSpacing(0)
        bc.addWidget(lab("ZENTREK", "brand"))
        bc.addWidget(lab("AVI KNOWLEDGE HUB", "brandsub"))
        brand.addLayout(bc)
        brand.addStretch(1)
        brand.setContentsMargins(8, 0, 0, 12)
        sl.addLayout(brand)
        sl.addWidget(lab("WORKSPACE", "navh"))
        self.nav_btns = {}
        for key, text, ic in self.NAV:
            b = QPushButton("  " + text)
            b.setObjectName("nav")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIcon(icon(ic, "#BDBDBD", 19))
            b.setIconSize(QSize(19, 19))
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            sl.addWidget(b)
            self.nav_btns[key] = (b, ic)
        sl.addWidget(lab("DATABASE", "navh"))
        for text, ic, cb in (("Reconnect", "refresh", self.reconnect), ("Open other CSV", "folder", self.open_csv), ("Save database", "save", self.save_db)):
            b = QPushButton("  " + text)
            b.setObjectName("nav")
            b.setIcon(icon(ic, "#BDBDBD", 19))
            b.setIconSize(QSize(19, 19))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=cb: c())
            sl.addWidget(b)
        sl.addStretch(1)
        ec = QFrame()
        ec.setObjectName("editorcard")
        eh = QHBoxLayout(ec)
        eh.setContentsMargins(12, 12, 8, 12)
        self.avatar = QLabel()
        self.avatar.setFixedSize(36, 36)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        eh.addWidget(self.avatar)
        ecol = QVBoxLayout()
        ecol.setSpacing(0)
        self.ed_title = lab("Viewer mode", "edt")
        self.ed_sub = lab("Read-only access", "eds")
        ecol.addWidget(self.ed_title)
        ecol.addWidget(self.ed_sub)
        eh.addLayout(ecol, 1)
        kb = QPushButton()
        kb.setProperty("kind", "gh")
        kb.setIcon(icon("key", "#BDBDBD", 17))
        kb.setFixedSize(32, 32)
        kb.setStyleSheet("background:transparent;border:0;min-height:0;")
        kb.setToolTip("Change editor password")
        kb.setCursor(Qt.CursorShape.PointingHandCursor)
        kb.clicked.connect(self.password_dialog)
        eh.addWidget(kb)
        sl.addWidget(ec)
        self.ed_btn = QPushButton()
        self.ed_btn.setObjectName("nav")
        self.ed_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ed_btn.clicked.connect(self.toggle_editor)
        sl.addWidget(self.ed_btn)
        h.addWidget(sb)
        # right
        right = QVBoxLayout()
        right.setSpacing(0)
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(68)
        th = QHBoxLayout(top)
        th.setContentsMargins(28, 0, 28, 0)
        th.setSpacing(16)
        cb = QVBoxLayout()
        cb.setSpacing(0)
        self.crumb_s = lab("ZENTREK Operations", "crumbs")
        self.crumb_t = lab("Dashboard", "crumbt")
        cb.addStretch(1)
        cb.addWidget(self.crumb_s)
        cb.addWidget(self.crumb_t)
        cb.addStretch(1)
        th.addLayout(cb)
        th.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("gsearch")
        self.search.setPlaceholderText("Search knowledge articles, symptoms, machines…")
        self.search.returnPressed.connect(self.global_search)
        self.search_action = self.search.addAction(icon("search", T["ink3"], 17), QLineEdit.ActionPosition.LeadingPosition)
        th.addWidget(self.search)
        th.addStretch(1)
        self.db_pill = lab("", "pill")
        self.dirty_pill = lab("●  Unsaved changes", "pill")
        self.dirty_pill.setStyleSheet(f"background:{T['att_soft']};color:#C2410C;border-radius:15px;padding:6px 12px;font-weight:600;border:0;")
        self.theme_btn = QPushButton()
        self.theme_btn.setProperty("kind", "gh")
        self.theme_btn.setFixedSize(38, 38)
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        th.addWidget(self.db_pill)
        th.addWidget(self.dirty_pill)
        th.addWidget(self.theme_btn)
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

    def apply_theme(self):
        T.clear()
        T.update(THEMES[self.theme])
        QApplication.instance().setStyleSheet(build_qss(T))
        self.search_action.setIcon(icon("search", T["ink3"], 17))
        self.dirty_pill.setStyleSheet(f"background:{T['att_soft']};color:#C2410C;border-radius:15px;padding:6px 12px;font-weight:600;border:0;")
        self.refresh_chrome()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"
        self.settings.setValue("theme", self.theme)
        self.apply_theme()
        self.refresh()

    def refresh_chrome(self):
        for key, (b, ic) in self.nav_btns.items():
            on = key == self.view
            setprop(b, "active", "true" if on else "false")
            b.setIcon(icon(ic, "#FFFFFF" if on else "#BDBDBD", 19))
            if key == "registry":
                n = self.attention_count()
                b.setText("  Machine Registry" + (f"      ● {n}" if n else ""))
        ed = self.is_editor
        self.avatar.setPixmap(pix("unlock" if ed else "lock", "#FFFFFF" if ed else "#A3A3A3", 19))
        self.avatar.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #FF6A00,stop:1 #FFB347);border-radius:10px;" if ed else "background:#262626;border-radius:10px;")
        self.ed_title.setText("Editor mode" if ed else "Viewer mode")
        self.ed_sub.setText(("Signed in as " + EDITOR_USER) if ed else "Read-only access")
        self.ed_btn.setText("  " + ("Lock editor" if ed else "Unlock editor"))
        self.ed_btn.setIcon(icon("lock" if ed else "unlock", "#BDBDBD", 19))
        self.ed_btn.setIconSize(QSize(19, 19))
        titles = {k: t for k, t, _ in self.NAV}
        self.crumb_t.setText(titles.get(self.view, ""))
        self.theme_btn.setIcon(icon("sun" if self.theme == "dark" else "moon", T["ink2"], 19))
        self.theme_btn.setIconSize(QSize(19, 19))
        ok = self.be.path.exists()
        self.db_pill.setText(("●  Database connected" if ok else "●  Database missing"))
        self.db_pill.setStyleSheet(f"border:1px solid {T['line']};border-radius:15px;padding:6px 12px;font-weight:600;background:{T['surface']};color:{'#059669' if ok else '#DC2626'};")
        self.db_pill.setToolTip(str(self.be.path))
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
         "knowledge": self.build_knowledge, "shift": self.build_shift}[self.view]()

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
            self.be.logout()
            self.token = None
            self.floor["edit"] = False
            self.refresh()
            self.toast("Editor locked")
        else:
            self.login_dialog()

    def login_dialog(self):
        d = QDialog(self)
        d.setWindowTitle("Editor sign-in")
        d.setMinimumWidth(420)
        v = QVBoxLayout(d)
        v.setContentsMargins(26, 24, 26, 22)
        v.setSpacing(14)
        v.addWidget(lab("Editor sign-in", "h3"))
        v.addWidget(lab("Unlock editing for records, layout and wizard flows.", "muted", True))
        u = QLineEdit(EDITOR_USER)
        p = QLineEdit()
        p.setEchoMode(QLineEdit.EchoMode.Password)
        v.addLayout(field("Username", u))
        v.addLayout(field("Password", p))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn("Cancel", None, None, d.reject))
        go = btn("Unlock editor", "unlock", "pri")
        go.setDefault(True)
        row.addWidget(go)
        v.addLayout(row)

        def submit():
            try:
                self.token = self.be.login(u.text(), p.text())
            except ApiError as e:
                p.clear()
                self.toast(e.message, True)
                return
            d.accept()
            self.refresh()
            self.toast("Editor unlocked")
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

    # ═════════════════════════ DASHBOARD ═════════════════════════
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

    def build_dashboard(self):
        page = self.pages["dashboard"]
        lay = page.reset()
        be, ms = self.be, self.lay["machines"]
        counts = {k: 0 for k in ORDER}
        for m in ms:
            counts[self.dstat(m["id"])] += 1
        att = counts["Stopped"] + counts["Attention"] + counts["Maintenance"]
        hour = datetime.now().hour
        greet = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"
        for w in be.warnings:
            lay.addWidget(lab("⚠  " + w, "warn", True))
        acts = []
        if not be.path.exists() and (be.path.parent / "AVI_Database_TEMPLATE.csv").exists():
            acts.append(btn("Create database from template", "db", "pri", self.create_template))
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
        grid = QGridLayout()
        grid.setSpacing(18)
        grid.setColumnStretch(0, 7)
        grid.setColumnStretch(1, 5)
        # fleet status
        f, v = card()
        card_header(v, "Fleet status", "Heartbeat-derived production state", btn("View floor", "right", "gh", lambda: self.go("registry")))
        row = QHBoxLayout()
        row.setSpacing(28)
        row.addWidget(Donut(counts, len(ms)))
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
        row.addLayout(leg, 1)
        v.addLayout(row)
        grid.addWidget(f, 0, 0)
        # pinboard
        f, v = card()
        card_header(v, "Pinboard", "Priority notes for the production team", btn("Pin note", "plus", "pri", lambda: self.note_dialog(None)))
        if not self.lay["notes"]:
            v.addWidget(self.empty("pin", "No active notes", "Pin a production reminder or action item here."))
        for i, n in enumerate(self.lay["notes"]):
            nf = QFrame()
            nf.setObjectName("cardflat")
            nf.setStyleSheet(f"#cardflat{{border-left:3px solid {T['brand']};}}")
            nh = QHBoxLayout(nf)
            nh.setContentsMargins(14, 10, 8, 10)
            col = QVBoxLayout()
            col.setSpacing(2)
            t = lab(n["title"])
            t.setStyleSheet("font-weight:700;")
            col.addWidget(t)
            if n.get("body"):
                col.addWidget(lab(n["body"], "muted", True))
            nh.addLayout(col, 1)
            nh.addWidget(iconbtn("pencil", lambda i=i: self.note_dialog(i), "gh", "Edit", color=T["ink3"]))
            nh.addWidget(iconbtn("trash", lambda i=i: self.note_delete(i), "gh", "Remove", color=T["ink3"]))
            v.addWidget(nf)
        v.addStretch(1)
        grid.addWidget(f, 0, 1)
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
        grid.addWidget(f, 1, 0)
        # today's shift
        f, v = card()
        card_header(v, "Today’s shift", date.today().strftime("%A, %d %B %Y"))
        v.addWidget(self.shift_cards(be.shift_assignment(date.today())))
        v.addStretch(1)
        grid.addWidget(f, 1, 1)
        # recent knowledge
        f, v = card()
        card_header(v, "Recent knowledge", "Latest troubleshooting articles", btn("Open library", "right", "gh", lambda: self.go("knowledge")))
        recent = list(enumerate(be.rows))[::-1][:5]
        if not recent:
            v.addWidget(self.empty("book", "No articles yet", "Connect a database or add your first article."))
        for i, r in recent:
            v.addWidget(row_item("file", T["brand"], T["brand_soft"], r["title"] or "Untitled", f"{r['machine'] or 'Any machine'} · {r['category'] or 'Uncategorized'}", None, lambda i=i: self.open_article_in_kb(i)))
        v.addStretch(1)
        grid.addWidget(f, 2, 0)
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
        grid.addWidget(f, 2, 1)
        lay.addLayout(grid)
        lay.addStretch(1)

    def empty(self, ic, title, sub, color=None):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.setContentsMargins(0, 22, 0, 22)
        v.setSpacing(6)
        b = bubble(ic, color or T["ink3"], T["surface2"], 56, 26)
        v.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
        t = lab(title, None, False, Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("font-weight:700;")
        v.addWidget(t)
        v.addWidget(lab(sub, "faint", True, Qt.AlignmentFlag.AlignCenter))
        return w

    def shift_cards(self, a):
        w = QWidget()
        if not a:
            v = QVBoxLayout(w)
            v.addWidget(self.empty("calendar", "No roster", "Only the supplied 2026 roster is supported."))
            return w
        if a[0] == "RD":
            v = QVBoxLayout(w)
            v.addWidget(self.empty("sun", "Rest day", "All three groups (1, 2, 3) are off.", "#10B981"))
            return w
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        for (name, ic), g in zip((("MORNING", "sun"), ("NIGHT", "moon"), ("OFF", "clock")), a):
            f, v = card(4, (14, 12, 14, 12), flat=True)
            r = QHBoxLayout()
            i = QLabel()
            i.setPixmap(pix(ic, T["ink3"], 14))
            r.addWidget(i)
            r.addWidget(lab(name, "faint"))
            r.addStretch(1)
            v.addLayout(r)
            gl = lab(f"Group {g}")
            gl.setStyleSheet("font-size:20px;font-weight:700;")
            v.addWidget(gl)
            h.addWidget(f)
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
            self.view_floor.setMinimumHeight(430)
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
                    m["status"] if m.get("status") in ("Attention", "Maintenance") else "None", str(n)]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c == 1:
                    it.setForeground(QColor(ST[val][0]))
                t.setItem(i, c, it)
            t.setRowHeight(i, 46)
        t.cellClicked.connect(lambda r, c: self.machine_dialog(rows[r]["id"]))
        t.setMinimumHeight(min(640, 60 + 46 * max(len(rows), 1)))
        f, v = card(0, (0, 0, 0, 0))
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
        st.addItems(["None", "Attention", "Maintenance"])
        st.setCurrentText(m.get("status") if m.get("status") in ("Attention", "Maintenance") else "None")
        sym = QComboBox()
        sym.setEditable(True)
        sym.addItems(SYMBOLS)
        sym.setCurrentText(m.get("symbol", "▣"))
        v.addLayout(field("Display name", name))
        v.addLayout(field("Manual override (attention or maintenance only)", st))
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
                              ("MANUAL OVERRIDE", m["status"] if m.get("status") in ("Attention", "Maintenance") else "None", "Production plan: " + (m.get("status") or "None"))):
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
        page = self.pages["wizard"]
        lay = page.reset()
        W = self.wiz
        flows = self.be.load_wizard_flows()
        names = list(flows)
        if not W["issue"] or W["issue"] not in flows:
            W["issue"] = names[0] if names else None
        if not W["machine"] and self.lay["machines"]:
            W["machine"] = self.lay["machines"][0]["id"]
        steps = flows.get(W["issue"], [])
        page_header(lay, "Guided troubleshooting", "Interactive decision paths and site-approved guidance", [btn("Edit wizard flow", "pencil", None, self.flow_dialog)])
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
            br.addWidget(btn("Start over", "undo", None, self.wiz_restart))
            br.addWidget(btn("Save as knowledge record", "save", "pri", self.wiz_save))
            br.addStretch(1)
            v.addLayout(br)
            v.addStretch(1)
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
        self.wiz.update(issue=name, step=0, answers=[], done=None)
        self.refresh()

    def wiz_restart(self):
        self.wiz.update(step=0, answers=[], done=None)
        self.refresh()

    def wiz_answer(self, val):
        W = self.wiz
        steps = self.be.load_wizard_flows().get(W["issue"], [])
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
        lf, lv = card(0, (0, 0, 0, 0))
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
    def build_shift(self):
        page = self.pages["shift"]
        lay = page.reset()
        S = self.shift
        mt = lab(f"{MONTHS[S['m'] - 1]} {S['y']}", None, False, Qt.AlignmentFlag.AlignCenter)
        mt.setStyleSheet("font-size:16px;font-weight:700;")
        mt.setMinimumWidth(170)
        acts = [btn("", "left", None, lambda: self.shift_move(-1)), mt, btn("", "right", None, lambda: self.shift_move(1)), btn("Today", None, "pri", self.shift_today)]
        page_header(lay, "Shift calendar", "2026 shift roster · all groups shown equally · M = Morning · N = Night (graveyard)", acts)
        data = self.be.shift_month(S["y"], S["m"])
        cells = [c for wk in data["weeks"] for c in wk]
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
        r.addWidget(self.shift_cards(sc["assignment"] if sc else None), 1)
        v.addLayout(r)
        lay.addWidget(f)
        g = QGridLayout()
        g.setSpacing(8)
        for c, n in enumerate(("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")):
            g.addWidget(lab(n, "faint", False, Qt.AlignmentFlag.AlignCenter), 0, c)
            g.setColumnStretch(c, 1)
        today_iso = date.today().isoformat()
        for n, c in enumerate(cells):
            cell = ClickFrame()
            cell.setObjectName("day")
            cell.setProperty("sel", "true" if c["date"] == sel_iso else "false")
            cell.setProperty("out", "false" if c["inMonth"] else "true")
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
            a = c["assignment"]
            if not a:
                cv.addWidget(lab("No roster", "faint"))
            elif a[0] == "RD":
                rd = lab("REST DAY", None, False, Qt.AlignmentFlag.AlignCenter)
                rd.setStyleSheet(f"background:{T['ok_soft']};color:#10B981;font-weight:700;font-size:11px;border-radius:7px;padding:4px;")
                cv.addStretch(1)
                cv.addWidget(rd)
            else:
                for badge, col, txt in (("M", "#F59E0B", f"Group {a[0]}"), ("N", "#FAFAFA", f"Group {a[1]}"), ("–", "#94A3B8", f"Off {a[2]}")):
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

    def closeEvent(self, e):
        if (self.be.dirty or self.layout_dirty) and not self.ask("Unsaved edits", "Discard unsaved changes?", "Discard", True):
            e.ignore()
            return
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("AVI Knowledge Hub")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
