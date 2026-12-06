#!/usr/bin/env python3
"""buscar_fotos.py — busca fotos de licença livre (sem chave de API) e monta uma folha numerada para escolha.

  python3 buscar_fotos.py "strength training woman gym" --n 8 --out fotos/treino-forca
  python3 buscar_fotos.py "healthy food bowl|nutrition meal prep" --n 8          # várias consultas separadas por |

Fontes: Openverse (license_type=commercial, mature=false) + Wikimedia Commons (somente CC0/PD/CC BY/CC BY-SA).
Opcional, se houver chave no ambiente: UNSPLASH_ACCESS_KEY, PEXELS_API_KEY.
Exclui licenças NC e ND (a arte recorta e põe texto por cima). CC BY-SA entra com aviso (adaptação segue a mesma licença).
Saída em --out: NN_slug.jpg, fotos.json (fonte, autor, licença, atribuição) e opcoes.jpg (folha numerada para o celular).
Dica: consultas em inglês rendem muito mais; use palavras de cena ("woman lifting dumbbells window light").
"""
import argparse, concurrent.futures as cf, html, io, json, os, re, sys, unicodedata
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

UA = {'User-Agent': 'webdiet-gerador/1.0 (Victor Martellacci; uso editorial WebDiet)'}
BAD = re.compile(r'diagram|flow ?chart|chart|graph|table|figure|fig\\.|logo|map|screenshot|forest plot|characteristics|assessment|quality|svg|infographic|poster|scheme|study|trial|review|analysis', re.I)
GOOD = ('cc0', 'pdm', 'by', 'pexels', 'unsplash', 'pixabay')

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:40] or 'foto'

def strip_html(s):
    return html.unescape(re.sub(r'<[^>]+>', '', s or '')).strip()

def lic_ok(code):
    c = (code or '').lower()
    return not (('nc' in c.split('-')) or ('nd' in c.split('-')) or c.endswith('nc') or c.endswith('nd'))

def cand(**k):
    base = dict(fonte='', id='', titulo='', autor='', licenca='', licenca_versao='', licenca_url='', landing='', url='', thumb='', w=0, h=0, atribuicao='', exige_atribuicao=True, aviso='')
    base.update(k); return base

# ------------------------------------------------------------------ fontes
def openverse(q, tall, n):
    out = []
    for page in (1, 2):  # anônimo: page_size máx. 20 (acima disso a API responde 401)
        params = dict(q=q, license_type='commercial', mature='false', page_size=20, page=page)
        if not tall: params['category'] = 'photograph'
        if tall: params['aspect_ratio'] = 'tall'
        try:
            r = requests.get('https://api.openverse.org/v1/images/', params=params, headers=UA, timeout=25)
            if r.status_code != 200:
                print(f'  openverse HTTP {r.status_code}', file=sys.stderr); break
            js = r.json()
            if not js.get('results'): break
            for x in js.get('results', []):
                lic = x.get('license') or ''
                if not lic_ok(lic): continue
                ver = x.get('license_version') or ''
                out.append(cand(fonte='openverse/' + (x.get('source') or ''), id=x['id'], titulo=x.get('title') or '', autor=x.get('creator') or '',
                                licenca=('CC ' + lic.upper() + (' ' + ver if ver else '')) if lic not in ('cc0', 'pdm') else lic.upper(),
                                licenca_url=x.get('license_url') or '', landing=x.get('foreign_landing_url') or '', url=x.get('url') or '', thumb=x.get('thumbnail') or '',
                                w=x.get('width') or 0, h=x.get('height') or 0, atribuicao=x.get('attribution') or '',
                                exige_atribuicao=lic not in ('cc0', 'pdm'), aviso='CC BY-SA: adaptação deve seguir a mesma licença' if lic.endswith('sa') else ''))
        except Exception as e:
            print('  openverse falhou:', e, file=sys.stderr); break
    return out

