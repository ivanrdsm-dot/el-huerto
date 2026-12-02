#!/bin/zsh
# La Mac lo corre cada hora (launchd: mx.elhuerto.respaldo). Solo respalda si
# ya toca: una vez por semana, desde el domingo a las 9 pm. Si la Mac estaba
# dormida o el intento falló, se vuelve a intentar solo.
# A mano, aunque no toque:  ./respaldo/respaldar.sh ya
export PATH=/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/bin:/bin
cd "$(dirname "$0")/.."
LOCAL="$HOME/Library/Application Support/El Huerto"
mkdir -p "$LOCAL"
[ "$1" = ya ] && touch "$LOCAL/forzar"
python3 respaldo/respaldar.py --toca || exit 0
{
  echo "── $(date '+%Y-%m-%d %H:%M') ──"
  npx --yes firebase projects:list >/dev/null 2>&1 || echo "(no se pudo renovar el permiso de Firebase)"
  if R=$(python3 respaldo/respaldar.py 2>&1); then
    echo "$R"
    osascript -e 'display notification "La copia de la semana ya está guardada." with title "El Huerto: respaldo listo"'
  else
    echo "FALLÓ: $R"
    osascript -e 'display notification "No se pudo respaldar. Se vuelve a intentar solo; si sigue, hay que entrar otra vez a Firebase (firebase login)." with title "El Huerto: respaldo"'
    exit 1
  fi
} >> "$LOCAL/respaldo.log" 2>&1
