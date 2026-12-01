"""Respaldo semanal de El Huerto FUERA de Firebase.

Solo LEE de Firestore. Guarda todo en ~/Documents/El Huerto - Respaldos/
(fuera del repositorio: trae ventas, sueldos y clientes). Como Documentos
se sincroniza con iCloud, el respaldo también queda fuera de la Mac.

Cuidar la cuota (50 mil lecturas gratis al día):
  · Las colecciones chicas se bajan completas cada vez (~2 mil documentos).
  · Las tres grandes (ventas, conteos y bitácora) se bajan solo de los
    últimos 14 días y se suman a la copia acumulada en `base/`.
  · La historia vieja de esas tres se va completando por tandas, hacia
    atrás, hasta TOPE lecturas por corrida. En 3 o 4 semanas queda entera.

Cada corrida deja un zip con fecha (AAAA-MM-DD.zip) con todo lo que hay en
`base/`, y conserva los últimos GUARDAR zips.

Lo que se borra en Firebase NO se borra del respaldo: aquí sobra, no falta.

Uso:  ./respaldo/respaldar.sh          (lo corre la Mac cada domingo)
      python3 respaldo/respaldar.py     (a mano; antes: npx firebase projects:list)
"""
import json, os, sys, time, datetime, zipfile, urllib.request

PROY = 'el-huerto-95801'
B = os.environ.get('HUERTO_FS', 'https://firestore.googleapis.com/v1') + f'/projects/{PROY}/databases/(default)/documents'
DEST = os.path.expanduser(os.environ.get('HUERTO_RESPALDO', '~/Documents/El Huerto - Respaldos'))
BASE = os.path.join(DEST, 'base')
ESTADO = os.path.join(BASE, '_estado.json')
TOPE = int(os.environ.get('HUERTO_TOPE', '12000'))
GUARDAR = 12
RECIENTE_DIAS = 14
# colección grande -> (campo de fecha, tipo de valor)
GRANDES = {'ventas': ('fecha', 'stringValue'), 'invDiario': ('fecha', 'stringValue'), 'auditLog': ('ts', 'integerValue')}

TOK = 'owner' if 'HUERTO_FS' in os.environ else json.load(open(os.path.expanduser('~/.config/configstore/firebase-tools.json')))['tokens']['access_token']
leidos = 0

def pedir(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req, timeout=120))

def consulta(col, where=None, campo=None, desc=False, maximo=None):
    """runQuery paginado de 300 en 300. Con filtro de rango Firestore pide
    ordenar primero por ese campo y luego por el nombre del documento."""
    global leidos
    d = 'DESCENDING' if desc else 'ASCENDING'
    orden = ([{'field': {'fieldPath': campo}, 'direction': d}] if campo else []) + [{'field': {'fieldPath': '__name__'}, 'direction': d}]
    docs, ultimo = [], None
    while True:
        n = 300 if maximo is None else min(300, maximo - len(docs))
        if n <= 0: return docs
        sq = {'from': [{'collectionId': col}], 'orderBy': orden, 'limit': n}
        if where: sq['where'] = where
        if ultimo is not None:
            vals = ([ultimo['fields'].get(campo, {'nullValue': None})] if campo else []) + [{'referenceValue': ultimo['name']}]
            sq['startAt'] = {'values': vals, 'before': False}
        lote = [r['document'] for r in pedir(B + ':runQuery', {'structuredQuery': sq}) if 'document' in r]
        leidos += len(lote)
        docs += lote
        if len(lote) < n: return docs
        ultimo = lote[-1]

def filtro(campo, op, tipo, valor):
    return {'fieldFilter': {'field': {'fieldPath': campo}, 'op': op, 'value': {tipo: valor}}}

def valor(doc, campo, tipo):
    v = doc.get('fields', {}).get(campo, {})
    if tipo == 'integerValue':
        x = v.get('integerValue', v.get('doubleValue'))
        return None if x is None else str(int(float(x)))
    return v.get(tipo)

