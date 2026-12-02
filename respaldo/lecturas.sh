#!/bin/zsh
# Cada hora (launchd: mx.elhuerto.lecturas): lecturas reales de Firebase a la app.
export PATH=/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/bin:/bin
cd "$(dirname "$0")/.."
# La bitácora vive fuera de Documentos: iCloud llegó a estorbar (1-dic).
DIR="$HOME/Library/Application Support/El Huerto"; mkdir -p "$DIR"
LOG="$DIR/lecturas.log"
npx --yes firebase projects:list >/dev/null 2>&1
R=$(python3 respaldo/lecturas.py 2>&1); COD=$?
echo "$(date '+%Y-%m-%d %H:%M') $(echo "$R" | tail -1)" >> "$LOG"
[ "$(wc -l < "$LOG")" -gt 400 ] && { tail -200 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; }
exit $COD
