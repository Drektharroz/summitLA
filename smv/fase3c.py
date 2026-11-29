# Fase 3c: listas de empresas por tipo, hechos de importancia por emisor del universo y año, y lectura de resoluciones 2020-2022 digitalizadas
import requests, json, os, re, subprocess, csv, time, unicodedata, traceback, glob
from bs4 import BeautifulSoup
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
os.makedirs('smv/out/presencia', exist_ok=True); os.makedirs('smv/out/sanciones/txt_ocr', exist_ok=True)
URL = json.load(open('smv/config.json'))['url']; GRID = 'ctl00$MainContent$grdHechosImportancia2'
M = 'ctl00$MainContent$'
def N(s): return re.sub(r'[^A-Z0-9 ]', ' ', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().upper())
def hidden(soup): return {i['name']: i.get('value', '') for i in soup.find_all('input', {'type': 'hidden'}) if i.get('name') and 'grdTh' not in i['name']}
def opciones(soup):
    sel = soup.find('select', {'name': M + 'cboDenominacionSocial'})
    return [(o.get('value'), o.get_text(strip=True)) for o in sel.find_all('option')] if sel else []
s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
listas = {'inicial': opciones(s0)}
for tipo in ['040', '140', '300', '000']:
    for ret in ['', 'on']:
        try:
            f = hidden(s0); f.update({'__EVENTTARGET': M + 'cboTipoEmpresa', M + 'cboTipoEmpresa': tipo, M + 'cboSector': '-1', M + 'cboDenominacionSocial': '-2',
                                      M + 'Tipo': 'HI', M + 'cboTipoHechos': '%', M + 'TextBox2': 'TODOS', M + 'TextBox1': 'TODOS'})
            if ret: f[M + 'cbxRetiradas'] = 'on'
            s1 = BeautifulSoup(S.post(URL, data=f, timeout=120).text, 'lxml'); listas[f'{tipo}_{ret or "vig"}'] = opciones(s1)
            if ret:  # segundo paso, marcar retiradas tras elegir tipo
                f2 = hidden(s1); f2.update({'__EVENTTARGET': M + 'cbxRetiradas', M + 'cbxRetiradas': 'on', M + 'cboTipoEmpresa': tipo, M + 'cboSector': '-1',
                                            M + 'cboDenominacionSocial': '-2', M + 'Tipo': 'HI', M + 'cboTipoHechos': '%', M + 'TextBox2': 'TODOS', M + 'TextBox1': 'TODOS'})
                s2 = BeautifulSoup(S.post(URL, data=f2, timeout=120).text, 'lxml'); listas[f'{tipo}_ret2'] = opciones(s2)
            print('lista', tipo, ret, len(listas[f'{tipo}_{ret or "vig"}']), flush=True)
        except Exception: traceback.print_exc()
json.dump({k: v for k, v in listas.items()}, open('smv/out/presencia/listas.json', 'w'), ensure_ascii=False, indent=0)
todas = {}
for k, v in listas.items():
    for c, n in v:
        if c and c not in ('-2', '-1'): todas.setdefault(c, (n, set()))[1].add(k)
U = json.load(open('smv/universo47.json', encoding='utf-8'))
STOP = {'S', 'A', 'SA', 'SAA', 'SAC', 'DE', 'DEL', 'LA', 'LOS', 'Y', 'E', 'EN', 'PERU', 'CORPORACION', 'COMPANIA', 'EMPRESA', 'SOCIEDAD', 'ANONIMA', 'ABIERTA', 'CERRADA'}
def toks(s): return {t for t in N(s).split() if t not in STOP and len(t) > 1}
mapa = {}
for u in U:
    cands = []
    for nm in u['names']:
        tu = toks(nm)
        for c, (n, ks) in todas.items():
            tn = toks(n)
            if tu and tu <= tn | {'PERU'} or (tn and tn == tu): cands.append((c, n))
    mapa[u['name']] = sorted(set(cands))
json.dump(mapa, open('smv/out/presencia/mapa_codigos.json', 'w'), ensure_ascii=False, indent=0)
# consulta por emisor, todo el periodo
def form(soup, code, d1, d2):
    f = hidden(soup)
    f.update({M + 'cboTipoEmpresa': '000', M + 'cboSector': '-1', M + 'TextBox2': 'TODOS', M + 'cboDenominacionSocial': code, M + 'Tipo': 'HI',
              M + 'TextBox1': 'TODOS', M + 'cboTipoHechos': '%', M + 'txtBusquedaDesc': '', M + 'txtFechDesde': d1, M + 'txtFechHasta': d2})
    return f
