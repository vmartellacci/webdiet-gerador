#!/usr/bin/env python3
"""Baixa a(s) foto(s) de um post público do Instagram, em alta resolução.

  python3 baixar_instagram.py https://www.instagram.com/p/XXXX/ [--out pasta]

⚠ MÉTODO NÃO OFICIAL (terceiros): usa o redirecionamento /media/?size=l e, se possível,
o JSON que a página expõe para buscadores. Pode parar de funcionar a qualquer momento.
⚠ DIREITOS: a foto pertence a quem postou. Só use com autorização do autor ou como
inspiração privada. Para publicar, prefira `buscar_fotos.py` (licenças abertas).
Grava foto.jpg (a melhor), foto_N.jpg (carrossel) e _origem.json (autor, link, aviso).
"""
import argparse, json, os, re, sys, html
import requests

BOT = {'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'}
WEB = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}


def shortcode(url):
    m = re.search(r'instagram\.com/(?:[\w.]+/)?(?:p|reel|tv)/([\w-]+)', url)
    if not m: sys.exit('URL não parece um post do Instagram (/p/CODIGO/).')
    return m.group(1)


def melhores_urls(code):
    """Maior candidato por imagem exposto no JSON da página (vista de buscador)."""
    try:
        r = requests.get(f'https://www.instagram.com/p/{code}/', headers=BOT, timeout=30)
        txt = r.text.replace('\\/', '/').replace('\\u0026', '&')
    except Exception:
        return [], ''
    autor = ''
    m = re.search(r'"username":"([\w.]+)"', txt)
    if m: autor = m.group(1)
    cands = re.findall(r'"url":"(https://[^"]+?(?:cdninstagram|fbcdn)[^"]+?)","width":(\d+),"height":(\d+)', txt)
    best = {}
    for u, w, h in cands:
        base = re.sub(r'[?].*', '', u.split('/')[-1])
        if int(w) * int(h) > best.get(base, (0, ''))[0]: best[base] = (int(w) * int(h), html.unescape(u))
    return [v[1] for v in sorted(best.values(), reverse=True)], autor


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('url'); ap.add_argument('--out', default='.')
    a = ap.parse_args()
    code = shortcode(a.url); os.makedirs(a.out, exist_ok=True)
    print('⚠ Foto de terceiros: confirme que você tem permissão antes de publicar.', file=sys.stderr)
    urls, autor = melhores_urls(code)
    fontes = []
    for u in urls[:1]: fontes.append(('json da página', u))
    fontes.append(('media/?size=l', f'https://www.instagram.com/p/{code}/media/?size=l'))
    saved = None
    for nome, u in fontes:
        try:
            r = requests.get(u, headers=WEB, timeout=40, allow_redirects=True)
            if r.status_code == 200 and r.headers.get('content-type', '').startswith('image') and len(r.content) > 5000:
                dest = os.path.join(a.out, 'foto.jpg'); open(dest, 'wb').write(r.content)
                saved = (nome, dest); break
        except Exception as e:
            print('  falhou', nome, e, file=sys.stderr)
    if not saved: sys.exit('Não consegui baixar (post privado, removido ou bloqueio do Instagram).')
    try:
        from PIL import Image
        w, h = Image.open(saved[1]).size
    except Exception:
        w = h = 0
    meta = dict(url=a.url, shortcode=code, autor=('@' + autor) if autor else '', metodo=saved[0], arquivo=saved[1], largura=w, altura=h,
                aviso='Foto de terceiros. Direitos do autor. Só publicar com autorização.')
    json.dump(meta, open(os.path.join(a.out, '_origem.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'ok: {saved[1]} ({w}x{h}) via {saved[0]}')

if __name__ == '__main__': main()
