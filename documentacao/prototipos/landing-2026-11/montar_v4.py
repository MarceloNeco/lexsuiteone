# Protótipo 3 (30/Nov/2026; o 2 com os ajustes do dono): parte da página publicada (docs/index.html) e aplica só o que o dono pediu.
# Gera prototipo-v2.html num arquivo só (fonte e imagens embutidas; nenhum pedido externo). Não mexe no site.
import base64, pathlib, re

aqui = pathlib.Path(__file__).resolve().parent
docs = aqui.parents[2] / "docs"
t = (docs / "index.html").read_text(encoding="utf-8")
b64 = lambda p: base64.b64encode((docs / p).read_bytes()).decode()


def troca(velho, novo, n=1):
    global t
    assert t.count(velho) == n, (t.count(velho), velho[:80])
    t = t.replace(velho, novo)


# ---------- arquivos embutidos ----------
troca('url("fontes/figtree.woff2")', 'url("data:font/woff2;base64,%s")' % b64("fontes/figtree.woff2"))
troca('<img src="favicon.svg" alt="">', '<img src="data:image/svg+xml;base64,%s" alt="">' % b64("favicon.svg"))
for k in range(1, 5):
    troca('data-imagem="img/como-%d.webp"' % k, 'data-imagem="data:image/webp;base64,%s"' % b64("img/como-%d.webp" % k))
troca('<title>', '<title>Protótipo 4 · ')

# ---------- 1. capa: o radar no mesmo lugar, desenhado em vetor, e só o feixe gira ----------
# centro do radar da imagem atual: 152 px da borda direita e 170 px do topo (no celular, 40 e 90, em 55 %)
troca('''  background: url("img/capa.webp") no-repeat 0 0 / 100% 100%; pointer-events: none;''', '''  pointer-events: none;''')
troca('''.capa-fundo { position: absolute; z-index: -2; width: 2000px; height: 1116px; right: -380px; top: -378px;''',
      '''.capa-fundo { position: absolute; z-index: -2; width: 1120px; height: 1120px; right: -408px; top: -390px;''')
troca('''  .capa-fundo { width: 1100px; height: 614px; right: -253px; top: -211px; background-image: url("img/capa-celular.webp"); }''',
      '''  .capa-fundo { right: -520px; top: -470px; transform: scale(.55); }''')

PONTOS = [(-118, -346), (112, -267), (-137, -186), (236, -210), (336, -3), (264, 97), (-384, 122), (-343, 60),
          (-204, 152), (-211, 185), (41, 290), (-26, 339), (211, 261), (402, -128), (-300, -96),
          (-58, 34), (-163, -41), (77, 208), (-118, 270)]  # protótipo 4: mais quatro pontos dentro do radar, sem simetria
# traços retos, assimétricos, de ponto a ponto, esticados para além deles
LIGA = [(0, 2), (0, 1), (1, 3), (3, 4), (4, 5), (5, 12), (12, 10), (10, 11), (8, 10), (7, 8), (6, 9), (2, 7), (3, 13), (14, 2), (1, 5)]


def esticar(a, b, f=.42):
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    return x1 - dx * f, y1 - dy * f, x2 + dx * f, y2 + dy * f


linhas = "".join('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f"/>' % esticar(PONTOS[i], PONTOS[j]) for i, j in LIGA)
aneis = "".join('<circle r="%d"/>' % r for r in (92, 127, 162, 197, 232, 267, 302))
pontos = "".join('<circle class="p" cx="%d" cy="%d" r="3.2"/>' % p for p in PONTOS)
svg = ('<svg viewBox="-560 -560 1120 1120"><defs><radialGradient id="brilho" cx="70%" cy="30%" r="48%">'
       '<stop offset="0" stop-color="#e7c98e" stop-opacity=".42"/><stop offset=".45" stop-color="#d4ab6a" stop-opacity=".12"/>'
       '<stop offset="1" stop-color="#d4ab6a" stop-opacity="0"/></radialGradient></defs>'
       '<rect x="-560" y="-560" width="1120" height="1120" fill="url(#brilho)"/>'
       '<g class="rede">' + linhas + '</g><g class="aneis">' + aneis + '</g><g class="pontos-rede">' + pontos + '</g></svg>')
troca('<div class="capa-fundo" aria-hidden="true"></div>',
      '<div class="capa-fundo" aria-hidden="true">' + svg + '<div class="feixe"></div><div class="lampejos"></div></div>')

