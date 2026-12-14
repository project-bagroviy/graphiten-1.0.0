#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Graphiten — редактор заметок для GNOME (GTK4 + Libadwaita).

Заметки хранятся в ~/.local/share/mogged_notes/ (*.md, *.txt).
Настройки — в ~/.config/mogged_notes/settings.json.
Темы — в themes.py, настройки — в settings.py.
"""

import os

# Запуск из папки релиза: данные держим рядом, чтобы не трогать профиль.
import os as _os
_HOME = _os.environ.get("GRAPHITEN_HOME")
if _HOME:
    _os.environ.setdefault("XDG_DATA_HOME", _os.path.join(_HOME, "data"))
    _os.environ.setdefault("XDG_CONFIG_HOME", _os.path.join(_HOME, "config"))
    _os.environ.setdefault("XDG_CACHE_HOME", _os.path.join(_HOME, "cache"))
import re
import sys
import time
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("PangoCairo", "1.0")

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango, PangoCairo

from settings import Settings, list_fonts
from themes import THEMES, THEME_ORDER, ThemeManager

try:
    from installer import install, is_installed, uninstall
except ImportError:  # одиночный файл без рядом лежащего installer.py

    def install():
        return False, "Установщик недоступен"

    def uninstall():
        return False, "Установщик недоступен"

    def is_installed():
        return False


APP_ID = "io.mogged.notes"
APP_NAME = "Graphiten"
SIDEBAR_NAME = "Мои заметки"
NOTES_DIR = os.path.expanduser("~/.local/share/mogged_notes")
MAX_TITLE = 60
AUTOSAVE_SECONDS = 5
PRINT_MARGIN = 40

EDITOR_WIDTHS = {"narrow": 0.5, "medium": 0.7, "wide": 1.0}


def derive_title(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            line = re.sub(r"^#{1,6}\s*", "", line).strip()
            if len(line) > MAX_TITLE:
                line = line[:MAX_TITLE].rstrip() + "…"
            return line or "Без названия"
    return "Без названия"


def derive_snippet(text: str) -> str:
    seen = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        seen += 1
        if seen >= 2:
            if len(line) > 90:
                line = line[:90].rstrip() + "…"
            return line
    return ""


class Note(GObject.Object):
    __gtype_name__ = "MoggedNote"

    filename = GObject.Property(type=str, default="")
    title = GObject.Property(type=str, default="Без названия")
    snippet = GObject.Property(type=str, default="")
    modified = GObject.Property(type=bool, default=False)

    def __init__(self, filename="", text=""):
        super().__init__()
        self.filename = filename
        self.text = text
        self.title = derive_title(text)
        self.snippet = derive_snippet(text)


class EditorPane(Gtk.Box):
    """Панель редактора: сообщает о смене ширины для пресетов ширины текста."""

    def __init__(self, on_allocate=None, **kwargs):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, **kwargs)
        self.on_allocate = on_allocate

    def do_size_allocate(self, width, height, baseline):
        Gtk.Box.do_size_allocate(self, width, height, baseline)
        if self.on_allocate is not None:
            self.on_allocate(width)


class NotesApplication(Adw.Application):
    def __init__(self):
        # Запуск как отдельного файла / скрипта всегда открывает собственное окно:
        # без NON_UNIQUE второй запуск при живом первом экземпляре становился
        # «remote» и молча завершался с кодом 0, не показывая окна.
        unique = os.environ.get("GRAPHITEN_UNIQUE", "1") == "1"
        flags = (
            Gio.ApplicationFlags.DEFAULT_FLAGS
            if unique
            else Gio.ApplicationFlags.NON_UNIQUE
        )
        super().__init__(application_id=APP_ID, flags=flags)
        self.settings = Settings()
        self.themes = ThemeManager()

        self.window = None
        self.prefs_window = None
        self.notes = Gio.ListStore.new(Note)
        self.current = None
        self.loading = False
        self.last_edit = time.monotonic()

        self.buffer = None
        self.text_view = None
        self.editor_box = None
        self.split = None
        self.stack = None
        self.selection = None
        self.sidebar_stack = None
        self.sidebar_page = None
        self.content_page = None
        self.header = None
        self.back_button = None
        self.delete_button = None
        self.title_label = None
        self.toast_overlay = None
        self.ghost_box = None
        self.ghost_back = None
        self.font_dropdown = None
        self.font_list = []

        self.line_tag = None
        self._hl_active = False
        self._hl_start_line = -1
        self._editor_margin = -1

        self.print_pages = []
        self.print_line_height = 16

        self.create_action("new-note", self.on_new_note, ["<primary>n"])
        self.create_action("delete-note", self.on_delete_note)
        self.create_action("back", self.on_back)
        self.create_action("quit", self.on_quit, ["<primary>q"])
        self.create_action("preferences", self.on_preferences, ["<primary>comma"])
        self.create_action("export-pdf", self.on_export_pdf, ["<primary>p"])
        self.create_action("fullscreen", self.on_toggle_fullscreen, ["F11"])
        self.create_action(
            "install-app", self.on_install_app, ["<primary><shift>p"]
        )
        self.install_action = Gio.SimpleAction.new_stateful(
            "install-state", None, GLib.Variant.new_boolean(is_installed())
        )
        self.install_action.connect("activate", self.on_install_toggled)
        self.add_action(self.install_action)

    # ---------------------------------------------------------------- actions

    def create_action(self, name, callback, shortcuts=None):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)

    def on_new_note(self, action, param):
        self.save_current()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        note = Note(f"zametka-{stamp}.md", "")
        self.notes.insert(0, note)
        self.selection.set_selected(0)
        self.text_view.grab_focus()

    def on_delete_note(self, action, param):
        note = self.current
        if note is None:
            return
        position = self.find_note(note)
        path = os.path.join(NOTES_DIR, note.filename)
        try:
            os.remove(path)
        except OSError as exc:
            print(f"Не удалось удалить {path}: {exc}", file=sys.stderr)
        self.current = None
        note.modified = False
        if position is not None:
            self.notes.remove(position)
        self.save_current()
        self.switch_to(self.selection.get_selected_item())

    def on_back(self, action, param):
        self.save_current()
        if self.split.get_collapsed():
            self.split.set_show_content(False)

    def on_quit(self, action, param):
        self.save_current()
        self.quit()

    def on_install_app(self, action, param):
        dialog = Adw.AlertDialog(
            heading="Установить Graphiten?",
            body=(
                "Приложение появится в меню GNOME и станет доступно командой "
                "<b>graphiten</b>. Заметки и настройки останутся на месте."
            ),
        )
        dialog.add_response("cancel", "Позже")
        dialog.add_response("install", "Установить")
        dialog.set_response_appearance(
            "install", Adw.ResponseAppearance.SUGGESTED
        )
        dialog.set_default_response("install")
        dialog.set_close_response("cancel")
        dialog.connect("response", self.on_install_response)
        dialog.present(self.window)

    def on_install_toggled(self, action, param):
        current = action.get_state().get_boolean()
        if current:
            ok, message = uninstall()
        else:
            ok, message = install()
        if ok:
            action.set_state(GLib.Variant.new_boolean(not current))
        self.toast(message)

    def on_install_response(self, dialog, response):
        if response != "install":
            return
        try:
            from installer import install
        except ImportError:
            self.toast("Установщик недоступен")
            return
        ok, message = install()
        if ok:
            self.install_action.set_state(GLib.Variant.new_boolean(True))
        self.toast(message if ok else f"Ошибка установки: {message}")

    def toggle_fullscreen(self):
        if self.window is None:
            return
        if self.window.is_fullscreen():
            self.window.unfullscreen()
        else:
            self.window.fullscreen()

    def on_toggle_fullscreen(self, action, param):
        self.toggle_fullscreen()

    def on_preferences(self, action, param):
        if self.prefs_window is None:
            self.build_preferences_window()
        self.prefs_window.present()

    def on_export_pdf(self, action, param):
        note = self.current
        if note is None:
            return
        self.save_current()
        self.print_pages = []
        operation = Gtk.PrintOperation.new()
        operation.set_job_name(note.title)
        operation.connect("begin-print", self.on_begin_print, note)
        operation.connect("draw-page", self.on_draw_page, note)
        result = operation.run(Gtk.PrintAction.EXPORT, self.window)
        if result in (
            Gtk.PrintOperationResult.PRINT,
            Gtk.PrintOperationResult.EXPORT,
            Gtk.PrintOperationResult.PREVIEW,
        ):
            self.toast("Заметка экспортирована в PDF")
        elif result == Gtk.PrintOperationResult.ERROR:
            self.toast("Не удалось экспортировать в PDF")

    # ------------------------------------------------------------- lifecycle

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.load_notes()
        GLib.timeout_add_seconds(AUTOSAVE_SECONDS, self.on_autosave_timer)

        self.settings.connect("notify::theme", self.on_look_changed)
        self.settings.connect("notify::font-family", self.on_look_changed)
        self.settings.connect("notify::font-size", self.on_look_changed)
        self.settings.connect(
            "notify::sidebar-position", self.on_sidebar_position_changed
        )
        self.settings.connect("notify::show-toolbar", self.on_toolbar_changed)
        self.settings.connect("notify::editor-width", self.on_editor_width_changed)
        self.settings.connect(
            "notify::editor-margins", self.on_editor_margins_changed
        )
        self.settings.connect(
            "notify::highlight-current-line", self.on_highlight_changed
        )

    def do_activate(self):
        if self.window is None:
            self.build_window()
        self.window.present()
        self.themes.apply(
            self.settings.theme,
            self.settings.font_family,
            self.settings.font_size,
        )
        self.apply_editor_width()
        self.update_line_highlight()
        self._maybe_offer_desktop_shortcut()

    # -------------------------------------------------- desktop integration

    def _maybe_offer_desktop_shortcut(self):
        """При первом запуске установленной (deb) версии предлагает ярлык."""
        if not os.environ.get("GRAPHITEN_INSTALLED"):
            return
        marker = os.path.expanduser(
            "~/.config/mogged_notes/.desktop_shortcut_done"
        )
        if os.path.exists(marker):
            return
        desktop_dir = GLib.get_user_special_dir(
            GLib.UserDirectory.DIRECTORY_DESKTOP
        )
        if not desktop_dir or not os.path.isdir(desktop_dir):
            return
        target = os.path.join(desktop_dir, "io.mogged.notes.desktop")
        source = "/usr/share/applications/io.mogged.notes.desktop"
        if not os.path.exists(source):
            return
        if os.path.exists(target):
            self._mark_desktop_shortcut_done(marker)
            return
        dialog = Adw.AlertDialog(
            heading="Создать ярлык на рабочем столе?",
            body="Graphiten будет доступен с рабочего стола в один клик.",
        )
        dialog.add_response("later", "Не сейчас")
        dialog.add_response("create", "Создать")
        dialog.set_response_appearance(
            "create", Adw.ResponseAppearance.SUGGESTED
        )
        dialog.set_default_response("create")
        dialog.set_close_response("later")
        dialog.connect(
            "response",
            self._on_desktop_shortcut_response,
            source,
            target,
            marker,
        )
        dialog.present(self.window)

    def _on_desktop_shortcut_response(
        self, dialog, response, source, target, marker
    ):
        if response == "create":
            try:
                import shutil

                shutil.copyfile(source, target)
                os.chmod(target, 0o755)
                self._trust_desktop_file(target)
                self.toast("Ярлык создан на рабочем столе")
            except OSError as exc:
                self.toast(f"Не удалось создать ярлык: {exc}")
        self._mark_desktop_shortcut_done(marker)

    def _mark_desktop_shortcut_done(self, marker):
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            with open(marker, "w", encoding="utf-8") as fh:
                fh.write("done\n")
        except OSError:
            pass

    def _trust_desktop_file(self, path):
        try:
            file = Gio.File.new_for_path(path)
            info = Gio.FileInfo.new()
            info.set_attribute_boolean("metadata::trusted", True)
            file.set_attributes_from_info(
                info, Gio.FileQueryInfoFlags.NONE, None
            )
        except Exception:
            pass

    def on_autosave_timer(self):
        # Автосохранение через 5 секунд после последнего нажатия клавиши
        if self.current is not None and self.current.modified:
            if time.monotonic() - self.last_edit >= AUTOSAVE_SECONDS:
                self.save_current()
        return GLib.SOURCE_CONTINUE

    def on_close_request(self, window):
        self.save_current()
        return False

    # ------------------------------------------------------- settings apply

    def on_look_changed(self, obj, pspec):
        if Gdk.Display.get_default() is None:
            return
        self.themes.apply(
            self.settings.theme,
            self.settings.font_family,
            self.settings.font_size,
        )
        self.apply_line_tag_color()

    def on_sidebar_position_changed(self, obj, pspec):
        self.apply_sidebar_position()

    def on_toolbar_changed(self, obj, pspec):
        if self.header is not None:
            self.apply_toolbar()

    def on_editor_width_changed(self, obj, pspec):
        self.apply_editor_width()

    def on_editor_margins_changed(self, obj, pspec):
        self.apply_editor_margins()

    def on_highlight_changed(self, obj, pspec):
        self.update_line_highlight()

    def set_setting(self, key, value):
        setattr(self.settings, key, value)
        self.settings.save()

    def apply_sidebar_position(self):
        if self.split is None:
            return
        pack = (
            Gtk.PackType.END
            if self.settings.sidebar_position == "right"
            else Gtk.PackType.START
        )
        self.split.props.sidebar_position = pack

    def apply_toolbar(self):
        self.header.set_visible(self.settings.show_toolbar)
        self.ghost_box.set_visible(not self.settings.show_toolbar)
        self.update_back_button()

    def apply_editor_width(self):
        if self.editor_box is None:
            return
        width = self.editor_box.get_width()
        if width <= 0 and self.window is not None:
            width = self.window.get_width()
        if width <= 0:
            width = 920
        self._editor_margin = -1
        self.on_editor_allocated(width)

    def on_editor_allocated(self, width):
        fraction = EDITOR_WIDTHS.get(self.settings.editor_width, 1.0)
        margin = max(0, int(round((1.0 - fraction) / 2.0 * width)))
        if margin != self._editor_margin:
            self._editor_margin = margin
            self.editor_box.set_margin_start(margin)
            self.editor_box.set_margin_end(margin)

    def apply_editor_margins(self):
        if self.text_view is None or self.editor_box is None:
            return
        inner = 12 if self.settings.editor_margins else 0
        outer = 8 if self.settings.editor_margins else 0
        self.text_view.set_top_margin(inner)
        self.text_view.set_bottom_margin(inner)
        self.text_view.set_left_margin(inner)
        self.text_view.set_right_margin(inner)
        self.editor_box.set_margin_top(outer)
        self.editor_box.set_margin_bottom(outer)

    def toast(self, text):
        if self.toast_overlay is not None:
            self.toast_overlay.add_toast(Adw.Toast.new(text))

    # ------------------------------------------------------ line highlight

    def apply_line_tag_color(self):
        if self.line_tag is None:
            return
        theme = THEMES.get(self.settings.theme, THEMES["graphite"])
        rgba = Gdk.RGBA()
        if rgba.parse(theme["line_highlight"]):
            self.line_tag.props.background_rgba = rgba

    def on_cursor_changed(self, buf, pspec):
        self.update_line_highlight()

    def update_line_highlight(self):
        buf = self.buffer
        if buf is None:
            return
        if (
            not self.settings.highlight_current_line
            or self.current is None
            or self.loading
        ):
            self.clear_line_highlight()
            return
        it = buf.get_iter_at_mark(buf.get_insert())
        start = it.copy()
        start.set_line_offset(0)
        end = it.copy()
        if not end.ends_line():
            end.forward_to_line_end()
        if self._hl_active and self._hl_start_line == start.get_line():
            return
        self.clear_line_highlight()
        buf.apply_tag(self.line_tag, start, end)
        self._hl_active = True
        self._hl_start_line = start.get_line()

    def clear_line_highlight(self):
        if not self._hl_active:
            return
        self._hl_active = False
        if self.buffer is not None and self.line_tag is not None:
            start = self.buffer.get_start_iter()
            end = self.buffer.get_end_iter()
            self.buffer.remove_tag(self.line_tag, start, end)

    # ---------------------------------------------------------------- window

    def build_window(self):
        win = Adw.ApplicationWindow(
            application=self,
            title=APP_NAME,
            default_width=920,
            default_height=620,
        )
        win.connect("close-request", self.on_close_request)
        self.window = win

        self.title_label = Gtk.Label(label=APP_NAME, css_classes=["title-3"])

        self.back_button = Gtk.Button(
            icon_name="go-previous-symbolic",
            tooltip_text="Назад к списку (сохранить)",
            action_name="app.back",
        )
        new_button = Gtk.Button(
            icon_name="document-new-symbolic",
            tooltip_text="Новая заметка (Ctrl+N)",
            action_name="app.new-note",
        )
        self.delete_button = Gtk.Button(
            icon_name="user-trash-symbolic",
            tooltip_text="Удалить заметку",
            action_name="app.delete-note",
            sensitive=False,
        )
        export_button = Gtk.Button(
            icon_name="document-print-symbolic",
            tooltip_text="Экспорт в PDF (Ctrl+P)",
            action_name="app.export-pdf",
        )
        prefs_button = Gtk.Button(
            icon_name="preferences-system-symbolic",
            tooltip_text="Настройки (Ctrl+,)",
            action_name="app.preferences",
        )
        fullscreen_button = Gtk.Button(
            icon_name="view-fullscreen-symbolic",
            tooltip_text="На весь экран (F11)",
        )
        fullscreen_button.connect(
            "clicked", lambda *_: self.toggle_fullscreen()
        )
        self.fullscreen_button = fullscreen_button
        win.connect(
            "notify::fullscreened",
            lambda w, p: self.fullscreen_button.set_icon_name(
                "view-restore-symbolic"
                if w.is_fullscreen()
                else "view-fullscreen-symbolic"
            ),
        )

        self.header = Adw.HeaderBar()
        self.header.pack_start(self.back_button)
        self.header.set_title_widget(self.title_label)
        self.header.pack_end(prefs_button)
        self.header.pack_end(export_button)
        self.header.pack_end(fullscreen_button)
        self.header.pack_end(self.delete_button)
        self.header.pack_end(new_button)

        self.sidebar_page = Adw.NavigationPage(
            child=self.build_sidebar(), title="Заметки"
        )
        self.content_page = Adw.NavigationPage(
            child=self.build_content(), title="Редактор"
        )
        self.split = Adw.NavigationSplitView(
            sidebar=self.sidebar_page,
            content=self.content_page,
            min_sidebar_width=220,
            max_sidebar_width=380,
            sidebar_width_fraction=0.34,
        )
        self.split.connect("notify::collapsed", self.on_split_changed)
        self.split.connect("notify::show-content", self.on_split_changed)
        self.apply_sidebar_position()

        root = Adw.ToolbarView()
        root.add_top_bar(self.header)
        root.set_content(self.split)

        # Плавающие кнопки на случай скрытой панели инструментов
        self.ghost_back = Gtk.Button(
            icon_name="go-previous-symbolic",
            tooltip_text="Назад к списку (сохранить)",
            action_name="app.back",
            css_classes=["circular", "osd"],
        )
        ghost_prefs = Gtk.Button(
            icon_name="preferences-system-symbolic",
            tooltip_text="Настройки",
            action_name="app.preferences",
            css_classes=["circular", "osd"],
        )
        self.ghost_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
            valign=Gtk.Align.END,
            halign=Gtk.Align.END,
        )
        self.ghost_box.set_margin_end(16)
        self.ghost_box.set_margin_bottom(16)
        self.ghost_box.append(self.ghost_back)
        self.ghost_box.append(ghost_prefs)

        # ToastOverlay (libadwaita 1.7+) принимает только один дочерний виджет,
        # поэтому плавающие кнопки кладём в Gtk.Overlay поверх основного контента
        overlay = Gtk.Overlay()
        overlay.set_child(root)
        overlay.add_overlay(self.ghost_box)

        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(overlay)
        win.set_content(self.toast_overlay)

        self.apply_toolbar()
        self.apply_editor_margins()
        self.apply_line_tag_color()
        self.update_back_button()

    def build_sidebar(self):
        self.selection = Gtk.SingleSelection(model=self.notes)
        self.selection.connect("notify::selected", self.on_selection_changed)

        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self.on_item_setup)
        factory.connect("bind", self.on_item_bind)
        factory.connect("unbind", self.on_item_unbind)

        list_view = Gtk.ListView(model=self.selection, factory=factory)
        list_view.add_css_class("navigation-sidebar")

        scrolled = Gtk.ScrolledWindow(
            vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        scrolled.set_child(list_view)

        empty_page = Adw.StatusPage(
            icon_name="document-new-symbolic",
            title="Пока пусто",
            description="Создайте первую заметку кнопкой «+»",
        )

        self.sidebar_stack = Gtk.Stack(
            transition_type=Gtk.StackTransitionType.CROSSFADE
        )
        self.sidebar_stack.add_named(scrolled, "list")
        self.sidebar_stack.add_named(empty_page, "empty")

        self.notes.connect("items-changed", self.on_store_changed)

        sidebar_header = Adw.HeaderBar()
        sidebar_header.set_title_widget(
            Gtk.Label(label=SIDEBAR_NAME, css_classes=["title-3"])
        )

        toolbar = Adw.ToolbarView()
        toolbar.add_css_class("sidebar-pane")
        toolbar.add_top_bar(sidebar_header)
        toolbar.set_content(self.sidebar_stack)
        return toolbar

    def build_content(self):
        self.buffer = Gtk.TextBuffer()
        self.buffer.connect("changed", self.on_buffer_changed)

        self.line_tag = self.buffer.create_tag("current-line-highlight")
        self.buffer.connect("notify::cursor-position", self.on_cursor_changed)

        self.text_view = Gtk.TextView(
            buffer=self.buffer, wrap_mode=Gtk.WrapMode.WORD_CHAR
        )

        scrolled = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scrolled.set_child(self.text_view)

        self.editor_box = EditorPane(on_allocate=self.on_editor_allocated)
        self.editor_box.add_css_class("editor-pane")
        self.editor_box.append(scrolled)

        empty_page = Adw.StatusPage(
            icon_name="document-new-symbolic",
            title="Нет заметок",
            description="Создайте новую заметку, чтобы начать писать",
        )
        new_button = Gtk.Button(
            label="Создать заметку",
            action_name="app.new-note",
            halign=Gtk.Align.CENTER,
            css_classes=["pill", "suggested-action"],
        )
        empty_page.set_child(new_button)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(empty_page, "empty")
        self.stack.add_named(self.editor_box, "editor")
        self.stack.set_visible_child_name("empty")
        return self.stack

    # ------------------------------------------------------- preferences UI

    def build_preferences_window(self):
        page = Adw.PreferencesPage(
            title="Общие", icon_name="preferences-system-symbolic"
        )

        # --- Внешний вид
        group_looks = Adw.PreferencesGroup(title="Внешний вид")

        theme_names = Gtk.StringList()
        for theme_id in THEME_ORDER:
            theme_names.append(THEMES[theme_id]["name"])
        theme_row = Adw.ComboRow(
            title="Цветовая тема",
            subtitle="Перекрашивает всё приложение на лету",
            model=theme_names,
        )
        theme_row.set_selected(THEME_ORDER.index(self.settings.theme))
        theme_row.connect("notify::selected", self.on_theme_row_changed)
        group_looks.add(theme_row)

        self.font_list = list_fonts()
        font_model = Gtk.StringList()
        for name in self.font_list:
            font_model.append(name)
        self.font_dropdown = Gtk.DropDown(
            model=font_model, enable_search=True, hexpand=True
        )
        try:
            self.font_dropdown.set_selected(
                self.font_list.index(self.settings.font_family)
            )
        except ValueError:
            self.font_dropdown.set_selected(0)
        self.font_dropdown.connect("notify::selected", self.on_font_row_changed)
        font_row = Adw.ActionRow(
            title="Шрифт", subtitle="Шрифт области редактирования"
        )
        font_row.add_suffix(self.font_dropdown)
        font_row.set_activatable_widget(self.font_dropdown)
        group_looks.add(font_row)

        size_spin = Gtk.SpinButton.new_with_range(10, 24, 1)
        size_spin.set_value(self.settings.font_size)
        size_spin.set_numeric(True)
        size_spin.set_width_chars(3)
        size_spin.connect("value-changed", self.on_font_size_changed)
        size_row = Adw.ActionRow(
            title="Размер шрифта", subtitle="От 10 до 24 пунктов"
        )
        size_row.add_suffix(size_spin)
        size_row.set_activatable_widget(size_spin)
        group_looks.add(size_row)

        # --- Макет
        group_layout = Adw.PreferencesGroup(title="Макет")

        sidebar_model = Gtk.StringList()
        sidebar_model.append("Слева")
        sidebar_model.append("Справа")
        sidebar_row = Adw.ComboRow(
            title="Расположение сайдбара",
            subtitle="Список заметок относительно редактора",
            model=sidebar_model,
        )
        sidebar_row.set_selected(
            1 if self.settings.sidebar_position == "right" else 0
        )
        sidebar_row.connect("notify::selected", self.on_sidebar_row_changed)
        group_layout.add(sidebar_row)

        toolbar_switch = Adw.SwitchRow(
            title="Панель инструментов",
            subtitle="Показывать верхнюю панель с кнопками",
        )
        toolbar_switch.set_active(self.settings.show_toolbar)
        toolbar_switch.connect(
            "notify::active", self.on_toolbar_switch_changed
        )
        group_layout.add(toolbar_switch)

        # --- Редактор
        group_editor = Adw.PreferencesGroup(title="Редактор")

        width_model = Gtk.StringList()
        width_model.append("Узкая")
        width_model.append("Средняя")
        width_model.append("Широкая")
        width_row = Adw.ComboRow(
            title="Ширина текстового поля",
            subtitle="Максимальная ширина колонки текста",
            model=width_model,
        )
        width_row.set_selected(
            ["narrow", "medium", "wide"].index(self.settings.editor_width)
        )
        width_row.connect("notify::selected", self.on_width_row_changed)
        group_editor.add(width_row)

        margins_switch = Adw.SwitchRow(
            title="Отступы",
            subtitle="Поля вокруг текста в редакторе",
        )
        margins_switch.set_active(self.settings.editor_margins)
        margins_switch.connect(
            "notify::active", self.on_margins_switch_changed
        )
        group_editor.add(margins_switch)

        highlight_switch = Adw.SwitchRow(
            title="Подсветка текущей строки",
            subtitle="Выделять строку, где стоит курсор",
        )
        highlight_switch.set_active(self.settings.highlight_current_line)
        highlight_switch.connect(
            "notify::active", self.on_highlight_switch_changed
        )
        group_editor.add(highlight_switch)

        # --- Приложение
        group_app = Adw.PreferencesGroup(title="Приложение")

        install_switch = Adw.SwitchRow(
            title="Установить в GNOME",
            subtitle="Пункт меню и команда graphiten",
        )
        install_switch.set_active(
            self.install_action.get_state().get_boolean()
        )
        install_switch.connect(
            "notify::active", self.on_install_switch_changed
        )
        group_app.add(install_switch)
        self.install_switch = install_switch

        browse_button = Gtk.Button(
            label="Открыть папку заметок",
            valign=Gtk.Align.CENTER,
        )
        browse_button.connect("clicked", self.on_open_notes_dir)
        browse_row = Adw.ActionRow(
            title="Папка заметок",
            subtitle="~/.local/share/mogged_notes",
        )
        browse_row.add_suffix(browse_button)
        browse_row.set_activatable_widget(browse_button)
        group_app.add(browse_row)

        page.add(group_looks)
        page.add(group_layout)
        page.add(group_editor)
        page.add(group_app)

        # Обычное окно приложения (не модальный диалог): можно разворачивать,
        # менять размер; имеет собственную панель с кнопкой закрытия.
        win = Adw.ApplicationWindow(
            application=self,
            transient_for=self.window,
            title="Настройки",
            default_width=680,
            default_height=640,
        )
        win.set_resizable(True)
        win.set_modal(False)
        win.connect("destroy", self.on_prefs_destroyed)
        self.prefs_window = win

        close_button = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text="Закрыть",
        )
        close_button.connect("clicked", lambda *_: win.close())

        reset_button = Gtk.Button(
            icon_name="edit-undo-symbolic",
            tooltip_text="Сбросить настройки по умолчанию",
        )
        reset_button.connect("clicked", self.on_reset_settings)

        fullscreen_button = Gtk.Button(
            icon_name="view-fullscreen-symbolic",
            tooltip_text="На весь экран (F11)",
        )

        def toggle_fullscreen(*_args):
            if win.is_fullscreen():
                win.unfullscreen()
            else:
                win.fullscreen()

        def on_fullscreened(widget, _pspec):
            fullscreen_button.set_icon_name(
                "view-restore-symbolic"
                if widget.is_fullscreen()
                else "view-fullscreen-symbolic"
            )

        fullscreen_button.connect("clicked", toggle_fullscreen)
        win.connect("notify::fullscreened", on_fullscreened)

        header = Adw.HeaderBar()
        header.set_title_widget(
            Gtk.Label(label="Настройки", css_classes=["title-3"])
        )
        header.pack_start(reset_button)
        header.pack_end(close_button)
        header.pack_end(fullscreen_button)

        scrolled = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scrolled.set_child(page)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(scrolled)
        win.set_content(toolbar)

        # Esc и F11 как обычные окна приложения
        key_controller = Gtk.EventControllerKey()
        key_controller.connect("key-pressed", self.on_prefs_key_pressed)
        win.add_controller(key_controller)
        self.prefs_reset_button = reset_button

    def on_theme_row_changed(self, row, pspec):
        self.set_setting("theme", THEME_ORDER[row.get_selected()])

    def on_font_row_changed(self, dropdown, pspec):
        index = dropdown.get_selected()
        if 0 <= index < len(self.font_list):
            self.set_setting("font_family", self.font_list[index])

    def on_font_size_changed(self, spin):
        self.set_setting("font_size", int(spin.get_value()))

    def on_sidebar_row_changed(self, row, pspec):
        self.set_setting(
            "sidebar_position", "right" if row.get_selected() == 1 else "left"
        )

    def on_toolbar_switch_changed(self, row, pspec):
        self.set_setting("show_toolbar", bool(row.get_active()))

    def on_width_row_changed(self, row, pspec):
        self.set_setting(
            "editor_width", ["narrow", "medium", "wide"][row.get_selected()]
        )

    def on_margins_switch_changed(self, row, pspec):
        self.set_setting("editor_margins", bool(row.get_active()))

    def on_highlight_switch_changed(self, row, pspec):
        self.set_setting("highlight_current_line", bool(row.get_active()))

    def on_install_switch_changed(self, row, pspec):
        want = bool(row.get_active())
        if want == self.install_action.get_state().get_boolean():
            return
        ok, message = install() if want else uninstall()
        if ok:
            self.install_action.set_state(GLib.Variant.new_boolean(want))
        else:
            row.handler_block_by_func(self.on_install_switch_changed)
            row.set_active(not want)
            row.handler_unblock_by_func(self.on_install_switch_changed)
        self.toast(message if ok else f"Ошибка: {message}")

    def on_open_notes_dir(self, *_args):
        try:
            Gio.AppInfo.launch_default_for_uri(
                GLib.filename_to_uri(NOTES_DIR, None), None
            )
        except GLib.Error as exc:
            self.toast(f"Не удалось открыть папку: {exc.message}")

    def on_prefs_key_pressed(self, controller, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape:
            self.prefs_window.close()
            return True
        if keyval == Gdk.KEY_F11:
            self.toggle_prefs_fullscreen()
            return True
        return False

    def toggle_prefs_fullscreen(self):
        win = self.prefs_window
        if win is None:
            return
        if win.is_fullscreen():
            win.unfullscreen()
        else:
            win.fullscreen()

    def on_reset_settings(self, *_args):
        from settings import DEFAULTS

        for key, value in DEFAULTS.items():
            setattr(self.settings, key, value)
        self.settings.save()
        if self.prefs_window is not None:
            self.prefs_window.destroy()
            self.prefs_window = None
        self.toast("Настройки сброшены")

    def on_prefs_destroyed(self, window):
        self.prefs_window = None

    # ------------------------------------------------------------ list items

    def on_item_setup(self, factory, item):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        box.set_margin_start(12)
        box.set_margin_end(12)

        title = Gtk.Label(
            xalign=0,
            ellipsize=Pango.EllipsizeMode.END,
            css_classes=["note-title"],
        )
        snippet = Gtk.Label(
            xalign=0,
            ellipsize=Pango.EllipsizeMode.END,
            css_classes=["note-snippet", "dim-label"],
        )
        box.append(title)
        box.append(snippet)
        item.set_child(box)

    def on_item_bind(self, factory, item):
        note = item.get_item()
        box = item.get_child()
        title, snippet = box.get_first_child(), box.get_last_child()
        title.set_text(note.title)
        snippet.set_text(note.snippet)
        snippet.set_visible(bool(note.snippet))
        item.note_handlers = [
            note.connect(
                "notify::title",
                lambda n, p, lbl: lbl.set_text(n.title),
                title,
            ),
            note.connect(
                "notify::snippet",
                lambda n, p, lbl: (
                    lbl.set_text(n.snippet),
                    lbl.set_visible(bool(n.snippet)),
                ),
                snippet,
            ),
        ]

    def on_item_unbind(self, factory, item):
        note = item.get_item()
        for handler_id in getattr(item, "note_handlers", []):
            note.disconnect(handler_id)

    def on_store_changed(self, store, position, removed, added):
        name = "list" if store.get_n_items() > 0 else "empty"
        self.sidebar_stack.set_visible_child_name(name)

    # ---------------------------------------------------------- note routing

    def on_selection_changed(self, selection, pspec):
        self.save_current()
        self.switch_to(selection.get_selected_item())

    def switch_to(self, note):
        self.current = note
        self._hl_active = False
        self._hl_start_line = -1
        self.loading = True
        self.buffer.set_text(note.text if note else "")
        self.loading = False
        if note:
            self.stack.set_visible_child_name("editor")
            self.split.set_show_content(True)
            self.delete_button.set_sensitive(True)
        else:
            self.stack.set_visible_child_name("empty")
            self.delete_button.set_sensitive(False)
        self.update_back_button()
        self.update_line_highlight()

    def save_current(self):
        note = self.current
        if note is None or not note.modified:
            return
        path = os.path.join(NOTES_DIR, note.filename)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(note.text)
        except OSError as exc:
            print(f"Не удалось сохранить {path}: {exc}", file=sys.stderr)
            return
        note.title = derive_title(note.text)
        note.snippet = derive_snippet(note.text)
        note.modified = False

    def on_buffer_changed(self, buf):
        if self.loading or self.current is None:
            return
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        self.current.text = text
        self.current.modified = True
        self.last_edit = time.monotonic()

    def on_split_changed(self, split, pspec):
        self.update_back_button()

    def update_back_button(self):
        collapsed = self.split.get_collapsed() and self.split.get_show_content()
        self.back_button.set_visible(collapsed)
        self.ghost_back.set_visible(
            not self.settings.show_toolbar and collapsed
        )

    # ---------------------------------------------------------------- print

    def on_begin_print(self, operation, context, note):
        text = note.text or " "
        layout = context.create_pango_layout()
        description = Pango.FontDescription.from_string(
            f"{self.settings.font_family} {self.settings.font_size}"
        )
        layout.set_font_description(description)
        layout.set_text(text)
        layout.set_width(
            int((context.get_width() - 2 * PRINT_MARGIN) * Pango.SCALE)
        )
        usable = context.get_height() - 2 * PRINT_MARGIN
        fallback = max(10, int(self.settings.font_size * 1.4))

        pages = []
        current = []
        y = 0
        for line in layout.get_lines_readonly():
            _, logical = line.get_pixel_extents()
            line_height = max(logical.height, fallback)
            if current and y + line_height > usable:
                pages.append(current)
                current = []
                y = 0
            current.append(line)
            y += line_height
        if current or not pages:
            pages.append(current)

        self.print_pages = pages
        self.print_line_height = fallback
        operation.set_n_pages(len(pages))

    def on_draw_page(self, operation, context, page_nr, note):
        if page_nr >= len(self.print_pages):
            return
        cr = context.get_cairo_context()
        cr.set_source_rgb(0.08, 0.08, 0.09)
        y = PRINT_MARGIN
        for line in self.print_pages[page_nr]:
            cr.move_to(PRINT_MARGIN, y)
            PangoCairo.show_layout_line(cr, line)
            _, logical = line.get_pixel_extents()
            y += max(logical.height, self.print_line_height)

    # ---------------------------------------------------------------- helpers

    def find_note(self, note):
        for i in range(self.notes.get_n_items()):
            if self.notes.get_item(i) is note:
                return i
        return None

    def load_notes(self):
        os.makedirs(NOTES_DIR, exist_ok=True)
        entries = []
        for fname in os.listdir(NOTES_DIR):
            if not fname.endswith((".md", ".txt")):
                continue
            path = os.path.join(NOTES_DIR, fname)
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    text = fh.read()
            except OSError:
                continue
            entries.append((os.path.getmtime(path), fname, text))
        entries.sort(key=lambda e: e[0], reverse=True)
        for _, fname, text in entries:
            self.notes.append(Note(fname, text))


def main():
    app = NotesApplication()
    return app.run(sys.argv)


if __name__ == "__main__":
    main()
