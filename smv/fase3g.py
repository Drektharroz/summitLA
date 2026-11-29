# Fase 3g: régimen informativo de las 17 sociedades sin hechos de importancia ubicados
import requests, json, os, re, csv, time, zipfile, io, subprocess, unicodedata, traceback
from bs4 import BeautifulSoup
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
O = 'smv/out/regimen17'; os.makedirs(O + '/docs', exist_ok=True)
N = lambda s: re.sub(r'\s+', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().upper())
SOC = {'Centenario Renta Inmobiliaria S.A.C.': ['CENTENARIO RENTA'], 'Complejo Agroindustrial Beta S.A.': ['AGROINDUSTRIAL BETA'],
       'Concesionaria Trasvase Olmos S.A.': ['TRASVASE OLMOS'], 'Conelsur LT S.A.C.': ['CONELSUR'], 'Corporación Azucarera del Perú S.A.': ['AZUCARERA DEL PERU', 'COAZUCAR'],
       'Corporación Primax': ['PRIMAX'], 'Desarrolladora del Pacífico S.A.C.': ['DESARROLLADORA DEL PACIFICO'], 'Eco-Acuícola S.A.C.': ['ECO-ACUICOLA', 'ECO ACUICOLA', 'ECOACUICOLA'],
       'EuroCapital Servicios Financieros S.A.C.': ['EUROCAPITAL'], 'Finanty S.A.': ['FINANTY'], 'Gas Natural de Lima y Callao S.A.': ['GAS NATURAL DE LIMA', 'CALIDDA'],
       'Interconexión Eléctrica ISA Perú S.A.': ['ISA PERU', 'INTERCONEXION ELECTRICA ISA'], 'Lari Contratistas S.A.C.': ['LARI CONTRATISTAS'],
       'Pacífico S.A. Entidad Prestadora de Salud': ['PACIFICO S.A. ENTIDAD PRESTADORA', 'PACIFICO S.A. EPS', 'PACIFICO EPS', 'ENTIDAD PRESTADORA DE SALUD'],
       'Palmas del Espino S.A.': ['PALMAS DEL ESPINO'], 'San Martín Contratistas Generales S.A.': ['SAN MARTIN CONTRATISTAS'], 'Softys Perú S.A.C.': ['SOFTYS']}
def quien(s):
    s = N(s); return [k for k, v in SOC.items() if any(x in s for x in v)]
def texto(raw, fn):
    if raw[:4] == b'%PDF':
        open(fn, 'wb').write(raw); subprocess.run(['pdftotext', '-layout', fn, fn + '.txt'], timeout=120)
        return open(fn + '.txt', errors='ignore').read() if os.path.exists(fn + '.txt') else ''
    if raw[:2] == b'PK':
        try:
            x = zipfile.ZipFile(io.BytesIO(raw)).read('word/document.xml').decode('utf8', 'ignore')
            return re.sub(r'<[^>]+>', '', re.sub(r'</w:p>', '\n', x))
        except Exception: return ''
    return ''
# A. consulta de valores inscritos (bonos corporativos e instrumentos de corto plazo)
try:
    U = 'https://www.smv.gob.pe/SIMV/Frm_ValoresInscritosnew?data=FB7CBB7F55763D051C7193052D1100E04A6B82E20F'
    h = S.get(U, timeout=120).text; open(O + '/valores_inscritos.html', 'w', encoding='utf-8').write(h)
    s = BeautifulSoup(h, 'lxml'); filas = []
    for tr in s.find_all('tr'):
        c = [td.get_text(' ', strip=True) for td in tr.find_all(['td', 'th'])]
        if c and quien(' '.join(c)): filas.append(c)
    json.dump(filas, open(O + '/valores_inscritos_filas.json', 'w'), ensure_ascii=False, indent=0)
    for sel in s.find_all('select'): print('select', sel.get('name'), [(o.get('value'), o.get_text(strip=True)) for o in sel.find_all('option')][:40])
    print('valores inscritos', len(filas), flush=True)
except Exception: traceback.print_exc()
# B. normas legales de la SMV, todas las hojas, sin filtro
G = 'https://www.gob.pe/institucion/smv/normas-legales'; items = {}
for sheet in range(1, 200):
    try: s = BeautifulSoup(S.get(G, params={'filter[per_page]': '100', 'sheet': sheet}, timeout=120).text, 'lxml')
    except Exception as ex: print('nl', sheet, ex); time.sleep(5); continue
    li = [l for l in s.find_all('li') if l.find('a', attrs={'data-controller': 'download-track'})]
    if not li: break
    for l in li:
        dl = l.find('a', attrs={'data-controller': 'download-track'}); a = l.find('h3').find('a') if l.find('h3') else None
        tm = l.find('time'); key = a['href'] if a else dl['href']
        items[key] = {'titulo': a.get_text(' ', strip=True) if a else '', 'resumen': l.get_text(' ', strip=True)[:1500], 'pdf': dl['href'], 'fecha': tm.get('datetime', '')[:10] if tm else ''}
    print('nl', sheet, len(li), len(items), flush=True)
    if len(li) < 100: break
    time.sleep(0.7)
json.dump(items, open(O + '/normas_todas.json', 'w'), ensure_ascii=False, indent=0)
res = []
for k, v in items.items():
    q = quien(v['titulo'] + ' ' + v['resumen'])
    if not q: continue
    try: raw = S.get(v['pdf'], timeout=120).content
    except Exception: raw = b''
    slug = re.sub(r'[^a-z0-9]+', '-', k.split('/')[-1].lower())[:70]
    t = texto(raw, f'/tmp/{slug}.bin'); open(f'{O}/docs/{slug}.txt', 'w', encoding='utf-8').write(t)
    low = N(t)
    res.append({'sociedades': ' | '.join(q), 'fecha': v['fecha'], 'resumen': v['resumen'][:700], 'pagina': 'https://www.gob.pe' + k if k.startswith('/') else k, 'pdf': v['pdf'],
                'mii': len(re.findall(r'INVERSIONISTAS INSTITUCIONALES', low)), 'oferta_publica': len(re.findall(r'OFERTA PUBLICA', low)), 'oferta_privada': len(re.findall(r'OFERTA PRIVADA', low)),
                'acciones': len(re.findall(r'ACCIONES COMUNES|ACCIONES DE CAPITAL', low)), 'exclusion': len(re.findall(r'EXCLUSION', low)), 'chars': len(t), 'archivo': slug})
    print('doc', q, v['fecha'], flush=True); time.sleep(0.4)
with open(O + '/normas_17.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(res[0].keys()) if res else ['sociedades']); w.writeheader(); w.writerows(res)
print('fin', len(items), len(res))