CSS = r'''
/* ===== protótipo 2 ===== */
.prototipo { margin: 0; background: var(--latao-fundo); color: var(--latao-texto); text-align: center; padding: 6px 16px;
  font-size: .8125rem; font-weight: 600; border-bottom: 1px solid #e6d3ad; }
:root { --saida: cubic-bezier(0.23, 1, 0.32, 1); --meio: cubic-bezier(0.77, 0, 0.175, 1); --giro: 10s; }
.capa-fundo { -webkit-mask-image: radial-gradient(circle at 50% 50%, #000 52%, transparent 80%); mask-image: radial-gradient(circle at 50% 50%, #000 52%, transparent 80%); }
/* a transição para o dourado no canto superior direito, como na imagem de hoje */
.capa { background: radial-gradient(640px 460px at calc(100% + 40px) -60px, rgba(214,160,72,.42), rgba(212,160,80,.14) 42%, transparent 72%), var(--noite); }
@media (max-width: 860px) { .capa { background: radial-gradient(360px 260px at calc(100% + 20px) -30px, rgba(214,160,72,.38), transparent 72%), var(--noite); } }
.capa-fundo svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.capa-fundo .rede line { stroke: rgba(212,171,106,.42); stroke-width: 1; }
.capa-fundo .aneis circle { fill: none; stroke: rgba(226,198,146,.78); stroke-width: 1.9; }
.capa-fundo .pontos-rede .p { fill: #f0d9a8; filter: drop-shadow(0 0 4px rgba(240,217,168,.9)); }
/* o feixe: cunha que gira devagar (movimento constante = linear) */
.feixe { position: absolute; left: 50%; top: 50%; width: 604px; height: 604px; margin: -302px 0 0 -302px; border-radius: 50%;
  background: conic-gradient(from 0deg, rgba(212,171,106,0) 0deg, rgba(212,171,106,0) 318deg, rgba(212,171,106,.07) 336deg, rgba(231,207,159,.30) 354deg, rgba(246,226,184,.66) 359deg, rgba(255,244,215,.95) 360deg);
  animation: girar var(--giro) linear infinite; will-change: transform; }
@keyframes girar { to { transform: rotate(1turn); } }
/* lampejo: o ponto da rede acende quando o feixe passa por ele */
.lampejos { position: absolute; inset: 0; }
.lampejos i { position: absolute; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; opacity: 0;
  background: radial-gradient(circle, #fff3d6 0 2px, rgba(240,217,168,.55) 3px, transparent 70%);
  animation: lampejo var(--giro) linear infinite; }
.lampejos i::after { content: ""; position: absolute; inset: -9px; border-radius: 50%; border: 1px solid rgba(240,217,168,.75); animation: inherit; animation-name: onda; }
@keyframes lampejo { 0% { opacity: 1; transform: scale(1.6); } 8% { opacity: .9; transform: scale(1); } 40% { opacity: 0; } 100% { opacity: 0; } }
@keyframes onda { 0% { opacity: .9; transform: scale(.4); } 16% { opacity: 0; transform: scale(1.5); } 100% { opacity: 0; } }

/* Como funciona: o carrossel continua; a imagem que entra chega com uma aproximação suave */
.slide-img.com-imagem::after { content: ""; position: absolute; inset: 0; background: inherit; background-size: cover; background-position: center; }
.slide[aria-hidden="false"] .slide-img.com-imagem::after { animation: aproximar 1300ms var(--saida) both; }
@keyframes aproximar { from { transform: scale(1.09); filter: blur(5px); } to { transform: none; filter: none; } }

/* faixas de largura inteira para setorizar a página (o corte lateral passa do <main> para o <body>) */
body { overflow-x: clip; }
.com-marca-dagua main { overflow-x: visible; }
.com-marca-dagua section.dagua { overflow-x: clip; }
.faixa { position: relative; box-shadow: 0 0 0 100vmax var(--faixa); clip-path: inset(0 -100vmax); background: var(--faixa); }
section.faixa, section.faixa + section, section + section.faixa { border-top: 0; }
.faixa-cinza { --faixa: var(--papel-2); }
.faixa-cinza .onde > div:not(.nuvem) { background: var(--papel); }
.faixa-noite { --faixa: var(--noite); color: #d6dbe6; overflow: clip; }
.faixa-noite h2 { color: #fff; }
.sub-h2 { margin: -4px 0 26px; color: var(--tinta-3); max-width: 60ch; }
.faixa-noite .sub-h2 { color: #b8c3d4; }
.faixa-noite .seguranca { list-style: none; padding: 0; color: #d3dbe7; gap: 18px 56px; position: relative; z-index: 1; }
.faixa-noite .seguranca li { position: relative; padding-left: 32px; }
.faixa-noite .seguranca li::before { content: ""; position: absolute; left: 0; top: .32em; width: 17px; height: 17px; border-radius: 50%;
  border: 1px solid var(--latao); background: radial-gradient(circle, var(--latao) 0 3px, transparent 3.5px); }
.faixa-noite .seguranca a { color: var(--latao); }
.traco { position: absolute; pointer-events: none; color: var(--latao); }
.traco path, .traco circle, .traco rect { fill: none; stroke: currentColor; stroke-width: 1.2; stroke-linecap: round; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
.balanca { right: -20px; top: 50%; width: 440px; transform: translateY(-50%); opacity: .08; }
@media (max-width: 860px) { .balanca { width: 260px; right: -40px; top: 70%; } }

/* frentes: quatro */
.frentes { grid-template-columns: repeat(4, minmax(0, 1fr)); }
@media (max-width: 960px) { .frentes { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .frentes { grid-template-columns: 1fr; } }

/* instalar: números ligados por uma linha que se desenha uma vez */
.instalar .passos.quatro { position: relative; }
.instalar .passos li::before { background: var(--papel); border: 1px solid var(--latao); position: relative; z-index: 1; }
.instalar .passos.quatro::after { content: ""; position: absolute; left: 18px; right: 22%; top: 18px; height: 1px; background: var(--latao);
  transform: scaleX(0); transform-origin: left; transition: transform 1100ms var(--meio); }
.instalar .passos.quatro.visto::after { transform: scaleX(1); }
@media (max-width: 960px) { .instalar .passos.quatro::after { display: none; } }
.acoes-instalar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px; margin: 4px 0 14px; }
.botao:active, .botao-sec:active { transform: scale(.97); }
.botao, .botao-sec { transition: transform 160ms var(--saida), background-color 200ms ease, border-color 200ms ease; }

/* rodapé azul */
footer.miolo { max-width: none; padding: 0; background: var(--noite); position: relative; overflow: hidden; }
footer .rodape { max-width: 76rem; margin: 0 auto; padding: 40px 20px 48px; border-top: 0; color: #aab5c7; position: relative; z-index: 1; }
footer .rodape a { color: var(--latao); }
.martelo { right: 8%; top: -24px; height: 170px; opacity: .09; }

@media (prefers-reduced-motion: reduce) {
  .feixe { animation: none; transform: rotate(60deg); }
  .lampejos i, .lampejos i::after { animation: none; opacity: 0; }
  .slide[aria-hidden="false"] .slide-img.com-imagem::after { animation: none; }
  .instalar .passos.quatro::after { transition: none; }
}
'''
troca('</style>', CSS + '</style>')
troca('<body class="com-marca-dagua">', '<body class="com-marca-dagua">\n<p class="prototipo" role="note">Protótipo 4 para análise (não publicado)</p>')

