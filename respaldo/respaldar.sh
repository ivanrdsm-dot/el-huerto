#!/bin/zsh
# Lo corre la Mac cada domingo (launchd: mx.elhuerto.respaldo). Refresca el
# permiso de Firebase, respalda y avisa con una notificación.
export PATH=/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/bin:/bin
cd "$(dirname "$0")/.."
DEST="$HOME/Documents/El Huerto - Respaldos"
mkdir -p "$DEST"
{
  echo "── $(date '+%Y-%m-%d %H:%M') ──"
  if npx --yes firebase projects:list >/dev/null 2>&1 && R=$(python3 respaldo/respaldar.py 2>&1); then
    echo "$R"
    osascript -e "display notification \"$(echo "$R" | tail -1)\" with title \"El Huerto: respaldo listo\""
  else
    echo "FALLÓ: $R"
    osascript -e 'display notification "No se pudo respaldar. Puede que haya que volver a entrar a Firebase (firebase login)." with title "El Huerto: respaldo"'
    exit 1
  fi
} >> "$DEST/respaldo.log" 2>&1
