"""0.7.58, fatia 2: a fila do CNJ (complemento da anamnese, seção 3; decisão 77 do dono, 23/Dez):
- a leitura termina para a pessoa antes do CNJ, e os Diários ficam marcados como lidos antes dele;
- o CNJ e o histórico do Diário seguem numa etapa à parte, com andamento, que se interrompe e cede a vez;
- quem não foi achado volta em 3, 7, 14 e 28 dias, e depois a cada 30; a ordem é por utilidade;
- teto de tempo por leitura e de pedidos por dia; "muitos pedidos" para a fila por 1 h, 6 h e 24 h;
- tudo com a chave `radar.cnj_em_segundo_plano` para voltar ao jeito de antes.
Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import app, banco as bd, radar, rede  # noqa: E402
from test_v0758 import ServidorTeste, _espera, _lead, _novo  # noqa: E402

AGORA = dt.datetime(2026, 12, 23, 9, 0)
FORTE = {"texto_curto": "Processo distribuído por sorteio (fictício)."}
FRACO = {"texto_curto": "Audiência inicial designada (fictício)."}


def _regras(**mais):
    return radar.regras_da_fila(dict({"tribunais": ["TRT2"]}, **mais))


def _completar(b, consultar, agora=AGORA, historico=None, **mais):
    regras = mais.pop("regras", None) or _regras()
    return radar.completar_fontes(b, agora, consultar=consultar, historico=historico or (lambda *a: {}), aviso=mais.pop("aviso", lambda *_: None),
                                  regras=regras, **mais)


def _nada(ind, nums):
    return {}


class QuandoVoltaAPerguntar(unittest.TestCase):
    def test_nao_achado_volta_em_3_7_14_28_e_depois_a_cada_30(self):
        b = _novo()
        b.guardar_leads([_lead(1)], AGORA.date().isoformat())
        dias = []
        for d in range(0, 90):
            pedidos = []
            _completar(b, lambda ind, nums: pedidos.append(nums) or {}, AGORA + dt.timedelta(days=d))
            if pedidos:
                dias.append(d)
        self.assertEqual(dias, [0, 3, 10, 24, 52, 82], "5 consultas em 60 dias, em vez de 60")

    def test_prazos_vem_da_configuracao(self):
        b = _novo()
        b.guardar_leads([_lead(1)], AGORA.date().isoformat())
        r = _regras(cnj_voltar_em_dias=[1, 2], cnj_depois_dias=5)
        dias = [d for d in range(0, 15) if (lambda p: _completar(b, lambda i, n: p.append(n) or {}, AGORA + dt.timedelta(days=d), regras=r) and p)([])]
        self.assertEqual(dias, [0, 1, 3, 8, 13])

    def test_valor_errado_na_configuracao_vale_o_padrao(self):
        r = _regras(cnj_voltar_em_dias="abc", cnj_depois_dias=0, cnj_pedidos_por_dia="x", cnj_minutos_por_leitura=-3)
        self.assertEqual(r, _regras())

    def test_chave_desligada_nao_tem_regras(self):
        self.assertIsNone(_regras(cnj_em_segundo_plano=False))


class OrdemPorUtilidade(unittest.TestCase):
    def test_pedidos_e_abertos_depois_os_fracos_de_hoje_depois_o_resto(self):
        b, hoje = _novo(), AGORA.date()
        ontem = (hoje - dt.timedelta(days=1)).isoformat()
        b.guardar_leads([_lead(1), _lead(2)], (hoje - dt.timedelta(days=20)).isoformat())  # novas tentativas
        for k in (1, 2):
            b.marcar_fonte(_lead(k)["processo"], "cnj", "aguardando", AGORA, proxima_em=(AGORA - dt.timedelta(days=k)).isoformat())
        b.guardar_leads([_lead(3), _lead(4)], ontem)  # nunca consultados, de antes
        b.guardar_leads([_lead(5, **FORTE), _lead(6, **FRACO), _lead(7, **FORTE)], hoje.isoformat())  # desta leitura
        b.guardar_leads([_lead(8), _lead(9)], ontem)
        b.mudar_situacao([_lead(8)["processo"]], "em_analise", "teste")  # a pessoa abriu
        b.marcar_fonte(_lead(9)["processo"], "cnj", "aguardando", AGORA, proxima_em="2027-05-01")
        b.pedir_de_novo([_lead(9)["processo"]])  # "Tentar de novo"
        pedidos = []
        _completar(b, lambda ind, nums: pedidos.extend(nums) or {})
        ordem = [int(p[:7]) for p in pedidos]
        self.assertEqual(set(ordem[:2]), {8, 9})
        self.assertEqual(ordem[2], 6)
        self.assertEqual(set(ordem[3:5]), {5, 7})
        self.assertEqual(set(ordem[5:7]), {3, 4})
        self.assertEqual(ordem[7:], [2, 1], "novas tentativas: a marcada há mais tempo primeiro")

    def test_um_tribunal_nao_passa_na_frente_da_utilidade(self):
        b = _novo()
        velhos = [dict(_lead(k), processo=f"{k:07d}-11.2026.5.15.0001", tribunal="TRT15") for k in range(100, 200)]
        b.guardar_leads(velhos, "2026-12-20")
        b.guardar_leads([_lead(k, **FRACO) for k in range(1, 4)], AGORA.date().isoformat())
        lotes = []
        _completar(b, lambda ind, nums: lotes.append(nums) or {})
        self.assertEqual(len(lotes[0]), 3)
        self.assertIn("5.02.", lotes[0][0])


class TetoEPausa(unittest.TestCase):
    def _cheio(self, n=200):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, n + 1)], AGORA.date().isoformat())
        return b

    def test_teto_por_dia_vale_entre_leituras(self):
        b, r, n = self._cheio(), _regras(cnj_pedidos_por_dia=2), []
        est = _completar(b, lambda i, nums: n.append(len(nums)) or {}, regras=r)
        self.assertEqual(n, [40, 40])
        self.assertIn("dia", est["cnj_parou"])
        _completar(b, lambda i, nums: n.append(len(nums)) or {}, AGORA + dt.timedelta(hours=5), regras=r)
        self.assertEqual(n, [40, 40], "o teto do dia fica guardado no banco")
        _completar(b, lambda i, nums: n.append(len(nums)) or {}, AGORA + dt.timedelta(days=1), regras=r)
        self.assertEqual(n, [40] * 4)

    def test_passa_dos_600_quando_cabe_no_tempo(self):
        b, n = self._cheio(1000), []
        _completar(b, lambda i, nums: n.append(len(nums)) or {})
        self.assertEqual(sum(n), 1000)

    def test_teto_de_tempo_por_leitura(self):
        b, n, relogio = self._cheio(), [], [0.0]

        def consultar(ind, nums):
            n.append(len(nums))
            relogio[0] += 40
            return {}
        with mock.patch.object(radar.time, "monotonic", side_effect=lambda: relogio[0]):
            _completar(b, consultar, regras=_regras(cnj_minutos_por_leitura=1))
        self.assertEqual(len(n), 2)

    def test_muitos_pedidos_para_a_fila_1h_6h_24h(self):
        b, n = self._cheio(), []

        def ocupado(ind, nums):
            n.append(1)
            raise rede.ErroHTTP(429, "https://exemplo.invalid", "")
        t, esperas = AGORA, []
        for horas in (1, 6, 24, 24):
            antes = len(n)
            _completar(b, ocupado, t)
            self.assertEqual(len(n), antes + 1, "para no primeiro aviso")
            _completar(b, ocupado, t + dt.timedelta(hours=horas, minutes=-2))
            self.assertEqual(len(n), antes + 1, f"ainda na pausa de {horas} h")
            t += dt.timedelta(hours=horas, minutes=1)
            esperas.append(horas)
        _completar(b, _nada, t)
        self.assertEqual(radar.pausa_do_cnj(b, t), "")
        _completar(b, ocupado, t + dt.timedelta(days=4))
        self.assertEqual(radar.pausa_do_cnj(b, t + dt.timedelta(days=4))[:16], (t + dt.timedelta(days=4, hours=1)).isoformat()[:16], "respondeu: a contagem volta ao começo")

    def _arquivo(self, n):
        c = os.path.join(tempfile.mkdtemp(), "f.db")
        b = bd.Banco(c)
        b.guardar_leads([_lead(k) for k in range(1, n + 1)], AGORA.date().isoformat())
        self.addCleanup(b.con.close)
        o = bd.Banco(c)
        self.addCleanup(o.con.close)
        return b, o

    def test_pausa_gravada_por_outra_etapa_para_esta_e_nao_se_perde(self):
        """Revisor: "Tentar de novo" e a etapa rodam juntas; a que respondeu depois apagava a pausa que a outra recebeu."""
        b, outro = self._arquivo(80)
        n, ate = [], (AGORA + dt.timedelta(hours=6)).isoformat(timespec="seconds")

        def consultar(ind, nums):
            n.append(1)
            outro.gravar_controle_fonte("cnj", {"dia": AGORA.date().isoformat(), "pedidos": 7, "pausa_ate": ate, "pausas": 2})
            return {}
        est = _completar(b, consultar)
        self.assertEqual(len(n), 1, "para antes do pedido seguinte")
        self.assertIn("esperar", est["cnj_parou"])
        self.assertEqual({k: b.controle_fonte("cnj")[k] for k in ("pedidos", "pausa_ate", "pausas")}, {"pedidos": 7, "pausa_ate": ate, "pausas": 2})

    def test_pedidos_do_dia_somam_as_duas_etapas(self):
        b, outro = self._arquivo(80)
        _completar(b, lambda i, nums: outro.somar_pedido("cnj", AGORA.date().isoformat()) and {})
        self.assertEqual(b.controle_fonte("cnj")["pedidos"], 4)

    def test_numeros_de_cada_leitura_no_registro(self):
        b = self._cheio(80)
        doc = {"classe": {"nome": "Ação Trabalhista"}, "dataAjuizamento": "2026-12-20T00:00:00", "assuntos": [], "movimentos": []}
        _completar(b, lambda i, nums: {re.sub(r"\D", "", p): doc for p in nums[:10]})
        m = b.execucoes("fontes", 5)
        self.assertEqual(len(m), 1)
        self.assertEqual((m[0]["cnj_pedidos"], m[0]["cnj_ok"], m[0]["cnj_achados_de_primeira"]), (2, 20, 20))
        self.assertIn("cnj_ms_medio", m[0])
        self.assertEqual(m[0]["cnj_dias_ate_achar"], {"no mesmo dia": 20})
        self.assertNotIn("5.02.0001", json.dumps(m[0]))


class HistoricoDoDiario(unittest.TestCase):
    def test_o_que_nao_precisa_nao_ocupa_o_lugar_de_quem_precisa(self):
        b = _novo()
        b.guardar_leads([_lead(k, **FORTE) for k in range(1, 1501)], AGORA.date().isoformat())
        b.guardar_leads([_lead(k, **FRACO) for k in range(2000, 2005)], "2026-12-20")
        pedidos = []
        _completar(b, _nada, historico=lambda p, *_: pedidos.append(p) or {})
        self.assertEqual(len(pedidos), 5)

    def test_orcamento_de_tempo(self):
        b, relogio, n = _novo(), [0.0], []
        b.guardar_leads([_lead(k, **FRACO) for k in range(1, 101)], AGORA.date().isoformat())

        def hist(*_a):
            n.append(1)
            relogio[0] += 7
            return {}
        with mock.patch.object(radar.time, "monotonic", side_effect=lambda: relogio[0]):
            _completar(b, _nada, historico=hist, regras=_regras(historico_minutos_por_leitura=1))
        self.assertEqual(len(n), 9)


def _executar(b, cfg_radar, depois_do_cnj=None, pasta=None, **mais):
    """Uma leitura inteira com o Diário simulado."""
    ordem = []

    def coletar(tribs, dias, banco, *a, **k):
        k["lidos"].append(("TRT2", "2026-12-22", "v1"))
        k["tentativas"].append({"tribunal": "TRT2", "causa": "ok", "duracao": 4.0, "baixados": 1, "leu_ate": "2026-12-22"})
        return []

    def cnj(banco, *a, **k):
        ordem.append(("cnj", banco.versao_caderno("TRT2", "2026-12-22"), len(banco.execucoes("radar", 5))))
        if depois_do_cnj:
            depois_do_cnj()
        return {}
    with mock.patch.object(radar.monitor, "coletar_caderno", side_effect=coletar), mock.patch.object(radar.conta, "verificar"), \
            mock.patch.object(radar.conta, "bloqueio", return_value=""), mock.patch.object(radar, "completar_fontes", side_effect=cnj):
        s = radar.executar({"radar": dict({"tribunais": ["TRT2"]}, **cfg_radar)}, b, lambda *_: None, pasta, dias=1, **mais)
    return s, ordem


class ALeituraTerminaAntes(unittest.TestCase):
    def test_o_cnj_fica_para_depois(self):
        b = _novo()
        _s, ordem = _executar(b, {})
        self.assertEqual(ordem, [], "executar não chama o CNJ: quem abriu a leitura chama a etapa depois")
        self.assertEqual(b.versao_caderno("TRT2", "2026-12-22"), "v1")

    def test_com_a_chave_desligada_o_diario_ja_esta_marcado_antes_do_cnj(self):
        b = _novo()
        _s, ordem = _executar(b, {"cnj_em_segundo_plano": False})
        self.assertEqual([x[:2] for x in ordem], [("cnj", "v1")], "defeito C5: queda no CNJ fazia baixar tudo de novo")

    def test_queda_no_cnj_nao_perde_a_leitura(self):
        b = _novo()

        def cair():
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            _executar(b, {"cnj_em_segundo_plano": False}, cair)
        self.assertEqual(b.versao_caderno("TRT2", "2026-12-22"), "v1")

    def test_o_tempo_previsto_nao_conta_o_cnj(self):
        b, planos = _novo(), []
        for _ in range(3):
            b.registrar("tempo_leitura", {"tribunais": {"TRT2": [1, 10.0]}, "receita": 5, "fontes": 300, "gravacao": 5})
        _executar(b, {}, plano=planos.append)
        self.assertEqual(planos[0]["fontes"], 0)


class ABarraSemOCnj(unittest.TestCase):
    def test_a_leitura_passa_a_ter_tres_etapas(self):
        e = app.Estado()
        e.cnj_depois = True
        e.comecar()
        e.aviso("Radar: lista de distribuição de TRT2 (últimos 1 dia(s) úteis)")
        self.assertEqual(e.como_dict()["etapas"], ["diarios", "receita", "gravacao"])
        e.aviso("Processos gravados: 12")
        antes = e.como_dict()["progresso"]
        self.assertGreater(antes, 80, "sem o CNJ, a barra não pula de 60 % para o fim")
        e.aviso("Limpando os dados do programa…")
        self.assertGreaterEqual(e.como_dict()["progresso"], antes)

    def test_com_a_chave_desligada_continuam_cinco(self):
        self.assertEqual(len(app.Estado().como_dict()["etapas"]), 5)


class EtapaAParte(unittest.TestCase):
    """`app.completar_depois`: a etapa do CNJ no processo que acabou de ler."""

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.b = bd.Banco(os.path.join(self.pasta, "lexsuite.db"))
        self.b.guardar_leads([_lead(k) for k in range(1, 121)], dt.date.today().isoformat())
        self.arq = os.path.join(self.pasta, "saida", "fontes.json")
        self.cfg = {"radar": {"tribunais": ["TRT2"]}}

    def _ler(self):
        with open(self.arq, encoding="utf-8") as f:
            return json.load(f)

    def _rodar(self, consultar, **mais):
        with mock.patch.object(radar, "gravar_saida", return_value={"itens": []}) as saida, mock.patch.object(radar, "gravar_planilha", return_value=True) as planilha:
            app.completar_depois(self.pasta, self.cfg, self.b, aviso=lambda *_: None, consultar=consultar, historico=lambda *a: {}, **mais)
        return saida, planilha

    @staticmethod
    def _acha(ind, nums):
        return {re.sub(r"\D", "", p): {"classe": {"nome": "Ação Trabalhista"}, "dataAjuizamento": "2026-12-20T00:00:00"} for p in nums}

    def test_andamento_e_fim(self):
        vistos = []

        def consultar(ind, nums):
            vistos.append(self._ler())
            return self._acha(ind, nums)
        saida, _pl = self._rodar(consultar)
        self.assertEqual([(v["rodando"], v["etapa"], v["feitos"], v["total"]) for v in vistos], [(True, "cnj", 40, 120), (True, "cnj", 80, 120), (True, "cnj", 120, 120)])
        fim = self._ler()
        self.assertFalse(fim["rodando"])
        self.assertEqual(fim["completados"], 120)
        self.assertTrue(fim["fim"])
        self.assertEqual(saida.call_count, 1, "a planilha é gravada de novo, com as datas do CNJ")

    def test_sem_nada_novo_nao_regrava_a_planilha(self):
        saida, _pl = self._rodar(_nada)
        self.assertEqual(saida.call_count, 0)

    def test_cede_a_vez_antes_do_proximo_pedido(self):
        n = []

        def consultar(ind, nums):
            n.append(1)
            app.parar_fontes(self.pasta, ceder=True)
            return self._acha(ind, nums)
        saida, _pl = self._rodar(consultar)
        self.assertEqual(len(n), 1)
        self.assertEqual(saida.call_count, 0, "quem pediu a vez (a leitura) grava a planilha")
        self.assertFalse(self._ler()["rodando"])

    def test_interromper_grava_o_que_ja_veio(self):
        def consultar(ind, nums):
            app.parar_fontes(self.pasta, ceder=False)
            return self._acha(ind, nums)
        saida, _pl = self._rodar(consultar)
        self.assertEqual(saida.call_count, 1)
        self.assertEqual(self._ler()["completados"], 40)

    def test_pedido_antigo_nao_para_a_etapa_nova(self):
        app.parar_fontes(self.pasta, ceder=True)
        time.sleep(0.01)
        n = []
        self._rodar(lambda i, nums: n.append(1) or {})
        self.assertEqual(len(n), 3)

    def test_chave_desligada_ou_fontes_desligadas_nao_faz_nada(self):
        for chave in ("cnj_em_segundo_plano", "fontes_publicas"):
            self.cfg["radar"] = {"tribunais": ["TRT2"], chave: False}
            n = []
            self._rodar(lambda i, nums: n.append(1) or {})
            self.assertEqual(n, [], chave)
        self.assertFalse(os.path.exists(self.arq))

    def test_erro_na_etapa_nao_derruba_nada_e_termina(self):
        with mock.patch.object(radar, "completar_fontes", side_effect=RuntimeError("fictício")):
            self._rodar(_nada)
        self.assertFalse(self._ler()["rodando"])


    def test_pedido_de_vez_antes_do_comeco_nem_monta_a_fila(self):
        desde = dt.datetime.now().isoformat()
        time.sleep(0.01)
        app.parar_fontes(self.pasta, ceder=True)
        with mock.patch.object(radar, "completar_fontes") as fila:
            self.assertTrue(app.completar_depois(self.pasta, self.cfg, self.b, aviso=lambda *_: None, desde=desde))
        fila.assert_not_called()

    def test_arquivo_ocupado_no_windows_tenta_de_novo(self):
        vezes, trocar = [], os.replace

        def ocupado(a, b):
            vezes.append(1)
            if len(vezes) < 3:
                raise PermissionError("em uso (fictício)")
            return trocar(a, b)
        with mock.patch.object(app.os, "replace", side_effect=ocupado):
            app.parar_fontes(self.pasta, ceder=False)
        self.assertIsNotNone(app._pedido_de_parar(self.pasta, ""))


class ATelaComAEtapa(ServidorTeste):
    def _etapa(self, **mais):
        app.gravar_andamento_estatisticas(self.srv.arquivo_fontes, dict({"rodando": True, "etapa": "cnj", "feitos": 400, "total": 2300,
                                                                          "inicio": dt.datetime.now().isoformat()}, **mais))

    def _pedido(self):
        try:
            with open(os.path.join(self.pasta, "saida", "parar-fontes.json"), encoding="utf-8") as f:
                return json.load(f)
        except OSError:
            return None

    def test_o_estado_mostra_a_etapa_e_a_leitura_esta_livre(self):
        self._etapa()
        e = self.pedir("GET", "/estado")
        self.assertFalse(e["rodando"])
        self.assertEqual({k: e["fontes"][k] for k in ("rodando", "etapa", "feitos", "total", "parando")},
                         {"rodando": True, "etapa": "cnj", "feitos": 400, "total": 2300, "parando": False})
        self.assertFalse(self.srv.leitura_ativa())

    def test_processo_que_morreu_nao_fica_preso_na_tela(self):
        app.gravar_andamento_estatisticas(self.srv.arquivo_fontes, {"rodando": True, "etapa": "cnj", "feitos": 1, "total": 2}, pid=999999)
        self.assertFalse((self.pedir("GET", "/estado").get("fontes") or {}).get("rodando"))

    def test_a_janela_nao_fecha_com_a_etapa_neste_programa(self):
        self._etapa()
        self.assertTrue(app.etapa_fontes_aqui(self.pasta), "leitura feita na própria tela: fechar cortaria a etapa")
        with mock.patch.object(app, "processo_vivo", return_value=True):
            app.gravar_andamento_estatisticas(self.srv.arquivo_fontes, {"rodando": True}, pid=424242)
            self.assertFalse(app.etapa_fontes_aqui(self.pasta), "em processo à parte, a janela pode fechar")

    def _tentar_de_novo(self, estado="falhou", **controle):
        agora = dt.datetime.now()
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(1)], agora.date().isoformat())
        b.marcar_fonte(_lead(1)["processo"], "cnj", estado, agora)
        if controle:
            b.gravar_controle_fonte("cnj", dict({"dia": agora.date().isoformat(), "pedidos": 0, "pausa_ate": "", "pausas": 0}, **controle))
        b.con.close()
        with mock.patch.object(radar, "completar_fontes"):
            return self.pedir("POST", "/completar", {"processos": [_lead(1)["processo"]]})

    def test_tentar_de_novo_diz_que_o_cnj_pediu_para_esperar(self):
        r = self._tentar_de_novo(pausa_ate=(dt.datetime.now() + dt.timedelta(hours=2)).isoformat(timespec="seconds"), pausas=1)
        self.assertIn("pediu para esperar", r["espera"])
        self.assertIn("asked to wait", r["espera_en"])

    def test_tentar_de_novo_diz_que_as_consultas_do_dia_acabaram(self):
        r = self._tentar_de_novo(pedidos=600)
        self.assertIn("consultas de hoje", r["espera"])
        self.assertIn("today", r["espera_en"])

    def test_tentar_de_novo_sem_pausa_ou_so_do_historico_nao_avisa(self):
        self.assertNotIn("espera", self._tentar_de_novo())
        self.assertNotIn("espera", self._tentar_de_novo(estado="ok", pedidos=600))

    def test_planilha_aberta_no_excel_com_a_leitura_nesta_tela_grava_depois(self):
        def etapa(*_a, **_k):
            app.gravar_andamento_estatisticas(self.srv.arquivo_fontes, {"rodando": False, "planilha_pendente": True})
        with mock.patch.object(radar, "executar", return_value={"pt": "x", "en": "x"}), mock.patch.object(app, "completar_depois", side_effect=etapa), \
                mock.patch.object(app.agendar, "notificar"), mock.patch.object(self.srv, "planilha_depois") as depois:
            self.srv.estado.comecar()
            self.srv._rodar_aqui(1, "botão")
            self.assertTrue(_espera(lambda: depois.called, 5))

    def test_encerrar_pede_para_a_etapa_e_as_estatisticas_pararem(self):
        """Operação (24/Dez, ressalva 3): "Encerrar o RADAR" só olhava saida/leitura.json e deixava esses processos abertos."""
        for arquivo, pedido in (("fontes.json", "parar-fontes.json"), ("estatisticas.json", "parar-estatisticas.json")):
            arq, ped = (os.path.join(self.pasta, "saida", x) for x in (arquivo, pedido))
            app.gravar_andamento_estatisticas(arq, {"rodando": True}, pid=424242)

            def dormir(_s):
                if os.path.exists(ped):
                    app.gravar_andamento_estatisticas(arq, {"rodando": False}, pid=424242)
            with mock.patch.object(app, "processo_vivo", return_value=True), mock.patch.object(app, "procurar_aberto", return_value=None):
                self.assertTrue(app.encerrar_aberto(self.pasta, aviso=lambda *_: None, dormir=dormir, portas=[1]), arquivo)
            with open(arq, encoding="utf-8") as f:
                self.assertFalse(json.load(f)["rodando"], arquivo)

    def test_encerrar_pede_a_parada_mesmo_antes_de_a_etapa_comecar(self):
        """Entre o fim da leitura e o começo da etapa, ninguém estava "rodando" e a etapa começava depois do Encerrar."""
        with mock.patch.object(app, "procurar_aberto", return_value=None):
            app.encerrar_aberto(self.pasta, aviso=lambda *_: None, dormir=lambda s: None, portas=[1])
        self.assertTrue(self._pedido()["ceder"])

    def test_aviso_de_leitura_longa_nao_soma_o_cnj_que_ficou_para_depois(self):
        with mock.patch.object(radar, "estimar_tempo", return_value={"diarios": 60, "receita": 0, "fontes": 600, "gravacao": 0}):
            self.assertEqual(self.pedir("GET", "/estimativa?tribunais=TRT2&periodo=ultimo_util")["minutos"], 1)
            with mock.patch.object(radar, "regras_da_fila", return_value=None):
                self.assertEqual(self.pedir("GET", "/estimativa?tribunais=TRT2&periodo=ultimo_util")["minutos"], 11)

    def test_continuar_a_noite_tira_a_busca_da_fila(self):
        """Operação (24/Dez, ressalva 1): a tela dizia que terminava à noite, e a busca começava logo depois da leitura."""
        self.srv.enfileirar("estatisticas")
        self.pedir("POST", "/estatisticas/parar", {})
        self.assertNotIn("estatisticas", self.srv.fila)

    def test_interromper_so_a_etapa(self):
        self._etapa()
        self.assertTrue(self.pedir("POST", "/interromper", {})["ok"])
        self.assertFalse(self._pedido()["ceder"])
        self.assertTrue(self.pedir("GET", "/estado")["fontes"]["parando"])

    def test_quem_tem_pressa_passa_na_frente(self):
        for nome, chamar in (("ler", lambda: self.srv.rodar()), ("limpar", lambda: self.srv.limpar_agora({})),
                             ("trazer", lambda: self.pedir("POST", "/troca/juntar", {})), ("atualizar", lambda: self.pedir("POST", "/atualizar", {}))):
            self._etapa()
            arq = os.path.join(self.pasta, "saida", "parar-fontes.json")
            if os.path.exists(arq):
                os.remove(arq)
            with mock.patch.object(self.srv, "_rodar_aqui"), mock.patch.object(self.srv, "_limpar_agora"), \
                    mock.patch.object(app.atualizar, "atualizar", return_value={"ok": True}), mock.patch.object(app, "ESPERA_FONTES_S", 0.1):
                chamar()
            self.assertTrue((self._pedido() or {}).get("ceder"), nome)
            self.srv.estado.rodando = False
            self.srv.limpando = False

    def test_a_tela_fica_livre_quando_a_leitura_acaba_e_o_processo_continua(self):
        class Vivo:
            pid = 424242

            def __init__(self):
                self.fim = threading.Event()

            def poll(self):
                return 0 if self.fim.is_set() else None

            def wait(self, timeout=None):
                if not self.fim.wait(timeout):
                    raise app.subprocess.TimeoutExpired("x", timeout)
                return 0
        filho = Vivo()

        def escrever(rodando):
            d = {"rodando": rodando, "pid": filho.pid, "batida": dt.datetime.now().isoformat(), "inicio": "2026-12-23T09:00:00"}
            if not rodando:
                d.update({"fim": "2026-12-23T09:05:00", "situacao": {"pt": "Leitura fictícia.", "en": "x", "quando": "2026-12-23T09:05"}})
            os.makedirs(os.path.dirname(self.srv.arquivo_andamento), exist_ok=True)
            with open(self.srv.arquivo_andamento, "w", encoding="utf-8") as f:
                json.dump(d, f)
        try:
            with mock.patch.object(app, "_pode_processo", return_value=True), mock.patch.object(app, "processo_vivo", return_value=True), \
                    mock.patch.object(self.srv, "_abrir_processo", side_effect=lambda *_: escrever(True) or filho):
                self.assertTrue(self.srv.rodar())
                time.sleep(0.5)
                self.assertTrue(self.srv.leitura_ativa())
                escrever(False)
                self.assertTrue(_espera(lambda: not self.srv.leitura_ativa(), 6), "a tela não espera o processo acabar o CNJ")
                self.assertEqual(self.srv.estado.situacao["pt"], "Leitura fictícia.")
        finally:
            filho.fim.set()


if __name__ == "__main__":
    unittest.main()
