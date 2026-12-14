#!/usr/bin/env bash
# Запуск Graphiten 1.0.0 из этой папки. Заметки и настройки — внутри папки.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HERE/data" "$HERE/config" "$HERE/cache"
export GRAPHITEN_HOME="$HERE"
export GRAPHITEN_UNIQUE=0
exec python3 "$HERE/usr-share-mogged-notes/main.py" "$@"
