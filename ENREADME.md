# Graphiten 1.0.0

> **Experimental.** Work in progress: behavior and structure may change without notice.

A minimalist note editor for GNOME: GTK 4 + Libadwaita, Python 3.
No network, no accounts, no fuss: the note list on the left, the text on the right.

> **"1.0.0" here is not a version — it is part of the name.** It is the product
> name `Graphiten 1.0.0`, not a release number.
>
> **Why this fork exists.** The `1.0.0` branch is intentionally stopped from
> growing more complex: its goal is to keep total simplicity and comfort for
> any person — "just an editor you open and type in". This is not an abandoned
> frozen copy, but a deliberately fixed simple point that keeps being usable
> and moves toward simplicity. The advanced branch is
> [graphiten-for-mogen-os](https://github.com/project-bagroviy/graphiten-for-mogen-os);
> this one is "Graphiten 1.0.0": few buttons, few settings, nothing extra.
>
> **This is not frozen and not abandoned.** Stopping the growth is exactly the
> minimalism this branch exists for: "nothing personal, nothing extra". The
> project is **active**: fixes and small improvements keep shipping, while
> anything that would add buttons, windows or settings does not land here —
> that is what the advanced branch above is for. "1.0.0" is not an end point
> but a standing principle: the editor stays the way it is pleasant to open and
> start typing in.

## What it is

- **List and note.** On the left — the file list, on the right — the editor.
  No tabs, no panels, no settings at every turn.
- **Local data.** Notes are plain `.md`/`.txt` in
  `~/.local/share/graphiten/`; settings are in
  `~/.config/graphiten/settings.json`. Everything can be opened with any editor.
- **4 themes.** Graphite, Midnight, Chocolate, Light.
- **A few settings.** Theme, font and size, sidebar side, text column width,
  margins, toolbar, current-line highlight, install into GNOME (menu entry +
  command).
- **PDF export** via `Gtk.PrintOperation`.

What it does not have (on purpose): clouds, sync, plugins, Markdown markup in
the editor, search, tabs. It is "a plain simple text editor for notes".

## Inventory

A snapshot of what 1.0.0 has. This is a minimalist editor: "✓" — done and
checked, "◑" — present with a caveat, "✗" — absent on purpose.

### Present and polished

- ✓ **List and editor:** note list on the left, text on the right; one window,
  no tabs.
- ✓ **Notes:** `.md`/`.txt` in `~/.local/share/graphiten/`; create, delete,
  rename in the header, autosave.
- ✓ **4 themes:** Graphite, Midnight, Chocolate, Light; live switching.
- ✓ **Settings:** theme, font and size, sidebar side, column width, margins,
  toolbar, current-line highlight; install into GNOME.
- ✓ **PDF export** via `Gtk.PrintOperation`.
- ✓ **Launch:** `./run.sh` (data next to it), `./install-local.sh`, wrapper
  `/usr/bin/graphiten`; entry and icon `io.graphiten.notes.*`.
- ✓ **Data:** plain `.md`/`.txt` files that any editor can open.
- ✓ **Code quality:** 0 `except Exception`, 3 source files (~1288 lines),
  critical comments (2, EN), SPDX, GPL-3.0-only.
- ✓ **Checks:** `py_compile`, headless run, `bash -n` on scripts.

### Present with a caveat

- ◑ **Writes are not atomic:** `save_current()` writes the file directly
  (`open('w')`); an interrupted write can leave a truncated file. No backup on
  start and no symlink protection at this point of history (added in 1.2.3).
- ◑ **Save errors** — a message to stderr (`print(..., file=sys.stderr)`), no
  dialog and no toast.
- ◑ **No test suite** — it did not exist at this point of history (28/28 in the
  advanced branch); checks are a manual run + compile.
- ◑ **Autosave** — on a timer (5 s) and on window close.
- ◑ **Only 4 themes**, no "system" one (1.2.3 has 10).
- ◑ **No `.md` markup viewer** and no Markdown editor at all.

### Not present (on purpose)

- ✗ Cloud, accounts, telemetry, sync.
- ✗ Plugins, encryption, full-text search.
- ✗ Tabs, multi-document UI.
- ✗ Markdown markup, file viewer, note menu (added in 1.2.3).
- ✗ "Details"/"Rename" dialogs (in 1.0.0 renaming happens in the header).

## Requirements

- Debian/Ubuntu or another distro with GTK 4 and Libadwaita
- Python 3 + PyGObject
- Packages: `python3-gi`, `gir1.2-gtk-4.0`, `gir1.2-adw-1`

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

## Running

**From the folder, without touching the profile** — data and settings live next
to it, in `./data` and `./config`:

```bash
./run.sh              # just run it
./run.sh file.md      # open a file
```

**Install into `~/.local`** (the `graphiten` command + menu entry):

```bash
./install-local.sh
```

The system wrapper (`usr-bin/graphiten`) is for installing into `/usr/bin` and
`/usr/share/graphiten/`; it sets `GRAPHITEN_INSTALLED=1`.

## Keyboard shortcuts

| Keys | Action |
|---|---|
| `Ctrl+N` | New note |
| `Ctrl+Q` | Quit |
| `Ctrl+,` | Settings |
| `Ctrl+P` | Export to PDF |
| `F11` | Fullscreen |

A note has the buttons "Back to list", "Delete", "New note".

## Data

| Path | What |
|---|---|
| `~/.local/share/graphiten/` | Notes (`.md`, `.txt`) |
| `~/.config/graphiten/settings.json` | Settings |
| `~/.local/bin/graphiten` | Launch command (after install) |
| `~/.local/share/applications/io.graphiten.notes.desktop` | Menu entry |

## Structure

```
Graphiten 1.0.0/
├── README.md                    ← Russian version (this file's original)
├── ENREADME.md                  ← this file
├── README.txt                   ← original release notes
├── LICENSE                      ← GPL-3.0-only
├── run.sh                       ← run from the folder (data inside the folder)
├── install-local.sh             ← install into ~/.local
├── usr-bin/graphiten            ← /usr/bin/graphiten wrapper
├── usr-share-applications/
│   └── io.graphiten.notes.desktop  ← menu entry
└── usr-share-graphiten/
    ├── main.py                  ← window, list, editor, settings, PDF
    ├── settings.py              ← settings (JSON)
    └── themes.py                ← 4 themes + CSS
```

Sources are three files, ~1500 lines. There is nothing else at this point of
history.

## License

GPL-3.0-only (GNU GPL v3) — see [`LICENSE`](LICENSE). Free software: you may
use, study, modify and redistribute it; derivative works must stay under the
same license.
