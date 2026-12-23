"""0.7.55 (diagnóstico de 20/Dez/2026, propostas 1, 2 e 5, aprovadas pelo dono: "Começar a 0.7.55"):
1. Painel com o período vazio: os botões do período continuam à vista e a frase diz que não há processo NAQUELE período
   (antes: sumia com os botões e dizia "Nenhum processo guardado ainda").
2. Caderno que vem vazio ou muito menor que o normal do tribunal não vira "lido" para sempre: fica "a conferir" e é lido de
   novo nas próximas leituras (até 3 vezes); depois disso vale como está. Caso real: TRT9, 18/12/2026, nenhum processo.
5. "Atualizado em" nos quadros do Painel (Processos por dia, Sazonalidade, Estatísticas).
Dados FICTÍCIOS, sem internet."""

import datetime as dt
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)

from lexsuite import banco as bd, monitor, radar  # noqa: E402

HOJE = dt.date(2026, 12, 21)        # segunda-feira
DIA = "2026-12-18"                  # sexta-feira, o dia que veio vazio no escritório


def _meta(versoes):
    def meta(sigla, data, aviso=print, motivos=None, **_kw):
        return {"versao": versoes.get(data, "1"), "url": "x"} if data <= DIA else None
    return meta


class CadernoVazioFicaAConferir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.banco = bd.Banco(os.path.join(self.dir, "t.db"))

    def _ler(self, lotes, dias=1):
        tent, lidos = [], []
        def baixar(sigla, data, *a, **k):
            return list(lotes.get(data, [{"id": data + "-" + str(n)} for n in range(800)]))
        with mock.patch.object(monitor.djen, "meta_caderno", side_effect=_meta({})), \
             mock.patch.object(monitor.djen, "baixar_caderno", side_effect=baixar):
            pubs = monitor.coletar_caderno(["TRT9"], dias, self.banco, aviso=lambda *_: None, hoje=HOJE, tentativas=tent, lidos=lidos)
        monitor.guardar([], self.banco, lidos)
        return pubs, tent[-1], lidos

    def test_caderno_vazio_nao_vira_lido_e_e_lido_de_novo(self):
        _p, t, lidos = self._ler({DIA: []})
        self.assertNotIn(("TRT9", DIA, "1"), lidos)
        self.assertIsNone(self.banco.versao_caderno("TRT9", DIA), "a versão não é gravada: o caderno é baixado de novo")
        self.assertIn(DIA, self.banco.cadernos_pendentes("TRT9"))
        self.assertEqual(t.get("a_conferir"), [DIA])
        self.assertIn("a conferir", t["fez"])
        self.assertNotEqual(t["leu_ate"], DIA, "a faixa não diz que leu até 18/12")

    def test_depois_de_tres_vezes_vale_como_esta(self):
        for _ in range(3):
            _p, t, lidos = self._ler({DIA: []})
            self.assertEqual(t.get("a_conferir"), [DIA])
        _p, t, lidos = self._ler({DIA: []})
        self.assertFalse(t.get("a_conferir"))
        self.assertIn(("TRT9", DIA, "1"), lidos)
        self.assertEqual(self.banco.versao_caderno("TRT9", DIA), "1")
        self.assertNotIn(DIA, self.banco.cadernos_pendentes("TRT9"))

    def test_quando_o_caderno_completo_chega_sai_da_lista(self):
        self._ler({DIA: []})
        pubs, t, lidos = self._ler({})
        self.assertIn(("TRT9", DIA, "1"), lidos)
        self.assertNotIn(DIA, self.banco.cadernos_pendentes("TRT9"))
        self.assertFalse(t.get("a_conferir"))
        self.assertEqual(len([p for p in pubs if str(p["id"]).startswith(DIA)]), 800)

    def test_caderno_muito_menor_que_o_normal_fica_a_conferir(self):
        self._ler({}, dias=6)                       # seis cadernos normais (800 publicações) guardam a referência
        self.banco.con.execute("DELETE FROM cadernos WHERE data = ?", (DIA,))  # o 18/12 sai de novo, agora pequeno
        self.banco.con.commit()
        _p, t, _l = self._ler({DIA: [{"id": n} for n in range(50)]})
        self.assertEqual(t.get("a_conferir"), [DIA])
        self.banco.con.execute("DELETE FROM cadernos_pendentes")
        self.banco.con.commit()
        _p, t, lidos = self._ler({DIA: [{"id": n} for n in range(500)]})  # menor, mas dentro do normal
        self.assertFalse(t.get("a_conferir"))
        self.assertIn(("TRT9", DIA, "1"), lidos)

    def test_caderno_normal_continua_igual(self):
        _p, t, lidos = self._ler({})
        self.assertIn(("TRT9", DIA, "1"), lidos)
        self.assertFalse(t.get("a_conferir"))
        self.assertEqual(t["leu_ate"], DIA)

    def test_banco_sem_pendentes_continua_como_antes(self):
        class BancoFalso:
            def versao_caderno(self, *_a):
                return None
        tent, lidos = [], []
        with mock.patch.object(monitor.djen, "meta_caderno", side_effect=_meta({})), \
             mock.patch.object(monitor.djen, "baixar_caderno", return_value=[]):
            monitor.coletar_caderno(["TRT9"], 1, BancoFalso(), aviso=lambda *_: None, hoje=HOJE, tentativas=tent, lidos=lidos)
        self.assertIn(("TRT9", DIA, "1"), lidos)

    def test_texto_da_faixa(self):
        tent = [{"tribunal": "TRT9", "a_conferir": [DIA]}, {"tribunal": "TRT2", "a_conferir": []}]
        pt, en = radar.texto_a_conferir(tent)
        self.assertIn("18/DEZ", pt)
        self.assertIn("TRT9", pt)
        self.assertIn("lido de novo", pt)
        self.assertIn("read again", en)
        self.assertEqual(radar.texto_a_conferir([{"tribunal": "TRT9"}]), ("", ""))


