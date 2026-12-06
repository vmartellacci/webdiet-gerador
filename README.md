# WebDiet · Gerador de posts (v1.0)

Foto + tema → capa e carrossel em PNG (1080×1350, ou story 1080×1920), no estilo editorial "ofit"
(capa com degradê e pílula, miolo em papel claro com cartão de foto, régua "Arraste para o lado") e identidade WebDiet
(Fraunces + DM Sans, grafite/lima/verde/claro, símbolo e @webdiet.com.br).

> **v1.4: a página agora vive no app unificado WebDiet posts** (Texto no Traço + Post com cartão + Carrossel científico): https://vmartellacci.github.io/texto-no-traco/ · código: https://github.com/vmartellacci/texto-no-traco. Este repositório fica só com as ferramentas de linha de comando (`render_post.py`, `buscar_fotos.py`, `baixar_instagram.py`) e o renderizador `gerador.js`; a página `index.html` aqui não é mais mantida.

**Código deste repositório:** https://github.com/vmartellacci/webdiet-gerador

## Rodando por tema novo
1. **Estudo** (feito no chat): ≤ ~6 meses, aberto na fonte real (revista/PubMed/DOI), desenho sólido, número nunca inventado, limitações anotadas.
2. **Fotos:** `python3 buscar_fotos.py "woman lifting weights gym|strength training" --n 9 --out fotos/tema` → `opcoes.jpg` numerado + `fotos.json` (licença, autor, link). Escolha o número.
   Só CC0/PD/CC BY/CC BY-SA (sem NC/ND). Fontes: Openverse, Wikimedia Commons (+ Unsplash/Pexels se `UNSPLASH_KEY`/`PEXELS_KEY`).
3. **Spec do carrossel:** copie `specs/exemplo-spec.json` e troque o texto (tipos de slide: `texto`, `dado`, `lista`, `fonte`).
4. **Render:** `python3 render_post.py --foto foto.jpg --spec spec.json --out saida/` (`--formato story|ambos`, `--layout sobre|cartao|faixa|tipografico`, `--swatch`, `--texto claro|escuro`, `--posicao base|topo`, `--ajuste-y`).
   Post único sem spec: `--headline "Texto com *ênfase*" --sub ... --tag ...`. `python3 folha.py saida/` gera a folha de contato.
5. **Legenda:** `templates/legenda.md`. Revisão humana antes de postar.

Foto do Instagram (terceiros, sem garantia, só com autorização do autor): `python3 baixar_instagram.py <url-do-post> --out pasta/`.

## Como a colocação e o contraste funcionam
- Mapa de saliência da foto (distância ao fundo + contraste local + gradiente + viés ao centro) acha onde está o assunto.
- **sobre:** o bloco de texto vai embaixo; se a massa de saliência ali for bem maior que em cima, vai para o topo. Degradê ancorado no bloco.
  Se a zona de texto for clara e lisa, troca para texto escuro com marca-texto lima. A cor de ênfase cai para chip lima quando o contraste fica < 3:1.
- **cartão:** busca a posição (esquerda/centro/direita × altura) com menos saliência sob o cartão.
- Rodapé e logo escolhem claro/escuro pela luminância da região. `_decisoes.json` registra o que foi decidido e o porquê.
- Fraunces é de eixo óptico: textos grandes são desenhados a ≤34 px e escalados, para manter o desenho de display.

## Limites
- Busca no navegador: Openverse e Wikimedia (têm CORS). Algumas fotos de terceiros bloqueiam o carregamento; nesse caso baixe e envie.
- Resolução: fotos < 1080 px de largura saem ampliadas (aviso).
- Crédito: licenças BY/BY-SA exigem crédito; ele vai na lâmina de fonte (e na capa, se marcado). BY-SA: adaptação segue a mesma licença.
- Número e texto do slide vêm de você: o gerador não confere dado de estudo.

## Arquivos
`index.html` (página) · `gerador.js` (renderizador único, usado pela página e pela CLI) · `render_post.py` · `buscar_fotos.py` · `baixar_instagram.py` · `folha.py` · `specs/` · `templates/legenda.md`