def cargar(col):
    f = os.path.join(BASE, col + '.json')
    return {d['name']: d for d in json.load(open(f))} if os.path.exists(f) else {}

def guardar(col, docs):
    f = os.path.join(BASE, col + '.json')
    json.dump(sorted(docs.values(), key=lambda d: d['name']), open(f + '.tmp', 'w'), ensure_ascii=False)
    os.replace(f + '.tmp', f)

def main():
    os.makedirs(BASE, exist_ok=True)
    estado = json.load(open(ESTADO)) if os.path.exists(ESTADO) else {'historiaHasta': {}, 'historiaCompleta': {}}
    hoy = datetime.date.today()
    cols = pedir(B + ':listCollectionIds', {'pageSize': 100}).get('collectionIds', [])
    resumen = {}
    # 1) chicas: completas
    for c in cols:
        if c in GRANDES: continue
        docs = {d['name']: d for d in consulta(c)}
        guardar(c, docs); resumen[c] = len(docs)
    # 2) grandes: lo reciente
    for c, (campo, tipo) in GRANDES.items():
        if c not in cols: continue
        desde = (hoy - datetime.timedelta(days=RECIENTE_DIAS)).isoformat() if tipo == 'stringValue' \
            else str(int((time.time() - RECIENTE_DIAS * 86400) * 1000))
        base = cargar(c)
        for d in consulta(c, filtro(campo, 'GREATER_THAN_OR_EQUAL', tipo, desde), campo): base[d['name']] = d
        if c not in estado['historiaHasta']: estado['historiaHasta'][c] = desde
        guardar(c, base); resumen[c] = len(base)
    # 3) grandes: la historia, hacia atrás, mientras alcance el tope
    for c, (campo, tipo) in GRANDES.items():
        if c not in cols or estado['historiaCompleta'].get(c): continue
        resto = TOPE - leidos
        if resto < 500: break
        hasta = estado['historiaHasta'][c]
        op = 'LESS_THAN_OR_EQUAL' if estado.setdefault('incluye', {}).get(c) else 'LESS_THAN'
        lote = consulta(c, filtro(campo, op, tipo, hasta), campo, desc=True, maximo=resto)
        base = cargar(c)
        if len(lote) < resto:
            estado['historiaCompleta'][c] = True
        else:
            # El último día de la tanda pudo quedar a medias: la próxima
            # corrida lo vuelve a bajar entero (<=) y lo repetido se funde.
            estado['historiaHasta'][c] = valor(lote[-1], campo, tipo)
            estado['incluye'][c] = True
        for d in lote: base[d['name']] = d
        guardar(c, base); resumen[c] = len(base)
    estado.update({'ultimo': datetime.datetime.now().isoformat(timespec='seconds'), 'leidos': leidos, 'documentos': resumen})
    json.dump(estado, open(ESTADO, 'w'), ensure_ascii=False, indent=1)
    # 4) zip con fecha y limpieza de los viejos
    zpath = os.path.join(DEST, hoy.isoformat() + '.zip')
    with zipfile.ZipFile(zpath + '.tmp', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(BASE)):
            if f.endswith('.json'): z.write(os.path.join(BASE, f), f)
    os.replace(zpath + '.tmp', zpath)
    zips = sorted(f for f in os.listdir(DEST) if f.endswith('.zip') and f[:4].isdigit())
    for f in zips[:-GUARDAR]: os.remove(os.path.join(DEST, f))
    falta = [c for c in GRANDES if c in cols and not estado['historiaCompleta'].get(c)]
    print(f"Respaldo {hoy}: {sum(resumen.values())} documentos en {len(resumen)} colecciones · {leidos} lecturas"
          + (f" · historia pendiente: {', '.join(falta)}" if falta else ' · historia completa'))

if __name__ == '__main__':
    main()
