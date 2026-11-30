"""Página inicial nova (site judicial.solverone.com.br, protótipo 4 aprovado pelo dono em 30/Nov/2026; não é o programa).
Confere o que dá para automatizar: nenhum pedido externo, o radar em vetor no lugar da imagem, as quatro frentes (Analytics
"em preparação"), as faixas, o instalar só com "Baixar" e "Ler o manual", PT e EN, movimento reduzido e o marca.py em dia."""

import os
import re
import subprocess
import sys
import unittest

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_RAIZ_ = os.path.dirname(_ROBO_)


def _ler(*partes):
    with open(os.path.join(_RAIZ_, *partes), encoding="utf-8") as f:
        return f.read()


class PaginaInicial(unittest.TestCase):
    def setUp(self):
        self.modelo = _ler("paginas", "index.html")
        self.site = _ler("docs", "index.html")

    def test_nenhum_pedido_externo(self):
        for nome, h in (("paginas", self.modelo), ("docs", self.site)):
            self.assertIsNone(re.search(r'\bsrc\s*=\s*["\']?(https?:)?//', h), nome)
            self.assertIsNone(re.search(r'url\(\s*["\']?(https?:)?//', h), nome)
            self.assertIsNone(re.search(r'<link[^>]+href\s*=\s*["\'](https?:)?//', h), nome)
            self.assertNotIn("@import", h, nome)
            self.assertIsNone(re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon", h), nome)

    def test_radar_em_vetor_no_lugar_da_imagem(self):
        self.assertNotIn('url("img/capa', self.site)
        self.assertNotIn("capa-celular.webp\")", self.site)
        for f in ("capa.webp", "capa-celular.webp"):  # guardadas, não apagadas
            self.assertTrue(os.path.exists(os.path.join(_RAIZ_, "docs", "img", f)), f)
        self.assertIn('<div class="capa-fundo" aria-hidden="true"><svg viewBox="-560 -560 1120 1120">', self.site)
        self.assertEqual(self.site.count('<circle class="p" '), 19)
        self.assertIn("animation: girar var(--giro) linear infinite", self.site)
        self.assertIn("--giro: 10s", self.site)

    def test_movimento_reduzido(self):
        bloco = self.site[self.site.rindex("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".feixe { animation: none;", bloco)
        self.assertIn(".slide[aria-hidden=\"false\"] .slide-img.com-imagem::after { animation: none; }", bloco)

    def test_frentes_faixas_e_instalar(self):
        s = self.site
        self.assertEqual(s.count('<div class="frente">'), 4)
        self.assertIn("Jurisprudência predominante, padrões e estatísticas de decisões, prazos e valores por juízo, como insumo para "
                      "defesas mais assertivas.", s)
        self.assertIn('<i data-t="f4s">em preparação</i>', s)
        self.assertIn("Novos processos nos 24 TRTs, com consultas automáticas no DJEN, DataJud e na base de CNPJ da Receita Federal.", s)
        self.assertIn('<section class="faixa faixa-cinza">', s)
        self.assertIn('<section class="faixa faixa-noite">', s)
        self.assertIn("Os dados do escritório ficam com o escritório.", s)
        self.assertIn("Uns minutos no computador com Windows; a primeira leitura começa em seguida.", s)
        self.assertNotIn('data-t="completo"', s)
        self.assertNotIn("Arquivos do programa", s)
        self.assertIn('<div class="acoes-instalar"><a class="botao" id="b-baixar-instalar" href="downloads/Instalar-LexSuiteONE.zip" data-t="baixar">'
                      'Baixar o RADAR JUDICIAL</a><a href="manual.html" data-t="manual">Ler o manual</a></div>', s)
        self.assertIn('<footer class="miolo"><svg class="traco martelo"', s)
        self.assertIn("body { overflow-x: clip; }", s)
        self.assertIn(".botao:active, .botao-sec:active { transform: scale(.97); }", s)

    def test_textos_novos_em_ingles(self):
        for k in ("f4:", "f4d:", "f4s:", "seg_sub:", "inst_sub:"):
            self.assertIn("    " + k if k == "f4:" else k, self.site)
        self.assertIn('f4: "Analytics", f4d: "Prevailing case law, patterns and statistics on rulings, timelines and amounts by court, as '
                      'input for more assertive defenses.", f4s: "in preparation",', self.site)
        self.assertIn('seg_sub: "The firm\\u2019s data stays with the firm.", inst_sub: "A few minutes on a Windows computer; the first '
                      'reading starts right after.",', self.site)
        self.assertIn('<b data-t="f4">Analytics</b>', self.site)
        self.assertIn('<p class="sub-h2" data-t="seg_sub">Os dados do escritório ficam com o escritório.</p>', self.site)
        self.assertIn('f4d: "Prevailing case law, patterns and statistics on rulings, timelines and amounts by court', self.site)
        self.assertIn("the federal tax registry\\u2019s CNPJ database", self.site)
        self.assertNotIn("Federal Revenue", self.site)
        self.assertIsNone(re.search(r"[{,\s]completo:", self.site))  # a chave do link "Arquivos do programa" saiu (baixar_completo fica)

    def test_marca_em_dia(self):
        r = subprocess.run([sys.executable, os.path.join(_RAIZ_, "ferramentas", "marca.py"), "--conferir"], cwd=_RAIZ_,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
