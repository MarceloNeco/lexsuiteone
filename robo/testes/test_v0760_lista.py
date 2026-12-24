"""0.7.60, fatia 2 (linha pronta): a Lista nova é o item de hoje, campo a campo, na mesma ordem; nenhuma linha velha aparece; banco ocupado
não muda a resposta; a ficha é o item inteiro. Dados FICTÍCIOS, sem internet."""

import datetime as dt
import glob
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import banco as bd, preferencias, radar, troca  # noqa: E402
from test_v0758 import ServidorTeste, _novo  # noqa: E402

AGORA = dt.datetime(2026, 12, 21, 10, 0)
HOJE = AGORA.date()
CPF, CNPJ_A, CNPJ_B = "52998224725", "11222333000181", "11444777000161"  # números de teste conhecidos, sem dono
DO_DIA = ("novo", "dias_novo", "esconder_exc", "esconder_gig", "gigante", "excluida")
CFG = {"radar": {"tribunais": ["TRT2", "TRT15"], "teto_capital_gigante": 50000000}}
_EMPRESAS = [
    (["Padaria Fictícia do João Ltda"], None), (["PADARIA FICTICIA DO JOAO LTDA. - Intimação"], None), (["Bebidas Fictícias S.A.", "Outra Fictícia ME"], CNPJ_A),
    (["Bebidas Ficticias S/A"], CNPJ_B), ([f"Maria Fictícia {CPF}"], None), (["Magazine Luiza (fictício) S.A."], None), (["Metalúrgica Fictícia Ltda"], CNPJ_B),
    ([], None), (["Construtora Fictícia Eireli", "Bebidas Fictícias S.A."], None),
]


def _num(k):
    return f"{k:07d}-11.2026.5.02.0001"


