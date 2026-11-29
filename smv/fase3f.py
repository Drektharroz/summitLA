# Fase 3f: hechos de importancia por emisor y año, eligiendo primero la empresa en la lista
import requests, json, os, re, csv, time, unicodedata, traceback
from bs4 import BeautifulSoup
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
URL = json.load(open('smv/config.json'))['url']; GRID = 'ctl00$MainContent$grdHechosImportancia2'; M = 'ctl00$MainContent$'
def hidden(soup): return {i['name']: i.get('value', '') for i in soup.find_all('input', {'type': 'hidden'}) if i.get('name') and 'grdTh' not in i['name']}
def form(soup, code, name, d1, d2):
    f = hidden(soup)
    f.update({M + 'cboTipoEmpresa': '000', M + 'cboSector': '-1', M + 'TextBox2': name, M + 'cboDenominacionSocial': code, M + 'Tipo': 'HI',
              M + 'TextBox1': 'TODOS', M + 'cboTipoHechos': '%', M + 'txtBusquedaDesc': '', M + 'txtFechDesde': d1, M + 'txtFechHasta': d2})
    return f
def pages(soup): return sorted({int(p) for p in re.findall(r'Page\$(\d+)', str(soup))})
def consulta(code, name, d1, d2, maxp=60):
    s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
    f = form(s0, code, name, d1, d2); f['__EVENTTARGET'] = M + 'cboDenominacionSocial'; f['__EVENTARGUMENT'] = ''
    s0 = BeautifulSoup(S.post(URL, data=f, timeout=300).text, 'lxml')
    f = form(s0, code, name, d1, d2); f[M + 'btnBuscar'] = 'Buscar'
    soup = BeautifulSoup(S.post(URL, data=f, timeout=300).text, 'lxml'); seen = {1}; fechas = []; emp = set()
    while True:
        g = soup.find(id='MainContent_grdHechosImportancia2')
        if g:
            emp |= {sp.get_text(' ', strip=True) for sp in g.find_all('span', class_='titulo-empresa-azul')}
            fechas += re.findall(r'EXP\.\s*\d+\s+DEL\s+(\d\d/\d\d/\d{4})', g.get_text(' ', strip=True))
        nxt = [p for p in pages(soup) if p not in seen]
        if not nxt or len(seen) >= maxp: break
        p = nxt[0]; seen.add(p)
        f2 = form(soup, code, name, d1, d2); f2.update({'__EVENTTARGET': GRID, '__EVENTARGUMENT': f'Page${p}'})
        soup = BeautifulSoup(S.post(URL, data=f2, timeout=300).text, 'lxml'); time.sleep(0.4)
    eco = soup.find('input', {'name': M + 'txtFechDesde'})
    return {'fechas': fechas, 'empresas': sorted(emp), 'paginas': len(seen), 'eco_desde': eco.get('value') if eco else ''}
os.makedirs('smv/out/presencia', exist_ok=True)
pruebas = {}
for tag, code, name in [('codigo_y_nombre', '71436', 'SCOTIA SOCIEDAD TITULIZADORA S.A.'), 
                        ('solo_nombre_vacio', '', 'COSAPI S.A.'), ('codigo_todos', '71436', 'TODOS')]:
    try: r = consulta(code, name, '01/09/2020', '31/10/2020', 5); pruebas[tag] = {k: (v[:20] if isinstance(v, list) else v) for k, v in r.items()}
    except Exception as ex: pruebas[tag] = repr(ex)
    print(tag, pruebas[tag], flush=True)
json.dump(pruebas, open('smv/out/presencia/pruebas_3f.json', 'w'), ensure_ascii=False, indent=1)
def ok(r): return isinstance(r, dict) and r['fechas'] and all(f[-4:] == '2020' and f[3:5] in ('09', '10') for f in r['fechas'])
modo = 'codigo_y_nombre' if ok(pruebas.get('codigo_y_nombre')) else 'solo_nombre_todos' if ok(pruebas.get('solo_nombre_todos')) else 'solo_nombre_vacio' if ok(pruebas.get('solo_nombre_vacio')) else None
print('modo', modo, flush=True)
if modo:
    U = json.load(open('smv/universo47.json', encoding='utf-8')); mapa = json.load(open('smv/objetivos_3d.json', encoding='utf-8'))
    filas = []
    for u in U:
        sin = '-2' if modo == 'solo_nombre_todos' else ''
        objetivos = [((c if (c and modo == 'codigo_y_nombre') else sin), n) for c, n in mapa.get(u['name'], [])]
        for code, name in objetivos:
            cnt = {}; emps = set(); err = ''
            for y in range(2020, 2026):
                try:
                    r = consulta(code, name, f'01/01/{y}', f'31/12/{y}')
                    emps |= set(r['empresas']); cnt[str(y)] = sum(1 for f in r['fechas'] if f[-4:] == str(y))
                except Exception as ex: err = repr(ex)[:100]
            filas.append({'universo': u['name'], 'codigo': code, 'nombre_consultado': name, 'empresas_en_resultado': ' | '.join(sorted(emps)), 'error': err, **cnt})
            print('hi', u['name'], name, cnt, flush=True)
    with open('smv/out/presencia/hi_universo_por_anio_3f.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=['universo', 'codigo', 'nombre_consultado', 'empresas_en_resultado', 'error'] + [str(y) for y in range(2020, 2026)])
        w.writeheader(); w.writerows(filas)
