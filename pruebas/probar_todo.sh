#!/bin/zsh
# Antes de publicar: levanta el ambiente de pruebas si no está, carga la
# copia limpia y corre (1) el día completo de la cajera desde las pantallas
# y (2) los casos de permisos. Sale con error si algo falla.
# Nada de aquí toca El Huerto real.
set -e
cd "$(dirname "$0")/.."
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
export PATH="$JAVA_HOME/bin:$PATH"
PIDS=()
if ! curl -s 127.0.0.1:8080 >/dev/null || ! curl -s 127.0.0.1:9099 >/dev/null; then
  echo "Arrancando emuladores…"
  npx firebase emulators:start --only firestore,auth --project el-huerto-95801 >/tmp/huerto-emu.log 2>&1 &
  PIDS+=($!)
  until curl -s 127.0.0.1:8080 >/dev/null && curl -s 127.0.0.1:9099 >/dev/null; do sleep 1; done
fi
if ! curl -s localhost:5055 >/dev/null; then
  python3 -m http.server 5055 >/dev/null 2>&1 &
  PIDS+=($!)
  sleep 1
fi
trap 'for p in $PIDS; do kill $p 2>/dev/null; done' EXIT
python3 pruebas/cargar_emulador.py
echo "── Día de la cajera ──"
node pruebas/dia_cajera.mjs
echo "── Permisos ──"
python3 pruebas/probar_permisos.py | tail -1 | grep -q "fallas: 0" && echo "Permisos: OK" || { python3 pruebas/probar_permisos.py; exit 1; }
echo "Todo bien: se puede publicar."
