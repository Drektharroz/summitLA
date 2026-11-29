# Fase 3h: lectura completa de las resoluciones de las 17 sociedades, con nombre único por archivo y OCR de las digitalizadas
import requests, csv, os, re, subprocess, glob, zipfile, io
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
O = 'smv/out/regimen17'; D = O + '/docs2'; os.makedirs(D, exist_ok=True)
r = list(csv.DictReader(open(O + '/normas_17.csv', encoding='utf-8')))
out = []
for x in r:
    if 'CARTISA' in x['resumen'].upper(): continue
    fid = re.search(r'/file/(\d+)/', x['pdf']); fid = fid.group(1) if fid else re.sub(r'\W+', '', x['pdf'])[-20:]
    try: raw = S.get(x['pdf'], timeout=120).content
    except Exception as ex: print('err', ex); continue
    t = ''; modo = ''
    if raw[:2] == b'PK':
        try: t = re.sub(r'<[^>]+>', '', re.sub(r'</w:p>', '\n', zipfile.ZipFile(io.BytesIO(raw)).read('word/document.xml').decode('utf8', 'ignore'))); modo = 'docx'
        except Exception: pass
    elif raw[:4] == b'%PDF':
        open('/tmp/a.pdf', 'wb').write(raw); subprocess.run(['pdftotext', '-layout', '/tmp/a.pdf', '/tmp/a.txt'], timeout=120)
        t = open('/tmp/a.txt', errors='ignore').read(); modo = 'pdf'
        if len(t.strip()) < 300:
            for p in glob.glob('/tmp/ap*'): os.remove(p)
            subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '/tmp/a.pdf', '/tmp/ap'], timeout=600)
            t = ''
            for p in sorted(glob.glob('/tmp/ap*.png')):
                subprocess.run(['tesseract', p, p[:-4], '-l', 'spa'], timeout=300, capture_output=True)
                t += open(p[:-4] + '.txt', errors='ignore').read() if os.path.exists(p[:-4] + '.txt') else ''
            modo = 'ocr'
    elif raw[:4] == b'\xd0\xcf\x11\xe0':
        open('/tmp/a.doc', 'wb').write(raw); p = subprocess.run(['antiword', '/tmp/a.doc'], capture_output=True, timeout=120); t = p.stdout.decode('utf8', 'ignore'); modo = 'doc'
    open(f'{D}/{fid}.txt', 'w', encoding='utf-8').write(t)
    out.append({**{k: x[k] for k in ('sociedades', 'fecha', 'resumen', 'pagina', 'pdf')}, 'id': fid, 'modo': modo, 'chars': len(t)})
    print('doc', x['sociedades'], x['fecha'], modo, len(t), flush=True)
with open(O + '/normas_17_docs2.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
