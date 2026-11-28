"""Copia los datos de El Huerto (Firestore real) a pruebas/datos/ para el emulador.

Solo LEE de producción. Las colecciones grandes se recortan para no gastar
la cuota diaria (50 mil lecturas gratis): ventas, conteos, caja, retiros,
cortes y checadas de las últimas 8 semanas; la bitácora, de 7 días. El
archivo de ventas (ventasArchivo) va completo: ahí vive la historia vieja.

Uso:  npx firebase projects:list   (refresca el token)
      python3 pruebas/copiar_datos.py
La carpeta pruebas/datos/ NO se sube a GitHub (.gitignore): trae datos de
clientes y sueldos.
"""
import json, os, sys, time, datetime, urllib.request

PROY = 'el-huerto-95801'
B = f'https://firestore.googleapis.com/v1/projects/{PROY}/databases/(default)/documents'
AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, 'datos')
TOK = json.load(open(os.path.expanduser('~/.config/configstore/firebase-tools.json')))['tokens']['access_token']
SEMANAS = 8
CON_FECHA = {'ventas', 'invDiario', 'checkins', 'kpiCaptura', 'caja', 'retiros', 'cortes'}

def pedir(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(req))

def consulta(col, where=None):
    """runQuery paginado. Con filtro de rango, Firestore pide ordenar
    primero por ese campo y luego por el nombre del documento."""
    campo = where['fieldFilter']['field']['fieldPath'] if where else None
    orden = ([{'field': {'fieldPath': campo}}] if campo else []) + [{'field': {'fieldPath': '__name__'}}]
    docs, ultimo = [], None
    while True:
        sq = {'from': [{'collectionId': col}], 'orderBy': orden, 'limit': 300}
        if where: sq['where'] = where
        if ultimo is not None:
            vals = ([ultimo['fields'].get(campo, {'nullValue': None})] if campo else []) + [{'referenceValue': ultimo['name']}]
            sq['startAt'] = {'values': vals, 'before': False}
        res = pedir(B + ':runQuery', {'structuredQuery': sq})
        lote = [r['document'] for r in res if 'document' in r]
        docs += lote
        if len(lote) < 300: return docs
        ultimo = lote[-1]

def main():
    os.makedirs(DATOS, exist_ok=True)
    desde = (datetime.date.today() - datetime.timedelta(weeks=SEMANAS)).isoformat()
    cols = pedir(B + ':listCollectionIds', {'pageSize': 100}).get('collectionIds', [])
    total = 0
    for c in cols:
        if c in CON_FECHA:
            w = {'fieldFilter': {'field': {'fieldPath': 'fecha'}, 'op': 'GREATER_THAN_OR_EQUAL', 'value': {'stringValue': desde}}}
        elif c == 'auditLog':
            w = {'fieldFilter': {'field': {'fieldPath': 'ts'}, 'op': 'GREATER_THAN_OR_EQUAL',
                                 'value': {'integerValue': str(int((time.time() - 7 * 86400) * 1000))}}}
        else:
            w = None
        docs = consulta(c, w)
        json.dump(docs, open(os.path.join(DATOS, c + '.json'), 'w'), ensure_ascii=False)
        total += len(docs)
        print(f'{c:16} {len(docs):6}')
    json.dump({'copiado': datetime.datetime.now().isoformat(timespec='seconds'), 'desde': desde, 'documentos': total},
              open(os.path.join(DATOS, '_copia.json'), 'w'))
    print('total leído:', total)

if __name__ == '__main__':
    main()