def pages(soup): return sorted({int(p) for p in re.findall(r'Page\$(\d+)', str(soup))})
filas = []
s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
for u in U:
    for code, nom in mapa[u['name']]:
        cnt = {}; emp = set(); seen = {1}
        try:
            f = form(s0, code, '01/01/2020', '31/12/2025'); f[M + 'btnBuscar'] = 'Buscar'
            soup = BeautifulSoup(S.post(URL, data=f, timeout=300).text, 'lxml')
            while True:
                g = soup.find(id='MainContent_grdHechosImportancia2')
                if g:
                    for sp in g.find_all('span', class_='titulo-empresa-azul'): emp.add(sp.get_text(' ', strip=True))
                    for y in re.findall(r'EXP\.\s*\d+\s+DEL\s+\d\d/\d\d/(\d{4})', g.get_text(' ', strip=True)): cnt[y] = cnt.get(y, 0) + 1
                nxt = [p for p in pages(soup) if p not in seen]
                if not nxt or len(seen) > 120: break
                p = nxt[0]; seen.add(p)
                f2 = form(soup, code, '01/01/2020', '31/12/2025'); f2.update({'__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${p}'})
                soup = BeautifulSoup(S.post(URL, data=f2, timeout=300).text, 'lxml'); time.sleep(0.5)
        except Exception as ex: print('err', u['name'], ex)
        filas.append({'universo': u['name'], 'codigo': code, 'denominacion_portal': nom, 'empresas_en_resultado': ' | '.join(sorted(emp)), 'paginas': len(seen),
                      **{str(y): cnt.get(str(y), 0) for y in range(2020, 2026)}})
        print('hi', u['name'], code, cnt, flush=True)
    if not mapa[u['name']]:
        filas.append({'universo': u['name'], 'codigo': '', 'denominacion_portal': 'NO UBICADA EN LISTAS', 'empresas_en_resultado': '', 'paginas': 0})
with open('smv/out/presencia/hi_universo_por_anio.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=['universo', 'codigo', 'denominacion_portal', 'empresas_en_resultado', 'paginas'] + [str(y) for y in range(2020, 2026)])
    w.writeheader(); w.writerows(filas)
# prueba de consulta general por trimestre (diagnóstico de la fase anterior)
try:
    f = form(s0, '-2', '01/01/2021', '31/01/2021'); f[M + 'btnBuscar'] = 'Buscar'
    open('smv/out/presencia/prueba_mes.html', 'w', encoding='utf-8').write(S.post(URL, data=f, timeout=300).text)
except Exception: traceback.print_exc()
# resoluciones 2020-2022 de la SASCM y del Superintendente sin capa de texto
L = json.load(open('smv/out/sanciones/listado.json', encoding='utf-8'))
res = []; t0 = time.time()
for k, v in L.items():
    if not ('2020' <= v['fecha'][:4] <= '2022') or not any(x in ('SASC', 'Superintendente', 'IGCC', 'IGSC') for x in v['listas']): continue
    if time.time() - t0 > 6000: break
    try:
        r = S.get(v['pdf'], timeout=120)
        if r.content[:4] != b'%PDF': continue
        open('/tmp/r.pdf', 'wb').write(r.content); subprocess.run(['pdftotext', '/tmp/r.pdf', '/tmp/r.txt'], timeout=120)
        t = open('/tmp/r.txt', errors='ignore').read(); modo = 'texto'
        if len(t.strip()) < 500:
            for p in glob.glob('/tmp/rp*'): os.remove(p)
            subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '-l', '3', '/tmp/r.pdf', '/tmp/rp'], timeout=300)
            t = ''
            for p in sorted(glob.glob('/tmp/rp*.png')):
                subprocess.run(['tesseract', p, p[:-4], '-l', 'spa'], timeout=300, capture_output=True)
                t += open(p[:-4] + '.txt', errors='ignore').read() if os.path.exists(p[:-4] + '.txt') else ''
            modo = 'ocr3'
        low = re.sub(r'\s+', ' ', t.lower())
        hi = len(re.findall(r'hechos? de importancia', low)); san = bool(re.search(r'sancion|amonestaci|multa', low))
        slug = re.sub(r'[^a-z0-9]+', '-', k.split('/')[-1].lower())[:80]
        if hi and san and modo == 'ocr3': open(f'smv/out/sanciones/txt_ocr/{slug}.txt', 'w', encoding='utf-8').write(t)
        sm = re.search(r'sumilla\s*:?(.{0,700}?)(administrad|asunto|vistos)', low)
        res.append({'pagina': k, 'fecha': v['fecha'], 'listas': ';'.join(sorted(set(v['listas']))), 'modo': modo, 'chars': len(t.strip()), 'menciones_hi': hi,
                    'sancion': int(san), 'sumilla': sm.group(1).strip() if sm else low[:400], 'pdf': v['pdf'], 'archivo': slug})
    except Exception as ex: print('pdf', ex)
with open('smv/out/sanciones/res_2020_2022.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(res[0].keys()) if res else ['pagina']); w.writeheader(); w.writerows(res)
print('fin', len(res))