# ---------- 2. Onde roda: faixa cinza ----------
troca('<section>\n  <h2 data-t="onde">Onde roda</h2>', '<section class="faixa faixa-cinza">\n  <h2 data-t="onde">Onde roda</h2>')

# ---------- 3. Frentes: a quarta (Analytics, em preparação) ----------
troca('''<i data-t="f3s">em preparação</i></div>''',
      '''<i data-t="f3s">em preparação</i></div>
    <div class="frente"><b data-t="f4">Analytics</b><span data-t="f4d">Jurisprudência predominante, padrões e estatísticas de decisões, prazos e valores por juízo, como insumo para defesas mais assertivas.</span><br><i data-t="f4s">em preparação</i></div>''')

# ---------- 4. Segurança: faixa azul, texto branco, marcadores dourados, balança em traço fino ----------
BALANCA = ('<svg class="traco balanca" viewBox="0 0 400 400" aria-hidden="true" focusable="false"><circle cx="200" cy="58" r="10"/>'
           '<path d="M200 68 L200 330"/><path d="M150 330 L250 330 L262 356 L138 356 Z"/><path d="M60 96 Q200 70 340 96"/>'
           '<circle cx="60" cy="96" r="4"/><circle cx="340" cy="96" r="4"/><path d="M60 100 L22 210"/><path d="M60 100 L98 210"/>'
           '<path d="M10 210 Q60 250 110 210 Z"/><path d="M340 100 L302 196"/><path d="M340 100 L378 196"/><path d="M290 196 Q340 236 390 196 Z"/></svg>')
