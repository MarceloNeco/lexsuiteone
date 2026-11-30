# Protótipo da página inicial (30/Nov/2026), não publicado

Pedido do dono: repaginar `judicial.solverone.com.br` mantendo os tons (azul-noite, azul pastel, latão), com o radar girando e
elementos jurídicos discretos ao fundo, na linha de design engineering de Emil Kowalski (repositório `emilkowalski/skills`).

- `prototipo.html`: abra no navegador (arquivo único; fonte e imagens embutidas; nenhum pedido externo).
- `modelo.html` + `montar.py`: o que se edita; `python3 montar.py` gera o `prototipo.html`.
- `capa-computador.png`, `capa-celular.png`: como fica a capa.

O que mudou em relação ao site de hoje: capa com o radar girando (o feixe passa pelos pontos e a linha correspondente da amostra
acende); Têmis vendada, balança e martelo em traço fino de latão, quase transparentes; "Como funciona" acompanha a rolagem (a
imagem troca com o passo); passos de instalação com uma linha que se desenha uma vez; uma única coreografia de entrada; curvas
fortes (`cubic-bezier(0.23, 1, 0.32, 1)`); botões que respondem ao toque; quem pede menos movimento vê tudo parado.
Só PT por enquanto. Se aprovado, a Produto leva para `paginas/index.html` (PT e EN) com a Definition of done.

## Protótipo 2 (30/Nov/2026, depois da análise do dono)

- `prototipo-v2.html` (gerado por `montar_v2.py` a partir da página publicada `docs/index.html`; nada do site muda).
- Mantém a página de hoje (capa, textos, carrossel, cores exatas) e aplica só o que o dono pediu:
  - capa: o radar fica no mesmo lugar e tamanho da imagem de hoje (canto superior direito, com a transição para o dourado),
    redesenhado em vetor para só o feixe girar; traços retos assimétricos e pontos; o ponto acende quando o feixe passa;
  - carrossel "Como funciona" igual, com uma aproximação suave da imagem a cada troca de passo;
  - "Onde roda" numa faixa cinza; "Frentes" com a quarta, **Analytics** (em preparação); "Segurança e privacidade" numa
    faixa azul com texto branco e marcadores dourados; "Instalar" com subtítulo, linha que se desenha e botão; rodapé azul.
- Textos novos também em EN (Analytics, subtítulos). Quem pede menos movimento vê o radar parado.

## Protótipo 3 (30/Nov/2026)

- `prototipo-v3.html` (gerado por `montar_v3.py`): o protótipo 2 com os ajustes do dono:
  - Analytics: "Jurisprudência predominante, padrões e estatísticas de decisões, prazos e valores por juízo, como insumo para
    defesas mais assertivas." (EN: "Prevailing case law, patterns and statistics on rulings, timelines and amounts by court, as
    input for more assertive defenses.");
  - Trabalhista: "Novos processos nos 24 TRTs, com consultas automáticas no DJEN, DataJud e na base de CNPJ da Receita Federal.";
  - Instalar: só "Baixar o RADAR JUDICIAL" e "Ler o manual" (sai o link "Arquivos do programa…", que repetia o download).

## Protótipo 4 (30/Nov/2026)

- `prototipo-v4.html` (gerado por `montar_v4.py`): o 3 com mais quatro pontos dentro do radar, sem simetria (um perto do centro,
  dois no meio e um na borda de baixo, na parte que aparece na tela); todos piscam quando o feixe passa. `v4-radar.png`: o canto
  numa tela de 1920 px.
