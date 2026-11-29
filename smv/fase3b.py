# Fase 3b: texto de documentos no legibles, presencia de hechos de importancia por emisor y año, y corpus sancionador en gob.pe
import requests, json, os, re, subprocess, csv, time, zipfile, glob, traceback
from bs4 import BeautifulSoup
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
for d in ['smv/out/txt2', 'smv/out/presencia', 'smv/out/sanciones', 'smv/out/sanciones/txt']:
    os.makedirs(d, exist_ok=True)
PAT = {'dispensa': r'dispens', 'resguardo': r'resguardo', 'covenant': r'covenant', 'waiver': r'waiver', 'ratio': r'\bratio',
       'incumplimiento': r'incumpl', 'obligaciones financieras': r'obligaciones financieras', 'compromisos financieros': r'compromisos financieros',
       'aceleracion': r'acelera|vencimiento anticipado', 'clasificacion': r'clasificaci', 'apalancamiento': r'apalancamiento',
       'cobertura': r'cobertura', 'deuda financiera': r'deuda financiera'}

def sh(cmd, t=600):
    try: return subprocess.run(cmd, timeout=t, capture_output=True)
    except Exception as ex: print('cmd', cmd[0], ex)

def texto(fn, raw):
    if raw[:4] == b'%PDF':
        sh(['pdftotext', '-layout', fn, fn + '.txt'])
        t = open(fn + '.txt', errors='ignore').read() if os.path.exists(fn + '.txt') else ''
        if len(t.strip()) > 200: return 'pdf', t
        sh(['pdftoppm', '-r', '200', '-gray', '-png', fn, fn + '_p'], 900)
        out = ''
        for p in sorted(glob.glob(fn + '_p*.png')):
            sh(['tesseract', p, p[:-4], '-l', 'spa'], 300)
            out += '\n' + (open(p[:-4] + '.txt', errors='ignore').read() if os.path.exists(p[:-4] + '.txt') else '')
        return 'pdf-ocr', out
    if raw[:2] == b'PK':
        try:
            z = zipfile.ZipFile(fn); xml = z.read('word/document.xml').decode('utf8', 'ignore')
            xml = re.sub(r'</w:p>', '\n', xml); return 'docx', re.sub(r'<[^>]+>', '', xml)
        except Exception as ex: return 'zip?', f'[{ex}]'
    if raw[:4] == b'\xd0\xcf\x11\xe0':
        r = sh(['antiword', fn]); t = r.stdout.decode('utf8', 'ignore') if r else ''
        if len(t.strip()) < 50:
            sh(['soffice', '--headless', '--convert-to', 'txt:Text', '--outdir', os.path.dirname(fn), fn], 300)
            p = os.path.splitext(fn)[0] + '.txt'; t = open(p, errors='ignore').read() if os.path.exists(p) else t
        return 'doc', t
    if raw[:3] == b'\xff\xd8\xff' or raw[:4] == b'\x89PNG':
        sh(['tesseract', fn, fn, '-l', 'spa'], 300); return 'img', open(fn + '.txt', errors='ignore').read() if os.path.exists(fn + '.txt') else ''
    return 'otro', raw[:3000].decode('utf8', 'ignore')

