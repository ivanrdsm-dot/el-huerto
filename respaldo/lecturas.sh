#!/bin/zsh
# Cada hora (launchd: mx.elhuerto.lecturas): lecturas reales de Firebase a la app.
export PATH=/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/bin:/bin
cd "$(dirname "$0")/.."
LOG="$HOME/Documents/El Huerto - Respaldos/lecturas.log"
{ npx --yes firebase projects:list >/dev/null 2>&1; echo "$(date '+%Y-%m-%d %H:%M') $(python3 respaldo/lecturas.py 2>&1 | tail -1)"; } >> "$LOG" 2>&1
tail -200 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
