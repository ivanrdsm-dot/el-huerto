#!/bin/zsh
# Ambiente de pruebas de El Huerto: emuladores de Firebase con la copia de
# los datos y la app en http://localhost:5055 (franja morada "MODO PRUEBA").
# Nada de aquí escribe en el Firestore real.
#
#   ./pruebas/arrancar.sh            arranca emuladores + carga la copia + app
#   python3 pruebas/copiar_datos.py  refresca la copia (lee ~7 mil documentos)
set -e
cd "$(dirname "$0")/.."
export JAVA_HOME=/opt/homebrew/opt/openjdk@21
export PATH="$JAVA_HOME/bin:$PATH"
npx firebase emulators:start --only firestore,auth --project el-huerto-95801 &
EMU=$!
trap "kill $EMU 2>/dev/null" EXIT
until curl -s 127.0.0.1:8080 >/dev/null && curl -s 127.0.0.1:9099 >/dev/null; do sleep 1; done
python3 pruebas/cargar_emulador.py
echo "App de pruebas: http://localhost:5055"
python3 -m http.server 5055
