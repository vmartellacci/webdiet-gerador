#!/usr/bin/env python3
"""render_post.py — renderiza post (1080x1350) ou story (1080x1920) WebDiet, ou carrossel completo.

Exemplos:
  python3 render_post.py --foto foto.jpg --headline "Treino de força *preserva* músculo" --sub "Em 40 semanas de tirzepatida" \
        --tag "Estudo 2026" --layout cartao --swatch grafite --formato post --out saida/
  python3 render_post.py --foto foto.jpg --spec spec.json --out saida/        # carrossel (capa + slides)
  python3 render_post.py --foto foto.jpg --spec spec.json --layout sobre --formato story --out saida/

Não altera o Texto no Traço (/workspace/texto-no-traco): usa o renderizador próprio gerador.js,
o mesmo da página web (index.html), com o tema WebDiet (Fraunces + DM Sans, grafite/lima/verde/claro, símbolo e @webdiet.com.br).
"""
import argparse, base64, json, mimetypes, os, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = os.environ.get('CHROME_BIN', '/usr/bin/google-chrome')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--foto', help='imagem de fundo (jpg/png). Sem foto: capa tipográfica.')
    ap.add_argument('--headline', help='manchete; *palavra* = ênfase; | = quebra de linha')
    ap.add_argument('--sub', help='subtítulo de uma linha (opcional)')
    ap.add_argument('--tag', help='etiqueta em pílula (ex.: "Estudo 2026")')
    ap.add_argument('--spec', help='JSON com capa + slides (carrossel); ver specs/exemplo-spec.json')
    ap.add_argument('--layout', choices=['cartao', 'sobre', 'faixa', 'tipografico'], default=None)
    ap.add_argument('--swatch', choices=['grafite', 'lima', 'verde', 'claro'], default=None)
    ap.add_argument('--formato', choices=['post', 'story', 'ambos'], default=None)
    ap.add_argument('--texto', choices=['auto', 'claro', 'escuro'], default=None, help='cor do texto na capa "sobre" (auto escolhe pelo contraste)')
    ap.add_argument('--posicao', choices=['base', 'topo'], default=None, help='força o bloco de texto (padrão: automático)')
    ap.add_argument('--ajuste-y', type=float, default=None, help='ajuste fino vertical em %% da altura (+ desce)')
    ap.add_argument('--credito', help='linha de crédito da foto (vai na lâmina de fonte; --credito-na-arte também na imagem)')
    ap.add_argument('--credito-na-arte', action='store_true')
    ap.add_argument('--handle', default='@webdiet.com.br')
    ap.add_argument('--out', default='saida', help='pasta de saída')
    ap.add_argument('--prefixo', default=None)
    ap.add_argument('--info', action='store_true', help='imprime JSON com decisões de posicionamento e cor')
    a = ap.parse_args()

    spec = {}
    if a.spec: spec = json.load(open(a.spec, encoding='utf-8'))
    spec.setdefault('capa', {})
    for k, v in (('headline', a.headline), ('sub', a.sub), ('tag', a.tag)):
        if v is not None: spec['capa'][k] = v
    if not spec['capa'].get('headline'): ap.error('falta --headline (ou capa.headline no --spec)')
    spec['layout'] = a.layout or spec.get('layout') or 'cartao'
    spec['swatch'] = a.swatch or spec.get('swatch') or 'grafite'
    spec['textoModo'] = a.texto or spec.get('textoModo') or 'auto'
    if a.posicao: spec['posicao'] = a.posicao
    if a.ajuste_y is not None: spec['ajusteY'] = a.ajuste_y
    if a.credito: spec['credito'] = a.credito
    if a.credito_na_arte: spec['creditoNaArte'] = True
    spec['handle'] = a.handle
    fmt = a.formato or spec.get('formato') or 'post'
    formatos = ['post', 'story'] if fmt == 'ambos' else [fmt]
    os.makedirs(a.out, exist_ok=True)
    b64 = mime = None
    if a.foto:
        mime = mimetypes.guess_type(a.foto)[0] or 'image/jpeg'
        b64 = base64.b64encode(open(a.foto, 'rb').read()).decode()

    results, errs = [], []
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=CHROME, headless=True, args=['--no-sandbox'])
        page = br.new_page(viewport={'width': 900, 'height': 900})
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto('file://' + os.path.join(HERE, 'render.html')); page.wait_for_function('window.WD')
        for f in formatos:
            s = dict(spec, formato=f)
            res = page.evaluate("""async ([spec, b64, mime]) => {
              let img = null; if (b64) img = await WD.loadImage('data:' + mime + ';base64,' + b64);
              const out = await WD.renderAll(spec, img);
              return {fonts: document.fonts.check('700 40px "Fraunces"') && document.fonts.check('500 30px "DM Sans"'),
                      slides: out.map(o => ({png: o.canvas.toDataURL('image/png').split(',')[1], info: o.info, w: o.canvas.width, h: o.canvas.height}))};
            }""", [s, b64, mime])
            if not res['fonts']: print('AVISO: Fraunces/DM Sans não carregaram (sem rede?) — a arte usa fonte reserva', file=sys.stderr)
            n = len(res['slides'])
            for i, sl in enumerate(res['slides']):
                if n == 1: name = f"{a.prefixo or 'post'}-{spec['layout']}-{spec['swatch']}-{f}.png"
                else: name = f"{a.prefixo or 'slide'}-{i+1:02d}-{f}.png"
                p = os.path.join(a.out, name); open(p, 'wb').write(base64.b64decode(sl['png']))
                results.append({'arquivo': p, 'tamanho': [sl['w'], sl['h']], 'decisoes': sl['info']})
                print(p, f"{sl['w']}x{sl['h']}")
        br.close()
    if errs: print('ERROS JS:', errs, file=sys.stderr)
    if a.info: print(json.dumps(results, ensure_ascii=False, indent=1))
    json.dump(results, open(os.path.join(a.out, '_decisoes.json'), 'w'), ensure_ascii=False, indent=1)

if __name__ == '__main__':
    main()