def commons(q, tall, n):
    out = []
    params = dict(action='query', generator='search', gsrsearch=f'filetype:bitmap {q}', gsrnamespace=6, gsrlimit=min(50, n * 5), prop='imageinfo',
                  iiprop='url|size|extmetadata|mime', iiurlwidth=1600, format='json', origin='*')
    try:
        r = requests.get('https://commons.wikimedia.org/w/api.php', params=params, headers=UA, timeout=25)
        pages = (r.json().get('query') or {}).get('pages') or {}
        for p in pages.values():
            ii = (p.get('imageinfo') or [{}])[0]; em = ii.get('extmetadata') or {}
            if ii.get('mime') != 'image/jpeg': continue
            if BAD.search(p.get('title', '')): continue
            lic = (em.get('LicenseShortName') or {}).get('value', '')
            l = lic.lower()
            if not (l.startswith('cc0') or 'public domain' in l or l.startswith('pd') or l.startswith('cc by')): continue
            if '-nc' in l or '-nd' in l or ' nc' in l or ' nd' in l: continue
            artist = strip_html((em.get('Artist') or {}).get('value', '')) or 'autor não informado'
            title = strip_html((em.get('ObjectName') or {}).get('value', '')) or p.get('title', '').replace('File:', '')
            page = ii.get('descriptionurl') or ''
            sa = 'sa' in l.split()
            out.append(cand(fonte='commons', id=str(p.get('pageid')), titulo=title, autor=artist, licenca=lic, licenca_url=(em.get('LicenseUrl') or {}).get('value', ''),
                            landing=page, url=ii.get('thumburl') or ii.get('url') or '', thumb=ii.get('thumburl') or '', w=ii.get('thumbwidth') or ii.get('width') or 0, h=ii.get('thumbheight') or ii.get('height') or 0,
                            atribuicao=f'"{title}" por {artist}, {lic}, via Wikimedia Commons ({page})', exige_atribuicao=not (l.startswith('cc0') or 'public domain' in l or l.startswith('pd')),
                            aviso='CC BY-SA: adaptação deve seguir a mesma licença' if sa else ''))
    except Exception as e:
        print('  commons falhou:', e, file=sys.stderr)
    return out

def unsplash(q, tall, n):
    key = os.environ.get('UNSPLASH_ACCESS_KEY'); out = []
    if not key: return out
    try:
        r = requests.get('https://api.unsplash.com/search/photos', params=dict(query=q, per_page=min(30, n * 3), orientation='portrait' if tall else 'landscape', content_filter='high'), headers=dict(UA, Authorization='Client-ID ' + key), timeout=25)
        for x in r.json().get('results', []):
            u = x['urls']; au = x['user']['name']
            out.append(cand(fonte='unsplash', id=x['id'], titulo=x.get('description') or x.get('alt_description') or '', autor=au, licenca='Unsplash License', licenca_url='https://unsplash.com/license',
                            landing=x['links']['html'], url=u['raw'] + '&w=2000&q=85&fm=jpg', thumb=u['small'], w=x['width'], h=x['height'], atribuicao=f'Foto de {au} no Unsplash', exige_atribuicao=False))
    except Exception as e: print('  unsplash falhou:', e, file=sys.stderr)
    return out

def pexels(q, tall, n):
    key = os.environ.get('PEXELS_API_KEY'); out = []
    if not key: return out
    try:
        r = requests.get('https://api.pexels.com/v1/search', params=dict(query=q, per_page=min(40, n * 3), orientation='portrait' if tall else 'landscape'), headers=dict(UA, Authorization=key), timeout=25)
        for x in r.json().get('photos', []):
            out.append(cand(fonte='pexels', id=str(x['id']), titulo=x.get('alt') or '', autor=x['photographer'], licenca='Pexels License', licenca_url='https://www.pexels.com/license/',
                            landing=x['url'], url=x['src']['large2x'], thumb=x['src']['medium'], w=x['width'], h=x['height'], atribuicao=f"Foto de {x['photographer']} no Pexels", exige_atribuicao=False))
    except Exception as e: print('  pexels falhou:', e, file=sys.stderr)
    return out

