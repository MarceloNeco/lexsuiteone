"""0.7.57 (diagnóstico de 23/Dez, `documentacao/DIAGNOSTICO-RADAR-2026-12-23.md`; dono: "Pode, as duas coisas"):
- barra com todas as etapas (Diários, Receita, CNJ, histórico, gravação) e tempo restante só quando há histórico deste computador;
- a leitura diz quais tribunais ELA cobre e quantos processos já gravou;
- fila de uma leitura e de uma busca de estatísticas (12 horas; interromper cancela);
- busca de estatísticas em processo à parte, com volta automática para o jeito de antes;
- tribunal escolhido e nunca lido é dito pelo nome; recesso forense tem texto próprio.
Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import app, banco as bd, historico, monitor, radar  # noqa: E402
from test_v0756 import ServidorTeste  # noqa: E402

INICIO = "Radar: lista de distribuição de TRT2, TRT15 (últimos 2 dia(s) úteis)"


def _estado():
    e = app.Estado()
    e.comecar()
    return e


def _banco():
    return bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))


class BarraComTodasAsEtapas(unittest.TestCase):
    def test_a_barra_anda_no_cnj_e_no_historico(self):
        e, vistos = _estado(), []
        for m in (INICIO, "  Baixando o caderno TRT2 22/12 (pode levar alguns minutos)...", "  Baixando o caderno TRT15 22/12 (pode levar alguns minutos)...",
                  "  Consultando a Receita para 80 empresa(s) com CNPJ no Diário...", "  Receita: 50 de 80", "  Processos gravados: 120",
                  "  Consultando o CNJ: 40 de 600…", "  Consultando o CNJ: 600 de 600…", "  Histórico do Diário: 1 de até 120…",
                  "  Histórico do Diário: 111 de até 120…", "  Limpando os dados do programa…"):
            e.aviso(m)
            vistos.append(e.como_dict()["progresso"])
        self.assertEqual(vistos, sorted(vistos))
        self.assertEqual(len(set(vistos[4:])), len(vistos[4:]), f"cada passo move a barra: {vistos}")
        self.assertLess(vistos[-1], 100)

    def test_a_etapa_tem_nome_e_ordem(self):
        e = _estado()
        for m, etapa in ((INICIO, "diarios"), ("Consultando a Receita para 3 empresa(s) com CNPJ no Diário...", "receita"),
                         ("Consultando o CNJ: 40 de 80…", "cnj"), ("Histórico do Diário: 1 de até 120…", "historico"),
                         ("Limpando os dados do programa…", "gravacao")):
            e.aviso(m)
            self.assertEqual(e.como_dict()["etapa"], etapa)

    def test_a_etapa_nunca_volta(self):
        e = _estado()
        for m in (INICIO, "Consultando o CNJ: 40 de 80…", "Receita: 25 de 80"):
            e.aviso(m)
        self.assertEqual(e.como_dict()["etapa"], "cnj")

    def test_o_primeiro_dia_de_um_tribunal_nao_conta_como_o_tribunal_inteiro(self):
        e = _estado()
        e.aviso("Radar: lista de distribuição de TRT2 (últimos 5 dia(s) úteis)")
        e.aviso("  Baixando o caderno TRT2 22/12 (pode levar alguns minutos)...")
        um = e.como_dict()["progresso"]
        e.aviso("  Baixando o caderno TRT2 21/12 (pode levar alguns minutos)...")
        self.assertGreater(e.como_dict()["progresso"], um)


class ALeituraDizOQueCobre(unittest.TestCase):
    def test_tribunais_e_processos_gravados(self):
        arq = os.path.join(tempfile.mkdtemp(), "saida", "leitura.json")
        e = app.Estado(arquivo=arq)
        e.comecar()
        e.aviso(INICIO)
        self.assertEqual(e.como_dict()["tribunais"], ["TRT2", "TRT15"])
        self.assertEqual(e.como_dict()["gravados"], 0)
        e.aviso("  Processos gravados: 16081")
        self.assertEqual(e.como_dict()["gravados"], 16081)
        with open(arq, encoding="utf-8") as f:  # a leitura em processo à parte conta pela mesma via
            d = json.load(f)
        self.assertEqual((d["tribunais"], d["gravados"], d["etapa"]), (["TRT2", "TRT15"], 16081, "receita"))

    def test_nova_leitura_comeca_do_zero(self):
        e = _estado()
        e.aviso(INICIO)
        e.aviso("  Processos gravados: 10")
        e.terminar({"pt": "ok"})
        e.comecar()
        d = e.como_dict()
        self.assertEqual((d["tribunais"], d["gravados"], d["etapa"]), ([], 0, ""))


def _medida(banco, tribs, receita=10, fontes=240, gravacao=20):
    banco.registrar("tempo_leitura", {"tribunais": tribs, "receita": receita, "fontes": fontes, "gravacao": gravacao})


class TempoRestante(unittest.TestCase):
    HOJE = dt.date(2026, 11, 20)  # sexta-feira, fora do recesso

    def test_sem_historico_nao_ha_tempo(self):
        b = _banco()
        self.assertIsNone(radar.estimar_tempo(b, ["TRT2"], 5, self.HOJE))
        _medida(b, {"TRT2": [5, 500]})
        self.assertIsNone(radar.estimar_tempo(b, ["TRT2"], 5, self.HOJE), "uma leitura só não basta")

    def test_leitura_longa_aumenta_tambem_a_receita(self):
        """Operação (24/Dez, ressalva 2): quem lê 1 dia por vez e pede 5 via o tempo da Receita de um dia só."""
        b = _banco()
        for _ in range(2):
            _medida(b, {"TRT2": [1, 100]}, receita=60)
        r = radar.estimar_tempo(b, ["TRT2"], 5, self.HOJE)
        n = r["diarios"] / 100
        self.assertGreater(n, 2)
        self.assertEqual(r["receita"], 60 * n)

    def test_tribunal_nunca_medido_nao_ha_tempo(self):
        b = _banco()
        _medida(b, {"TRT2": [5, 500]})
        _medida(b, {"TRT2": [5, 500]})
        self.assertIsNone(radar.estimar_tempo(b, ["TRT2", "TRT15"], 5, self.HOJE))

    def test_conta_so_os_diarios_que_faltam_baixar(self):
        b = _banco()
        _medida(b, {"TRT2": [5, 500]})
        _medida(b, {"TRT2": [1, 100]}, receita=2)  # 2 s por Diário, como a de cima
        tudo = radar.estimar_tempo(b, ["TRT2"], 5, self.HOJE)
        self.assertEqual(tudo, {"diarios": 500, "receita": 10, "fontes": 240, "gravacao": 20})
        for d in monitor.dias_uteis(self.HOJE, 5)[-4:]:
            if d != self.HOJE:
                b.con.execute("INSERT INTO cadernos VALUES ('TRT2', ?, '1', 'x')", (d.isoformat(),))
        b.con.commit()
        self.assertLess(radar.estimar_tempo(b, ["TRT2"], 5, self.HOJE)["diarios"], 500)

    def test_o_tempo_que_falta_cai_com_as_etapas(self):
        e = _estado()
        e.definir_plano({"diarios": 600, "receita": 60, "fontes": 240, "gravacao": 60})
        e.aviso(INICIO)
        self.assertEqual(e.como_dict()["faltam_min"], 16)
        e.aviso("Consultando o CNJ: 40 de 80…")
        self.assertEqual(e.como_dict()["faltam_min"], 5)

    def test_sem_plano_ou_com_a_etapa_estourada_nao_ha_tempo(self):
        e = _estado()
        e.aviso(INICIO)
        self.assertIsNone(e.como_dict()["faltam_min"])
        e.definir_plano({"diarios": 100, "receita": 1, "fontes": 1, "gravacao": 1})
        e.etapa_desde = time.monotonic() - 500
        self.assertIsNone(e.como_dict()["faltam_min"], "passou do previsto: a tela não inventa um número")

    def test_a_leitura_completa_guarda_os_tempos(self):
        b = _banco()

        def coletar(tribs, dias, banco, *a, **k):
            k["tentativas"].append({"tribunal": "TRT2", "causa": "ok", "duracao": 42.0, "baixados": 3, "leu_ate": "2026-11-19"})
            return []
        planos = []
        with mock.patch.object(radar.monitor, "coletar_caderno", side_effect=coletar), mock.patch.object(radar.conta, "verificar"), \
                mock.patch.object(radar.conta, "bloqueio", return_value=""):
            radar.executar({"radar": {"tribunais": ["TRT2"]}}, b, lambda *_: None, None, dias=1, plano=planos.append)
        m = b.execucoes("tempo_leitura", 5)
        self.assertEqual(len(m), 1)
        self.assertEqual(m[0]["tribunais"], {"TRT2": [3, 42.0]})
        self.assertEqual(planos, [], "sem histórico, nenhum plano")


class Fila(ServidorTeste):
    def _ocupar(self):
        self.srv.processo_leitura = object()

    def _livrar(self):
        self.srv.processo_leitura = None

    def test_ler_em_seguida_entra_na_fila_e_comeca_depois(self):
        self._ocupar()
        _st, r = self.pedir("POST", "/rodar", {"em_seguida": True})
        self.assertTrue(r["ok"] and r["na_fila"])
        _st, e = self.pedir("GET", "/estado")
        self.assertEqual(e["fila"]["leitura"]["tribunais"], self.srv.config()["radar"]["tribunais"])
        with mock.patch.object(self.srv, "rodar", return_value=True) as rodar:
            app.conferir_fila(self.srv)
            self.assertFalse(rodar.called, "a leitura de agora ainda não terminou")
            self._livrar()
            app.conferir_fila(self.srv)
            self.assertEqual(rodar.call_count, 1)
            app.conferir_fila(self.srv)
            self.assertEqual(rodar.call_count, 1, "roda uma vez só")

    def test_sem_pedir_a_fila_continua_recusando(self):
        self._ocupar()
        _st, r = self.pedir("POST", "/rodar", {})
        self.assertFalse(r["ok"])
        self.assertFalse(self.srv.estado_atual().get("fila"))
        self._livrar()

    def test_estatisticas_na_fila_depois_da_leitura(self):
        self._ocupar()
        _st, r = self.pedir("POST", "/estatisticas/pedir", {"meses": 1, "em_seguida": True})
        self.assertTrue(r["ok"])
        self.assertGreater(r["na_fila"], 0)
        _st, r = self.pedir("POST", "/estatisticas/ler", {"em_seguida": True})
        self.assertTrue(r["ok"] and r["na_fila"])
        self.pedir("POST", "/rodar", {"em_seguida": True})
        ordem = []
        with mock.patch.object(self.srv, "rodar", side_effect=lambda *a, **k: ordem.append("leitura") or True), \
                mock.patch.object(self.srv, "buscar_estatisticas", side_effect=lambda *a, **k: ordem.append("estatisticas") or True):
            self._livrar()
            app.conferir_fila(self.srv)
            app.conferir_fila(self.srv)
        self.assertEqual(ordem, ["leitura", "estatisticas"])

    def test_interromper_cancela_a_fila(self):
        self._ocupar()
        self.pedir("POST", "/rodar", {"em_seguida": True})
        self.pedir("POST", "/estatisticas/ler", {"em_seguida": True})
        self.pedir("POST", "/interromper", {})
        self.assertEqual(self.srv.fila, {})
        self._livrar()

    def test_cancelar_so_um_item(self):
        self._ocupar()
        self.pedir("POST", "/rodar", {"em_seguida": True})
        self.pedir("POST", "/estatisticas/ler", {"em_seguida": True})
        self.pedir("POST", "/fila/cancelar", {"item": "leitura"})
        self.assertEqual(set(self.srv.fila), {"estatisticas"})
        self._livrar()

    def test_pedido_vale_12_horas(self):
        self.srv.fila = {"leitura": {"quando": (dt.datetime.now() - dt.timedelta(hours=13)).isoformat(timespec="seconds"), "tribunais": ["TRT2"]}}
        with mock.patch.object(self.srv, "rodar") as rodar:
            app.conferir_fila(self.srv)
        self.assertFalse(rodar.called)
        self.assertEqual(self.srv.fila, {})

    def test_se_a_leitura_nao_puder_comecar_o_pedido_fica(self):
        self.srv.fila = {"leitura": {"quando": dt.datetime.now().isoformat(timespec="seconds"), "tribunais": ["TRT2"]}}
        with mock.patch.object(self.srv, "rodar", return_value=False):
            app.conferir_fila(self.srv)
        self.assertIn("leitura", self.srv.fila)

    def test_o_programa_nao_fecha_com_a_fila_cheia(self):
        self.srv.fila = {"leitura": {"quando": dt.datetime.now().isoformat(timespec="seconds"), "tribunais": ["TRT2"]}}
        relogio = iter(range(0, 100000, 15))
        voltas = []

        def dormir(_s):
            voltas.append(1)
            if len(voltas) == 60:
                self.srv.fila = {}
        self.srv.ultimo_pedido = 0
        with mock.patch.object(self.srv, "shutdown"):
            app.vigiar_tela(self.srv, lambda *_: None, limite_s=60, relogio=lambda: next(relogio), dormir=dormir)
        self.assertGreaterEqual(len(voltas), 60)


class _FilhoEstatisticas:
    """Faz o papel do processo da busca: escreve saida/estatisticas.json."""

    def __init__(self, arquivo, escreve=True):
        self.pid, self.returncode, self._fim = 999998, None, threading.Event()

        def correr():
            if escreve:
                for d in ({"rodando": True, "k": 1, "total": 4, "tribunal": "TRT2", "data": "2026-11-19"},
                          {"rodando": False, "k": 4, "total": 4, "ultimo": {"lidos": 4, "sem_diario": 0, "erros": 0, "novas": 7}, "erro": "", "fim": "x"}):
                    app.gravar_andamento_estatisticas(arquivo, d, pid=self.pid)
                    time.sleep(0.3)
            self.returncode = 0
            self._fim.set()
        threading.Thread(target=correr, daemon=True).start()

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self._fim.wait(timeout)
        return self.returncode

    def kill(self):
        self.returncode = -9
        self._fim.set()


class EstatisticasEmProcesso(ServidorTeste):
    def _buscar(self, escreve):
        cmds = []

        def popen(cmd, **kw):
            cmds.append(cmd)
            return _FilhoEstatisticas(self.srv.arquivo_estatisticas, escreve)
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", side_effect=popen), \
                mock.patch.object(app, "ESPERA_PROCESSO_S", 1.0), \
                mock.patch.object(historico, "processar_tudo", return_value={"lidos": 1, "sem_diario": 0, "erros": 0, "novas": 2}) as aqui:
            self.assertTrue(self.srv.buscar_estatisticas())
            andamento = []
            for _ in range(1200):  # até 60 s: abrir o banco num Windows lento passa dos 4 s de antes
                andamento.append(self.srv.hist.get("k"))
                if not self.srv.hist.get("rodando"):
                    break
                time.sleep(0.05)
        return cmds, aqui, andamento

    def test_roda_em_outro_processo_e_a_tela_ve_o_andamento(self):
        cmds, aqui, andamento = self._buscar(True)
        self.assertIn("estatisticas", cmds[0])
        self.assertFalse(aqui.called)
        self.assertIn(1, andamento)
        self.assertEqual(self.srv.hist["ultimo"]["novas"], 7)
        self.assertFalse(self.srv.hist["rodando"])

    def test_se_o_processo_nao_comecar_busca_do_jeito_de_antes(self):
        _cmds, aqui, _a = self._buscar(False)
        self.assertTrue(aqui.called)
        self.assertEqual(self.srv.hist["ultimo"]["novas"], 2)

    def test_pausar_chega_ao_processo(self):
        self.srv.hist.update({"rodando": True, "n": 1})
        self.pedir("POST", "/estatisticas/parar", {})
        self.assertTrue(os.path.exists(self.srv.arquivo_parar_estatisticas))

    def test_chave_desligada_busca_do_jeito_de_antes(self):
        cfg = self.srv.config()
        cfg["radar"]["leitura_em_processo"] = False
        with open(self.srv.caminho_config, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        cmds, aqui, _a = self._buscar(True)
        self.assertEqual(cmds, [])
        self.assertTrue(aqui.called)


class NuncaLidos(ServidorTeste):
    def test_diz_os_escolhidos_que_nunca_foram_lidos(self):
        self.pedir("POST", "/config", {"tribunais": ["TRT2", "TRT15"]})
        _st, d = self.pedir("GET", "/dados?dias=30")
        self.assertEqual(d["nunca_lidos"], ["TRT2", "TRT15"])
        b = bd.Banco(self.srv.caminho_db)
        b.con.execute("INSERT INTO cadernos VALUES ('TRT2', '2026-12-18', '1', 'x')")
        b.con.commit()
        _st, d = self.pedir("GET", "/dados?dias=7")
        self.assertEqual(d["nunca_lidos"], ["TRT15"], "muda na hora, sem esperar a parte guardada")


class Recesso(unittest.TestCase):
    def test_dia_do_recesso(self):
        from lexsuite import prazos
        for d, esperado in ((dt.date(2026, 12, 19), False), (dt.date(2026, 12, 20), True), (dt.date(2027, 1, 6), True), (dt.date(2027, 1, 7), False)):
            self.assertEqual(prazos.recesso_forense(d), esperado, d)

    def test_texto_proprio_no_recesso(self):
        pt, en = radar.texto_a_conferir([{"tribunal": "TRT2", "a_conferir": ["2026-12-21", "2026-12-22"]}])
        self.assertIn("Recesso forense", pt)
        self.assertIn("poucas ou nenhuma publicação", pt)
        self.assertNotIn("incompleto", pt)
        self.assertIn("Year-end court recess", en)

    def test_fora_do_recesso_o_texto_e_o_de_antes_e_os_dois_convivem(self):
        pt, _en = radar.texto_a_conferir([{"tribunal": "TRT9", "a_conferir": ["2026-12-18", "2026-12-21"]}])
        self.assertIn("O Diário TRT9 18/DEZ veio vazio ou incompleto", pt)
        self.assertIn("Recesso forense", pt)
        self.assertEqual(pt.count("21/DEZ"), 1)


class MesIncompleto(unittest.TestCase):
    """Dono, 23/Dez (print da Sazonalidade): mês encerrado que não foi lido até o último dia ganha tracejado vermelho, por tribunal."""

    def _mes(self, linhas, historico_=(), cadernos=()):
        from lexsuite import historico
        b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        b.con.executemany("INSERT INTO estatisticas_diarias (data, tribunal, vara, frente, porte, faixa_valor, novas) VALUES (?,?,'','','','',1)", linhas)
        b.con.executemany("INSERT INTO historico (tribunal, data, situacao) VALUES (?,?,?)", historico_)
        b.con.executemany("INSERT INTO cadernos (tribunal, data) VALUES (?,?)", cadernos)
        b.con.commit()
        return {m["mes"]: m for m in historico.por_mes(b, ["TRT2", "TRT15"])}

    def test_ultimo_dia_util_e_ate_quando_cada_tribunal_foi_lido(self):
        m = self._mes([("2026-11-30", "TRT15"), ("2026-11-18", "TRT2"), ("2026-10-30", "TRT2")])
        self.assertEqual(m["2026-11"]["ultimo_util"], "2026-11-30")
        self.assertEqual(m["2026-11"]["ate_por_tribunal"], {"TRT15": "2026-11-30", "TRT2": "2026-11-18"})
        self.assertEqual(m["2026-10"]["ate_por_tribunal"], {"TRT2": "2026-10-30"})

    def test_dia_sem_diario_ou_sem_processo_conta_como_lido(self):
        m = self._mes([("2026-11-18", "TRT2"), ("2026-11-18", "TRT15")], [("TRT2", "2026-11-30", "sem_diario"), ("TRT15", "2026-11-27", "erro")],
                      [("TRT15", "2026-11-26")])
        self.assertEqual(m["2026-11"]["ate_por_tribunal"], {"TRT2": "2026-11-30", "TRT15": "2026-11-26"})

    def _dias(self, de, ate, menos=()):
        d, fim, r = dt.date.fromisoformat(de), dt.date.fromisoformat(ate), []
        while d <= fim:
            if d.weekday() < 5 and d.isoformat() not in menos:
                r.append(d.isoformat())
            d += dt.timedelta(days=1)
        return r

    def test_dezembro_lido_inteiro_nao_fica_incompleto(self):
        """Revisão: no recesso não há Diário; dezembro lido inteiro dava 14 de 23 dias e ficava vermelho para sempre."""
        com = self._dias("2025-12-01", "2025-12-19", ("2025-12-08",))
        m = self._mes([(d, "TRT2") for d in com], [("TRT2", d, "lido") for d in self._dias("2025-12-01", "2025-12-31")])["2025-12"]
        self.assertGreaterEqual(m["dias_por_tribunal"]["TRT2"], 0.8 * m["dias_uteis"])
        self.assertEqual(m["dias_uteis"], len(com), "sem o recesso e sem o feriado de 08/12 (Dia da Justiça)")

    def test_janeiro_com_recesso_e_dia_sem_diario(self):
        uteis = self._dias("2026-01-07", "2026-01-31")
        m = self._mes([(d, "TRT2") for d in uteis[:8]], [("TRT2", d, "sem_diario") for d in uteis[8:]])["2026-01"]
        self.assertEqual((m["dias_uteis"], m["dias_por_tribunal"]["TRT2"]), (len(uteis), len(uteis)), "dia lido sem processo não é falta de leitura")

    def test_mes_com_buraco_no_meio_continua_incompleto(self):
        uteis = self._dias("2026-03-01", "2026-03-31")
        m = self._mes([(d, "TRT2") for d in uteis[:5] + uteis[-1:]])["2026-03"]
        self.assertLess(m["dias_por_tribunal"]["TRT2"], 0.8 * m["dias_uteis"])

    def test_dezembro_termina_no_recesso(self):
        self.assertEqual(self._mes([("2025-12-05", "TRT2")])["2025-12"]["ultimo_util"], "2025-12-19")

if __name__ == "__main__":
    unittest.main()


class RevisaoDaFila(ServidorTeste):
    def test_fila_mostra_os_tribunais_que_vao_ser_lidos(self):
        self.srv.enfileirar("leitura")
        with open(self.srv.caminho_config, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("radar", {})["tribunais"] = ["TRT15"]
        with open(self.srv.caminho_config, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        self.assertEqual(self.srv.estado_atual()["fila"]["leitura"]["tribunais"], ["TRT15"], "a leitura da fila usa a configuração de agora")

    def test_busca_que_ainda_anda_de_outra_abertura_nao_ganha_uma_segunda(self):
        app.gravar_andamento_estatisticas(self.srv.arquivo_estatisticas, {"rodando": True}, pid=999998)
        with mock.patch.object(app, "processo_vivo", return_value=True), mock.patch.object(app.threading, "Thread") as th:
            self.assertFalse(self.srv.buscar_estatisticas())
            th.assert_not_called()
        with mock.patch.object(app, "processo_vivo", return_value=False), mock.patch.object(app.threading, "Thread") as th:
            self.assertTrue(self.srv.buscar_estatisticas(), "o processo antigo já não existe")
            th.assert_called_once()