troca('<section class="dagua">\n  <h2 data-t="seg">Segurança e privacidade</h2>',
      '<section class="faixa faixa-noite">' + BALANCA + '\n  <h2 data-t="seg">Segurança e privacidade</h2>\n  <p class="sub-h2" data-t="seg_sub">Os dados do escritório ficam com o escritório.</p>')

# ---------- 5. Instalar: subtítulo, linha que se desenha, botão e manual ----------
troca('<h2 data-t="inst">Instalar em quatro passos</h2>',
      '<h2 data-t="inst">Instalar em quatro passos</h2>\n  <p class="sub-h2" data-t="inst_sub">Uns minutos no computador com Windows; a primeira leitura começa em seguida.</p>')
troca('<p class="links-instalar"><a href="manual.html" data-t="manual">Ler o manual</a>',
      '<div class="acoes-instalar"><a class="botao" href="downloads/Instalar-LexSuiteONE.zip" data-t="baixar">Baixar o RADAR JUDICIAL</a>'
      '<a href="manual.html" data-t="manual">Ler o manual</a></div>\n  <p class="links-instalar">')

# ---------- 6. Rodapé azul com o martelo em traço fino ----------
MARTELO = ('<svg class="traco martelo" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><g transform="rotate(-40 30 26)">'
           '<rect x="17" y="17" width="26" height="12" rx="3"/><rect x="14" y="15" width="5" height="16" rx="2"/>'
           '<rect x="41" y="15" width="5" height="16" rx="2"/><rect x="28" y="29" width="4.5" height="24" rx="2"/></g>'
           '<rect x="31" y="47" width="22" height="6" rx="2"/></svg>')
troca('<footer class="miolo"><div class="rodape">', '<footer class="miolo">' + MARTELO + '<div class="rodape">')

# ---------- textos em inglês das partes novas ----------
troca('f3s: "in preparation",', 'f3s: "in preparation",\n    f4: "Analytics", f4d: "Prevailing case law, patterns and statistics on rulings, timelines and amounts by court, as input for more assertive defenses.", f4s: "in preparation",\n    seg_sub: "The firm\\u2019s data stays with the firm.", inst_sub: "A few minutes on a Windows computer; the first reading starts right after.",')

# ---------- comportamento: lampejos sincronizados com o feixe e a linha dos passos ----------
JS = r'''
<script>
(function () {
  var cx = 560, cy = 560, giro = 10, raio = 302, caixa = document.querySelector(".lampejos");
  [].forEach.call(document.querySelectorAll(".capa-fundo .pontos-rede .p"), function (p) {
    var x = +p.getAttribute("cx"), y = +p.getAttribute("cy"), d = Math.sqrt(x * x + y * y);
    if (d > raio + 6) return;  // só os pontos dentro do radar acendem
    var ang = (Math.atan2(x, -y) * 180 / Math.PI + 360) % 360, i = document.createElement("i");
    i.style.left = (cx + x) / 11.2 + "%"; i.style.top = (cy + y) / 11.2 + "%";
    i.style.animationDelay = (-(giro - ang / 360 * giro)).toFixed(2) + "s"; caixa.appendChild(i);
  });
  var g = document.querySelector(".instalar .passos.quatro");
  if (g && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { g.classList.add("visto"); io.disconnect(); } }, { threshold: .4 });
    io.observe(g);
  } else if (g) g.classList.add("visto");
})();
</script>
</body>'''
troca('</body>', JS)

assert "url(\"img/" not in t and 'src="img/' not in t, "sobrou imagem de fora"
# ---------- protótipo 3: Trabalhista com as fontes; instalar só com "Baixar" e "Ler o manual" ----------
troca('<span data-t="f1d">Novos processos nos 24 TRTs.</span>',
      '<span data-t="f1d">Novos processos nos 24 TRTs, com consultas automáticas no DJEN, DataJud e na base de CNPJ da Receita Federal.</span>')
troca('f1d: "New lawsuits in the 24 regional labor courts."',
      'f1d: "New lawsuits in the 24 regional labor courts, with automatic lookups in the DJEN, DataJud and the federal tax registry\\u2019s CNPJ database."')
t = re.sub(r'\n  <p class="links-instalar"><span data-t="completo">.*?</span></p>', '', t, count=1)
assert 'Arquivos do programa, para' not in t
(aqui / "prototipo-v4.html").write_text(t, encoding="utf-8")
print("prototipo-v4.html", len(t) // 1024, "KB")
