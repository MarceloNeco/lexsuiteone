"""0.7.56 (desenho da Arquitetura, `documentacao/DESENHO-0.7.56-2026-12-20.md`; dono: "Pode, três versões" e "Começar a 0.7.56"):
navegar durante a leitura e banco que não fica lento, SEM mudar o jeito de gravar o banco.
Rede de proteção (fotos do comportamento de hoje) e testes de cada parte:
- C: três índices e filtro direto por data com o MESMO resultado do filtro de hoje (foto da Lista para 1, 7, 15, 30 e 90 dias);
- B: nenhuma gravação fica aberta enquanto o programa espera a internet (antes, marcar situação durante o histórico do Diário
  esperava até 30 s e falhava);
- D: o que não depende do período (Agendador do Windows, pastas, sazonalidade) é guardado 5 minutos e refeito quando muda;
- A: "Ler o Diário agora" em processo à parte, com volta automática para o jeito de hoje se o processo não começar.
Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)

from lexsuite import app, banco as bd, radar  # noqa: E402

HOJE = dt.date(2026, 12, 21)

_SQL_ANTIGO = ("SELECT processo FROM leads NOT INDEXED WHERE coalesce(fora_criterio, 0) = 0 AND (CASE WHEN data GLOB "
               "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*' THEN substr(data, 1, 10) ELSE substr(primeira_vez, 1, 10) END) >= ? "
               "ORDER BY primeira_vez DESC")


def _banco_variado():
    """Processos FICTÍCIOS com data no formato, data vazia, data fora do formato, data com hora e fora do critério."""
    b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
    linhas, k = [], 0
    for n in range(120):
        d = (HOJE - dt.timedelta(days=n)).isoformat()
        for data, prim in ((d, d + "T08:00:00"), ("", d + "T09:00:00"), ("18/12/2026", d + "T10:00:00"), (d + " 10:00", d + "T11:00:00"),
                           (d, d + "T08:00:00"), ("", d + "T08:00:00")):  # empates: o mesmo instante de chegada (uma leitura grava vários)
            k += 1
            proc = f"{k:07d}-11.2026.5.09.0001"
            linhas.append((proc, prim, "TRT9", "", json.dumps({"processo": proc}), "novo", "trabalhista", data, "", "", k % 17 == 0))
    b.con.executemany("INSERT INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor, "
                      "fora_criterio) VALUES (?,?,?,?,?,?,?,?,?,?,?)", linhas)
    b.con.commit()
    return b


class FotoDaLista(unittest.TestCase):
    """Rede de proteção: o filtro novo (com índice) devolve o mesmo conjunto, na mesma ordem, que o filtro de hoje."""

    def test_mesmo_resultado_para_cada_periodo(self):
        b = _banco_variado()
        for dias in (1, 7, 15, 30, 90):
            desde = radar.inicio_periodo(HOJE, dias)
            esperado = [r[0] for r in b.con.execute(_SQL_ANTIGO, (desde,))]
            obtido = [x["processo"] for x in b.todos_leads(desde_diario=desde)]
            self.assertEqual(obtido, esperado, f"{dias} dias")
            self.assertTrue(esperado, dias)

    def test_chave_desligada_usa_o_filtro_de_hoje(self):
        b = _banco_variado()
        desde = radar.inicio_periodo(HOJE, 7)
        with mock.patch.object(bd, "FILTRO_POR_DATA", False):
            obtido = [x["processo"] for x in b.todos_leads(desde_diario=desde)]
        self.assertEqual(obtido, [r[0] for r in b.con.execute(_SQL_ANTIGO, (desde,))])


class Indices(unittest.TestCase):
    def test_tres_indices_e_versao_756(self):
        b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        nomes = {r[1] for t in ("leads", "execucoes") for r in b.con.execute(f"PRAGMA index_list({t})")}  # nosec B608
        for n in ("leads_data", "leads_primeira_vez", "execucoes_tipo_quando"):
            self.assertIn(n, nomes)
        self.assertGreaterEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 756)

    def test_consulta_do_periodo_usa_o_indice(self):
        b = _banco_variado()
        plano = " ".join(str(r) for r in b.con.execute("EXPLAIN QUERY PLAN " + b.sql_periodo()[0], b.sql_periodo()[1]("2026-12-14")))
        self.assertIn("leads_data", plano)
        self.assertIn("leads_primeira_vez", plano)


class GravacaoNaoFicaAberta(unittest.TestCase):
    """B: entre abrir uma gravação e confirmar não pode haver pedido à internet (o histórico do Diário fazia até 120 pedidos com a
    gravação aberta; marcar situação na tela esperava 30 s e falhava)."""

    def test_tela_grava_enquanto_o_historico_espera_a_internet(self):
        caminho = os.path.join(tempfile.mkdtemp(), "t.db")
        b = bd.Banco(caminho)
        for n in range(3):
            proc = f"999000{n}-11.2026.5.02.0001"
            b.guardar_lead({"processo": proc, "tribunal": "TRT2", "vara": "1ª Vara (fictícia)", "empresas": ["Empresa Ficticia Ltda"],
                            "data_publicacao": "2026-11-16", "cnpjs": [], "texto_curto": "audiência de conciliação designada",
                            "tipo": "Intimação"}, "2026-11-16")
        gravou = []

        def historico(proc, *_a):
            outra = sqlite3.connect(caminho, timeout=0.3)
            try:
                outra.execute("UPDATE leads SET status = 'visto' WHERE processo = ?", (proc,))
                outra.commit()
                gravou.append(True)
            except sqlite3.OperationalError:
                gravou.append(False)
            finally:
                outra.close()
            return {"pub1": "2026-11-10", "pubN": "2026-11-16", "dias": 2, "tipos": [], "distribuicao": ""}

        radar.completar_fontes(b, dt.datetime(2026, 11, 20, 9, 0), consultar=lambda ind, nums: {n: None for n in nums}, historico=historico)
        self.assertEqual(len(gravou), 3)
        self.assertTrue(all(gravou), "a tela conseguiu gravar em cada pedido do histórico: " + str(gravou))

    def test_gravacao_ocupada_tem_mensagem_clara(self):
        self.assertIn("A leitura está gravando; tente de novo em instantes.", open(os.path.join(_ROBO_, "lexsuite", "app.py"), encoding="utf-8").read())


class ServidorTeste(unittest.TestCase):
    def setUp(self):
        import shutil
        self.pasta = tempfile.mkdtemp()
        shutil.copy(os.path.join(_ROBO_, "radar_modelo.html"), self.pasta)
        self.srv = app.Servidor(("127.0.0.1", 0), self.pasta)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.porta = self.srv.server_address[1]

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def pedir(self, metodo, caminho, corpo=None):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=20)
        c.request(metodo, caminho, body=json.dumps(corpo) if corpo is not None else None,
                  headers={"Content-Type": "application/json", "X-LexSuite": "1"})
        r = c.getresponse()
        d = r.read()
        c.close()
        return r.status, json.loads(d)


class DadosComParteFixaGuardada(ServidorTeste):
    """D: trocar de período não consulta de novo o Agendador do Windows nem refaz armazenamento e sazonalidade (até 5 minutos ou
    até algo mudar); a tela recebe os mesmos campos de antes."""

    def test_agendador_consultado_uma_vez_e_de_novo_depois_de_salvar(self):
        with mock.patch.object(app.agendar, "agendado", return_value=True) as ag, \
                mock.patch.object(app.armazenamento, "situacao", wraps=app.armazenamento.situacao) as arm:
            _s, d1 = self.pedir("GET", "/dados?dias=1")
            _s, d7 = self.pedir("GET", "/dados?dias=7")
            self.assertEqual(ag.call_count, 1)
            self.assertEqual(arm.call_count, 1)
            for campo in ("armazenamento", "espaco", "historico", "totais_dia", "ultima_tentativa", "criterio", "retorno", "amostras"):
                self.assertIn(campo, d7)
            self.assertEqual(d7["app"]["config"]["agendado"], d1["app"]["config"]["agendado"])
            self.assertEqual(d7["dias"], 7)
            self.pedir("POST", "/config", {"avisar_ao_terminar": False})
            self.pedir("GET", "/dados?dias=7")
            self.assertEqual(ag.call_count, 2, "salvar a Configuração refaz a parte fixa")

    def test_chave_desligada_refaz_tudo(self):
        cfg = self.srv.config()
        cfg["radar"]["dados_fixos_guardados"] = False
        with open(self.srv.caminho_config, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        with mock.patch.object(app.agendar, "agendado", return_value=True) as ag:
            self.pedir("GET", "/dados?dias=1")
            self.pedir("GET", "/dados?dias=7")
        self.assertEqual(ag.call_count, 2)

    def test_tempo_e_tamanho_vao_ao_registro_tecnico(self):
        self.pedir("GET", "/dados?dias=3")
        b = bd.Banco(self.srv.caminho_db)
        m = b.execucoes("dados_medida", 5)
        self.assertTrue(m)
        self.assertEqual(set(m[0]), {"quando", "tipo", "dias", "visao", "ms", "kb", "itens"})


class _FilhoFalso:
    """Faz o papel do processo da leitura: escreve saida/leitura.json como o `cmd_radar` faz (com um Estado de verdade)."""

    def __init__(self, arquivo, escreve=True, resultado=True, rapido=False):
        self.pid = 999999
        self._fim = threading.Event()
        self.returncode = None

        def correr():
            if escreve:
                e = app.Estado(arquivo=arquivo, origem="botão")
                with mock.patch.object(app.os, "getpid", return_value=self.pid):
                    e.comecar()
                    e.aviso("Radar: lista de distribuição de TRT9 (fictícia)")
                    time.sleep(0 if rapido else 0.3)
                    if resultado:
                        e.terminar({"pt": "Leitura fictícia: 3 processos novos.", "en": "Fictitious reading.", "quando": "2026-12-21T09:00"})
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


class LeituraEmProcesso(ServidorTeste):
    """A: o botão abre a leitura num processo à parte (a tela fica livre); se o processo não começar, a tela lê como antes."""

    def _rodar(self, filho):
        criados = []

        def popen(cmd, **kw):
            criados.append((cmd, kw))
            return filho(self.srv.arquivo_andamento)
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", side_effect=popen), \
                mock.patch.object(app, "processo_vivo", return_value=True), mock.patch.object(app, "ESPERA_PROCESSO_S", 1.0):
            self.assertTrue(self.srv.rodar(origem="botão"))
            for _ in range(80):
                if not self.srv.estado_atual().get("rodando") and (self.srv.estado.situacao or self.srv.estado.erro):
                    break
                time.sleep(0.1)
        return criados

    def test_processo_a_parte_e_resultado_na_tela(self):
        criados = self._rodar(lambda arq: _FilhoFalso(arq))
        self.assertEqual(len(criados), 1)
        cmd, kw = criados[0]
        self.assertIn("radar", cmd)
        self.assertIn("--origem", cmd)
        self.assertEqual(self.srv.estado.situacao["pt"], "Leitura fictícia: 3 processos novos.")
        self.assertFalse(self.srv.estado.rodando)

    def test_leitura_rapida_que_termina_antes_de_a_tela_olhar(self):
        # achado no teste de verdade: leitura que termina num instante (ex.: falta o código de cliente) não pode cair na volta
        with mock.patch.object(radar, "executar") as ex:
            self._rodar(lambda arq: _FilhoFalso(arq, rapido=True))
        self.assertFalse(ex.called)
        self.assertEqual(self.srv.estado.situacao["pt"], "Leitura fictícia: 3 processos novos.")
        self.assertNotIn("leitura_processo", self.srv.sinais)

    def test_volta_para_o_jeito_de_hoje_se_o_processo_nao_comecar(self):
        with mock.patch.object(radar, "executar", return_value={"pt": "Lida pela tela.", "en": "x", "quando": "2026-12-21T09:00"}) as ex:
            self._rodar(lambda arq: _FilhoFalso(arq, escreve=False))
        self.assertTrue(ex.called, "a tela leu do jeito de antes")
        self.assertEqual(self.srv.estado.situacao["pt"], "Lida pela tela.")
        self.assertIn("leitura_processo", self.srv.sinais)

    def test_chave_desligada_le_do_jeito_de_hoje(self):
        cfg = self.srv.config()
        cfg["radar"]["leitura_em_processo"] = False
        with open(self.srv.caminho_config, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        with mock.patch.object(radar, "executar", return_value={"pt": "Lida pela tela.", "en": "x", "quando": "2026-12-21T09:00"}), \
                mock.patch.object(app.subprocess, "Popen") as po, mock.patch.object(app, "_pode_processo", return_value=True):
            self.srv.rodar(origem="botão")
            for _ in range(50):
                if self.srv.estado.situacao:
                    break
                time.sleep(0.1)
        self.assertFalse(po.called)

    def test_com_a_leitura_do_processo_nada_que_mexe_nos_arquivos_passa(self):
        # revisão (bloqueio 1): Atualizar, Trazer do escritório e conferir a licença esperam a leitura do processo à parte,
        # inclusive nos primeiros segundos, antes de o processo escrever a 1ª linha
        self.srv.processo_leitura = object()
        try:
            self.assertTrue(self.srv.leitura_ativa())
            for caminho in ("/atualizar", "/troca/juntar"):
                _st, r = self.pedir("POST", caminho, {})
                self.assertFalse(r.get("ok"), caminho)
            _st, r = self.pedir("POST", "/sair", {})
            self.assertFalse(r.get("ok"))
        finally:
            self.srv.processo_leitura = None

    def test_janela_nao_fecha_com_a_leitura_do_processo(self):
        # revisão (bloqueio 2): vigiar_tela não encerra o programa enquanto a leitura do processo à parte anda
        texto = open(os.path.join(_ROBO_, "lexsuite", "app.py"), encoding="utf-8").read()
        self.assertIn("ocupado = _leitura_ativa(servidor) or", texto)

    def test_resultado_final_fica_no_arquivo(self):
        arq = os.path.join(tempfile.mkdtemp(), "saida", "leitura.json")
        e = app.Estado(arquivo=arq)
        e.comecar()
        e.terminar(erro="O site do CNJ não respondeu.", info={"causa": "governo_fora", "pt": "x", "en": "y", "detalhe": ""})
        d = json.load(open(arq, encoding="utf-8"))
        self.assertFalse(d["rodando"])
        self.assertEqual(d["erro_info"]["causa"], "governo_fora")


class RessalvasDa0755(unittest.TestCase):
    def test_atualizado_em_so_leitura_completa(self):
        b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        b.con.execute("INSERT INTO execucoes VALUES ('2026-12-20T18:04:00', 'radar', '{\"resultado\": \"ok\", \"lidas\": 10}')")
        b.con.execute("INSERT INTO execucoes VALUES ('2026-12-20T19:00:00', 'radar', '{\"resultado\": \"interrompida\", \"lidas\": 3}')")
        b.con.commit()
        self.assertEqual(app._ultima_em(None, b), "2026-12-20T18:04:00")

    def test_reconferir_so_nos_dias_que_a_leitura_percorre(self):
        texto = open(os.path.join(_ROBO_, "lexsuite", "monitor.py"), encoding="utf-8").read()
        self.assertIn("reconferir_dias_sem_processo(sigla, min(dias_uteis(hoje, 10)).isoformat()", texto)


class CmdRadar(unittest.TestCase):
    def test_aceita_a_origem(self):
        texto = open(os.path.join(_ROBO_, "lexsuite_robo.py"), encoding="utf-8").read()
        self.assertIn('s.add_argument("--origem"', texto)


if __name__ == "__main__":
    unittest.main()
