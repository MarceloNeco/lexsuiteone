"""0.7.59 (correções registradas em 24/Dez): nenhum dia de Diário se perde quando a leitura é interrompida; o instalador fecha o programa
antes de trocar os arquivos; "Encerrar o RADAR" para também as estatísticas da leitura agendada; "Ler em seguida" com as estatísticas
rodando. Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import re
import sys
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import app, conta, monitor, radar  # noqa: E402
from test_v0758 import ServidorTeste, _novo  # noqa: E402

SEXTA, SEGUNDA = dt.date(2026, 11, 20), dt.date(2026, 11, 23)  # quinta 19/11 é o último dia útil da sexta
INSTALADORES = [os.path.join(os.path.dirname(_ROBO_), "instalador", n) for n in ("INSTALAR.bat", "INSTALAR-COMPLETO.bat")]


def _leitura(b, quando, resultado, **mais):
    b.con.execute("INSERT INTO execucoes (quando, tipo, resumo) VALUES (?, 'radar', ?)", (quando, json.dumps(dict({"resultado": resultado}, **mais))))
    b.con.commit()


def _executar(b, tribs, dia, periodo="ultimo_util", fora=(), parar=None, na_receita=False, dias=None, dia_fora="", sem_link=""):
    """Uma leitura inteira do programa, sem internet, no `dia`. Devolve os (tribunal, dia) que ela baixou."""
    baixados, na_etapa = [], []

    def meta(sigla, data, *a, **k):
        if sigla in fora or data == dia_fora:
            raise OSError("rede caiu (fictício)")
        return {"versao": "1"}

    def baixar(sigla, data, *a, **k):
        if data == sem_link:
            return None
        baixados.append((sigla, data))
        return [{"id": f"{sigla}-{data}-{n}"} for n in range(800)]

    def acoes(*a):
        na_etapa.append(1)
        return [{"processo": "0000001-11.2026.5.02.0001", "tribunal": tribs[0], "empresas": ["Empresa Fictícia Ltda"], "data_publicacao": "2026-11-19"}] if na_receita else []

    def verificar(cfg, versao, hoje=None, **k):
        cfg.setdefault("conta", {}).update({"ok": True, "resposta": "ok", "ultima_ok": hoje.isoformat(), "codigo": "LEX-7K4M-2PQ9"})
    r = {"tribunais": tribs, "fontes_publicas": False, "receita": False}
    if periodo:
        r["periodo_botao"] = periodo
    with mock.patch.object(monitor.djen, "meta_caderno", side_effect=meta), mock.patch.object(monitor.djen, "baixar_caderno", side_effect=baixar), \
         mock.patch.object(monitor.rede, "sondar", return_value={}), mock.patch.object(conta, "verificar", verificar), mock.patch.object(radar, "acoes_do_dia", acoes), \
         mock.patch.object(monitor, "dt", _Hoje(dia)):
        try:
            radar.executar({"radar": r, "conta": {"codigo": "LEX-7K4M-2PQ9"}}, b, lambda *_: None, agora=dt.datetime.combine(dia, dt.time(9)), dias=dias,
                           parar=lambda: bool(na_etapa) if na_receita else bool(parar and parar(baixados)))
        except (radar.Interrompida, OSError):
            pass
    return baixados


class _Hoje:
    """O módulo datetime com o "hoje" do teste, para o `monitor` (que não recebe a data)."""

    def __init__(self, dia):
        self.date = type("date", (dt.date,), {"today": classmethod(lambda c: dia)})

    def __getattr__(self, nome):
        return getattr(dt, nome)


def _coletar(b, tribs, parar=None, dias=1, hoje=SEXTA):
    """(publicações, tentativas, lidos); com `parar`, a leitura é interrompida e nada é guardado, como no programa."""
    tent, lidos, baixados = [], [], []

    def baixar(sigla, data, *a, **k):
        baixados.append((sigla, data))
        return [{"id": f"{sigla}-{data}-{n}"} for n in range(800)]
    with mock.patch.object(monitor.djen, "meta_caderno", side_effect=lambda *a, **k: {"versao": "1"}), \
         mock.patch.object(monitor.djen, "baixar_caderno", side_effect=baixar):
        try:
            monitor.coletar_caderno(tribs, dias, b, aviso=lambda *_: None, hoje=hoje, tentativas=tent, lidos=lidos,
                                    parar=(lambda: parar(baixados)) if parar else None)
            monitor.guardar([], b, lidos)
        except radar.Interrompida:
            pass
    return tent, lidos, baixados


class DiaPendente(unittest.TestCase):
    """O Diário que o CNJ não entregou num dia fica pendente; só deixa de estar quando o que ele trouxe foi gravado."""

    def setUp(self):
        self.b = _novo()
        self.addCleanup(self.b.con.close)
        self.b.marcar_caderno_pendente("TRT9", "2026-11-16")

    def test_interrompida_depois_de_baixar_o_dia_continua_pendente(self):
        _coletar(self.b, ["TRT9", "TRT15"], parar=lambda bx: ("TRT9", "2026-11-16") in bx)
        self.assertEqual(self.b.cadernos_pendentes("TRT9"), {"2026-11-16"})

    def test_leitura_completa_tira_da_lista(self):
        _coletar(self.b, ["TRT9"])
        self.assertEqual(self.b.cadernos_pendentes("TRT9"), set())
        self.assertEqual(self.b.versao_caderno("TRT9", "2026-11-16"), "1")


DIAS_7 = ["2026-11-13", "2026-11-16", "2026-11-17", "2026-11-18", "2026-11-19", "2026-11-20"]  # os "Últimos 7 dias" da sexta, com ela


class Retomar(unittest.TestCase):
    """Cada tribunal deve os dias desde o começo da leitura que não terminou, até uma leitura dele ser gravada."""

    def setUp(self):
        self.b = _novo()
        self.addCleanup(self.b.con.close)

    def _dias(self, baixados, trib):
        return sorted(d for t, d in baixados if t == trib)

    def _sexta_interrompida(self, tribs=("TRT2", "TRT15")):
        _executar(self.b, list(tribs), SEXTA, "7dias", parar=lambda bx: len(bx) >= 1)

    def test_a_proxima_le_tudo_o_que_faltou_em_qualquer_periodo(self):
        for periodo in ("ultimo_util", None):  # None: quem nunca escolheu o período
            self.b.con.execute("DELETE FROM cadernos")
            self._sexta_interrompida()
            bx = _executar(self.b, ["TRT2", "TRT15"], SEGUNDA, periodo)
            for trib in ("TRT2", "TRT15"):
                self.assertEqual(self._dias(bx, trib), DIAS_7 + ["2026-11-23"], (periodo, trib))
            self.assertEqual(radar.a_retomar(self.b), {})

    def test_tribunal_que_falhou_na_seguinte_continua_devendo(self):
        """Revisão: a leitura "ok" do TRT2 apagava o que faltava do TRT15, que caiu por erro de rede."""
        self._sexta_interrompida()
        _executar(self.b, ["TRT2", "TRT15"], SEGUNDA, fora=("TRT15",))
        self.assertEqual(radar.a_retomar(self.b), {"TRT15": "2026-11-13"})
        bx = _executar(self.b, ["TRT2", "TRT15"], SEGUNDA + dt.timedelta(days=1))
        self.assertEqual(self._dias(bx, "TRT15"), DIAS_7 + ["2026-11-23", "2026-11-24"])
        self.assertEqual(self._dias(bx, "TRT2"), ["2026-11-24"], "o outro não volta mais dias por causa dele")

    def test_tribunal_que_saiu_e_voltou_continua_devendo(self):
        self._sexta_interrompida(["TRT9"])
        _executar(self.b, ["TRT2"], SEGUNDA)
        self.assertEqual(radar.a_retomar(self.b), {"TRT9": "2026-11-13"})
        self.assertEqual(self._dias(_executar(self.b, ["TRT9"], SEGUNDA), "TRT9"), DIAS_7 + ["2026-11-23"])

    def test_programa_que_caiu_no_meio(self):
        """Queda de luz: nada roda depois; vale o que foi anotado no começo da leitura."""
        class Caiu(BaseException):
            pass

        def cair(_bx):
            raise Caiu()
        with self.assertRaises(Caiu):
            _executar(self.b, ["TRT2"], SEXTA, "7dias", parar=cair)
        self.assertEqual(self._dias(_executar(self.b, ["TRT2"], SEGUNDA), "TRT2"), DIAS_7 + ["2026-11-23"])

    def test_interrompida_na_gravacao_dos_processos(self):
        _executar(self.b, ["TRT2"], SEXTA, "7dias", na_receita=True)
        self.assertEqual(radar.a_retomar(self.b), {"TRT2": "2026-11-13"})
        self.assertEqual(self._dias(_executar(self.b, ["TRT2"], SEGUNDA), "TRT2"), DIAS_7 + ["2026-11-23"])

    def test_dias_pedidos_a_mao_tambem_retomam(self):
        self._sexta_interrompida(["TRT2"])
        self.assertEqual(self._dias(_executar(self.b, ["TRT2"], SEGUNDA, dias=1), "TRT2"), DIAS_7 + ["2026-11-23"])

    def test_cnj_fora_no_meio_dos_dias_devidos(self):
        """Três Diários seguidos com erro 5xx: a leitura não chega aos dias mais antigos, e eles continuam devidos."""
        self._sexta_interrompida(["TRT2"])
        t = {"tribunal": "TRT2", "causa": "ok", "incompleto": True}
        radar.quitar(self.b, [t])
        self.assertEqual(radar.a_retomar(self.b), {"TRT2": "2026-11-13"})
        radar.quitar(self.b, [dict(t, incompleto=False)])
        self.assertEqual(radar.a_retomar(self.b), {})

    def test_diario_que_veio_sem_link_continua_devido(self):
        """2ª revisão: a ficha do CNJ sem o arquivo não é erro, mas o dia não foi lido."""
        _executar(self.b, ["TRT2"], SEXTA, "7dias", sem_link="2026-11-17")
        self.assertEqual(radar.a_retomar(self.b), {"TRT2": "2026-11-13"})
        bx = _executar(self.b, ["TRT2"], SEGUNDA)
        self.assertEqual(self._dias(bx, "TRT2"), ["2026-11-17", "2026-11-23"], "os outros já estavam lidos, na mesma versão")
        self.assertEqual(radar.a_retomar(self.b), {})

    def test_a_divida_nao_cresce_e_vale_o_dia_mais_antigo(self):
        self._sexta_interrompida(["TRT2"])
        _executar(self.b, ["TRT2"], SEGUNDA, parar=lambda bx: True)
        self.assertEqual(radar.a_retomar(self.b), {"TRT2": "2026-11-13"})
        self.assertEqual(self.b.con.execute("SELECT count(*) FROM execucoes WHERE tipo = 'a_retomar'").fetchone()[0], 1)

    def test_limite_de_10_dias_uteis_e_registro_estragado(self):
        self.b.registrar("a_retomar", {"tribunais": {"TRT2": "2026-09-01", "TRT9": "xx", "TRT15": None}})
        self.assertEqual(radar.dias_a_retomar(self.b, SEGUNDA), {"TRT2": 10})

    def test_desde_a_ultima_nao_conta_a_interrompida(self):
        """Parada durante a Receita: ela tem publicações lidas, mas nenhum Diário ficou marcado como lido."""
        _leitura(self.b, "2026-11-16T20:00:00", "ok", lidas=3)
        _leitura(self.b, "2026-11-20T09:00:00", "interrompida", lidas=900)  # gravada pela 0.7.58
        self.assertEqual(radar.ultima_leitura_ok(self.b), "2026-11-16")
        self.assertEqual(radar.dias_do_periodo("desde_ultima", self.b, SEGUNDA), 5)  # 16 a 20/11

    def test_o_tempo_aproximado_conta_os_dias_devidos(self):
        for _ in range(2):
            self.b.registrar("tempo_leitura", {"tribunais": {"TRT2": [1, 100]}, "receita": 0, "fontes": 0, "gravacao": 0})
        self.assertEqual(radar.estimar_tempo(self.b, ["TRT2"], 1, SEGUNDA)["diarios"], 100)
        self.b.registrar("a_retomar", {"tribunais": {"TRT2": "2026-11-18"}})
        self.assertEqual(radar.estimar_tempo(self.b, ["TRT2"], 1, SEGUNDA)["diarios"], 300)


class HistoricoDaInterrompida(unittest.TestCase):
    def test_tribunal_baixado_e_nao_gravado_nao_conta_como_lido(self):
        """O histórico dizia "leu até 19/NOV" do TRT2, e o Diário dele era baixado de novo na leitura seguinte."""
        b = _novo()
        self.addCleanup(b.con.close)
        tent, _l, _b = _coletar(b, ["TRT2", "TRT9"], parar=lambda bx: any(s == "TRT9" for s, _d in bx))
        radar.registrar_tentativas(b, tent, "botão", "0.7.59")
        self.assertEqual([t["tribunal"] for t in tent], ["TRT2", "TRT9"])
        self.assertEqual(tent[0]["leu_ate"], "")
        self.assertNotIn("leu até", tent[0]["fez"])
        self.assertNotIn("read up to", tent[0]["fez_en"])
        self.assertEqual(tent[0]["causa"], "interrompida")
        self.assertEqual(b.tribunais_lidos(), set())

    def test_interrompida_na_gravacao_dos_processos(self):
        """Revisão: parada depois dos Diários, o histórico continuava com "leu até"."""
        b = _novo()
        self.addCleanup(b.con.close)
        _executar(b, ["TRT2"], SEXTA, na_receita=True)
        t = b.execucoes("tentativa", 5)
        self.assertEqual([(x["causa"], x["leu_ate"]) for x in t], [("interrompida", "")])
        self.assertNotIn("leu até", t[0]["fez"])
        self.assertIsNone(b.versao_caderno("TRT2", "2026-11-19"))

    def test_erro_na_gravacao_dos_processos(self):
        b = _novo()
        self.addCleanup(b.con.close)
        with mock.patch.object(radar, "LoteDeLeads", side_effect=OSError("disco cheio (fictício)")):
            _executar(b, ["TRT2"], SEXTA)
        t = b.execucoes("tentativa", 5)
        self.assertEqual([(x["causa"], x["leu_ate"]) for x in t], [("erro_do_programa", "")])
        self.assertIn("erro", t[0]["fez"])
        self.assertEqual(radar.a_retomar(b), {"TRT2": "2026-11-19"})

    def test_erro_ainda_baixando_os_diarios(self):
        """2ª revisão: baixou um dia, falhou no seguinte e nenhum tribunal foi lido: nada é gravado."""
        b = _novo()
        self.addCleanup(b.con.close)
        self.assertEqual(len(_executar(b, ["TRT2"], SEXTA, "7dias", dia_fora="2026-11-18")), 2)
        t = b.execucoes("tentativa", 5)
        self.assertEqual([x["leu_ate"] for x in t], [""])
        self.assertNotIn("leu até", t[0]["fez"])
        self.assertNotIn(t[0]["causa"], ("ok", "interrompida"))
        self.assertEqual(radar.a_retomar(b), {"TRT2": "2026-11-13"})

    def test_a_causa_e_a_do_erro(self):
        """3ª revisão: TRT2 lido e "fora do Brasil" no TRT9: o TRT2 não vira defeito do programa."""
        from lexsuite import rede
        t = [{"tribunal": "TRT2", "causa": "ok", "baixados": 1, "leu_ate": "2026-11-19"}, {"tribunal": "TRT9", "causa": "governo_fora", "baixados": 1}]
        monitor.nao_gravados(t, rede.BloqueadoForaDoBrasil("fictício"))
        self.assertEqual([x["causa"] for x in t], ["bloqueio_fora_do_brasil", "governo_fora"])

    def test_leitura_completa_registra_uma_vez_so(self):
        b = _novo()
        self.addCleanup(b.con.close)
        _executar(b, ["TRT2", "TRT9"], SEXTA)
        self.assertEqual(sorted((x["tribunal"], x["causa"]) for x in b.execucoes("tentativa", 9)), [("TRT2", "ok"), ("TRT9", "ok")])

    def test_tribunal_ja_conferido_antes_continua_lido(self):
        b = _novo()
        self.addCleanup(b.con.close)
        _coletar(b, ["TRT2"])
        tent, _l, _b = _coletar(b, ["TRT2", "TRT9"], parar=lambda bx: any(s == "TRT9" for s, _d in bx))
        self.assertIn("leu até", tent[0]["fez"])
        self.assertEqual(b.tribunais_lidos(), {"TRT2"})


class Tela(ServidorTeste):
    def test_ler_em_seguida_com_as_estatisticas_rodando(self):
        self.srv.hist["rodando"] = True
        with mock.patch.object(type(self.srv), "leitura_ativa", return_value=True):
            r = self.pedir("POST", "/rodar", {"em_seguida": True})
        self.assertTrue(r["ok"], r)
        self.assertIn("leitura", self.srv.fila)
        self.assertFalse(self.pedir("POST", "/rodar", {})["ok"], "sem leitura andando, as estatísticas continuam barrando")

    def test_a_tela_sabe_de_que_dia_retomar(self):
        b = _novo(self.pasta)
        b.registrar("a_retomar", {"tribunais": {"TRT2": "2026-11-17"}})
        b.con.close()
        self.srv.invalidar_fixo()
        self.assertEqual(self.pedir("GET", "/dados")["app"]["config"]["retomar_de"], {"TRT2": "2026-11-17"})


class EncerrarParaAsEstatisticasDaNoite(ServidorTeste):
    def test_encerrar_pede_a_parada_e_a_busca_obedece(self):
        voltas = []

        def tudo(_banco, aviso=None, parar=None, lote=None, andamento=None):
            andamento(1, 2, "TRT2", "2026-10-01")
            self.assertFalse(parar(), "um pedido antigo não vale")
            with mock.patch.object(app, "procurar_aberto", return_value=None), mock.patch.object(app, "leitura_em_outro_processo",
                                                                                                side_effect=lambda a, **k: a.endswith("estatisticas-noite.json") and not voltas):
                app.encerrar_aberto(self.pasta, aviso=lambda *_: None, dormir=voltas.append, portas=[1])
            self.assertTrue(parar())
        os.makedirs(os.path.join(self.pasta, "saida"), exist_ok=True)
        with open(os.path.join(self.pasta, "saida", "parar-estatisticas-noite.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        from lexsuite import historico
        with mock.patch.object(historico, "processar_tudo", side_effect=tudo) as p:
            app.estatisticas_da_noite(self.pasta, None, lambda: False, 5)
        self.assertEqual(p.call_count, 1)
        self.assertEqual(len(voltas), 1, "esperou a busca parar")
        with open(os.path.join(self.pasta, "saida", "estatisticas-noite.json"), encoding="utf-8") as f:
            self.assertFalse(json.load(f)["rodando"])


@unittest.skipUnless(all(map(os.path.exists, INSTALADORES)), "instalador fora do pacote")
class InstaladorFechaOPrograma(unittest.TestCase):
    def test_pede_para_parar_antes_de_trocar_os_arquivos(self):
        for arquivo in INSTALADORES:
            with open(arquivo, encoding="ascii", newline="") as f:
                texto = f.read()
            self.assertEqual(re.findall(r"(?<!\r)\n", texto), [], arquivo)
            pedido = '"%DEST%\\python\\python.exe" "%DEST%\\lexsuite_robo.py" parar <nul >nul 2>nul'
            self.assertEqual(texto.count(pedido), 1, arquivo)
            self.assertLess(texto.index("goto hash_ruim"), texto.index(pedido), "só depois de o pacote baixado ser conferido")
            self.assertLess(texto.index(pedido), texto.index("call :extrair_pacote"))
            antes = texto[:texto.index(pedido)][-700:]
            self.assertIn('if not exist "%DEST%\\python\\python.exe" goto programa_fechado', antes, "instalação nova: não há o que fechar")
            self.assertIn('if not exist "%DEST%\\lexsuite_robo.py" goto programa_fechado', antes)
            self.assertEqual(texto.count("\r\n:programa_fechado\r\n"), 1)


if __name__ == "__main__":
    unittest.main()
