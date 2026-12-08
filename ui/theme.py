"""eOkul-Foto için modern Açık ve Koyu tema stil tanımları."""

from __future__ import annotations

_LIGHT = {
    "bg": "#f3f5f9",
    "surface": "#ffffff",
    "surface_alt": "#f8fafc",
    "border": "#dbe1ea",
    "text": "#1e293b",
    "muted": "#64748b",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "success": "#16a34a",
    "success_hover": "#15803d",
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "badge_ok_bg": "#dcfce7",
    "badge_ok_fg": "#166534",
    "badge_warn_bg": "#fef3c7",
    "badge_warn_fg": "#92400e",
    "input_bg": "#ffffff",
    "scroll_thumb": "#cbd5e1",
}

_DARK = {
    "bg": "#0f172a",
    "surface": "#1e293b",
    "surface_alt": "#162033",
    "border": "#334155",
    "text": "#f1f5f9",
    "muted": "#94a3b8",
    "accent": "#3b82f6",
    "accent_hover": "#2563eb",
    "success": "#22c55e",
    "success_hover": "#16a34a",
    "danger": "#ef4444",
    "danger_hover": "#dc2626",
    "badge_ok_bg": "#14532d",
    "badge_ok_fg": "#bbf7d0",
    "badge_warn_bg": "#78350f",
    "badge_warn_fg": "#fde68a",
    "input_bg": "#0f172a",
    "scroll_thumb": "#475569",
}

_TEMPLATE = """
QMainWindow, QDialog, QWidget {{
    background-color: {bg};
    color: {text};
    font-family: "Segoe UI", "Noto Sans", "Ubuntu", sans-serif;
    font-size: 13px;
}}
#headerBar, #footerBar {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 10px;
}}
#appTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {text};
    background: transparent;
}}
#appSubtitle, #mutedLabel {{
    font-size: 12px;
    color: {muted};
    background: transparent;
}}
#sidebarScroll {{
    background: transparent;
    border: none;
}}
#sidebarPanel {{
    background: transparent;
}}
QGroupBox {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 10px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {accent};
    background-color: {surface};
}}
#dropCard {{
    background-color: {surface};
    border: 2px dashed {border};
    border-radius: 14px;
}}
#dropTitle {{
    font-size: 17px;
    font-weight: 600;
    color: {text};
    background: transparent;
}}
#previewScroll {{
    background-color: {surface_alt};
    border: 1px solid {border};
    border-radius: 10px;
}}
#previewContainer {{
    background: transparent;
}}
QPushButton {{
    background-color: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: 6px;
    padding: 6px 10px;
    font-weight: 500;
}}
QPushButton:hover {{
    border-color: {accent};
    background-color: {surface_alt};
}}
QPushButton:disabled {{
    opacity: 0.45;
}}
QPushButton#btnPrimary {{
    background-color: {accent};
    color: #ffffff;
    border: none;
    font-weight: 600;
}}
QPushButton#btnPrimary:hover {{ background-color: {accent_hover}; }}
QPushButton#btnSuccess {{
    background-color: {success};
    color: #ffffff;
    border: none;
    font-weight: 600;
}}
QPushButton#btnSuccess:hover {{ background-color: {success_hover}; }}
QPushButton#btnDanger {{
    background-color: {danger};
    color: #ffffff;
    border: none;
    font-weight: 600;
}}
QPushButton#btnDanger:hover {{ background-color: {danger_hover}; }}
QComboBox, QSpinBox, QLineEdit {{
    background-color: {input_bg};
    color: {text};
    border: 1px solid {border};
    border-radius: 6px;
    padding: 5px 8px;
}}
QComboBox:focus, QSpinBox:focus, QLineEdit:focus {{
    border-color: {accent};
}}
QProgressBar {{
    background-color: {surface_alt};
    border: 1px solid {border};
    border-radius: 5px;
    height: 10px;
    text-align: center;
    font-size: 10px;
}}
QProgressBar::chunk {{
    background-color: {accent};
    border-radius: 4px;
}}
PhotoCard#photoCard {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 10px;
}}
PhotoCard#photoCard:hover {{
    border: 1.5px solid {accent};
}}
#photoThumb {{
    background-color: {surface_alt};
    border-radius: 6px;
}}
#cardName {{
    font-weight: 600;
    font-size: 12px;
    color: {text};
    background: transparent;
}}
#cardMeta {{
    font-size: 11px;
    color: {muted};
    background: transparent;
}}
#badgeOk {{
    background-color: {badge_ok_bg};
    color: {badge_ok_fg};
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
#badgeWarn {{
    background-color: {badge_warn_bg};
    color: {badge_warn_fg};
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {scroll_thumb};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
"""


def get_stylesheet(dark: bool = False) -> str:
    """Seçilen tema için derlenmiş QSS stil metnini döndürür."""
    return _TEMPLATE.format(**(_DARK if dark else _LIGHT))
