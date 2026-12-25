"""0.7.60, fatia 3 (Arquivo): blocos por ordem de chegada, sem repetir nem pular; a busca acha o mesmo que o caminho antigo; com os textos
de busca incompletos, vale o caminho antigo; nenhum texto velho. Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import re
import sqlite3
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import app, banco as bd, classificar as cl, radar  # noqa: E402
from test_v0758 import ServidorTeste, _novo  # noqa: E402
from test_v0760_lista import AGORA, CENARIOS, CFG, CNPJ_A, DO_DIA, HOJE, _num, _variado  # noqa: E402

BUSCAS = ("fict", "padaria", "bebidas ficticias", "turma", "2 vara", "0000012-11", CNPJ_A, "sao paulo", "sp", "none", "intimacao", "nada disso existe", "ltda", "%", "_", "joao")


def _itens(pag):
    return json.loads("[" + ",".join(pag["itens_prontos"]) + "]")


def _filtro_antigo(itens, q):
    """A busca da 0.7.59, copiada de lá."""
    q = cl.sem_acento(q).lower().strip()[:80]
    return [i for i in itens if q in cl.sem_acento(" ".join(str(x) for x in (
        i.get("processo"), i.get("vara"), " ".join(i.get("empresas") or []), (i.get("empresa") or {}).get("cnpj"),
        (i.get("empresa") or {}).get("razao_social"), (i.get("empresa") or {}).get("municipio")))).lower()]


class Arquivo(unittest.TestCase):
    def setUp(self):
        self.b = _novo()
        _variado(self.b, dias=130)
        self.b.con.execute("DELETE FROM busca")  # um banco que veio da 0.7.59: os processos já estavam lá, sem os gatilhos
        self.b.con.commit()

    def antigo(self, prefs=None):
        return radar.montar_radar(CFG, self.b, AGORA, prefs=prefs or CENARIOS["padrão"], visao="arquivo")["itens"]

    def blocos(self, q="", prefs=None, entre=None):
        """Todos os blocos até o fim: [página, ...]."""
        paginas, cursor = [], ""
        while True:
            pag = radar.montar_arquivo(CFG, self.b, q, cursor, AGORA, prefs=prefs or CENARIOS["padrão"])
            self.assertIsNotNone(pag, q)
            paginas.append(pag)
            cursor = pag["cursor"]
            if not cursor:
                return paginas
            self.assertLess(len(paginas), 200)
            if entre:
                entre(len(paginas))

    def preencher(self):
        return self.b.preencher_busca(radar.montador_de_busca(self.b))


class NovoArquivoPorBlocos(Arquivo):
    def test_todos_os_blocos_sao_o_arquivo_de_antes(self):
        for nome, prefs in CENARIOS.items():
            with self.subTest(criterio=nome), mock.patch.object(radar, "ARQUIVO_POR_VEZ", 90):
                antes = {i["id"]: i for i in self.antigo(prefs)}
                itens = [i for p in self.blocos(prefs=prefs) for i in _itens(p)]
                self.assertEqual(len(itens), len(antes))
                for i in itens:
                    e = antes[i["id"]]
                    self.assertEqual(i, json.loads(json.dumps(dict(radar.linha_de(e), ficha=False, **{k: e[k] for k in DO_DIA}))))
        self.assertGreater(len(antes), 300)

    def test_um_bloco_so_vem_na_ordem_de_antes_e_diz_o_total(self):
        pag = radar.montar_arquivo(CFG, self.b, "", "", AGORA, prefs=CENARIOS["padrão"])
        self.assertEqual([i["id"] for i in _itens(pag)], [i["id"] for i in self.antigo()])
        self.assertEqual((pag["cursor"], pag["arquivo_total"], pag["formato"], pag["visao"]), ("", len(self.antigo()), 2, "arquivo"))

    def test_mais_recentes_primeiro_sem_repetir_nem_pular_com_processo_chegando(self):
        esperado = {i["id"] for i in self.antigo()}

        def chega(n):
            self.b.guardar_leads([{"processo": _num(50000 + n), "tribunal": "TRT2", "vara": "1ª", "empresas": ["Nova Fictícia"], "data_publicacao": HOJE.isoformat(),
                                   "visto_em": "2026-12-21T09:00:00"}], "2026-12-21T09:00:00")
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 37):
            paginas = self.blocos(entre=chega)
        ids = [[i["id"] for i in _itens(p)] for p in paginas]
        todos = [x for p in ids for x in p]
        self.assertEqual(len(todos), len(set(todos)))
        self.assertEqual(set(todos), esperado)
        chegada = dict(self.b.con.execute("SELECT processo, primeira_vez FROM leads"))
        for a, b in zip(ids, ids[1:]):
            if a and b:
                self.assertGreaterEqual(min(chegada[x] for x in a), max(chegada[x] for x in b))
        self.assertIsNone(paginas[0]["arquivo_total"])  # sem os textos completos, a conta incluiria os escondidos (Operação, 24/Dez)

    def test_o_total_nao_conta_o_que_o_arquivo_nao_mostra(self):  # achado do revisor
        self.preencher()
        fora = self.b.con.execute("SELECT count(*) FROM leads").fetchone()[0] - len(self.antigo())
        self.assertGreater(fora, 0)
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 90):
            self.assertEqual(radar.montar_arquivo(CFG, self.b, "", "", AGORA)["arquivo_total"], len(self.antigo()))

    def test_mesma_hora_de_chegada_e_sem_hora_nenhuma(self):
        self.b.con.execute("UPDATE leads SET primeira_vez = '2026-12-01T07:00:00' WHERE rowid % 2 = 0")
        self.b.con.execute("UPDATE leads SET primeira_vez = NULL WHERE rowid % 7 = 0")
        self.b.con.commit()
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 41):
            todos = [i["id"] for p in self.blocos() for i in _itens(p)]
        self.assertEqual((len(todos), set(todos)), (len(set(todos)), {i["id"] for i in self.antigo()}))

    def test_linha_antiga_nao_fica_guardada_e_cursor_estranho_volta_ao_inicio(self):
        radar.montar_arquivo(CFG, self.b, "", "", AGORA, prefs=CENARIOS["padrão"])
        velha = (HOJE - dt.timedelta(days=101)).isoformat()
        self.assertEqual(self.b.con.execute("SELECT count(*) FROM linhas WHERE dia < ? AND quando < ?", (velha, velha)).fetchone()[0], 0)
        inicio = radar.montar_arquivo(CFG, self.b, "", "", AGORA, prefs=CENARIOS["padrão"])["itens_prontos"]
        for ruim in ("x", "[]", "{}", "[1, 2]", '["a", "b"]', "[null]", '["2026", 1e999]', '["\\ud800", 0]', "9" * 5000):
            self.assertEqual(radar.montar_arquivo(CFG, self.b, "", ruim, AGORA, prefs=CENARIOS["padrão"])["itens_prontos"], inicio, ruim)


class NovoBuscaNoArquivo(Arquivo):
    def igual(self, nome="", buscas=BUSCAS):
        antigos = self.antigo()
        achou = 0
        for q in buscas:
            esperado = _filtro_antigo(antigos, q)
            for por_vez in (1000, 23):
                with mock.patch.object(radar, "BUSCA_POR_VEZ", por_vez):
                    paginas = self.blocos(cl.sem_acento(q).lower().strip())
                ids = [i["id"] for p in paginas for i in _itens(p)]
                self.assertEqual((len(ids), set(ids)), (len(esperado), {i["id"] for i in esperado}), (nome, q))
                self.assertEqual(paginas[0]["arquivo_total"], len(esperado), (nome, q))
            achou += len(esperado)
        self.assertGreater(achou, 0)

    def test_acha_o_mesmo_que_antes_e_so_depois_de_completa(self):
        self.assertFalse(self.b.busca_completa())
        self.assertIsNone(radar.montar_arquivo(CFG, self.b, "fict", "", AGORA))  # incompleta: quem chama usa o caminho de antes
        self.assertGreater(self.preencher(), 400)
        self.assertTrue(self.b.busca_completa())
        self.igual()
        self.assertEqual(self.preencher(), 0)

    def test_para_no_meio_e_continua_de_onde_parou(self):
        vezes = []
        self.b.preencher_busca(radar.montador_de_busca(self.b), lote=50, parar=lambda: vezes.append(1) or len(vezes) > 3)
        n = self.b.con.execute("SELECT count(*) FROM busca").fetchone()[0]
        self.assertTrue(50 <= n < 400, n)
        self.assertIsNone(radar.montar_arquivo(CFG, self.b, "fict", "", AGORA))
        self.preencher()
        self.igual("continuou", BUSCAS[:4])

    def test_cada_jeito_de_mudar_aparece_na_busca_seguinte(self):
        b = self.b
        self.preencher()
        turma = [i["id"] for i in _filtro_antigo(self.antigo(), "turma")] or [None]
        fora = b.con.execute("SELECT processo FROM leads WHERE vara LIKE '%Turma%' AND lower(status) = 'novo' AND processo NOT IN (SELECT processo FROM contatos)").fetchall()
        escondido, outro = fora[0][0], fora[1][0]
        self.assertNotIn(escondido, turma)
        q = ("turma", "fict", "nova", escondido, outro, _num(3))
        for nome, fazer in (
                ("2º grau trabalhado aparece", lambda: b.mudar_situacao([escondido], "visto")),
                ("2º grau volta a novo e some", lambda: b.mudar_situacao([escondido], "novo")),
                ("2º grau com contato aparece", lambda: b.guardar_contato({"processo": outro, "canal": "telefone", "valor": "11 0000-0009", "fonte": "PJe", "data": "2026-12-01"})),
                ("contato apagado", lambda: (b.con.execute("DELETE FROM contatos WHERE processo = ?", (outro,)), b.con.commit())),
                ("processo novo", lambda: b.guardar_leads([{"processo": _num(9000), "tribunal": "TRT2", "vara": "1ª", "empresas": ["Nova Fictícia"], "data_publicacao": HOJE.isoformat(),
                                                            "visto_em": "2026-12-21T09:00:00"}], "2026-12-21T09:00:00")),
                ("saiu do critério", lambda: (b.con.execute("UPDATE leads SET fora_criterio = 1 WHERE processo = ?", (_num(3),)), b.con.commit())),
                ("voltou ao critério", lambda: (b.con.execute("UPDATE leads SET fora_criterio = 0 WHERE processo = ?", (_num(3),)), b.con.commit())),
                ("apagado", lambda: (b.con.execute("DELETE FROM leads WHERE processo = ?", (_num(9000),)), b.con.commit()))):
            fazer()
            self.igual(nome, q)
        self.assertTrue(b.busca_completa())
        self.assertEqual(b.con.execute("SELECT count(*) FROM busca WHERE texto IS NULL").fetchone()[0], 0)

    def test_banco_ocupado_busca_certo_sem_guardar(self):
        self.preencher()
        self.b.mudar_situacao([_num(k) for k in range(1, 200)], "visto")
        outro = sqlite3.connect(self.b.con.execute("PRAGMA database_list").fetchone()[2])
        outro.execute("BEGIN IMMEDIATE")
        por_pagina, comandos, montar = [], [], radar.montar_arquivo

        def medir(*a, **k):
            t0 = time.monotonic()
            pag = montar(*a, **k)
            por_pagina.append(time.monotonic() - t0)
            return pag
        self.b.con.set_trace_callback(comandos.append)
        try:
            with mock.patch.object(radar, "montar_arquivo", medir):
                self.igual("ocupado", BUSCAS[:3])
        finally:
            self.b.con.set_trace_callback(None)
            outro.rollback()
        self.assertIn("PRAGMA busy_timeout = 250", comandos)  # o tempo exato, sem depender da velocidade do computador
        self.assertGreater(len(por_pagina), 10)
        self.assertLess(max(por_pagina), 5)  # cada página espera no máximo duas vezes 250 ms; sem esse limite, esperaria 30 s
        self.assertGreater(self.b.con.execute("SELECT count(*) FROM busca WHERE texto IS NULL").fetchone()[0], 100)
        self.igual("livre", BUSCAS[:3])

    def test_texto_refeito_no_meio_da_busca_nao_some_nem_vem_em_dobro(self):  # achado do revisor
        self.preencher()
        esperado = {i["id"] for i in _filtro_antigo(self.antigo(), "fict")}
        real, procs = self.b.con, [r[0] for r in self.b.con.execute("SELECT processo FROM busca WHERE texto LIKE '%fict%' ORDER BY rowid")]
        for alvo, na_parte in ((procs[0], 1), (procs[-1], 1), (procs[len(procs) // 2], 2)):
            partes = []

            class NoMeio:
                """Depois da parte N da varredura, a leitura muda o processo e refaz o texto dele."""
                def execute(s, sql, *a):
                    r = real.execute(sql, *a)
                    if sql.startswith("WITH a AS"):
                        partes.append(1)
                        if len(partes) == na_parte:
                            linhas = r.fetchall()
                            real.execute("UPDATE leads SET motivo = 'x' || coalesce(motivo, '') WHERE processo = ?", (alvo,))
                            real.execute("INSERT OR REPLACE INTO leads SELECT * FROM leads WHERE processo = ?", (procs[1],))
                            real.commit()
                            radar_montar = radar.montador_de_busca(self.b)
                            self.b.con = real
                            self.b.preencher_busca(radar_montar)
                            self.b.con = s
                            return mock.Mock(fetchall=lambda: linhas)
                    return r

                def __getattr__(s, nome):
                    return getattr(real, nome)
            with mock.patch.object(bd, "FAIXA_DA_BUSCA", 60):
                self.b.con = NoMeio()
                try:
                    achou, total, _ = self.b.buscar_texto("fict", radar.montador_de_busca(self.b))
                finally:
                    self.b.con = real
            self.assertGreater(len(partes), 3)
            self.assertEqual((len(achou), set(achou), total), (len(esperado), esperado, len(esperado)), (alvo, na_parte))

    def test_a_ordem_da_varredura_e_coluna_do_banco(self):  # nota do revisor: sem coluna própria, a compactação poderia renumerar
        self.assertIn("n", [r[1] for r in self.b.con.execute("PRAGMA table_info(busca)") if r[5]])

    def test_regra_nova_refaz_tudo_e_obedece_ao_interromper(self):
        self.preencher()
        with mock.patch.object(bd, "REGRA_DA_BUSCA", 2):
            self.assertFalse(self.b.busca_completa())
            antes = self.b.con.execute("SELECT count(*) FROM busca").fetchone()[0]
            self.b.preencher_busca(radar.montador_de_busca(self.b), parar=lambda: True)
            self.assertEqual(self.b.con.execute("SELECT count(*) FROM busca").fetchone()[0], antes)
            self.assertFalse(self.b.busca_completa())
            self.assertEqual(self.preencher(), antes)
            self.igual("regra nova", BUSCAS[:3])

    def test_gatilhos_da_busca(self):
        tem = {(t, re.search(r"AFTER (INSERT|UPDATE|DELETE)", s).group(1)) for t, s in
               self.b.con.execute("SELECT tbl_name, sql FROM sqlite_master WHERE type = 'trigger' AND sql LIKE '%busca%'")}
        self.assertEqual(tem, {(t, g) for t in ("leads", "contatos") for g in ("INSERT", "UPDATE", "DELETE")})

    def test_a_regra_do_texto_esta_travada(self):
        """Se este texto mudar, os textos já guardados ficam velhos: aumente `banco.REGRA_DA_BUSCA`, que faz refazer todos."""
        lead = {"processo": _num(1), "vara": "1ª Vara de São José", "empresas": ["PADARIA FICTÍCIA LTDA. - Intimação", "Outra ME"],
                "empresa_receita": {"cnpj": CNPJ_A, "razao_social": "Padaria Fictícia Ltda", "municipio": "São Paulo"}}
        self.assertEqual((bd.REGRA_DA_BUSCA, radar.texto_de_busca(radar.item_de_lead(lead, {}))),
                         (1, "0000001-11.2026.5.02.0001 1ª vara de sao jose padaria ficticia ltda. outra me 11222333000181 padaria ficticia ltda sao paulo"))
        self.preencher()
        with mock.patch.object(bd, "REGRA_DA_BUSCA", 2):
            novo = bd.Banco(self.b.con.execute("PRAGMA database_list").fetchone()[2])
            self.assertFalse(novo.busca_completa())
            self.assertIsNone(radar.montar_arquivo(CFG, novo, "fict", "", AGORA))
            novo.preencher_busca(radar.montador_de_busca(novo))
            self.assertTrue(novo.busca_completa())
            novo.con.close()


class NovoRotaDoArquivo(ServidorTeste):
    def setUp(self):
        super().setUp()
        self.b = bd.Banco(self.srv.caminho_db)
        for k in range(1, 61):
            d = (dt.date.today() - dt.timedelta(days=k)).isoformat()
            self.b.guardar_leads([{"processo": _num(k), "tribunal": "TRT9", "vara": "1ª", "empresas": [f"Empresa Fictícia {k:02d}"], "data_publicacao": d, "visto_em": d + "T08:00:00",
                                   "link": "https://example.com"}], d + "T08:00:00")

    def config(self, **radar_):
        arq = self.srv.caminho_config
        cfg = json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {}
        cfg.setdefault("radar", {}).update(radar_)
        json.dump(cfg, open(arq, "w", encoding="utf-8"))

    def test_blocos_busca_e_chave_desligada(self):
        from urllib.parse import quote
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 25):
            um = self.pedir("GET", "/dados?visao=arquivo")
            self.assertEqual((len(um["itens"]), um["arquivo_total"], um["arquivo_busca"], um["formato"]), (25, None, "", 2))
            self.assertEqual({i["id"] for i in um["itens"]}, {_num(k) for k in range(1, 26)})  # os que chegaram por último
            dois = self.pedir("GET", "/dados?visao=arquivo&cursor=" + quote(um["cursor"]))
            tres = self.pedir("GET", "/dados?visao=arquivo&cursor=" + quote(dois["cursor"]))
            self.assertEqual((len(dois["itens"]), len(tres["itens"]), tres["cursor"]), (25, 10, ""))
        antes = self.pedir("GET", "/dados?visao=arquivo&q=" + quote("fictícia 0"))
        self.assertEqual((len(antes["itens"]), antes["arquivo_total"], antes.get("formato"), antes.get("cursor", "")), (9, 9, None, ""))
        self.assertTrue(app.completar_depois)  # o fim da leitura preenche
        radar.preparar_linhas(self.srv.config(), self.b)
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 25):
            self.assertEqual(self.pedir("GET", "/dados?visao=arquivo")["arquivo_total"], 60)
        depois = self.pedir("GET", "/dados?visao=arquivo&q=" + quote("fictícia 0"))
        self.assertEqual((depois["formato"], depois["arquivo_total"], depois["arquivo_busca"]), (2, 9, "ficticia 0"))
        self.assertEqual([i["id"] for i in depois["itens"]], [i["id"] for i in antes["itens"]])
        self.config(lista_leve=False)
        velho = self.pedir("GET", "/dados?visao=arquivo")
        self.assertEqual((len(velho["itens"]), velho.get("formato"), "contatos" in velho["itens"][0]), (60, None, True))


if __name__ == "__main__":
    unittest.main()