class ReconferirDiasSemProcesso(unittest.TestCase):
    """Revisão: na primeira leitura da 0.7.55, só um buraco isolado (dia útil sem nenhum processo num tribunal que tem processo
    novo em quase todos os dias) volta a ser baixado; tribunal pequeno não; uma vez só; maiúscula e minúscula tanto faz."""
    DIAS = ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]

    def _banco(self, com_processo, trib_caderno="TRT9"):
        b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        for d in self.DIAS:
            b.guardar_caderno(trib_caderno, d, "1")
        for k, d in enumerate(com_processo):
            b.con.execute("INSERT INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?)", (f"{k:07d}-11.2026.5.09.0001", d, "trt9", "", "{}", "novo", "trabalhista", d, "", ""))
        b.con.commit()
        return b

    def test_buraco_isolado_volta_uma_vez(self):
        b = self._banco(self.DIAS[:-1])
        self.assertEqual(b.reconferir_dias_sem_processo("TRT9", "2026-12-07", "2026-12-21"), [DIA])
        self.assertIsNone(b.versao_caderno("TRT9", DIA))
        self.assertIn(DIA, b.cadernos_pendentes("TRT9"))
        self.assertEqual(b.versao_caderno("TRT9", "2026-12-17"), "1")
        self.assertEqual(b.reconferir_dias_sem_processo("TRT9", "2026-12-07", "2026-12-21"), [], "uma vez só")

    def test_tribunal_pequeno_nao_e_relido(self):
        b = self._banco(["2026-12-10", "2026-12-15", "2026-12-17"])
        self.assertEqual(b.reconferir_dias_sem_processo("TRT9", "2026-12-07", "2026-12-21"), [])
        self.assertEqual(b.versao_caderno("TRT9", DIA), "1")

    def test_maiuscula_e_minuscula(self):
        b = self._banco(self.DIAS[:-1], trib_caderno="trt9")
        self.assertEqual(b.reconferir_dias_sem_processo("TRT9", "2026-12-07", "2026-12-21"), [DIA])
        self.assertIsNone(b.versao_caderno("trt9", DIA))

    def test_dia_a_conferir_com_erro_5xx_em_outro_dia_nao_derruba(self):
        from lexsuite import rede
        b = bd.Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        def meta(sigla, data, aviso=print, motivos=None, **_kw):
            if data == "2026-12-17":
                raise rede.ErroHTTP(503, "https://comunicaapi.pje.jus.br/api/v1/caderno/TRT9/2026-12-17/D", "{}")
            return {"versao": "1", "url": "x"} if data <= DIA else None
        tent = []
        with mock.patch.object(monitor.djen, "meta_caderno", side_effect=meta), \
             mock.patch.object(monitor.djen, "baixar_caderno", return_value=[]):
            monitor.coletar_caderno(["TRT9"], 2, b, aviso=lambda *_: None, hoje=HOJE, tentativas=tent)
        self.assertIn(DIA, tent[-1]["a_conferir"])  # não levanta o 503; os dias vazios ficam a conferir


class Tela0755(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(_ROBO_, "radar_modelo.html"), encoding="utf-8") as f:
            self.h = f.read()

    def test_periodo_vazio_mantem_os_botoes(self):
        i = self.h.index("function desenharPainel_(itens)")
        corpo = self.h[i:self.h.index("var min = minimo(), comCnpj", i)]
        self.assertIn("cabPainel(itens)", corpo, "os botões do período são desenhados antes da frase de vazio")
        self.assertIn("vazioLista(", corpo)  # 0.7.57: o motivo (período ou tribunal ainda não lido) sai de um lugar só
        for chave in ("vazio_per_1", "vazio_per_n"):
            self.assertEqual(len(re.findall(chave + r': "', self.h)), 2, chave + " em PT e EN")

    def test_lista_vazia_diz_o_periodo(self):
        self.assertIn('vazioLista((D.itens || []).length ? t("vazio") : "")', self.h)
        self.assertIn("comItens || vazioDoPeriodo()", self.h)

    def test_atualizado_em_nos_quadros(self):
        self.assertEqual(len(re.findall(r'atualizado_em: "', self.h)), 2)
        self.assertGreaterEqual(self.h.count("atualizadoEm("), 4)


class Programa0755(unittest.TestCase):
    def test_dados_trazem_a_hora_da_ultima_leitura_e_da_sazonalidade(self):
        with open(os.path.join(_ROBO_, "lexsuite", "app.py"), encoding="utf-8") as f:
            a = f.read()
        self.assertIn('"ultima_leitura_em": fixo["_ultima_em"]', a)  # 0.7.56: vem da parte fixa do /dados
        self.assertIn('"_ultima_em": _ultima_em(s, banco)', a)
        from lexsuite import historico
        d = tempfile.mkdtemp()
        b = bd.Banco(os.path.join(d, "t.db"))
        b.con.execute("INSERT INTO historico (tribunal, data, situacao, novas, quando) VALUES ('TRT9', '2026-06-01', 'lido', 5, '2026-12-19T10:00:00')")
        b.con.commit()
        self.assertEqual(historico.situacao(b).get("atualizado_em"), "2026-12-19T10:00:00")


if __name__ == "__main__":
    unittest.main()