def _variado(b, dias=100):
    """Processos de todo tipo: tribunais dentro e fora, 2º grau, arquivado, sem data, data fora do formato, homônimos, CPF no nome, grande
    grupo, capital alto, outra área, fora do Diário, fora do critério, com contato, valor digitado, CNJ, histórico e área logada."""
    leads, k = [], 0
    for n in range(dias):
        d = (HOJE - dt.timedelta(days=n)).isoformat()
        for j in range(4):
            k += 1
            nomes, cnpj = _EMPRESAS[(k * 7 + j) % len(_EMPRESAS)]
            lead = {"processo": _num(k), "tribunal": ("TRT2", "TRT15", "TRT9", "trt2")[(k + n) % 4], "vara": "5ª Turma (fictícia)" if k % 11 == 0 else f"{k % 5}ª Vara (fictícia)",
                    "empresas": nomes, "data_publicacao": d if k % 13 else ("" if k % 2 else "18/12/2026"), "valor_causa": (None, 1000 * (k % 6), 150000.5)[k % 3],
                    "visto_em": f"{d}T{8 + k % 3:02d}:00:00", "tipo": "Lista de distribuição" if k % 4 == 0 else "Edital", "texto_curto": "Texto \"fictício\" com ação",
                    "classe": "AçãO", "rito": "Ordinário", "link": "https://example.com/x", "rodada": f"r{n}", "cnpjs": [CNPJ_A] if k % 17 == 0 else []}
            if k % 19 == 0:
                lead["fonte"] = "DATAJUD"
            if cnpj:
                lead["empresa_receita"] = {"cnpj": cnpj, "razao_social": nomes[0], "nome_fantasia": "Fantasia", "porte": ("ME", "DEMAIS")[k % 2], "capital_social": (60000000, 1000)[k % 2],
                                           "uf": "SP", "municipio": "São Paulo", "telefone": "11 0000-0000", "email": "x@example.com", "atividade": "Comércio varejista",
                                           "cnae": "4711302", "socios": [{"nome": "Sócia Fictícia", "qualificacao": "Administradora"}], "logradouro": "Rua Fictícia"}
            if k % 9 == 0:
                lead["frente"] = "tributario"
            leads.append((lead, d + "T07:00:00"))
    for lead, quando in leads:
        b.guardar_leads([lead], quando)
    b.con.execute("UPDATE leads SET fora_criterio = 1 WHERE rowid % 23 = 0")
    b.con.execute("UPDATE leads SET frente = 'tributario' WHERE rowid % 9 = 0")
    b.con.commit()
    for i in range(1, k, 10):
        b.mudar_situacao([_num(i)], ("arquivado", "em_contato", "descartado", "visto")[i // 10 % 4], motivo="sem interesse", por="Ana (fictícia)")
    for i in range(3, k, 14):
        b.guardar_contato({"processo": _num(i), "canal": ("telefone", "site")[i % 2], "valor": "11 0000-0001", "fonte": "PJe", "data": "2026-12-01"})
    for i in range(5, k, 21):
        b.completar(_num(i), "valor_causa", 99000 + i)
        b.completar(_num(i + 1), "data_ajuizamento", "2026-10-0%d" % (i % 9 + 1))
    for i in range(6, k, 8):
        b.gravar_no_lead(_num(i), "cnj", {"ajuizado": "2026-11-%02d" % (i % 28 + 1), "andamento": ("sentenca", "")[i % 2], "classe": "Ação", "marcos": [["2026-11-01", "x"]], "pub1": "2026-11-02"})
        b.marcar_fonte(_num(i), "cnj", "ok", AGORA)
    for i in range(7, k, 12):
        b.gravar_no_lead(_num(i), "diario_hist", {"pub1": "2026-11-05", "distribuicao": "2026-11-04" if i % 2 else ""})
    b.area_registrar_pedido("p1", {_num(2): ["valor"], _num(4): ["socio"]}, 1, "x.md")
    b.area_registrar_resposta([{"processo": _num(8), "dado": "valor", "resultado": "encontrado"}, {"processo": _num(12), "dado": "valor", "resultado": "tentar_depois"}])
    return k


def _prefs(**mais):
    return dict(preferencias.PADRAO, **mais)


CENARIOS = {
    "padrão": _prefs(),
    "exclusão por nome": _prefs(exclusoes=[{"nome": "Padaria Ficticia do Joao Ltda", "motivo": "Cliente"}]),
    "exclusão por CNPJ e homônimo": _prefs(exclusoes=[{"nome": "Bebidas Fictícias S.A.", "cnpj": CNPJ_A, "motivo": ""}, {"nome": CNPJ_B, "motivo": "x"}]),
    "exclusão por CPF": _prefs(exclusoes=[{"nome": CPF, "motivo": "MEI \"fictício\""}]),
    "mínimo de 3 em 30 dias": _prefs(minimo_acoes=3, janela_dias=30),
    "mínimo de 20 em 60 dias com exclusão": _prefs(minimo_acoes=20, janela_dias=60, exclusoes=[{"nome": "Outra Ficticia ME", "motivo": "x"}]),
    "sem teto de capital": _prefs(teto_capital_gigante=0),
    "teto de mil reais, esconde jurídico próprio, mostra excluídas": _prefs(teto_capital_gigante=1000, esconder_gigantes=True, esconder_excluidas=False),
    "processo novo em 5 dias": _prefs(dias_processo_novo=5),
}


class ListaIgual(unittest.TestCase):
    def igual(self, b, cfg=CFG, dias=30, prefs=None, agora=AGORA, nome=""):
        antiga = radar.montar_radar(cfg, b, agora, dias=dias, prefs=prefs)
        nova = radar.montar_lista(cfg, b, agora, dias=dias, prefs=prefs)
        esperado = json.loads(json.dumps([dict(radar.linha_de(i), ficha=False, **{k: i[k] for k in DO_DIA}) for i in antiga.pop("itens")]))
        obtido = json.loads("[" + ",".join(nova.pop("itens_prontos")) + "]")
        self.assertEqual([i["id"] for i in obtido], [i["id"] for i in esperado], nome)
        for o, e in zip(obtido, esperado):
            self.assertEqual(o, e, nome)
        self.assertEqual({k: v for k, v in nova.items() if k in antiga}, antiga, nome)
        return obtido


class NovoLinhaPronta(ListaIgual):
    @classmethod
    def setUpClass(cls):
        cls.b = _novo()
        _variado(cls.b)

    def test_lado_a_lado_em_cada_periodo_e_criterio(self):
        for nome, prefs in CENARIOS.items():
            for dias in (1, 7, 30, 90):
                with self.subTest(criterio=nome, dias=dias):
                    itens = self.igual(self.b, dias=dias, prefs=prefs, nome=nome)
                    if dias == 90:
                        self.assertGreater(len(itens), 100)
                        if nome.startswith(("excl", "mín")):
                            self.assertTrue(any(i["excluida"] for i in itens) and any(not i["excluida"] for i in itens), "o cenário não exercita a regra")

    def test_tribunal_marcado_e_desmarcado_sem_refazer_linha(self):
        self.igual(self.b, dias=90, prefs=CENARIOS["padrão"])
        antes = self.b.con.execute("SELECT count(*), min(rowid), max(rowid) FROM linhas").fetchone()
        with mock.patch.object(radar, "item_de_lead", side_effect=AssertionError("refez uma linha à toa")):
            for tribs in (["TRT9"], ["TRT2", "TRT9", "TRT15"]):
                radar.montar_lista({"radar": {"tribunais": tribs}}, self.b, AGORA, dias=90, prefs=CENARIOS["padrão"])
            for prefs in CENARIOS.values():
                radar.montar_lista(CFG, self.b, AGORA, dias=90, prefs=prefs)
            radar.montar_lista(CFG, self.b, AGORA + dt.timedelta(days=1), dias=30, prefs=CENARIOS["padrão"])
        self.assertEqual(self.b.con.execute("SELECT count(*), min(rowid), max(rowid) FROM linhas").fetchone(), antes)
        for tribs in (["TRT9"], ["TRT2", "TRT9", "TRT15"]):
            self.igual(self.b, {"radar": {"tribunais": tribs}}, dias=90, prefs=CENARIOS["padrão"])
        self.igual(self.b, dias=30, agora=AGORA + dt.timedelta(days=1), prefs=CENARIOS["mínimo de 3 em 30 dias"])

    def test_campos_da_linha_sao_os_do_desenho_e_nenhum_da_ficha(self):
        i = self.igual(self.b, dias=30)[0]
        self.assertEqual(set(i), set("processo id tribunal vara frente situacao motivo primeira_vez visto_em hora rodada fonte_leitura caderno_pendente resumido sinal "
                                     "distribuida_em diario_em ajuizado ajuizado_fonte empresas setor valor_causa valor_fonte contato cnpj_a_conferir cnpj_inferido area cnj "
                                     "empresa ficha".split()) | set(DO_DIA))
        self.assertEqual(set(i["empresa"]), set("cnpj razao_social nome_fantasia porte_legivel uf municipio".split()))
        texto = "".join(r[0] + r[1] for r in self.b.con.execute("SELECT linha, marca FROM linhas"))
        for fora in ("Sócia Fictícia", "Rua Fictícia", "x@example.com", "11 0000-0000"):
            self.assertNotIn(fora, texto)

    def test_sem_os_indices_tambem_e_igual(self):
        self.b.tem_indices = False
        try:
            self.igual(self.b, dias=30, prefs=CENARIOS["mínimo de 3 em 30 dias"])
        finally:
            self.b.tem_indices = True

    def test_acordo_que_depois_transitou_continua_no_filtro(self):
        """O filtro "Acordo" lia os marcos do CNJ, que ficam na ficha: a linha leva só o sim ou não (código 466, homologação de transação)."""
        b = _novo()
        _variado(b, 5)
        com, sem = [i["id"] for i in self.igual(b)][:2]
        b.gravar_no_lead(com, "cnj", {"ajuizado": "2026-08-08", "andamento": "transito", "marcos": [["2026-09-01", 466, ""], ["2026-10-01", 848, ""]]})
        b.gravar_no_lead(sem, "cnj", {"ajuizado": "2026-08-08", "andamento": "transito", "marcos": [["2026-10-01", 848, ""]]})
        itens = {i["id"]: i["cnj"] for i in self.igual(b)}
        self.assertEqual((itens[com], itens[sem]), ({"andamento": "transito", "acordo": True}, {"andamento": "transito"}))

    def test_ficha_e_o_item_de_hoje_inteiro(self):
        for prefs in (CENARIOS["padrão"], CENARIOS["mínimo de 3 em 30 dias"], _prefs(mostrar_socios=False), CENARIOS["exclusão por CPF"]):
            antigos = {i["id"]: i for i in radar.montar_radar(CFG, self.b, AGORA, dias=90, prefs=prefs, visao="arquivo")["itens"]}
            fichas = radar.fichas(CFG, self.b, list(antigos), AGORA, prefs=prefs)
            self.assertEqual(set(fichas), set(antigos))
            for p, f in fichas.items():
                esperado = dict(antigos[p], ficha=True)
                esperado.pop("acoes_na_janela", None)
                del esperado["excluida"]  # depende do mínimo de ações (conta no banco inteiro); a linha da Lista já traz
                self.assertEqual(f, esperado)
        self.assertEqual(radar.fichas(CFG, self.b, ["nao-existe"], AGORA), {})


class NovoLinhaNuncaVelha(ListaIgual):
    """Um teste por jeito de mudar um processo: a abertura seguinte é igual à do caminho antigo."""

    def setUp(self):
        self.b = _novo()
        _variado(self.b, dias=25)
        self.igual(self.b, dias=30)
        self.assertGreater(self.b.con.execute("SELECT count(*) FROM linhas").fetchone()[0], 80)

    def depois_de(self, nome, fazer, mudou=True):
        antes = json.dumps(self.igual(self.b, dias=30))
        with self.subTest(nome):
            fazer()
            self.assertFalse(self.b.con.in_transaction)
            depois = json.dumps(self.igual(self.b, dias=30, nome=nome))
            if mudou:
                self.assertNotEqual(antes, depois, nome + ": o teste não mudou nada na Lista")

    def test_cada_jeito_de_mudar(self):
        b, vis = self.b, [i["id"] for i in self.igual(self.b, dias=30)]
        livres = [i["id"] for i in self.igual(b, dias=30) if i["situacao"] == "novo" and not i["empresa"]["cnpj"] and i["empresas"]]
        r = {}
        self.depois_de("situação de um", lambda: r.update(b.mudar_situacao(vis[:1], "em_analise")))
        self.depois_de("situação em massa", lambda: r.update(b.mudar_situacao(vis, "visto")))
        self.depois_de("desfazer", lambda: b.desfazer_situacao(r["antes"]))
        self.depois_de("arquivar", lambda: b.mudar_situacao(vis[5:7], "arquivado", motivo="outro"))
        self.depois_de("valor digitado", lambda: b.completar(vis[1], "valor_causa", 777777))
        self.depois_de("data digitada", lambda: b.completar(vis[2], "data_ajuizamento", "2026-09-09"))
        self.depois_de("UF da área logada", lambda: b.completar_fonte(livres[5], "uf", "RJ", "PJe dados do processo"))
        novo = {"processo": livres[0], "canal": "whatsapp", "valor": "11 0000-0009", "fonte": "PJe", "data": "2026-12-01", "empresa": "x"}
        self.depois_de("contato novo", lambda: b.guardar_contato(novo))
        ids = []
        self.depois_de("copiar contato", lambda: ids.extend(b.copiar_contatos(livres[0], livres[1:3])))
        self.depois_de("desfazer a cópia", lambda: b.desfazer_copia(ids))

        def descartar():
            b.con.execute("UPDATE contatos SET validacao = 'descartado' WHERE processo = ?", (livres[0],))
            b.con.commit()
        self.depois_de("descartar contato", descartar)

        def cnpj():
            nome = json.loads(b.con.execute("SELECT dados FROM leads WHERE processo = ?", (livres[4],)).fetchone()[0])["empresas"][0]
            self.assertGreater(radar.usar_cnpj(b, nome, CNPJ_B, "ana"), 0)
        self.depois_de("CNPJ confirmado", cnpj)
        self.depois_de("pedido à área logada", lambda: b.area_registrar_pedido("p2", {vis[10]: ["valor"]}, 1, "y.md"))
        self.depois_de("cancelar o pedido", lambda: b.area_cancelar("p2"))
        self.depois_de("resposta da área logada", lambda: b.area_registrar_resposta([{"processo": vis[11], "dado": "valor", "resultado": "nao_consta"}]))
        self.depois_de("CNJ", lambda: b.gravar_no_lead(vis[12], "cnj", {"ajuizado": "2026-08-08", "andamento": "transito"}))
        self.depois_de("histórico do Diário", lambda: b.gravar_no_lead(vis[13], "diario_hist", {"distribuicao": "2026-08-07"}))

        def do_outro():
            troca._aplicar(b, {"t": "sit", "p": vis[14], "s": "virou_cliente", "q": "2027-01-01T00:00:00", "por": "João", "vp": "João", "vq": "2027-01-01T00:00:00"}, set(), "PC-B")
            b.con.commit()
        self.depois_de("troca entre computadores", do_outro)
        self.depois_de("saiu do critério", lambda: (b.con.execute("UPDATE leads SET fora_criterio = 1 WHERE processo = ?", (vis[15],)), b.con.commit()))
        self.depois_de("voltou ao critério", lambda: (b.con.execute("UPDATE leads SET fora_criterio = 0 WHERE processo = ?", (vis[15],)), b.con.commit()))
        self.depois_de("processo novo", lambda: b.guardar_leads([{"processo": _num(9000), "tribunal": "TRT2", "vara": "1ª", "empresas": ["Nova Fictícia"], "data_publicacao": HOJE.isoformat(),
                                                                "visto_em": "2026-12-21T09:00:00"}], "2026-12-21T09:00:00"))
        self.depois_de("resumir (limpeza)", lambda: b._resumir(vis[:50]), mudou=False)
        self.assertEqual(b.con.execute("SELECT count(*) FROM linhas WHERE processo = ?", (vis[20],)).fetchone()[0], 1)
        self.depois_de("apagar (limpeza)", lambda: b.limpeza_automatica(6, 24, hoje=HOJE + dt.timedelta(days=900)))
        self.assertEqual(b.con.execute("SELECT count(*) FROM linhas WHERE processo NOT IN (SELECT processo FROM leads)").fetchone()[0], 0)

    def test_linha_de_outra_versao_e_refeita(self):
        self.b.con.execute("UPDATE linhas SET versao = '0.0.1', linha = '{\"id\":\"velha\"}'")
        self.b.con.commit()
        self.assertNotIn("velha", json.dumps(self.igual(self.b, dias=30)))
        self.assertEqual(self.b.con.execute("SELECT count(*) FROM linhas WHERE versao = '0.0.1' AND dia >= '2026-11-25'").fetchone()[0], 0)

    def test_gatilhos_das_tres_tabelas_e_nenhum_replace(self):
        tem = {(t, re.search(r"AFTER (INSERT|UPDATE|DELETE)( OF)?", s).groups()) for t, s in
               self.b.con.execute("SELECT tbl_name, sql FROM sqlite_master WHERE type = 'trigger' AND sql LIKE '%FROM linhas%'")}
        self.assertEqual(tem, {(t, (g, None)) for t in ("leads", "contatos", "area_logada") for g in ("INSERT", "UPDATE", "DELETE")})
        for arq in glob.glob(os.path.join(_ROBO_, "lexsuite", "*.py")):
            texto = open(arq, encoding="utf-8").read()
            self.assertIsNone(re.search(r"REPLACE INTO (leads|contatos|area_logada)\b", texto), arq)
            self.assertNotRegex(texto, r"DROP TABLE (IF EXISTS )?(linhas|busca)\b")

    def test_so_guarda_os_ultimos_100_dias(self):
        b = _novo()
        _variado(b, dias=130)
        radar.montar_lista(CFG, b, AGORA, dias=90, prefs=CENARIOS["padrão"])
        b.limpar_linhas(HOJE + dt.timedelta(days=60))
        mais_velho = b.con.execute("SELECT min(max(dia, substr(quando, 1, 10))) FROM linhas").fetchone()[0]
        self.assertGreaterEqual(mais_velho, (HOJE - dt.timedelta(days=40)).isoformat())
        self.igual(b, dias=90)


class NovoJanelaLonga(ListaIgual):
    """Revisão da fatia 2: o mínimo de ações aceita janela de até 365 dias, e a linha pronta só fica guardada por 100."""
    LONGA = _prefs(minimo_acoes=3, janela_dias=365)

    def setUp(self):
        self.b = _novo()
        _variado(self.b, dias=300)

    def test_conta_igual_e_so_abre_cada_processo_uma_vez(self):
        self.igual(self.b, dias=30, prefs=self.LONGA)
        n = self.b.con.execute("SELECT count(*), sum(linha IS NULL) FROM linhas").fetchone()
        self.assertEqual(n[0], self.b.con.execute("SELECT count(*) FROM leads").fetchone()[0])
        self.assertGreater(n[1], 900)  # dos antigos ficam só os nomes, não a linha
        with mock.patch.object(bd.Banco, "leads_para_linha", side_effect=AssertionError("abriu os processos de novo")):
            radar.montar_lista(CFG, self.b, AGORA, dias=30, prefs=self.LONGA)
            with mock.patch.object(bd.Banco, "linhas_do_periodo", side_effect=AssertionError("a ficha não conta o banco")):
                self.assertEqual(len(radar.fichas(CFG, self.b, [_num(1), _num(2)], AGORA, prefs=self.LONGA)), 2)
        self.igual(self.b, dias=90, prefs=self.LONGA)  # quem só tinha os nomes vira linha inteira quando a Lista pede
        self.b.mudar_situacao([_num(900)], "visto")
        self.igual(self.b, dias=30, prefs=self.LONGA)

    def test_limpeza_guarda_os_nomes_da_janela_e_tira_a_linha(self):
        cfg = {"radar": dict(CFG["radar"], dias_na_pagina=90)}
        with mock.patch.object(radar, "_prefs_por_area", return_value=lambda area: self.LONGA):
            radar.preparar_linhas(cfg, self.b, AGORA)
            radar.preparar_linhas(cfg, self.b, AGORA + dt.timedelta(days=60))
        limite = (HOJE - dt.timedelta(days=40)).isoformat()
        velhas = self.b.con.execute("SELECT count(*), sum(linha IS NOT NULL) FROM linhas WHERE dia < ? AND quando < ?", (limite, limite)).fetchone()
        self.assertGreater(velhas[0], 900)
        self.assertEqual(velhas[1], 0)
        with mock.patch.object(radar, "_prefs_por_area", return_value=lambda area: _prefs()):
            radar.preparar_linhas(cfg, self.b, AGORA + dt.timedelta(days=60))
        self.assertEqual(self.b.con.execute("SELECT count(*) FROM linhas WHERE dia < ? AND quando < ?", (limite, limite)).fetchone()[0], 0)


class NovoBancoOcupado(ListaIgual):
    def test_responde_certo_sem_conseguir_guardar(self):
        b = _novo()
        _variado(b, dias=25)
        arq = b.con.execute("PRAGMA database_list").fetchone()[2]
        outro = sqlite3.connect(arq)
        outro.execute("BEGIN IMMEDIATE")
        t0 = time.monotonic()
        try:
            self.igual(b, dias=30, prefs=CENARIOS["mínimo de 3 em 30 dias"])
        finally:
            outro.rollback()
        self.assertLess(time.monotonic() - t0, 5)
        self.assertEqual(b.con.execute("SELECT count(*) FROM linhas").fetchone()[0], 0)
        self.igual(b, dias=30)
        self.assertGreater(b.con.execute("SELECT count(*) FROM linhas").fetchone()[0], 80)
        self.assertEqual(b.con.execute("PRAGMA busy_timeout").fetchone()[0], 30000)  # a espera de sempre volta

    def test_leitura_gravando_e_lista_montando_em_dois_processos(self):
        """Um processo grava e muda situações; aqui a Lista monta sem parar. Nenhuma recusa, nenhuma linha velha, espera curta."""
        b = _novo()
        _variado(b, dias=25)
        arq = b.con.execute("PRAGMA database_list").fetchone()[2]
        codigo = f"""
import sys, time
sys.path.insert(0, {_ROBO_!r}); sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})
from lexsuite import banco as bd
from test_v0760_lista import _num, HOJE
b, pior, st = bd.Banco({arq!r}), 0, ("visto", "em_contato", "em_analise")
fim, n = time.monotonic() + 6, 0
while time.monotonic() < fim:
    n += 1
    t = time.monotonic()
    b.guardar_leads([{{"processo": _num(20000 + n * 100 + j), "tribunal": "TRT2", "vara": "1a", "empresas": ["Nova Ficticia"], "data_publicacao": HOJE.isoformat(), "visto_em": "2026-12-21T09:00:00"}} for j in range(60)], "2026-12-21T09:00:00")
    b.mudar_situacao([_num(k) for k in range(1, 90)], st[n % 3])
    pior = max(pior, time.monotonic() - t)
    time.sleep(0.02)
print(n, round(pior * 1000))
"""
        p = subprocess.Popen([sys.executable, "-W", "ignore", "-c", codigo], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        voltas, pior = 0, 0
        while p.poll() is None:
            t = time.monotonic()
            pag = radar.montar_lista(CFG, b, AGORA, dias=30, respirar=True)
            pior = max(pior, time.monotonic() - t)
            json.loads("[" + ",".join(pag["itens_prontos"]) + "]")
            voltas += 1
        saida, erro = p.communicate()
        self.assertEqual(p.returncode, 0, erro[-500:])
        self.assertGreater(voltas, 3)
        gravou, espera = map(int, saida.split())
        self.assertGreater(gravou, 5)
        self.assertLess(espera, 600, "duas gravações seguidas da leitura esperaram demais")  # cada uma abaixo de 300 ms
        self.igual(b, dias=30)


class NovoRotasDaLista(ServidorTeste):
    def setUp(self):
        super().setUp()
        self.b = bd.Banco(self.srv.caminho_db)
        ontem = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        self.b.guardar_leads([{"processo": _num(k), "tribunal": "TRT2", "vara": "1ª", "empresas": [f"Empresa Fictícia {k}"], "data_publicacao": ontem, "valor_causa": k * 1000,
                               "visto_em": ontem + "T08:00:00", "link": "https://example.com"} for k in range(1, 31)], ontem)

    def config(self, **radar_):
        arq = self.srv.caminho_config
        cfg = json.load(open(arq, encoding="utf-8")) if os.path.exists(arq) else {}
        cfg.setdefault("radar", {}).update(radar_)
        json.dump(cfg, open(arq, "w", encoding="utf-8"))

    def test_dados_formato_2_e_a_chave_desligada_responde_como_antes(self):
        self.config(tribunais=["TRT2"])
        leve = self.pedir("GET", "/dados?dias=7")
        self.config(tribunais=["TRT2"], lista_leve=False)
        antiga = self.pedir("GET", "/dados?dias=7")
        self.assertEqual((leve["formato"], antiga.get("formato")), (2, None))
        self.assertEqual([i["id"] for i in leve["itens"]], [i["id"] for i in antiga["itens"]])
        self.assertEqual(len(leve["itens"]), 30)
        self.assertTrue(all(i["ficha"] is False and "contatos" not in i for i in leve["itens"]))
        self.assertTrue(all("ficha" not in i and "contatos" in i for i in antiga["itens"]))
        self.assertEqual(set(leve) - {"formato"}, set(antiga))
        self.assertEqual({k: leve[k] for k in ("dia", "desde", "inicios", "prefs", "excluidas", "valor_minimo_area", "tribunais", "nunca_lidos")},
                         {k: antiga[k] for k in ("dia", "desde", "inicios", "prefs", "excluidas", "valor_minimo_area", "tribunais", "nunca_lidos")})

    def test_ficha_fichas_apagado_e_limite(self):
        f = self.pedir("GET", "/ficha?processo=" + _num(3))
        self.assertTrue(f["ok"])
        self.assertEqual((f["item"]["id"], f["item"]["ficha"], f["item"]["link_djen"]), (_num(3), True, "https://example.com"))
        self.assertEqual(self.pedir("GET", "/ficha?processo=nao-existe"), {"ok": False, "motivo": "apagado"})
        r = self.pedir("POST", "/fichas", {"processos": [_num(5), "nao-existe", _num(4)]})
        self.assertEqual((r["ok"], [i["id"] for i in r["itens"]]), (True, [_num(5), _num(4)]))
        r = self.pedir("POST", "/fichas", {"processos": [str(k) for k in range(2001)]})
        self.assertFalse(r["ok"])
        self.assertIn("2.000", r["motivo"])

    def test_ver_a_ficha_nao_refaz_a_parte_guardada(self):
        self.pedir("GET", "/dados?dias=7")
        with mock.patch.object(type(self.srv), "invalidar_fixo") as inv:
            self.pedir("POST", "/fichas", {"processos": [_num(5)]})
        inv.assert_not_called()


class NovoSemAcento(unittest.TestCase):
    def test_mais_rapido_e_igual_letra_a_letra(self):
        import unicodedata
        from lexsuite import classificar as cl

        def antigo(s):
            return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")
        for n in range(0x20, 0x30000):
            if 0xD800 <= n < 0xE000:
                continue
            s = "a" + chr(n) + "é"
            if antigo(s) != cl.sem_acento(s):
                self.fail(f"U+{n:04X}")
        for s in ("", None, "ACAO LTDA", "Ação & Cia – São João", "Ω ação", "a\u0301b"):
            self.assertEqual(cl.sem_acento(s), antigo(s))
        with mock.patch.object(cl.unicodedata, "category", side_effect=AssertionError("foi letra a letra")):
            self.assertEqual(cl.sem_acento("Metalúrgica São João Ltda"), "Metalurgica Sao Joao Ltda")


class NovoLinhasNoFimDaLeitura(ListaIgual):
    def test_prepara_o_periodo_da_tela_e_a_abertura_nao_monta_nada(self):
        b = _novo()
        _variado(b)
        cfg = {"radar": dict(CFG["radar"], dias_na_pagina=30)}
        self.assertGreater(radar.preparar_linhas(cfg, b, AGORA), 80)
        with mock.patch.object(radar, "item_de_lead", side_effect=AssertionError("montou de novo")):
            pag = radar.montar_lista(cfg, b, AGORA)
        self.assertGreater(len(pag["itens_prontos"]), 40)
        self.assertEqual(radar.preparar_linhas(cfg, b, AGORA), 0)

    def test_para_quando_pedem_e_nada_quebra(self):
        b = _novo()
        _variado(b)
        self.assertEqual(radar.preparar_linhas(CFG, b, AGORA, parar=lambda: True), 0)
        self.assertEqual(radar.preparar_linhas({"radar": dict(CFG["radar"], lista_leve=False)}, b, AGORA), 0)
        self.igual(b, dias=30)


if __name__ == "__main__":
    unittest.main()