# 1. documentos que no se pudieron leer en la fase anterior
try:
    H = {h['expediente']: h for h in json.load(open('smv/hechos_universo.json', encoding='utf-8'))}
    pend = [r['expediente'] for r in csv.DictReader(open('smv/out/ocr_resultados.csv', encoding='utf-8'))]
    res = []
    for e in pend:
        h = H[e]; docs = [d for d in h['documentos'].split(' | ') if d]; txt = ''; tipos = []
        for i, u in enumerate(docs):
            try:
                r = S.get(u, timeout=120); fn = f'/tmp/f3b/{e}_{i}.bin'; os.makedirs('/tmp/f3b', exist_ok=True)
                open(fn, 'wb').write(r.content); tp, t = texto(fn, r.content); tipos.append(f'{tp}:{len(r.content)}'); txt += '\n' + t
            except Exception as ex: tipos.append(f'error:{ex}')
        open(f'smv/out/txt2/{e}.txt', 'w', encoding='utf-8').write(txt)
        low = txt.lower()
        res.append({'expediente': e, 'empresa': h['empresa'], 'fecha': h['fecha_presentacion'], 'descripcion': h['descripcion'],
                    'n_docs': len(docs), 'formatos': ' ; '.join(tipos), 'chars': len(txt.strip()), **{k: len(re.findall(p, low)) for k, p in PAT.items()}})
        print('doc', e, tipos, len(txt.strip()), flush=True)
    with open('smv/out/txt2_resultados.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
except Exception: traceback.print_exc()

# 2. presencia de hechos de importancia por emisor y trimestre (todas las empresas, sin filtro de denominación)
URL = json.load(open('smv/config.json'))['url']; GRID = 'ctl00$MainContent$grdHechosImportancia2'
def hidden(soup): return {i['name']: i.get('value', '') for i in soup.find_all('input', {'type': 'hidden'}) if i.get('name') and 'grdTh' not in i['name']}
def form(soup, d1, d2):
    f = hidden(soup)
    f.update({'ctl00$MainContent$cboTipoEmpresa': '000', 'ctl00$MainContent$cboSector': '-1', 'ctl00$MainContent$TextBox2': 'TODOS',
              'ctl00$MainContent$cboDenominacionSocial': '-2', 'ctl00$MainContent$Tipo': 'HI', 'ctl00$MainContent$TextBox1': 'TODOS',
              'ctl00$MainContent$cboTipoHechos': '%', 'ctl00$MainContent$txtBusquedaDesc': '',
              'ctl00$MainContent$txtFechDesde': d1, 'ctl00$MainContent$txtFechHasta': d2})
    return f
def grupos(soup):
    out = []; grid = soup.find(id='MainContent_grdHechosImportancia2')
    if not grid: return out
    for sp in grid.find_all('span', class_='titulo-empresa-azul'):
        tr = sp.find_parent('tr'); n = len(tr.find_all('div', class_='card-body'))
        fechas = re.findall(r'EXP\.\s*\d+\s+DEL\s+(\d\d/\d\d/\d{4})', tr.get_text(' ', strip=True))
        out.append((sp.get_text(' ', strip=True), n, min(fechas, key=lambda x: x[6:] + x[3:5] + x[:2]) if fechas else '', max(fechas, key=lambda x: x[6:] + x[3:5] + x[:2]) if fechas else ''))
    return out
def pages(soup): return sorted({int(p) for p in re.findall(r'Page\$(\d+)', str(soup))})
pres = []; log = []
try:
    s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
    for y in range(2020, 2026):
        for q, (a, b) in enumerate([('01/01', '31/03'), ('01/04', '30/06'), ('01/07', '30/09'), ('01/10', '31/12')], 1):
            d1, d2 = f'{a}/{y}', f'{b}/{y}'
            f = form(s0, d1, d2); f['ctl00$MainContent$btnBuscar'] = 'Buscar'
            try: soup = BeautifulSoup(S.post(URL, data=f, timeout=300).text, 'lxml')
            except Exception as ex: log.append([y, q, 'ERROR', repr(ex)]); continue
            got = grupos(soup); seen = {1}
            while True:
                nxt = [p for p in pages(soup) if p not in seen]
                if not nxt: break
                p = nxt[0]; seen.add(p)
                f2 = form(soup, d1, d2); f2.update({'__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${p}'})
                for intento in range(3):
                    try: soup = BeautifulSoup(S.post(URL, data=f2, timeout=300).text, 'lxml'); break
                    except Exception as ex: time.sleep(5)
                got += grupos(soup); time.sleep(0.5)
            for g in got: pres.append({'anio': y, 'trimestre': q, 'empresa': g[0], 'hechos': g[1], 'primera': g[2], 'ultima': g[3]})
            log.append([y, q, len(got), len(seen)]); print('pres', y, q, len(got), 'grupos', len(seen), 'pag', flush=True)
except Exception: traceback.print_exc()
with open('smv/out/presencia/hi_por_empresa_trimestre.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=['anio', 'trimestre', 'empresa', 'hechos', 'primera', 'ultima']); w.writeheader(); w.writerows(pres)
json.dump({'consultado': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'log': log}, open('smv/out/presencia/log.json', 'w'), indent=0)

# 3. corpus sancionador en gob.pe, normas legales de la SMV 2020-2025
G = 'https://www.gob.pe/institucion/smv/normas-legales'
items = {}
def listar(params, tag):
    for sheet in range(1, 80):
        p = dict(params); p.update({'filter[start_date]': '2020-01-01', 'filter[end_date]': '2025-12-31', 'filter[per_page]': '100', 'sheet': sheet})
        try: s = BeautifulSoup(S.get(G, params=p, timeout=120).text, 'lxml')
        except Exception as ex: print('nl', tag, sheet, ex); break
        li = [l for l in s.find_all('li') if l.find('a', attrs={'data-controller': 'download-track'})]
        if not li: break
        nuevos = 0
        for l in li:
            a = l.find('h3').find('a') if l.find('h3') else None; dl = l.find('a', attrs={'data-controller': 'download-track'})
            tm = l.find('time'); key = a['href'] if a else dl['href']
            if key not in items: nuevos += 1
            it = items.setdefault(key, {'titulo': a.get_text(strip=True) if a else '', 'pagina': key, 'pdf': dl['href'],
                                        'resumen': (l.find(id=re.compile('description')) or l).get_text(' ', strip=True)[:600],
                                        'fecha': tm.get('datetime', '')[:10] if tm else '', 'listas': []})
            it['listas'].append(tag)
        print('nl', tag, sheet, len(li), nuevos, flush=True)
        if len(li) < 100: break
        time.sleep(1)
try:
    for t, n in [('979', 'SASC'), ('947', 'Superintendente'), ('982', 'IGCC'), ('981', 'IGSC'), ('946', 'ResSMV')]:
        listar({'filter[type]': t}, n)
    for term in ['hecho de importancia', 'hechos de importancia', 'sancionar']:
        listar({'filter[terms]': term}, 'term:' + term)
except Exception: traceback.print_exc()
json.dump(items, open('smv/out/sanciones/listado.json', 'w'), ensure_ascii=False, indent=0)
print('listado', len(items), flush=True)
cand = [v for v in items.values() if any(x in ('SASC', 'Superintendente', 'IGCC', 'IGSC') or x.startswith('term:') for x in v['listas'])]
filas = []
t0 = time.time()
for v in cand:
    if time.time() - t0 > 5400: print('tiempo agotado'); break
    try:
        r = S.get(v['pdf'], timeout=120); fn = '/tmp/san.pdf'; open(fn, 'wb').write(r.content)
        if r.content[:4] != b'%PDF': continue
        sh(['pdftotext', fn, '/tmp/san.txt']); t = open('/tmp/san.txt', errors='ignore').read()
    except Exception as ex: print('pdf', ex); continue
    low = t.lower()
    hi = len(re.findall(r'hechos? de importancia', low)); san = bool(re.search(r'sancionar|sanciona[r]? a|amonestaci|multa de', low))
    if hi == 0 or not san: continue
    slug = re.sub(r'[^a-z0-9]+', '-', v['pagina'].split('/')[-1].lower())[:80]
    open(f'smv/out/sanciones/txt/{slug}.txt', 'w', encoding='utf-8').write(t)
    sum_ = re.search(r'Sumilla\s*:?(.{0,900}?)(Administrad|Asunto|VISTOS)', t, re.S)
    adm = re.search(r'Administrad[oa]s?\s*:?\s*([^\n]{3,150})', t)
    fec = re.search(r'Lima,\s*(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})', t)
    filas.append({'titulo': v['titulo'], 'fecha_pub': v['fecha'], 'fecha_res': fec.group(1) if fec else '', 'administrado': adm.group(1).strip() if adm else '',
                  'sumilla': re.sub(r'\s+', ' ', sum_.group(1)).strip() if sum_ else '', 'menciones_hi': hi,
                  'extemporanea': len(re.findall(r'extempor', low)), 'omision': len(re.findall(r'omisi[oó]n|omiti', low)),
                  'amonestacion': len(re.findall(r'amonestaci', low)), 'multa_uit': '; '.join(sorted(set(re.findall(r'multa de\s+([\d.,]+\s*\(?[^)]{0,40}\)?\s*UIT)', t))))[:300],
                  'leve': len(re.findall(r'\bleves?\b', low)), 'grave': len(re.findall(r'\bgraves?\b', low)), 'muy_grave': len(re.findall(r'muy graves?', low)),
                  'covenant_terms': sum(len(re.findall(p, low)) for p in [r'covenant', r'resguardo', r'dispens', r'obligacionistas', r'bonos']),
                  'pdf': v['pdf'], 'pagina': 'https://www.gob.pe' + v['pagina'] if v['pagina'].startswith('/') else v['pagina'], 'archivo': slug})
    print('san', v['titulo'], hi, flush=True)
    time.sleep(0.5)
with open('smv/out/sanciones/sanciones_hi.csv', 'w', newline='', encoding='utf-8') as fh:
    cols = list(filas[0].keys()) if filas else ['titulo']
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(filas)
json.dump({'consultado': time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), 'listado': len(items), 'candidatas': len(cand), 'con_hi_y_sancion': len(filas)},
          open('smv/out/sanciones/meta.json', 'w'), indent=1)
