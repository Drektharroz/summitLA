# Fase 3e: resoluciones publicadas en formato Word en la sección de normas legales de la SMV
import requests, json, os, re, csv, time, zipfile, io
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
os.makedirs('smv/out/sanciones/txt', exist_ok=True)
L = json.load(open('smv/out/sanciones/listado.json', encoding='utf-8'))
cand = [v for v in L.values() if any(x in ('SASC', 'Superintendente', 'IGCC', 'IGSC') or x.startswith('term:') for x in v['listas']) and not v['pdf'].lower().endswith('.pdf')]
filas = []; log = []
for v in cand:
    try:
        r = S.get(v['pdf'], timeout=120)
        z = zipfile.ZipFile(io.BytesIO(r.content)); xml = z.read('word/document.xml').decode('utf8', 'ignore')
        t = re.sub(r'<[^>]+>', '', re.sub(r'</w:p>', '\n', xml))
    except Exception as ex: log.append([v['pdf'], repr(ex)[:80]]); continue
    low = t.lower()
    hi = len(re.findall(r'hechos? de importancia', low)); san = bool(re.search(r'sancionar|sanciona[r]? a|amonestaci|multa de', low))
    log.append([v['pdf'], hi, int(san)])
    if hi == 0 or not san: continue
    slug = 'docx-' + re.sub(r'[^a-z0-9]+', '-', v['pdf'].split('/')[-2] + '-' + v['pdf'].split('/')[-1].lower())[:80]
    open(f'smv/out/sanciones/txt/{slug}.txt', 'w', encoding='utf-8').write(t)
    sum_ = re.search(r'Sumilla\s*:?(.{0,900}?)(Administrad|Asunto|VISTOS)', t, re.S)
    adm = re.search(r'Administrad[oa]s?\s*:?\s*([^\n]{3,150})', t)
    fec = re.search(r'Lima,\s*(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})', t)
    filas.append({'titulo': v['resumen'][:120], 'fecha_pub': v['fecha'], 'fecha_res': fec.group(1) if fec else '', 'administrado': adm.group(1).strip() if adm else '',
                  'sumilla': re.sub(r'\s+', ' ', sum_.group(1)).strip() if sum_ else v['resumen'][:400], 'menciones_hi': hi,
                  'extemporanea': len(re.findall(r'extempor', low)), 'omision': len(re.findall(r'omisi[oó]n|omiti', low)),
                  'amonestacion': len(re.findall(r'amonestaci', low)), 'multa_uit': '', 'leve': len(re.findall(r'\bleves?\b', low)),
                  'grave': len(re.findall(r'\bgraves?\b', low)), 'muy_grave': len(re.findall(r'muy graves?', low)),
                  'covenant_terms': sum(len(re.findall(p, low)) for p in [r'covenant', r'resguardo', r'dispens', r'obligacionistas', r'bonos']),
                  'pdf': v['pdf'], 'pagina': v['pagina'], 'archivo': slug})
    time.sleep(0.3)
with open('smv/out/sanciones/sanciones_hi_docx.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()) if filas else ['titulo']); w.writeheader(); w.writerows(filas)
json.dump(log, open('smv/out/sanciones/log_docx.json', 'w'), indent=0)
print('docx', len(cand), 'con hi y sancion', len(filas))
