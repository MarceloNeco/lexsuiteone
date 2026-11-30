# Prompt para a Produto: página inicial nova (protótipo 4 aprovado pelo dono, 30/Nov/2026)

Copie o bloco abaixo e cole na conversa da Produto.

---

Produto, o dono aprovou o protótipo 4 da página inicial ("pode levar", 30/Nov). Aplique na página de verdade, sem publicar.

1. git pull; leia `documentacao/prototipos/landing-2026-11/LEIA-ME.md` e o gerador `montar_v4.py` (ele parte do `docs/index.html` publicado e lista, em ordem, cada mudança; o resultado está em `prototipo-v4.html`). Leve as mesmas mudanças para `paginas/index.html` (o modelo, com `{{marca.*}}`) e gere `docs/` com `python ferramentas/marca.py`; nunca edite `docs/index.html` à mão.
2. O que muda (cores exatas de hoje; nada de fonte, imagem ou script de fora):
   a) Capa: o radar no mesmo lugar e tamanho da `img/capa.webp` de hoje (centro a 152 px da direita e 170 px do topo; no celular, 40 e 90 px, em 55 %), desenhado em SVG para só o feixe girar (10 s, linear); 7 anéis, traços retos assimétricos e pontos; os pontos dentro do radar (incluindo os 4 novos do protótipo 4) acendem quando o feixe passa; brilho dourado no canto superior direito; quem pede menos movimento vê o feixe parado. Pode tirar `capa.webp`/`capa-celular.webp` do CSS (guarde os arquivos).
   b) "Como funciona": o MESMO carrossel de hoje, com a aproximação da imagem a cada troca (scale 1.09 → 1 e blur 5 → 0 px, 1300 ms, `cubic-bezier(0.23, 1, 0.32, 1)`).
   c) "Onde roda" numa faixa cinza (`--papel-2`) de largura inteira.
   d) "Frentes" com quatro colunas (duas no tablet, uma no celular). Trabalhista: "Novos processos nos 24 TRTs, com consultas automáticas no DJEN, DataJud e na base de CNPJ da Receita Federal." Nova: **Analytics**, "Jurisprudência predominante, padrões e estatísticas de decisões, prazos e valores por juízo, como insumo para defesas mais assertivas.", selo "em preparação". EN no `montar_v4.py`.
   e) "Segurança e privacidade" numa faixa azul-noite de largura inteira, texto branco, marcadores dourados, subtítulo "Os dados do escritório ficam com o escritório." e a balança em traço fino (8 % de opacidade). Textos s1 a s6 como estão.
   f) "Instalar em quatro passos": subtítulo "Uns minutos no computador com Windows; a primeira leitura começa em seguida.", números ligados por uma linha que se desenha uma vez, e embaixo SÓ "Baixar o RADAR JUDICIAL" e "Ler o manual" (sai o link "Arquivos do programa…", que repetia o download; tire também a referência a `data-t="completo"` no script).
   g) Rodapé azul-noite com o martelo em traço fino.
   h) Botões com resposta ao toque (`scale(.97)`); faixas sem barra de rolagem lateral no celular (o protótipo resolveu com `body { overflow-x: clip }`, `section.dagua { overflow-x: clip }` e `.faixa-noite { overflow: clip }`).
3. Textos novos também em EN (estão no `montar_v4.py`). Confira a página em PT e EN, a 1920, 1440 e 390 px, e com movimento reduzido.
4. Definition of done numa folha `documentacao/dod/site-2026-11-30.md` (modelo `documentacao/dod/LEIA-ME.md`): site, manual (nada a mudar?), e-mail de boas-vindas (cita o site? nada a mudar?), termos (não mudam: "Analytics" está "em preparação" e não promete dado novo), RootifyONE/ArchONE/EaglePlanONE (roadmap: frente Analytics anunciada como em preparação), segurança (nenhum pedido externo novo), qualidade (teste que a página não pede nada de fora e que o `marca.py --conferir` passa).
5. Faça tudo na sua branch `claude/lexsuiteone-judicial-product-22f871` (a `main` publica o site na hora). Anote no quadro "site novo pronto para publicar" com o commit e pare. A Operação revisa e só leva à `main` com o "pode publicar o site" do dono.
6. No fim, me diga em até 5 linhas o que mudou e o que eu confiro no navegador.