# ------------------------------------------------------------------ pontuação
def clean_score(im):
    """0..1 — quanto da foto tem 'espaço limpo' (pouca borda/detalhe) em uma faixa superior ou inferior onde o texto pode entrar."""
    g = np.asarray(im.convert('L').resize((48, 60)), dtype=np.float32)
    gx = np.abs(np.diff(g, axis=1))[:-1]; gy = np.abs(np.diff(g, axis=0))[:, :-1]
    e = np.clip((gx + gy) / 40.0, 0, 1)
    top, bot = e[:int(e.shape[0] * 0.4)].mean(), e[int(e.shape[0] * 0.6):].mean()
    return float(1 - min(top, bot) * 1.6) if min(top, bot) < 0.62 else 0.0

def download(c, dest):
    try:
        r = requests.get(c['url'], headers=UA, timeout=40)
        if r.status_code != 200 or len(r.content) < 20000: return None
        im = Image.open(io.BytesIO(r.content)); im.load(); im = im.convert('RGB')
        if max(im.size) > 2600: im.thumbnail((2600, 2600), Image.LANCZOS)
        im.save(dest, quality=92)
        return im
    except Exception:
        return None

def photo_like(im):
    g = np.asarray(im.convert('L').resize((128, 128)), dtype=np.uint8); h = np.bincount(g.ravel(), minlength=256) / g.size; h = h[h > 0]
    return float(-(h * np.log2(h)).sum()) > 5.2

def score(c, im):
    w, h = im.size; asp = w / h
    a = 1.0 if 0.72 <= asp <= 0.85 else (0.85 if 0.85 < asp <= 1.05 else (0.6 if asp < 0.72 else (0.35 if asp <= 1.4 else 0.15)))
    res = min(1.0, w / 1080) ** 1.5 * (1.0 if h >= 1350 or w >= 1080 else 0.8)
    cl = clean_score(im)
    lic = 0.1 if c['licenca'].lower().startswith(('cc0', 'public', 'pdm', 'unsplash', 'pexels', 'cc by 4', 'cc by 3', 'cc by 2')) and 'sa' not in c['licenca'].lower().split() else 0.0
    return round(0.30 * a + 0.28 * res + 0.32 * cl + lic, 3), round(cl, 2)

# ------------------------------------------------------------------ folha de contato
def font(sz, bold=True):
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()

