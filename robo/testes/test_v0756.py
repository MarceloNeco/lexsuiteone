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
        self.assertEqual(self.srv.estado.situacao["pt"], "Lida pela tela.")
        # só o processo da leitura não pode abrir: no Windows, o nome do antivírus é perguntado ao PowerShell, que também passa por aqui
        self.assertEqual([c for c in po.call_args_list if "radar" in c.args[0]], [])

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


class BloqueiosDaOperacao(ServidorTeste):
    """23/Dez (revisão da Operação, B1 a B4 e médios): cada teste repete o que a pessoa veria de errado."""

    def _andamento(self, pid, origem):
        os.makedirs(os.path.dirname(self.srv.arquivo_andamento), exist_ok=True)
        agora = dt.datetime.now().isoformat(timespec="seconds")
        with open(self.srv.arquivo_andamento, "w", encoding="utf-8") as f:
            json.dump({"rodando": True, "progresso": 20, "inicio": agora, "fim": None, "mensagens": [], "pid": pid, "origem": origem, "batida": agora}, f)

    def _parar(self):
        return os.path.join(os.path.dirname(self.srv.arquivo_andamento), "parar.json")

    # --- B1
    def test_b1_leitura_do_botao_nao_e_automatica(self):
        self.srv.processo_leitura = mock.Mock(pid=999999)
        try:
            self.assertFalse(self.srv.estado_atual()["externa"], "antes da 1ª linha do processo")
            self.assertFalse(self.srv.estado_atual()["parando"])
            os.makedirs(os.path.dirname(self._parar()), exist_ok=True)
            open(self._parar(), "w", encoding="utf-8").close()
            self.assertTrue(self.srv.estado_atual()["parando"], "o Interromper dos primeiros segundos aparece")
            os.remove(self._parar())
            self._andamento(999999, "tela (horário das 07:00)")
            with mock.patch.object(app, "processo_vivo", return_value=True):
                self.assertFalse(self.srv.estado_atual()["externa"], "o processo aberto por esta tela")
        finally:
            self.srv.processo_leitura = None

    def test_b1_leitura_do_windows_continua_automatica(self):
        self._andamento(999998, "agendada")
        with mock.patch.object(app, "processo_vivo", return_value=True):
            self.assertTrue(self.srv.estado_atual()["externa"])
        self._andamento(999998, "botão")  # o botão de outra janela do RADAR também não é "automática"
        with mock.patch.object(app, "processo_vivo", return_value=True):
            self.assertFalse(self.srv.estado_atual()["externa"])

    # --- B2
    def _filho_que_sai(self, codigo, escreve_outra):
        """O processo aberto pela tela sai sem ler, porque a leitura agendada começou antes dele."""
        def popen(_cmd, **_kw):
            if escreve_outra:
                self._andamento(999998, "agendada")
            return mock.Mock(pid=999999, returncode=codigo, poll=lambda: codigo)
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", side_effect=popen), \
                mock.patch.object(app, "processo_vivo", side_effect=lambda pid: int(pid) == 999998), \
                mock.patch.object(self.srv, "_rodar_aqui") as aqui, mock.patch.object(app, "sinal_do_computador") as sinal:
            self.assertTrue(self.srv.rodar(origem="botão"))
            for _ in range(50):
                if self.srv.processo_leitura is None:
                    break
                time.sleep(0.05)
            self.assertIsNone(self.srv.processo_leitura)
            self.assertFalse(self.srv.estado.rodando)
            aqui.assert_not_called()
            sinal.assert_not_called()

    def test_b2_com_outra_leitura_viva_nao_le_em_paralelo(self):
        self._filho_que_sai(0, True)

    def test_b2_a_outra_ja_terminou_quando_a_tela_olha(self):
        self._filho_que_sai(app.SAIDA_OUTRA_LEITURA, False)

    def test_b2_processo_diz_que_ja_ha_leitura(self):
        import lexsuite_robo
        with mock.patch.object(lexsuite_robo, "AQUI", self.pasta), mock.patch.object(app, "leitura_em_outro_processo", return_value={"pid": 1}):
            a = mock.Mock(config=self.srv.caminho_config, diagnostico=False, agendado=False, origem="botão", dias=None, sem_cnpj=False)
            with self.assertRaises(SystemExit) as e:
                lexsuite_robo.cmd_radar(a)
            self.assertEqual(e.exception.code, app.SAIDA_OUTRA_LEITURA)
            a.origem = None
            self.assertIsNone(lexsuite_robo.cmd_radar(a), "agendada ou à mão: sai sem erro, como antes")

    def test_b2_pelo_programa_inteiro_com_outra_leitura_viva(self):
        """Revisão: o código tem de passar pelo `main` (que troca os outros erros por 1 e avisa no Windows)."""
        import lexsuite_robo
        with mock.patch.object(lexsuite_robo, "AQUI", self.pasta), mock.patch.object(app, "leitura_em_outro_processo", return_value={"pid": 1}), \
                mock.patch.object(lexsuite_robo, "ligar_registro"), mock.patch.object(lexsuite_robo, "_avisar_erro") as aviso, \
                self.assertRaises(SystemExit) as e:
            lexsuite_robo.main(["radar", "--origem", "botão", "--config", self.srv.caminho_config])
        self.assertEqual(e.exception.code, app.SAIDA_OUTRA_LEITURA)
        aviso.assert_not_called()

    # --- Arquitetura (23/Dez, complemento da anamnese, item c)
    def test_computador_que_dormiu_nao_encerra_a_leitura(self):
        """Dormiu 3 horas: a última batida é velha no relógio, mas a leitura volta a andar; a tela não pode encerrá-la ao acordar."""
        self._andamento(999999, "botão")
        with open(self.srv.arquivo_andamento, encoding="utf-8") as f:
            d = json.load(f)
        velha = (dt.datetime.now() - dt.timedelta(hours=3)).isoformat(timespec="seconds")
        with open(self.srv.arquivo_andamento, "w", encoding="utf-8") as f:
            json.dump(dict(d, batida=velha), f)
        voltas = []

        def esperar(timeout):
            voltas.append(1)
            if len(voltas) == 1:  # acabou de acordar
                raise app.subprocess.TimeoutExpired("x", timeout)
            with open(self.srv.arquivo_andamento, "w", encoding="utf-8") as f:
                json.dump(dict(d, rodando=False, fim="2026-12-23T10:00:00", situacao={}), f)
        proc = mock.Mock(pid=999999, returncode=0, wait=esperar, poll=lambda: 0 if len(voltas) > 1 else None)
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", return_value=proc), \
                mock.patch.object(app, "processo_vivo", return_value=False), mock.patch.object(app, "_matar") as matar:
            self.assertTrue(self.srv.rodar(origem="botão"))
            for _ in range(60):
                if self.srv.processo_leitura is None:
                    break
                time.sleep(0.05)
        matar.assert_not_called()

    def test_leitura_pendurada_continua_sendo_encerrada(self):
        self._andamento(999999, "botão")
        proc = mock.Mock(pid=999999, returncode=None, poll=lambda: None)
        proc.wait.side_effect = app.subprocess.TimeoutExpired("x", 30)
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", return_value=proc), \
                mock.patch.object(app, "processo_vivo", return_value=False), mock.patch.object(app, "_matar") as matar:
            self.assertTrue(self.srv.rodar(origem="botão"))
            for _ in range(60):
                if self.srv.processo_leitura is None:
                    break
                time.sleep(0.05)
        matar.assert_called_once()
        self.assertEqual(sum(c.kwargs.get("timeout") or 0 for c in proc.wait.call_args_list), 45 * 60, "45 minutos acordado, sem nenhuma batida nova")

    def test_sinal_do_antivirus_nao_segura_o_salvar_regras(self):
        livre = []

        def sinal(*_a, **_k):
            def outra():  # em outra thread: a trava deixa a mesma thread entrar de novo
                ok = app._TRAVA_REGRAS.acquire(timeout=1)
                if ok:
                    app._TRAVA_REGRAS.release()
                livre.append(ok)
            th = threading.Thread(target=outra)
            th.start()
            th.join()
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app.subprocess, "Popen", side_effect=OSError("barrado")), \
                mock.patch.object(self.srv, "_rodar_aqui") as aqui, mock.patch.object(app, "sinal_do_computador", side_effect=sinal):
            self.assertTrue(self.srv.rodar(origem="botão"))
            for _ in range(60):
                if livre and aqui.called:
                    break
                time.sleep(0.05)
        self.assertEqual(livre, [True], "o envio pela internet não pode segurar a trava das regras")
        aqui.assert_called_once()

    def test_medida_do_dados_no_maximo_uma_a_cada_dez_minutos(self):
        for _ in range(4):
            self.pedir("GET", "/dados?dias=3")
        self.pedir("GET", "/dados?dias=7")
        def medidas():
            b = bd.Banco(self.srv.caminho_db)
            try:
                return sorted(m["dias"] for m in b.execucoes("dados_medida", 20))
            finally:
                b.con.close()
        for _ in range(100):  # a medida é gravada depois da resposta: com o computador ocupado, chega um pouco mais tarde
            if len(medidas()) >= 2:
                break
            time.sleep(0.05)
        self.assertEqual(medidas(), [3, 7])

    # --- B3
    def test_b3_dados_espera_o_banco_mais_que_5_segundos(self):
        bd.Banco(self.srv.caminho_db).con.close()
        con = sqlite3.connect(self.srv.caminho_db, check_same_thread=False, isolation_level=None)
        con.execute("BEGIN EXCLUSIVE")
        threading.Timer(6.5, lambda: con.execute("ROLLBACK")).start()
        st, d = self.pedir("GET", "/dados?dias=1")
        self.assertEqual(st, 200)
        self.assertIn("itens", d)

    # --- médios
    def test_interromper_nos_primeiros_segundos_vale(self):
        import lexsuite_robo
        vistos = []
        os.makedirs(os.path.dirname(self._parar()), exist_ok=True)

        def pedir_parada():  # clicado antes de o processo escrever a 1ª linha
            with open(self._parar(), "w", encoding="utf-8") as f:
                json.dump({"quando": (dt.datetime.now() - dt.timedelta(seconds=3)).isoformat(timespec="seconds")}, f)

        def executar(*_a, parar=None, **_k):
            vistos.append(parar())
            raise radar.Interrompida("fictícia")
        a = mock.Mock(config=self.srv.caminho_config, diagnostico=False, agendado=False, origem="botão", dias=None, sem_cnpj=False)
        with mock.patch.object(lexsuite_robo, "AQUI", self.pasta), mock.patch.object(radar, "executar", side_effect=executar):
            pedir_parada()
            lexsuite_robo.cmd_radar(a)
            a.origem = None  # agendada: um pedido antigo não vale, como antes
            pedir_parada()
            lexsuite_robo.cmd_radar(a)
        self.assertEqual(vistos, [True, False])

    def test_parou_no_meio_nao_diz_que_nao_comecou(self):
        with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app, "processo_vivo", return_value=True), \
                mock.patch.object(app.subprocess, "Popen", side_effect=lambda *_a, **_k: _FilhoFalso(self.srv.arquivo_andamento, resultado=False)), \
                mock.patch.object(self.srv, "_rodar_aqui") as aqui:
            self.srv.rodar(origem="botão")
            for _ in range(60):
                if aqui.called:
                    break
                time.sleep(0.05)
        aqui.assert_called_once()
        self.assertEqual(list(self.srv.sinais), ["leitura_parou"])
        self.assertIn("parou no meio", self.srv.sinais["leitura_parou"]["pt"])
        self.assertIn("stopped halfway", self.srv.sinais["leitura_parou"]["en"])

    def test_andamento_gravado_mesmo_com_a_tela_lendo_o_arquivo(self):
        e, real, falhas = app.Estado(arquivo=self.srv.arquivo_andamento), os.replace, [1, 1]

        def replace(a, b):  # Windows: "acesso negado" enquanto outro programa está com o arquivo aberto
            if falhas:
                falhas.pop()
                raise PermissionError(13, "fictício")
            return real(a, b)
        with mock.patch.object(app.os, "replace", side_effect=replace):
            e.comecar()
        self.assertTrue(json.load(open(self.srv.arquivo_andamento, encoding="utf-8"))["rodando"])

    def test_parte_fixa_montada_no_meio_da_gravacao_nao_fica(self):
        real, real_todo, terminou = app.Tratador._do_post, app.Tratador.do_POST, threading.Event()

        def do_post(trat):
            r = real(trat)
            self.srv.parte_fixa(self.srv.config(), bd.Banco(self.srv.caminho_db))  # um /dados que correu junto com a gravação
            return r

        def do_post_todo(trat):  # a resposta chega à tela antes de o pedido acabar: espera o fim dele, e não um tempo fixo
            try:
                return real_todo(trat)
            finally:
                terminou.set()
        with mock.patch.object(app.agendar, "agendado", return_value=True) as ag, mock.patch.object(app.Tratador, "_do_post", do_post), \
             mock.patch.object(app.Tratador, "do_POST", do_post_todo):
            self.pedir("POST", "/config", {"avisar_ao_terminar": False})
            self.assertTrue(terminou.wait(20))
            antes = ag.call_count
            self.pedir("GET", "/dados?dias=1")
            self.assertEqual(ag.call_count, antes + 1)

    def test_preparando_o_banco_chega_a_tela(self):
        self.assertFalse(self.pedir("GET", "/estado")[1].get("preparando"))
        with mock.patch.object(bd, "PREPARANDO", True):
            self.assertTrue(self.pedir("GET", "/estado")[1]["preparando"])


