"""Carga la copia de pruebas/datos/ en el emulador de Firestore y crea las
cuentas de prueba en el emulador de Auth. No toca El Huerto real: todo va a
127.0.0.1 (puertos 8080 y 9099).

Cuentas: el dueño (admin@elhuerto.app) y las dos cajeras activas con el
mismo correo que usa la app (emp2002@, emp2005@). Las contraseñas se generan
al azar y quedan en pruebas/cuentas.local.json (no se sube a GitHub).
"""
import json, os, glob, secrets, urllib.request

PROY = 'el-huerto-95801'
FS = f'http://127.0.0.1:8080/v1/projects/{PROY}/databases/(default)/documents'
AU = 'http://127.0.0.1:9099'
AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, 'datos')
CUENTAS = os.path.join(AQUI, 'cuentas.local.json')

def pedir(url, body=None, metodo=None, auth='owner'):
    h = {'Content-Type': 'application/json'}
    if auth: h['Authorization'] = 'Bearer ' + auth
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=h, method=metodo)
    with urllib.request.urlopen(req) as r:
        t = r.read()
        return json.loads(t) if t else {}

def limpiar():
    # Empezar de cero en cada carga: datos y cuentas
    pedir(f'http://127.0.0.1:8080/emulator/v1/projects/{PROY}/databases/(default)/documents', metodo='DELETE')
    pedir(f'{AU}/emulator/v1/projects/{PROY}/accounts', metodo='DELETE')

def cargar_datos():
    total = 0
    for f in sorted(glob.glob(os.path.join(DATOS, '*.json'))):
        col = os.path.basename(f)[:-5]
        if col.startswith('_') or col == 'usuarios': continue
        docs = json.load(open(f))
        for i in range(0, len(docs), 400):
            writes = [{'update': {'name': d['name'], 'fields': d.get('fields', {})}} for d in docs[i:i + 400]]
            pedir(FS + ':commit', {'writes': writes})
        total += len(docs)
    return total

def crear_cuentas():
    previas = json.load(open(CUENTAS)) if os.path.exists(CUENTAS) else {}
    gente = [('admin', 'admin', 'Iván (Admin)', None), ('2002', 'empleado', 'Claudia', '2002'), ('2005', 'empleado', 'Erandy', '2005')]
    out = {}
    for quien, rol, nombre, emp in gente:
        correo = 'admin@elhuerto.app' if quien == 'admin' else f'emp{quien}@elhuerto.app'
        clave = previas.get(quien, {}).get('clave') or ('prueba-' + secrets.token_urlsafe(9))
        r = pedir(f'{AU}/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo', {'email': correo, 'password': clave, 'returnSecureToken': True}, auth=None)
        uid = r['localId']
        campos = {'id': uid, 'uid': uid, 'quien': quien, 'rol': rol, 'nombre': nombre, 'creada': 'emulador'}
        if emp: campos['empId'] = emp
        pedir(FS + ':commit', {'writes': [{'update': {'name': f'projects/{PROY}/databases/(default)/documents/usuarios/{uid}',
              'fields': {k: {'stringValue': v} for k, v in campos.items()}}}]})
        out[quien] = {'correo': correo, 'clave': clave, 'rol': rol, 'nombre': nombre}
    json.dump(out, open(CUENTAS, 'w'), indent=1, ensure_ascii=False)
    return out

if __name__ == '__main__':
    limpiar()
    n = cargar_datos()
    c = crear_cuentas()
    print(f'Emulador listo: {n} documentos y {len(c)} cuentas de prueba (claves en pruebas/cuentas.local.json)')
