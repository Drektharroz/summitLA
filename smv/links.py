# Verifica el contenido de las fichas estables de dos informes de clasificación de Cineplex
import requests, json, subprocess
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (investigacion academica)'
U = 'https://www.smv.gob.pe/ConsultasP8/documento.aspx?vidDoc='
out = {}
for k, v in {'class_2021': '{70EBC579-0000-CD1B-8EF3-73C460B8CD69}', 'apoyo_2022': '{B0FDCA84-0000-C410-8E7A-88BADA321755}'}.items():
    r = S.get(U + v, timeout=120)
    open('/tmp/x.pdf', 'wb').write(r.content)
    subprocess.run(['pdftotext', '-l', '2', '/tmp/x.pdf', '/tmp/x.txt'])
    out[k] = {'status': r.status_code, 'bytes': len(r.content), 'pdf': r.content[:4] == b'%PDF', 'texto': open('/tmp/x.txt', errors='ignore').read()[:2500]}
json.dump(out, open('smv/out/links_verif.json', 'w'), ensure_ascii=False, indent=1)
