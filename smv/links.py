# Ubica las fichas estables de dos informes de clasificación de Cineplex
import requests, json, re, os
from bs4 import BeautifulSoup
URL = json.load(open('smv/config.json'))['url']
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
def hidden(soup):
    return {i['name']: i.get('value', '') for i in soup.find_all('input', {'type': 'hidden'}) if i.get('name') and 'grdTh' not in i['name']}
out = []
for term in ['', 'clasificaci', 'Cineplex', 'Cineplanet']:
    for d1, d2 in [('01/05/2021', '31/07/2021'), ('01/09/2022', '31/12/2022'), ('01/12/2020', '30/04/2021')]:
        f = hidden(s0)
        f.update({'ctl00$MainContent$cboTipoEmpresa': '000', 'ctl00$MainContent$cboSector': '-1', 'ctl00$MainContent$TextBox2': 'TODOS',
                  'ctl00$MainContent$cboDenominacionSocial': '-2', 'ctl00$MainContent$Tipo': 'HI', 'ctl00$MainContent$TextBox1': 'TODOS',
                  'ctl00$MainContent$cboTipoHechos': '%', 'ctl00$MainContent$txtBusquedaDesc': term,
                  'ctl00$MainContent$txtFechDesde': d1, 'ctl00$MainContent$txtFechHasta': d2, 'ctl00$MainContent$btnBuscar': 'Buscar'})
        if term == '':
            continue
        soup = BeautifulSoup(S.post(URL, data=f, timeout=180).text, 'lxml')
        pages = sorted({int(p) for p in re.findall(r'Page\$(\d+)', str(soup))}); seen = {1}
        while True:
            grid = soup.find(id='MainContent_grdHechosImportancia2')
            if grid:
                for sp in grid.find_all('span', class_='titulo-empresa-azul'):
                    emp = sp.get_text(' ', strip=True)
                    if 'CINEPLEX' not in emp.upper(): continue
                    tr = sp.find_parent('tr')
                    for cb in tr.find_all('div', class_='card-body'):
                        out.append({'term': term, 'emp': emp, 'texto': cb.get_text(' ', strip=True)[:600],
                                    'docs': [(a.get_text(' ', strip=True), a['href']) for a in cb.find_all('a', href=True)]})
            nxt = [p for p in pages if p not in seen]
            if not nxt: break
            p = nxt[0]; seen.add(p)
            f2 = hidden(soup); f2.update({k: v for k, v in f.items() if k.startswith('ctl00$MainContent$') and 'btnBuscar' not in k})
            f2.update({'__EVENTTARGET': 'ctl00$MainContent$grdHechosImportancia2', '__EVENTARGUMENT': f'Page${p}'})
            soup = BeautifulSoup(S.post(URL, data=f2, timeout=180).text, 'lxml')
            pages = sorted(set(pages) | {int(x) for x in re.findall(r'Page\$(\d+)', str(soup))})
# probar también los nombres de archivo temporales
for fn in ['Cineplanet%20Set-22.pdf', 'FundamentosCineplexDic2020.pdf']:
    try:
        r = S.get('https://www.smv.gob.pe/ConsultasP8/temp/' + fn, timeout=60)
        out.append({'temp': fn, 'status': r.status_code, 'len': len(r.content)})
    except Exception as e:
        out.append({'temp': fn, 'error': repr(e)})
json.dump(out, open('smv/out/links.json', 'w'), ensure_ascii=False, indent=1)
print(len(out))
