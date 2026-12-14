#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Настройки приложения. Хранятся в ~/.config/mogged_notes/settings.json."""

import json
import os
import sys

import gi

gi.require_version("PangoCairo", "1.0")

from gi.repository import GObject, PangoCairo

SETTINGS_PATH = os.path.expanduser("~/.config/mogged_notes/settings.json")

DEFAULTS = {
    "theme": "graphite",
    "font_family": "Sans",
    "font_size": 13,
    "sidebar_position": "left",
    "show_toolbar": True,
    "editor_width": "wide",
    "editor_margins": True,
    "highlight_current_line": False,
}

VALID_THEMES = {"graphite", "midnight", "chocolate", "light"}
VALID_WIDTHS = {"narrow", "medium", "wide"}
FONT_MIN, FONT_MAX = 10, 24


class Settings(GObject.Object):
    __gtype_name__ = "MoggedSettings"

    theme = GObject.Property(type=str, default="graphite")
    font_family = GObject.Property(type=str, default="Sans")
    font_size = GObject.Property(type=int, default=13)
    sidebar_position = GObject.Property(type=str, default="left")
    show_toolbar = GObject.Property(type=bool, default=True)
    editor_width = GObject.Property(type=str, default="wide")
    editor_margins = GObject.Property(type=bool, default=True)
    highlight_current_line = GObject.Property(type=bool, default=False)

    def __init__(self):
        super().__init__()
        self.path = SETTINGS_PATH
        self.load()

    def load(self):
        data = {}
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}

        theme = data.get("theme", DEFAULTS["theme"])
        if theme not in VALID_THEMES:
            theme = DEFAULTS["theme"]

        family = str(data.get("font_family", DEFAULTS["font_family"])).strip()
        if not family:
            family = DEFAULTS["font_family"]

        try:
            size = int(data.get("font_size", DEFAULTS["font_size"]))
        except (TypeError, ValueError):
            size = DEFAULTS["font_size"]
        size = max(FONT_MIN, min(FONT_MAX, size))

        position = data.get("sidebar_position", DEFAULTS["sidebar_position"])
        if position not in ("left", "right"):
            position = DEFAULTS["sidebar_position"]

        toolbar = data.get("show_toolbar", DEFAULTS["show_toolbar"])
        if not isinstance(toolbar, bool):
            toolbar = DEFAULTS["show_toolbar"]

        width = data.get("editor_width", DEFAULTS["editor_width"])
        if width not in VALID_WIDTHS:
            width = DEFAULTS["editor_width"]

        margins = data.get("editor_margins", DEFAULTS["editor_margins"])
        if not isinstance(margins, bool):
            margins = DEFAULTS["editor_margins"]

        highlight = data.get(
            "highlight_current_line", DEFAULTS["highlight_current_line"]
        )
        if not isinstance(highlight, bool):
            highlight = DEFAULTS["highlight_current_line"]

        self.theme = theme
        self.font_family = family
        self.font_size = size
        self.sidebar_position = position
        self.show_toolbar = toolbar
        self.editor_width = width
        self.editor_margins = margins
        self.highlight_current_line = highlight

    def save(self):
        data = {
            "theme": self.theme,
            "font_family": self.font_family,
            "font_size": self.font_size,
            "sidebar_position": self.sidebar_position,
            "show_toolbar": self.show_toolbar,
            "editor_width": self.editor_width,
            "editor_margins": self.editor_margins,
            "highlight_current_line": self.highlight_current_line,
        }
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
        except OSError as exc:
            print(f"Не удалось сохранить настройки: {exc}", file=sys.stderr)


def list_fonts():
    """Список имён системных шрифтов (семейства Pango), отсортированный."""
    families = set()
    try:
        font_map = PangoCairo.FontMap.get_default()
        for family in font_map.list_families():
            name = family.get_name()
            if name:
                families.add(name)
    except Exception:
        pass
    return sorted(families, key=str.lower)
