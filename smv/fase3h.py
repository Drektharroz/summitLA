# Fase 3h: lectura de las resoluciones digitalizadas de las 17 sociedades y diagnóstico de Cálidda y Trasvase Olmos en el buscador de hechos
import requests, csv, os, re, subprocess, glob, json
from bs4 import BeautifulSoup
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
O = 'smv/out/regimen17'
r = list(csv.DictReader(open(O + '/normas_17.csv', encoding='utf-8')))
for x in r:
    if int(x['chars']) > 300 or 'CARTISA' in x['resumen'].upper(): continue
    raw = S.get(x['pdf'], timeout=120).content
    if raw[:4] != b'%PDF': continue
    open('/tmp/a.pdf', 'wb').write(raw)
    for p in glob.glob('/tmp/ap*'): os.remove(p)
    subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '/tmp/a.pdf', '/tmp/ap'], timeout=600)
    t = ''
    for p in sorted(glob.glob('/tmp/ap*.png')):
        subprocess.run(['tesseract', p, p[:-4], '-l', 'spa'], timeout=300, capture_output=True)
        t += open(p[:-4] + '.txt', errors='ignore').read() if os.path.exists(p[:-4] + '.txt') else ''
    open(f"{O}/docs/{x['archivo']}.txt", 'w', encoding='utf-8').write(t); print('ocr', x['sociedades'], x['fecha'], len(t), flush=True)