class BancoSemEspaco(unittest.TestCase):
    """B4: disco cheio na 1ª abertura da 0.7.56: o programa abre, lê sem os índices e tenta de novo depois."""

    def setUp(self):
        self.arq = os.path.join(tempfile.mkdtemp(), "t.db")
        b = bd.Banco(self.arq)
        b.con.execute("INSERT INTO leads (processo, primeira_vez, tribunal, dados, status, data) VALUES "
                      "('0000001-11.2026.5.09.0001', '2026-12-20T08:00:00', 'TRT9', '{\"processo\": \"0000001-11.2026.5.09.0001\"}', 'novo', '2026-12-20')")
        for nome, _ in bd.INDICES_0756:
            b.con.execute(f"DROP INDEX {nome}")
        b.con.execute("PRAGMA user_version = 719")
        b.con.commit()
        b.con.close()
        bd.PREPARO_FALHOU.clear()
        self.addCleanup(bd.PREPARO_FALHOU.clear)

    def _confere_sem_indice(self):
        b = bd.Banco(self.arq)
        self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 719)
        self.assertEqual([x["processo"] for x in b.todos_leads(desde_diario="2026-12-01")], ["0000001-11.2026.5.09.0001"])
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.arq)) if n.endswith(".tmp")], [])
        b.con.close()

    def _confere_depois(self):
        bd.PREPARO_FALHOU.clear()  # passou o tempo de tentar de novo
        b = bd.Banco(self.arq)
        self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 756)
        self.assertTrue(b.tem_indices)
        # 0.7.58: índice não muda dado, então não há mais cópia de antes (com 1,4 milhão de processos ela era o mais demorado)
        self.assertEqual([n for n in os.listdir(os.path.dirname(self.arq)) if ".antes-" in n], [])

    def test_b4_copia_nao_coube(self):
        # 0.7.58: a cópia só existe quando a versão muda dado (banco de antes da 0.7.19)
        con = sqlite3.connect(self.arq)
        con.execute("PRAGMA user_version = 714")
        con.close()
        with mock.patch.object(bd.Banco, "_copia_antes", return_value=False) as copia:
            for _ in range(2):
                b = bd.Banco(self.arq)
                self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 714)
                self.assertEqual([x["processo"] for x in b.todos_leads(desde_diario="2026-12-01")], ["0000001-11.2026.5.09.0001"])
                b.con.close()
            self.assertEqual(copia.call_count, 1, "não tenta de novo a cada pedido da tela")
            self.assertGreater(bd.PREPARO_FALHOU[os.path.abspath(self.arq)] - time.monotonic(), 600)
        bd.PREPARO_FALHOU.clear()
        b = bd.Banco(self.arq)
        self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 756)
        self.assertTrue([n for n in os.listdir(os.path.dirname(self.arq)) if ".antes-0.7.18-" in n])

    def test_b4_indice_nao_coube(self):
        class SemEspaco(sqlite3.Connection):
            def execute(self, sql, *a):
                if sql.startswith("CREATE INDEX"):
                    raise sqlite3.OperationalError("database or disk is full")
                return super().execute(sql, *a)
        real = sqlite3.connect
        with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=SemEspaco, **k)):
            self._confere_sem_indice()
        self._confere_depois()

    def test_b4_nada_novo_coube_de_verdade(self):
        """24/Dez (Operação): o B4 voltou na 0.7.60. O arquivo não pode crescer nem uma página e nada do que é novo existe ainda."""
        con = sqlite3.connect(self.arq, isolation_level=None)
        for tipo in ("trigger", "table"):
            for nome, in con.execute("SELECT name FROM sqlite_master WHERE type = ? AND (name LIKE 'linhas%' OR name LIKE 'busca%')", (tipo,)).fetchall():
                con.execute(f"DROP {tipo} {nome}")
        con.execute("VACUUM")
        con.close()

        class Cheio(sqlite3.Connection):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                self.execute("PRAGMA max_page_count = %d" % self.execute("PRAGMA page_count").fetchone()[0])
        real = sqlite3.connect
        with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=Cheio, **k)):
            self._confere_sem_indice()
        self._confere_depois()

    def test_banco_ocupado_tenta_de_novo_logo(self):
        outra = sqlite3.connect(self.arq, isolation_level=None)
        outra.execute("BEGIN IMMEDIATE")
        b = bd.Banco(self.arq, espera=0.2)
        self.assertFalse(b.tem_indices)
        outra.execute("ROLLBACK")
        self.assertLessEqual(bd.PREPARO_FALHOU[os.path.abspath(self.arq)] - time.monotonic(), 60, "ocupado não é disco cheio")
        self._confere_depois()

    def test_avisa_que_esta_preparando(self):
        vistos, real = [], sqlite3.connect

        class Espia(sqlite3.Connection):
            def execute(self, sql, *a):
                if sql.startswith("CREATE INDEX"):  # 0.7.58: sem a cópia, o que demora são os índices
                    vistos.append(bd.PREPARANDO)
                return super().execute(sql, *a)
        with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=Espia, **k)):
            bd.Banco(self.arq)
        self.assertEqual((vistos, bd.PREPARANDO), ([True] * len(bd.INDICES_0756), False))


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
