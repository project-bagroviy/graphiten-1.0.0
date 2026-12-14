#!/usr/bin/env bash
# Установка Graphiten 1.0.0 в ~/.local (пункт меню + команда graphiten).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
LIB="$PREFIX/lib/graphiten"
mkdir -p "$LIB" "$PREFIX/bin" "$PREFIX/share/applications"
install -m 644 "$HERE"/usr-share-graphiten/*.py "$LIB"/
cat > "$PREFIX/bin/graphiten" <<LAUNCH
#!/usr/bin/env bash
exec python3 "$LIB/main.py" "\$@"
LAUNCH
chmod 755 "$PREFIX/bin/graphiten"
install -m 644 "$HERE/usr-share-applications/io.graphiten.notes.desktop" "$PREFIX/share/applications/io.graphiten.notes.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true
echo "Graphiten 1.0.0 установлен в $PREFIX"
