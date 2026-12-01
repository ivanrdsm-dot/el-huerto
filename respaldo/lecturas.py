"""Cada hora: el número REAL de lecturas de Firestore por día (Cloud
Monitoring) a sistema/lecturas.real, para que la app lo muestre junto a su
estimación. Días de Google = medianoche del Pacífico. Guarda 30 días.

Escribe con el permiso de Firebase de la Mac (npx firebase projects:list lo
refresca). Lo corre launchd: mx.elhuerto.lecturas.
"""
import json, os, time, datetime, urllib.request, urllib.parse
from zoneinfo import ZoneInfo

PROY = 'el-huerto-95801'
TOK = json.load(open(os.path.expanduser('~/.config/configstore/firebase-tools.json')))['tokens']['access_token']
H = {'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'}
PT = ZoneInfo('America/Los_Angeles')

def main():
    fin = datetime.datetime.now(datetime.UTC)
    ini = datetime.datetime.combine((fin.astimezone(PT) - datetime.timedelta(days=30)).date(), datetime.time(), PT).astimezone(datetime.UTC)
    q = {'filter': 'metric.type="firestore.googleapis.com/document/read_count"',
         'interval.startTime': ini.strftime('%Y-%m-%dT%H:%M:%SZ'), 'interval.endTime': fin.strftime('%Y-%m-%dT%H:%M:%SZ'),
         'aggregation.alignmentPeriod': '3600s', 'aggregation.perSeriesAligner': 'ALIGN_SUM', 'aggregation.crossSeriesReducer': 'REDUCE_SUM'}
    url = f'https://monitoring.googleapis.com/v3/projects/{PROY}/timeSeries?' + urllib.parse.urlencode(q)
    dia = {}
    while url:
        r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60))
        for s in r.get('timeSeries', []):
            for p in s['points']:
                # el punto cubre la hora que TERMINA en endTime: se cuenta en el día de su inicio
                t = datetime.datetime.fromisoformat(p['interval']['endTime'].replace('Z', '+00:00')) - datetime.timedelta(seconds=1)
                d = t.astimezone(PT).date().isoformat()
                dia[d] = dia.get(d, 0) + int(p['value'].get('int64Value', 0))
        tok = r.get('nextPageToken')
        url = (url.split('&pageToken=')[0] + '&pageToken=' + tok) if tok else None
    body = {'fields': {'real': {'mapValue': {'fields': {d: {'integerValue': str(n)} for d, n in dia.items()}}},
                       'realTs': {'integerValue': str(int(time.time() * 1000))}}}
    u = (f'https://firestore.googleapis.com/v1/projects/{PROY}/databases/(default)/documents/sistema/lecturas'
         '?updateMask.fieldPaths=real&updateMask.fieldPaths=realTs')
    urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(body).encode(), headers=H, method='PATCH'), timeout=60)
    hoy = datetime.datetime.now(PT).date().isoformat()
    print(f'lecturas: hoy {dia.get(hoy, 0)} · {len(dia)} días')

if __name__ == '__main__':
    main()
