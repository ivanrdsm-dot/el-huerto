"""Prueba las reglas de Firestore contra el EMULADOR, entrando con las cuentas
de prueba (dueño y cajera). Cada caso dice si se debe permitir o negar.
Solo habla con 127.0.0.1: nunca con El Huerto real.

Uso: python3 pruebas/probar_permisos.py   (con ./pruebas/arrancar.sh corriendo)
"""
import json, os, urllib.request, urllib.error

PROY = 'el-huerto-95801'
FS = f'http://127.0.0.1:8080/v1/projects/{PROY}/databases/(default)/documents'
AU = 'http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1'
AQUI = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(AQUI, 'cuentas.local.json')))

def token(quien):
    body = {'email': C[quien]['correo'], 'password': C[quien]['clave'], 'returnSecureToken': True}
    r = urllib.request.Request(f'{AU}/accounts:signInWithPassword?key=demo', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    return json.load(urllib.request.urlopen(r))['idToken']

def req(tok, metodo, ruta, body=None, mask=None):
    url = f'{FS}/{ruta}' + (('?' + '&'.join(f'updateMask.fieldPaths={m}' for m in mask)) if mask else '')
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, method=metodo,
                               headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(r); return True
    except urllib.error.HTTPError as e:
        if e.code == 403: return False
        raise

def primero(col):
    r = urllib.request.Request(f'{FS}/{col}?pageSize=1', headers={'Authorization': 'Bearer owner'})
    return json.load(urllib.request.urlopen(r))['documents'][0]['name'].split('/documents/')[1]

def main():
    caj, dueno = token('2002'), token('admin')
    venta, insumo, receta = primero('ventas'), primero('inventario'), primero('recetas')
    num = lambda v: {'doubleValue': v}
    txt = lambda v: {'stringValue': v}
    casos = [
        # (quién, descripción, se espera, función)
        ('cajera', 'mueve el estado de una orden', True, lambda t: req(t, 'PATCH', venta, {'fields': {'estado': txt('lista')}}, ['estado'])),
        ('cajera', 'agrega nota a una venta', True, lambda t: req(t, 'PATCH', venta, {'fields': {'nota': txt('prueba')}}, ['nota'])),
        ('cajera', 'cambia el TOTAL de una venta', False, lambda t: req(t, 'PATCH', venta, {'fields': {'total': num(1)}}, ['total'])),
        ('cajera', 'anula una venta', False, lambda t: req(t, 'PATCH', venta, {'fields': {'anulada': {'booleanValue': True}}}, ['anulada'])),
        ('cajera', 'borra una venta', False, lambda t: req(t, 'DELETE', venta)),
        ('cajera', 'cambia la existencia de un insumo', True, lambda t: req(t, 'PATCH', insumo, {'fields': {'qty': num(5)}}, ['qty'])),
        ('cajera', 'cambia el PRECIO de un insumo', False, lambda t: req(t, 'PATCH', insumo, {'fields': {'precio': num(1)}}, ['precio'])),
        ('cajera', 'borra un insumo', False, lambda t: req(t, 'DELETE', insumo)),
        ('cajera', 'edita una receta', False, lambda t: req(t, 'PATCH', receta, {'fields': {'nota': txt('x')}}, ['nota'])),
        ('cajera', 'crea un retiro de caja', True, lambda t: req(t, 'PATCH', 'retiros/prueba-permisos', {'fields': {'fecha': txt('2026-11-28'), 'tipo': txt('retiro')}})),
        ('cajera', 'borra un retiro de caja', False, lambda t: req(t, 'DELETE', 'retiros/prueba-permisos')),
        ('cajera', 'crea un corte', True, lambda t: req(t, 'PATCH', 'cortes/prueba-permisos', {'fields': {'fecha': txt('2026-11-28')}})),
        ('cajera', 'cambia la configuración', False, lambda t: req(t, 'PATCH', 'sistema/config', {'fields': {'tel': txt('x')}}, ['tel'])),
        ('cajera', 'lee los gastos', False, lambda t: req(t, 'GET', primero('gastos'))),
        ('cajera', 'da de alta una tarjeta de lealtad', True, lambda t: req(t, 'PATCH', 'lealtad/prueba-permisos', {'fields': {'nombre': txt('Prueba'), 'sellos': num(1)}})),
        ('cajera', 'pone un sello', True, lambda t: req(t, 'PATCH', 'lealtad/prueba-permisos', {'fields': {'sellos': num(2)}}, ['sellos'])),
        ('cajera', 'borra una tarjeta de lealtad', False, lambda t: req(t, 'DELETE', 'lealtad/prueba-permisos')),
        ('cajera', 'registra su conteo del día', True, lambda t: req(t, 'PATCH', 'invDiario/prueba-permisos', {'fields': {'fecha': txt('2026-11-28'), 'qty': num(3)}})),
        ('cajera', 'borra un conteo', False, lambda t: req(t, 'DELETE', 'invDiario/prueba-permisos')),
        ('cajera', 'registra una merma', True, lambda t: req(t, 'PATCH', 'kpiCaptura/prueba-permisos', {'fields': {'tipo': txt('merma'), 'fecha': txt('2026-11-28')}})),
        ('cajera', 'suma sus lecturas de Firebase', True, lambda t: req(t, 'PATCH', 'sistema/lecturas', {'fields': {'est': {'mapValue': {'fields': {'2026-11-28': num(10)}}}}}, ['est'])),
        ('cajera', 'escribe el número real de Google', True, lambda t: req(t, 'PATCH', 'sistema/lecturas', {'fields': {'realTs': num(1)}}, ['realTs'])),
        ('cajera', 'manda una foto de mercancía', True, lambda t: req(t, 'PATCH', 'ticketsPend/1', {'fields': {'estado': txt('pendiente'), 'fecha': txt('2026-12-02')}})),
        ('cajera', 'sube la imagen del ticket', True, lambda t: req(t, 'PATCH', 'ticketsFotos/tp-1-0', {'fields': {'data': txt('x')}})),
        ('cajera', 'cambia la imagen ya subida', False, lambda t: req(t, 'PATCH', 'ticketsFotos/tp-1-0', {'fields': {'data': txt('y')}})),
        ('cajera', 'sube la foto de OTRO gasto', False, lambda t: req(t, 'PATCH', 'ticketsFotos/12345', {'fields': {'data': txt('x')}})),
        ('cajera', 've la imagen de un ticket', False, lambda t: req(t, 'GET', 'ticketsFotos/tp-1-0')),
        ('cajera', 'se aprueba su propio ticket', False, lambda t: req(t, 'PATCH', 'ticketsPend/1', {'fields': {'estado': txt('registrado')}}, ['estado'])),
        ('cajera', 'crea un ticket ya aprobado', False, lambda t: req(t, 'PATCH', 'ticketsPend/2', {'fields': {'estado': txt('registrado')}})),
        ('cajera', 'borra un ticket por revisar', False, lambda t: req(t, 'DELETE', 'ticketsPend/1')),
        ('cajera', 'dice que el respaldo está al día', False, lambda t: req(t, 'PATCH', 'sistema/respaldo', {'fields': {'ultimoTs': num(1)}})),
        ('dueño', 've la imagen del ticket', True, lambda t: req(t, 'GET', 'ticketsFotos/tp-1-0')),
        ('dueño', 'aprueba el ticket', True, lambda t: req(t, 'PATCH', 'ticketsPend/1', {'fields': {'estado': txt('registrado')}}, ['estado'])),
        ('dueño', 'borra el ticket de prueba', True, lambda t: req(t, 'DELETE', 'ticketsPend/1')),
        # v3.4: fichas de porción
        ('cajera', 'manda un pesaje de porción', True, lambda t: req(t, 'PATCH', 'pesajes/1', {'fields': {'estado': txt('pendiente'), 'fecha': txt('2026-12-07')}})),
        ('cajera', 'sube la foto de su pesaje', True, lambda t: req(t, 'PATCH', 'fichasFotos/p-1', {'fields': {'data': txt('x')}})),
        ('cajera', 'se aprueba su propio pesaje', False, lambda t: req(t, 'PATCH', 'pesajes/1', {'fields': {'estado': txt('aprobado')}}, ['estado'])),
        ('cajera', 'cambia la foto de una ficha', False, lambda t: req(t, 'PATCH', 'fichasFotos/1001', {'fields': {'data': txt('x')}})),
        ('cajera', 'escribe una ficha', False, lambda t: req(t, 'PATCH', 'fichas/1001', {'fields': {'fecha': txt('2026-12-07')}})),
        ('cajera', 'cambia las porciones de toppings', False, lambda t: req(t, 'PATCH', 'sistema/porciones', {'fields': {'ts': num(1)}}, ['ts'])),
        ('cajera', 'lee las fichas', True, lambda t: req(t, 'GET', 'pesajes/1')),
        ('dueño', 'aprueba el pesaje', True, lambda t: req(t, 'PATCH', 'pesajes/1', {'fields': {'estado': txt('aprobado')}}, ['estado'])),
        ('dueño', 'escribe la ficha', True, lambda t: req(t, 'PATCH', 'fichas/1001', {'fields': {'fecha': txt('2026-12-07')}})),
        ('dueño', 'cambia las porciones de toppings', True, lambda t: req(t, 'PATCH', 'sistema/porciones', {'fields': {'ts': num(1)}}, ['ts'])),
        ('dueño', 'borra lo de prueba de fichas', True, lambda t: all([req(t, 'DELETE', 'pesajes/1'), req(t, 'DELETE', 'fichasFotos/p-1'), req(t, 'DELETE', 'fichas/1001'), req(t, 'DELETE', 'sistema/porciones')])),
        ('cajera', 'checa su entrada', True, lambda t: req(t, 'PATCH', 'checkins/prueba-permisos', {'fields': {'fecha': txt('2026-11-28')}})),
        ('dueño', 'borra la tarjeta de prueba', True, lambda t: req(t, 'DELETE', 'lealtad/prueba-permisos')),
        ('dueño', 'borra el conteo de prueba', True, lambda t: req(t, 'DELETE', 'invDiario/prueba-permisos')),
        ('dueño', 'cambia el PRECIO de un insumo', True, lambda t: req(t, 'PATCH', insumo, {'fields': {'precio': num(9.99)}}, ['precio'])),
        ('dueño', 'edita una receta', True, lambda t: req(t, 'PATCH', receta, {'fields': {'nota': txt('x')}}, ['nota'])),
        ('dueño', 'borra el retiro de prueba', True, lambda t: req(t, 'DELETE', 'retiros/prueba-permisos')),
        ('dueño', 'borra el corte de prueba', True, lambda t: req(t, 'DELETE', 'cortes/prueba-permisos')),
    ]
    mal = 0
    for quien, desc, espera, f in casos:
        ok = f(caj if quien == 'cajera' else dueno)
        bien = ok == espera; mal += not bien
        print(f"{'OK ' if bien else 'MAL'} {quien:6} {desc:38} {'permitido' if ok else 'negado'}")
    print('fallas:', mal)

if __name__ == '__main__':
    main()
