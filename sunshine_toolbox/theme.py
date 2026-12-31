"""Colours and see-through level of the window.

The themes are the ones of Sunshine Store (the shared UNI engine) when it is installed; "Sunshine" is built in.
Only the backgrounds are see-through: text and buttons stay solid, and dialogs are never see-through."""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT = {"id": "sunshine", "label": "Sunshine", "bg": "#1d1526", "surface": "#271c31", "primary": "#ffb86b", "secondary": "#f6ead6"}
DEFAULT_OPACITY = 70
LOWEST_OPACITY = 40
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "sunshine-toolbox" / "look.json"


def _rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def rgba(colour, percent):
    r, g, b = _rgb(colour)
    return f"rgba({r}, {g}, {b}, {round(255 * percent / 100)})"


def luminance(colour):
    r, g, b = (v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in _rgb(colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def themes():
    """Every usable theme by id, the built-in one first. A theme with a colour this window cannot read is left out."""
    found = {DEFAULT["id"]: DEFAULT}
    try:
        from uni.engine import themes as store, themes_extra
        extra = list(themes_extra.WORLDS) + list(store.THEMES)
    except Exception:  # the store is optional
        extra = []
    for theme in extra:
        try:
            for key in ("bg", "surface", "primary", "secondary"):
                _rgb(theme[key])
            found.setdefault(theme["id"], theme)
        except (KeyError, TypeError, ValueError):
            continue
    return found


def clamp_opacity(value):
    try:
        return min(100, max(LOWEST_OPACITY, int(value)))
    except (TypeError, ValueError):
        return DEFAULT_OPACITY


def load(path=None):
    try:
        data = json.loads(Path(path or CONFIG).read_text())
        return {"theme": str(data.get("theme", DEFAULT["id"])), "opacity": clamp_opacity(data.get("opacity", DEFAULT_OPACITY))}
    except (OSError, ValueError, AttributeError):
        return {"theme": DEFAULT["id"], "opacity": DEFAULT_OPACITY}


def save(look, path=None):
    target = Path(path or CONFIG)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(look))
    except OSError:
        pass


def palette(theme):
    """The roles the style sheet uses, derived from a theme and kept readable."""
    bg, surface = theme["bg"], theme["surface"]
    text = theme["secondary"]
    if contrast(text, surface) < 4.5:
        text = "#f6ead6" if luminance(surface) < 0.3 else "#241f1b"
    accent = theme["primary"] if contrast(theme["primary"], bg) >= 3 else text
    on_accent = max(("#1a120c", "#ffffff"), key=lambda c: contrast(c, accent))
    muted = mix(text, surface, 0.22)
    if contrast(muted, surface) < 4.5:
        muted = text
    return {"bg": bg, "surface": surface, "text": text, "accent": accent, "on_accent": on_accent, "muted": muted,
            "line": mix(surface, text, 0.14), "button": mix(surface, text, 0.10), "hover": mix(surface, text, 0.18),
            "edge": mix(surface, text, 0.30), "faint": mix(surface, text, 0.45), "rail": mix(bg, "#000000", 0.18 if luminance(bg) < 0.3 else 0.04),
            "good": "#9fdc8a" if luminance(surface) < 0.3 else "#2f7a2a", "bad": "#ff8a7a" if luminance(surface) < 0.3 else "#b3261e"}


SHEET = """
QWidget {{ background: transparent; color: {text}; font-size: 14px; }}
QWidget#root {{ background: transparent; }}
QFrame#rail, QFrame#side {{ background: {rail_a}; border: 0; }}
QFrame#rail QLineEdit {{ margin: 0 8px; }}
QListWidget#nav {{ background: transparent; border: 0; padding: 4px 8px; outline: 0; }}
QListWidget#nav::item {{ padding: 6px 10px; border-radius: 6px; }}
QListWidget#nav::item:hover {{ background: {button}; }}
QListWidget#nav::item:selected {{ background: {accent}; color: {on_accent}; }}
QListWidget#nav::item:disabled {{ background: transparent; color: {muted}; padding: 10px 2px 2px 2px; font-size: 12px; }}
QLabel#h1 {{ font-size: 24px; font-weight: bold; }}
QLabel#section {{ font-size: 15px; font-weight: bold; padding-top: 16px; padding-bottom: 2px; }}
QLabel#rowtitle {{ font-weight: bold; }}
QLabel#muted {{ color: {muted}; font-size: 13px; }}
QLabel#good {{ color: {good}; }} QLabel#bad {{ color: {bad}; }}
QFrame#card {{ background: {card_a}; border: 1px solid {line}; border-radius: 10px; }}
QFrame#rule {{ background: {line}; border: 0; max-height: 1px; min-height: 1px; }}
QPushButton {{ background: {button}; border: 1px solid {edge}; border-radius: 6px; padding: 6px 14px; }}
QPushButton:hover {{ background: {hover}; border-color: {accent}; }}
QPushButton:focus {{ border: 1px solid {accent}; }}
QPushButton:disabled {{ background: transparent; color: {faint}; border-color: {line}; }}
QPushButton#primary {{ background: {accent}; color: {on_accent}; border: 0; font-weight: bold; padding: 8px 16px; }}
QPushButton#primary:disabled {{ background: {button}; color: {faint}; }}
QLineEdit, QComboBox {{ background: {card_a}; border: 1px solid {line}; border-radius: 6px; padding: 6px 8px; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {accent}; }}
QComboBox QAbstractItemView {{ background: {surface}; selection-background-color: {accent}; selection-color: {on_accent}; }}
QSlider::groove:horizontal {{ height: 4px; background: {edge}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 16px; margin: -6px 0; border-radius: 8px; background: {accent}; }}
QPlainTextEdit, QTableWidget, QTreeWidget, QListWidget {{ background: {card_a}; border: 1px solid {line}; border-radius: 8px; selection-background-color: {accent}; selection-color: {on_accent}; alternate-background-color: {stripe_a}; }}
QTableWidget::item, QTreeWidget::item {{ padding: 4px; }}
QHeaderView::section {{ background: {button}; color: {text}; border: 0; padding: 7px; }}
QProgressBar {{ background: {card_a}; border: 1px solid {line}; border-radius: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 5px; }}
QScrollArea {{ border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 11px; }} QScrollBar::handle:vertical {{ background: {edge}; border-radius: 5px; min-height: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QCheckBox::indicator, QTreeWidget::indicator {{ width: 15px; height: 15px; border: 1px solid {edge}; border-radius: 3px; background: {bg}; }}
QCheckBox::indicator:checked, QTreeWidget::indicator:checked {{ background: {accent}; }}
QMessageBox, QInputDialog, QDialog {{ background: {bg}; }}
"""


def stylesheet(theme, opacity):
    colours = palette(theme)
    # rows and lists sit a little more solid than the window behind them, so text keeps its contrast
    solid = min(100, opacity + 15)
    return SHEET.format(**colours, rail_a=rgba(colours["rail"], min(100, opacity + 8)), card_a=rgba(colours["surface"], solid),
                        stripe_a=rgba(colours["button"], solid))


def window_colour(theme, opacity):
    """(r, g, b, alpha 0-255) painted behind the whole window."""
    return (*_rgb(palette(theme)["bg"]), round(255 * opacity / 100))
