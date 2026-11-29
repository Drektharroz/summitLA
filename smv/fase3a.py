# Fase 3a: lectura de documentos escaneados, lista completa de emisores y reconocimiento de gob.pe
import requests, json, os, re, subprocess, csv, time
from bs4 import BeautifulSoup
os.makedirs('smv/out/ocr', exist_ok=True); os.makedirs('smv/out/recon', exist_ok=True)
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
H = {h['expediente']: h for h in json.load(open('smv/hechos_universo.json', encoding='utf-8'))}
rows = list(csv.DictReader(open('smv/out/documentos_terminos.csv', encoding='utf-8')))
scan = [x['expediente'] for x in rows if int(x['chars']) < 200]
PAT = {'dispensa': r'dispens', 'resguardo': r'resguardo', 'covenant': r'covenant', 'waiver': r'waiver', 'ratio': r'\bratio',
       'incumplimiento': r'incumpl', 'obligaciones financieras': r'obligaciones financieras', 'compromisos financieros': r'compromisos financieros',
       'aceleracion': r'acelera|vencimiento anticipado', 'clasificacion': r'clasificaci'}
res = []
for e in scan:
    h = H[e]; docs = [d for d in h['documentos'].split(' | ') if d]; txt = ''
    for i, u in enumerate(docs):
        try:
            r = S.get(u, timeout=120); fn = f'/tmp/{e}_{i}'
            ct = r.headers.get('content-type', '')
            open(fn + '.bin', 'wb').write(r.content)
            if r.content[:4] == b'%PDF':
                subprocess.run(['ocrmypdf', '-l', 'spa', '--force-ocr', '--sidecar', fn + '.txt', fn + '.bin', fn + '_o.pdf'], timeout=900, capture_output=True)
                txt += '\n' + (open(fn + '.txt', errors='ignore').read() if os.path.exists(fn + '.txt') else '')
            elif 'image' in ct or r.content[:3] in (b'\xff\xd8\xff', b'\x89PN'):
                subprocess.run(['tesseract', fn + '.bin', fn, '-l', 'spa'], timeout=300, capture_output=True)
                txt += '\n' + (open(fn + '.txt', errors='ignore').read() if os.path.exists(fn + '.txt') else '')
            else:
                txt += f'\n[tipo {ct} {len(r.content)} bytes]'
        except Exception as ex:
            txt += f'\n[ERROR {ex}]'
    open(f'smv/out/ocr/{e}.txt', 'w', encoding='utf-8').write(txt)
    low = txt.lower()
    res.append({'expediente': e, 'empresa': h['empresa'], 'fecha': h['fecha_presentacion'], 'descripcion': h['descripcion'], 'chars': len(txt),
                **{k: len(re.findall(p, low)) for k, p in PAT.items()}})
    print(e, len(txt), flush=True)
with open('smv/out/ocr_resultados.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(res[0].keys())); w.writeheader(); w.writerows(res)
# lista de emisores con retiradas
URL = json.load(open('smv/config.json'))['url']
s0 = BeautifulSoup(S.get(URL, timeout=90).text, 'lxml')
f = {i['name']: i.get('value', '') for i in s0.find_all('input', {'type': 'hidden'}) if i.get('name')}
f.update({'__EVENTTARGET': 'ctl00$MainContent$cbxRetiradas', 'ctl00$MainContent$cbxRetiradas': 'on', 'ctl00$MainContent$cboTipoEmpresa': '000',
          'ctl00$MainContent$cboSector': '-1', 'ctl00$MainContent$cboDenominacionSocial': '-2', 'ctl00$MainContent$Tipo': 'HI', 'ctl00$MainContent$cboTipoHechos': '%'})
r = S.post(URL, data=f, timeout=120); open('smv/out/recon/hi_retiradas.html', 'w', encoding='utf-8').write(r.text)
s1 = BeautifulSoup(r.text, 'lxml'); sel = s1.find('select', {'name': 'ctl00$MainContent$cboDenominacionSocial'})
opts = [(o.get('value'), o.get_text(strip=True)) for o in sel.find_all('option')] if sel else []
json.dump(opts, open('smv/out/emisores_con_retiradas.json', 'w'), ensure_ascii=False, indent=0)
print('emisores', len(opts))
# reconocimiento de gob.pe
for k, u in {'nl1': 'https://www.gob.pe/institucion/smv/normas-legales',
             'nl_term': 'https://www.gob.pe/institucion/smv/normas-legales?term=hechos+de+importancia',
             'nl_s2': 'https://www.gob.pe/institucion/smv/normas-legales?sheet=2',
             'busq': 'https://www.gob.pe/busquedas?contenido[]=normas&institucion[]=smv&term=hechos%20de%20importancia',
             'res036': 'https://cdn.www.gob.pe/uploads/document/file/8208014/6860840-rsascm-036-cosapi.pdf'}.items():
    try:
        r = S.get(u, timeout=90); ext = 'pdf' if r.content[:4] == b'%PDF' else 'html'
        open(f'smv/out/recon/{k}.{ext}', 'wb').write(r.content); print(k, r.status_code, len(r.content))
    except Exception as ex: print(k, ex)
subprocess.run(['pdftotext', '-layout', 'smv/out/recon/res036.pdf', 'smv/out/recon/res036.txt'])
