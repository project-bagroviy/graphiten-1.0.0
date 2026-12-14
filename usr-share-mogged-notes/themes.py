#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Темы оформления: глобальные CSS-стили, цветовые схемы, применение на лету.

CSS применяется глобально через
Gtk.StyleContext.add_provider_for_display() с приоритетом APPLICATION,
поэтому перекрашивается всё окно: фон, панели, заголовки, текст.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, Gtk

THEME_ORDER = ["graphite", "midnight", "chocolate", "light"]

THEMES = {
    "graphite": {
        "name": "Graphite",
        "scheme": Adw.ColorScheme.FORCE_DARK,
        "line_highlight": "rgba(139, 145, 153, 0.07)",
        "css": """
window.background { background-color: #1b1d20; }
headerbar, headerbar.titlebar, headerbar:backdrop, headerbar.titlebar:backdrop {
    background-color: #24272b;
    color: #d8dcdf;
}
.note-title, .note-snippet { color: #d8dcdf; }
textview { color: #d8dcdf; }
textview text selection { background-color: #3d4348; color: #d8dcdf; }
.sidebar-pane { background-color: #24272b; }
.editor-pane { background-color: #1b1d20; }
.navigation-sidebar row:selected { background-color: rgba(139, 145, 153, 0.22); }
.navigation-sidebar row:hover { background-color: rgba(139, 145, 153, 0.10); }
""",
    },
    "midnight": {
        "name": "Midnight",
        "scheme": Adw.ColorScheme.FORCE_DARK,
        "line_highlight": "rgba(53, 132, 228, 0.08)",
        "css": """
window.background { background-color: #050608; }
headerbar, headerbar.titlebar, headerbar:backdrop, headerbar.titlebar:backdrop {
    background-color: #12151a;
    color: #dce1e7;
}
.note-title, .note-snippet { color: #dce1e7; }
textview { color: #dce1e7; }
textview text selection { background-color: #1e3a5f; color: #dce1e7; }
.sidebar-pane { background-color: #12151a; }
.editor-pane { background-color: #050608; }
.navigation-sidebar row:selected { background-color: rgba(53, 132, 228, 0.26); }
.navigation-sidebar row:hover { background-color: rgba(53, 132, 228, 0.12); }
""",
    },
    "chocolate": {
        "name": "Chocolate",
        "scheme": Adw.ColorScheme.FORCE_DARK,
        "line_highlight": "rgba(224, 208, 192, 0.06)",
        "css": """
window.background { background-color: #1a1512; }
headerbar, headerbar.titlebar, headerbar:backdrop, headerbar.titlebar:backdrop {
    background-color: #2b221c;
    color: #e0d0c0;
}
.note-title, .note-snippet { color: #e0d0c0; }
textview { color: #e0d0c0; }
textview text selection { background-color: #3d3129; color: #e0d0c0; }
.sidebar-pane { background-color: #2b221c; }
.editor-pane { background-color: #1a1512; }
.navigation-sidebar row:selected { background-color: rgba(224, 208, 192, 0.15); }
.navigation-sidebar row:hover { background-color: rgba(224, 208, 192, 0.07); }
""",
    },
    "light": {
        "name": "Light",
        "scheme": Adw.ColorScheme.FORCE_LIGHT,
        "line_highlight": "rgba(90, 100, 114, 0.08)",
        "css": """
window.background { background-color: #faf9f7; }
headerbar, headerbar.titlebar, headerbar:backdrop, headerbar.titlebar:backdrop {
    background-color: #efede8;
    color: #38362f;
}
.note-title, .note-snippet { color: #38362f; }
textview { color: #38362f; }
textview text selection { background-color: #d4dbe6; color: #38362f; }
.sidebar-pane { background-color: #efede8; }
.editor-pane { background-color: #faf9f7; }
.navigation-sidebar row:selected { background-color: rgba(90, 100, 114, 0.18); }
.navigation-sidebar row:hover { background-color: rgba(90, 100, 114, 0.10); }
""",
    },
}

BASE_CSS = """
.navigation-sidebar row {
    padding: 4px 8px;
    border-radius: 10px;
}
.note-title {
    font-weight: 600;
}
.note-snippet {
    opacity: 0.6;
}
.sidebar-pane scrolledwindow { background-color: transparent; }
.editor-pane scrolledwindow { background-color: transparent; }
.editor-pane textview { background-color: transparent; }

/* Шапка: панель, кнопки и иконки остаются нативными и кликабельными */
headerbar.titlebar button { min-width: 28px; min-height: 28px; }
window .title-3 { font-weight: 700; }
"""


def _escape_css_string(value):
    return value.replace("\\", "\\\\").replace('"', '\\"')


def font_css(family, size):
    return 'textview { font-family: "%s"; font-size: %dpt; }\n' % (
        _escape_css_string(family),
        int(size),
    )


class ThemeManager:
    """Применяет цветовую схему, глобальную CSS-тему и шрифт одним провайдером."""

    def __init__(self):
        self.style = Adw.StyleManager.get_default()
        self.provider = None

    def apply(self, theme_id, font_family="Sans", font_size=13):
        display = Gdk.Display.get_default()
        if display is None:
            return
        theme = THEMES.get(theme_id, THEMES["graphite"])
        self.style.set_color_scheme(theme["scheme"])
        css = BASE_CSS + theme["css"] + font_css(font_family, font_size)
        if self.provider is None:
            self.provider = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_display(
                display,
                self.provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
        self.provider.load_from_string(css)
