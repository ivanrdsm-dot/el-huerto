"""Respaldo semanal de El Huerto FUERA de Firebase.

De los datos solo LEE. Lo único que escribe en Firestore es cómo le fue
(sistema/respaldo), para que Inicio avise si el respaldo falla o se atrasa.

El zip queda en ~/Documents/El Huerto - Respaldos/ (fuera del repositorio:
trae ventas, sueldos y clientes). Como Documentos se sincroniza con iCloud,
el respaldo también queda fuera de la Mac. La copia de trabajo vive en
~/Library/Application Support/El Huerto/ (v16.14): iCloud "duerme"
los archivos viejos de Documentos y una tarea automática no los puede leer
(error 11, visto el 2-dic). En Documentos solo se escribe, nunca se lee.

Cuidar la cuota (50 mil lecturas gratis al día):
  · Las colecciones chicas se bajan completas cada vez (~2 mil documentos).
  · Las tres grandes (ventas, conteos y bitácora) se bajan solo de los
    últimos 14 días y se suman a la copia acumulada en `base/`.
  · La historia vieja de esas tres se va completando por tandas, hacia
    atrás, hasta TOPE lecturas por corrida. En 3 o 4 semanas queda entera.

Cada corrida deja un zip con fecha (AAAA-MM-DD.zip) con todo lo que hay en
`base/`, y conserva los últimos GUARDAR zips.

Lo que se borra en Firebase NO se borra del respaldo: aquí sobra, no falta.

Uso:  ./respaldo/respaldar.sh          (la Mac lo revisa cada hora)
      python3 respaldo/respaldar.py     (a mano; antes: npx firebase projects:list)
"""
import json, os, shutil, sys, time, datetime, zipfile, urllib.parse, urllib.request

PROY = 'el-huerto-95801'
B = os.environ.get('HUERTO_FS', 'https://firestore.googleapis.com/v1') + f'/projects/{PROY}/databases/(default)/documents'
DEST = os.path.expanduser(os.environ.get('HUERTO_RESPALDO', '~/Documents/El Huerto - Respaldos'))
LOCAL = os.path.expanduser(os.environ.get('HUERTO_LOCAL', '~/Library/Application Support/El Huerto'))
BASE = os.path.join(LOCAL, 'base')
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

def publicar(campos):
    """Escribe en sistema/respaldo solo los campos dados (lo demás se queda)."""
    def v(x):
        if x is None: return {'nullValue': None}
        if isinstance(x, bool): return {'booleanValue': x}
        if isinstance(x, int): return {'integerValue': str(x)}
        if isinstance(x, list): return {'arrayValue': {'values': [v(y) for y in x]}}
        return {'stringValue': str(x)}
    mask = '&'.join('updateMask.fieldPaths=' + urllib.parse.quote(k) for k in campos)
    req = urllib.request.Request(B + '/sistema/respaldo?' + mask, method='PATCH',
                                 data=json.dumps({'fields': {k: v(x) for k, x in campos.items()}}).encode(),
                                 headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'})
    urllib.request.urlopen(req, timeout=60)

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
    os.makedirs(DEST, exist_ok=True)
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
    json.dump(estado, open(ESTADO, 'w'), ensure_ascii=False, indent=1)   # por dónde va la historia
    # 4) zip con fecha: se arma aparte, se revisa y hasta entonces se guarda
    tmp = os.path.join(LOCAL, 'armando.zip')
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(BASE)):
            if f.endswith('.json'): z.write(os.path.join(BASE, f), f)
    with zipfile.ZipFile(tmp) as z:
        for c, n in resumen.items():
            hay = len(json.loads(z.read(c + '.json')))
            if hay != n: raise RuntimeError(f'el zip trae {hay} de {n} en {c}')
    peso = os.path.getsize(tmp)
    shutil.copyfile(tmp, os.path.join(DEST, hoy.isoformat() + '.zip')); os.remove(tmp)
    zips = sorted(f for f in os.listdir(DEST) if f.endswith('.zip') and f[:4].isdigit())
    for f in zips[:-GUARDAR]: os.remove(os.path.join(DEST, f))
    falta = [c for c in GRANDES if c in cols and not estado['historiaCompleta'].get(c)]
    # 5) ya está guardado: se apunta y se le dice a la app
    estado.update({'ultimo': datetime.datetime.now().isoformat(timespec='seconds'), 'leidos': leidos, 'documentos': resumen})
    json.dump(estado, open(ESTADO, 'w'), ensure_ascii=False, indent=1)
    try:
        publicar({'ultimoTs': int(time.time() * 1000), 'docs': sum(resumen.values()), 'pesoKB': peso // 1024, 'copias': len(zips[-GUARDAR:]),
                  'pendiente': falta, 'error': None, 'errorTs': None, 'intentos': 0})
    except Exception as e:
        print('(no se pudo avisar a la app:', type(e).__name__ + ')')
    print(f"Respaldo {hoy}: {sum(resumen.values())} documentos en {len(resumen)} colecciones · {leidos} lecturas"
          + (f" · historia pendiente: {', '.join(falta)}" if falta else ' · historia completa'))

# ── ¿Ya toca? ── La Mac pregunta cada hora. Toca si no hay respaldo bueno
# desde el último domingo a las 9 pm. Si un intento falla, se vuelve a
# intentar a la hora (dos veces) y luego cada 6 horas: cada intento cuesta
# lecturas, no conviene insistir sin parar.
INTENTO = os.path.join(LOCAL, 'intento.json')
def leer(f):
    try: return json.load(open(f))
    except Exception: return {}

def toca(ahora=None):
    ahora = ahora or datetime.datetime.now()
    if os.path.exists(os.path.join(LOCAL, 'forzar')): return True
    domingo = (ahora - datetime.timedelta(days=(ahora.weekday() + 1) % 7)).replace(hour=21, minute=0, second=0, microsecond=0)
    if domingo > ahora: domingo -= datetime.timedelta(days=7)
    ultimo = leer(ESTADO).get('ultimo')
    if ultimo and datetime.datetime.fromisoformat(ultimo) >= domingo: return False
    it = leer(INTENTO)
    if not it.get('n'): return True
    espera = 50 * 60 if it['n'] <= 2 else 6 * 3600 - 600
    return time.time() - it['ts'] >= espera

if __name__ == '__main__':
    if '--toca' in sys.argv: sys.exit(0 if toca() else 1)
    n = leer(INTENTO).get('n', 0) + 1
    os.makedirs(LOCAL, exist_ok=True)
    json.dump({'n': n, 'ts': time.time()}, open(INTENTO, 'w'))
    try:
        main()
    except Exception as e:
        # A la app solo va qué tipo de falla fue: sin rutas ni llaves.
        codigo = getattr(e, 'code', None)
        que = f'Firebase contestó {codigo}' if codigo else type(e).__name__
        try: publicar({'error': que, 'errorTs': int(time.time() * 1000), 'intentos': n})
        except Exception: pass
        print(f'{type(e).__name__}: {e}'); sys.exit(1)
    for f in (INTENTO, os.path.join(LOCAL, 'forzar')):
        if os.path.exists(f): os.remove(f)