def contact_sheet(items, path, cols=3, tw=360, th=450):
    rows = (len(items) + cols - 1) // cols; cap = 54; pad = 8
    sheet = Image.new('RGB', (cols * (tw + pad) + pad, rows * (th + cap + pad) + pad), '#1E2423'); d = ImageDraw.Draw(sheet)
    for i, it in enumerate(items):
        x = pad + (i % cols) * (tw + pad); y = pad + (i // cols) * (th + cap + pad)
        im = Image.open(it['arquivo']).convert('RGB'); k = max(tw / im.width, th / im.height); im = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.LANCZOS)
        l, t = (im.width - tw) // 2, (im.height - th) // 2; sheet.paste(im.crop((l, t, l + tw, t + th)), (x, y))
        d.ellipse((x + 10, y + 10, x + 66, y + 66), fill='#DBE826'); f = font(34); s = str(it['n']); bb = d.textbbox((0, 0), s, font=f)
        d.text((x + 38 - (bb[2] - bb[0]) / 2 - bb[0], y + 38 - (bb[3] - bb[1]) / 2 - bb[1]), s, fill='#1E2423', font=f)
        lic = it['licenca'][:22]; au = (it['autor'] or '?')[:26]
        d.text((x + 2, y + th + 6), f"{au}", fill='#F2EFEF', font=font(17)); d.text((x + 2, y + th + 28), f"{lic} · {it['largura']}×{it['altura']}" + (' ⚠' if it['aviso'] or it['largura'] < 1080 else ''), fill='#B9BDBA', font=font(15, False))
    sheet.save(path, quality=88); return sheet.size

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('query'); ap.add_argument('--n', type=int, default=8); ap.add_argument('--out', default=None)
    ap.add_argument('--min-w', type=int, default=1080, help='largura mínima desejada (abaixo disso entra com aviso)')
    ap.add_argument('--qualquer-orientacao', action='store_true', help='não priorizar retrato')
    ap.add_argument('--so-alta', action='store_true', help='descartar fotos com largura abaixo de --min-w')
    a = ap.parse_args()
    queries = [q.strip() for q in a.query.split('|') if q.strip()]
    out = a.out or os.path.join('fotos', slug(queries[0])); os.makedirs(out, exist_ok=True)
    allc = []
    with cf.ThreadPoolExecutor(8) as ex:
        futs = []
        for q in queries:
            for tall in ([True, False] if not a.qualquer_orientacao else [False]):
                for fn in (openverse, commons, unsplash, pexels): futs.append(ex.submit(fn, q, tall, a.n))
        for f in futs: allc += f.result()
    seen, uniq = set(), []
    for c in allc:
        k = c['url'].split('?')[0] or c['id']
        k2 = (re.sub(r'\W+', '', c['titulo'].lower())[:40], c['autor'], c['w'], c['h'])
        if not c['url'] or k in seen or k2 in seen: continue
        seen.add(k); seen.add(k2); uniq.append(c)
    print(f'{len(uniq)} candidatos únicos (de {len(allc)}); baixando e pontuando…')
    # pré-filtro por tamanho declarado
    pre = [c for c in uniq if (c['w'] == 0 or c['w'] >= (a.min_w if a.so_alta else 600))]
    pre.sort(key=lambda c: (-(c['w'] >= a.min_w), -(c['h'] > c['w']), -c['w']))
    pre = pre[:max(a.n * 4, 24)]
    pre = pre[:max(a.n * 5, 30)]
    tmp = os.path.join(out, '_tmp'); os.makedirs(tmp, exist_ok=True); done = []
    def work(ic):
        i, c = ic; p = os.path.join(tmp, f'{i:03d}.jpg'); im = download(c, p)
        if im is None: return None
        if a.so_alta and im.width < a.min_w: return None
        if not photo_like(im): return None
        s, cl = score(c, im); c = dict(c, w=im.width, h=im.height, pont=s, limpeza=cl, _tmp=p); return c
    with cf.ThreadPoolExecutor(8) as ex: done = [r for r in ex.map(work, enumerate(pre)) if r]
    done.sort(key=lambda c: -c['pont']); done = done[:a.n]
    items = []
    for n, c in enumerate(done, 1):
        fn = os.path.join(out, f"{n:02d}_{slug(c['titulo'] or c['autor'])}.jpg"); os.replace(c['_tmp'], fn)
        aviso = c['aviso']
        if c['w'] < a.min_w: aviso = (aviso + '; ' if aviso else '') + f"largura {c['w']}px < {a.min_w}px (será ampliada)"
        items.append(dict(n=n, arquivo=os.path.abspath(fn), titulo=c['titulo'], autor=c['autor'], licenca=c['licenca'], licenca_url=c['licenca_url'], fonte=c['fonte'],
                          url_origem=c['landing'], url_download=c['url'], largura=c['w'], altura=c['h'], pontuacao=c['pont'], limpeza=c['limpeza'] if 'limpeza' in c else c.get('limpeza'),
                          atribuicao=c['atribuicao'], exige_atribuicao=c['exige_atribuicao'], aviso=aviso))
    for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    if not items: print('Nenhuma foto utilizável — tente outra consulta (em inglês) ou --qualquer-orientacao.'); sys.exit(2)
    json.dump(dict(consulta=a.query, data='06/12/2026', itens=items), open(os.path.join(out, 'fotos.json'), 'w'), ensure_ascii=False, indent=1)
    sz = contact_sheet(items, os.path.join(out, 'opcoes.jpg'))
    print(f'\n{len(items)} opções em {out}/  (folha: opcoes.jpg {sz[0]}x{sz[1]})')
    for it in items: print(f"  {it['n']:>2}. {it['largura']}x{it['altura']} {it['licenca']:<14} {it['fonte']:<22} {it['autor'][:28]:<28} {it['titulo'][:40]}" + (f"  ⚠ {it['aviso']}" if it['aviso'] else ''))

if __name__ == '__main__':
    main()
