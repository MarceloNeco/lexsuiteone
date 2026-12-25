"""0.7.58, fatia 1: a gravação (desenho `documentacao/DESENHO-GRAVACAO-2026-12-23.md`, seção 8; dono: "Pode fazer a 0.7.58"):
- lotes montados na memória e gravados de uma vez: a tela não espera a leitura;
- totais do fim da leitura só dos dias que mudaram, com dia (e mês) fechado pela limpeza (defeito C1: 10 virava 2);
- tamanho do banco sem contar a tabela; a contagem do Armazenamento em pedido próprio;
- cópia do banco pela API de cópia do SQLite, conferida, só quando a versão muda dado; no máximo 2 guardadas;
- compactação com disco conferido, nunca dentro de um pedido da tela;
- WAL preparado e desligado, com a conferência da versão do SQLite;
- números para o suporte (só contagens) e o erro do processo da leitura em arquivo.
Dados FICTÍCIOS, sem internet."""

import datetime as dt
import json
import os
import signal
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

from lexsuite import app, banco as bd, diagnostico, historico, radar  # noqa: E402
import test_v0756  # noqa: E402


class ServidorTeste(test_v0756.ServidorTeste):
    """O servidor de teste da 0.7.56; aqui `pedir` confere o 200 e devolve só o conteúdo."""

    def pedir(self, metodo, caminho, corpo=None):
        status, d = super().pedir(metodo, caminho, corpo if corpo is not None or metodo == "GET" else {})
        self.assertEqual(status, 200, d)
        return d


def _novo(pasta=None):
    b = bd.Banco(os.path.join(pasta or tempfile.mkdtemp(), "lexsuite.db"))
    b.con.execute("PRAGMA synchronous = OFF")  # banco descartável: não espera o disco (no Windows, 13 mil gravações levavam 8 minutos)
    return b


def _lead(k, dia="2026-12-21", trib="TRT2", **mais):
    return dict({"processo": f"{k:07d}-11.2026.5.02.0001", "tribunal": trib, "vara": f"{k % 3 + 1}ª Vara (fictícia)",
                 "empresas": [f"Empresa Ficticia {k} Ltda"], "data_publicacao": dia, "valor_causa": 1000 * k}, **mais)


def _total(b, dia, trib="TRT2"):
    return b.con.execute("SELECT coalesce(sum(novas), 0) FROM estatisticas_diarias WHERE data = ? AND tribunal = ?", (dia, trib)).fetchone()[0]


def _foto(b):
    """Os totais por dia e por mês, sem a hora em que foram gravados."""
    return (b.con.execute("SELECT data, tribunal, vara, frente, porte, faixa_valor, novas FROM estatisticas_diarias ORDER BY 1,2,3,4,5,6").fetchall(),
            b.con.execute("SELECT mes, tribunal, frente, dimensao, valor, n FROM estatisticas_leves ORDER BY 1,2,3,4,5").fetchall())


def _espera(condicao, limite_s=20):
    fim = time.monotonic() + limite_s
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.02)
    return False


_GRAVADOR = """
import sys, time
sys.path.insert(0, {robo!r})
from lexsuite import banco as bd
b = bd.Banco({arq!r})
lote = bd.LoteDeLeads(b, "2026-12-21", espera_s=60)
k = 0
maior, gravar = [0.0], b.guardar_leads
def cronometrado(*a):
    t = time.monotonic()
    gravar(*a)
    maior[0] = max(maior[0], time.monotonic() - t)
b.guardar_leads = cronometrado
print("pronto", flush=True)
fim = time.monotonic() + {segundos}
while time.monotonic() < fim:
    k += 1
    lote.por({{"processo": f"{{k:07d}}-11.2026.5.02.0001", "tribunal": "TRT2", "vara": "1", "empresas": ["Ficticia"],
              "data_publicacao": "2026-12-21", "texto_curto": "FICTICIO " * 400}})
    if k % 20 == 0:
        time.sleep(0.002)
lote.fechar()
print(maior[0], flush=True)
"""


class _Cronometro:
    """A conexão da tela, medindo quanto o disco leva para confirmar a gravação dela."""

    def __init__(self, con, tempos):
        self.con, self.tempos = con, tempos

    def __getattr__(self, nome):
        return getattr(self.con, nome)

    def commit(self):
        t = time.perf_counter()
        self.con.commit()
        self.tempos.append(time.perf_counter() - t)


class LoteNaMemoria(unittest.TestCase):
    def test_mesmo_banco_que_gravando_um_a_um(self):
        leads = [_lead(k) for k in range(1, 31)] + [_lead(5, vara="outra (repetido)")] + [_lead(40, empresa_receita={"porte": "ME"}, _interno=1)]
        a, b = _novo(), _novo()
        for x in leads:
            a.guardar_lead(x, "2026-12-22")
        self.assertEqual(b.guardar_leads(leads, "2026-12-22"), 31)
        foto = "SELECT * FROM leads ORDER BY rowid"
        self.assertEqual(a.con.execute(foto).fetchall(), b.con.execute(foto).fetchall())
        self.assertFalse(b.con.in_transaction)

    def test_grava_com_200_ou_com_2_segundos_ou_ao_fechar(self):
        b, relogio = _novo(), [100.0]
        n = lambda: b.con.execute("SELECT count(*) FROM leads").fetchone()[0]
        lote = bd.LoteDeLeads(b, "2026-12-22", relogio=lambda: relogio[0])
        for k in range(1, 200):
            lote.por(_lead(k))
        self.assertEqual(n(), 0)
        lote.por(_lead(200))
        self.assertEqual(n(), 200)
        lote.por(_lead(201))
        relogio[0] += 1.9
        lote.conferir()
        self.assertEqual(n(), 200)
        relogio[0] += 0.2
        lote.conferir()
        self.assertEqual(n(), 201)
        lote.por(_lead(202))
        lote.fechar()
        lote.fechar()
        self.assertEqual(n(), 202)

    def test_chave_desligada_grava_um_a_um(self):
        b = _novo()
        lote = bd.LoteDeLeads(b, "2026-12-22", ligado=False)
        lote.por(_lead(1))
        self.assertEqual(b.con.execute("SELECT count(*) FROM leads").fetchone()[0], 1)

    def test_a_tela_grava_enquanto_a_leitura_grava(self):
        b = _novo()
        b.guardar_lead(_lead(9999999))
        p = subprocess.Popen([sys.executable, "-c", _GRAVADOR.format(robo=_ROBO_, arq=b.caminho, segundos=3)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        p.stdout.readline()
        esperas, proprias, st = [], [0.0], ("em_analise", "em_contato")
        while p.poll() is None:
            t = time.perf_counter()
            tela = bd.Banco(b.caminho, espera=5)
            tela.con = _Cronometro(tela.con, proprias)
            tela.mudar_situacao([_lead(9999999)["processo"]], st[len(esperas) % 2])
            tela.con.close()
            esperas.append(time.perf_counter() - t)
            time.sleep(0.01)
        self.assertEqual(p.returncode, 0)
        self.assertGreater(len(esperas), 20)
        # 24/Dez: a tela espera no máximo a gravação em curso. Uma travada isolada do disco (servidor compartilhado do GitHub: 0,33 e 1,1 s)
        # não é defeito do programa: vale 300 ms em 95 de cada 100 e, em todas, 300 ms além da maior gravação de um lote e da própria tela.
        piores, maior_lote = sorted(esperas)[::-1], float(p.stdout.readline())
        self.assertLess(piores[len(piores) // 20], 0.3, piores[:10])
        self.assertLess(piores[0], 0.3 + maior_lote + max(proprias), (piores[:10], maior_lote, max(proprias)))
        self.assertGreater(b.con.execute("SELECT count(*) FROM leads").fetchone()[0], 1000)

    @unittest.skipIf(os.name == "nt", "mata o processo com SIGKILL")
    def test_morto_no_meio_fica_lote_inteiro_ou_nada(self):
        b = _novo()
        p = subprocess.Popen([sys.executable, "-c", _GRAVADOR.format(robo=_ROBO_, arq=b.caminho, segundos=30)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        p.stdout.readline()
        n = lambda: b.con.execute("SELECT count(*) FROM leads").fetchone()[0]
        self.assertTrue(_espera(lambda: n() >= 600))
        p.send_signal(signal.SIGKILL)
        p.wait()
        self.assertEqual(n() % 200, 0)
        self.assertEqual(b.con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        antes = n()
        b.guardar_leads([_lead(k, texto_curto="FICTICIO") for k in range(1, antes + 51)])  # a leitura seguinte refaz e completa
        self.assertEqual(n(), antes + 50)

    def _ler(self, b, cfg_radar=None, **k):
        """Uma leitura inteira com publicações fictícias já separadas (a internet fica de fora)."""
        novos = [_lead(i, cnpjs=["11222333000181"] if i <= 3 else []) for i in range(1, 8)]
        cfg = {"radar": dict({"tribunais": ["TRT2"], "receita": True}, **(cfg_radar or {})), "conta": {}}

        def coletar(*_a, lidos=None, **_k):
            lidos.append(("TRT2", "2026-12-21", "v1"))
            return [{"processo": n["processo"]} for n in novos]
        with mock.patch.object(radar.monitor, "coletar_caderno", coletar), mock.patch.object(radar, "acoes_do_dia", lambda *_a: novos), \
                mock.patch.object(radar.conta, "verificar", lambda *_a, **_k: None), mock.patch.object(radar.conta, "bloqueio", lambda *_a: ""):
            return radar.executar(cfg, b, aviso=lambda *_: None, agora=dt.datetime(2026, 12, 22, 8, 0), versao="teste", **k)

    def test_nada_fica_gravando_enquanto_a_receita_responde(self):
        b, abertas = _novo(), []

        def receita(_c, banco):
            abertas.append(banco.con.in_transaction)
            return None
        with mock.patch.object(radar.receita, "consultar", receita):
            self._ler(b)
        self.assertEqual(abertas, [False] * 3)
        self.assertEqual(b.con.execute("SELECT count(*) FROM leads").fetchone()[0], 7)

    def test_interromper_grava_o_que_estava_na_memoria(self):
        b, vezes = _novo(), []

        def parar():
            vezes.append(1)
            return len(vezes) > 4
        with mock.patch.object(radar.receita, "consultar", lambda *_a: None):
            with self.assertRaises(radar.Interrompida):
                self._ler(b, parar=parar)
        self.assertEqual(b.con.execute("SELECT count(*) FROM leads").fetchone()[0], 4)

    def test_erro_no_meio_grava_o_que_estava_na_memoria(self):
        b, vezes = _novo(), []

        def receita(*_a):
            vezes.append(1)
            if len(vezes) == 3:
                raise ValueError("fictício")
        with mock.patch.object(radar.receita, "consultar", receita):
            with self.assertRaises(ValueError):
                self._ler(b)
        self.assertEqual(b.con.execute("SELECT count(*) FROM leads").fetchone()[0], 2)
        self.assertIsNone(b.versao_caderno("TRT2", "2026-12-21"), "o Diário volta na próxima leitura")


class PausaEntreGravacoes(unittest.TestCase):
    """Volume, 23/Dez: lotes gravados um atrás do outro deixaram a tela esperando 531 ms; entre um e outro há uma pausa curta."""

    def test_lotes_e_totais_deixam_a_vez(self):
        b = _novo()
        with mock.patch.object(bd, "_respirar") as pausa:
            lote = bd.LoteDeLeads(b, "2026-12-23")
            for k in range(1, 401):
                lote.por(_lead(k, "2026-12-21" if k < 200 else "2026-12-22"))
            self.assertEqual(pausa.call_count, 2)
            pausa.reset_mock()
            b.atualizar_estatisticas()
            self.assertEqual(pausa.call_count, 2)


class TotaisSoDoQueMudou(unittest.TestCase):
    def _banco(self):
        b = _novo()
        b.guardar_leads([_lead(k, "2024-11-04") for k in range(1, 11)] + [_lead(k, "2026-12-21") for k in range(11, 16)], "2024-11-05")
        b.con.execute("UPDATE leads SET primeira_vez = '2026-12-22' WHERE data = '2026-12-21'")
        b.con.commit()
        b.mudar_situacao([_lead(1)["processo"], _lead(2)["processo"]], "em_contato")
        self._atualizar(b)
        return b

    @staticmethod
    def _atualizar(b, **k):
        b.atualizar_estatisticas(**k)
        b.atualizar_estatisticas_leves(radar.setor_do_lead, **k)

    def test_c1_total_do_dia_e_do_mes_nao_caem_depois_da_limpeza(self):
        b = self._banco()
        self.assertEqual(_total(b, "2024-11-04"), 10)
        antes = _foto(b)
        lp = b.limpeza_automatica(6, 24, hoje=dt.date(2026, 12, 23))
        self.assertEqual((lp["apagados"], lp["mantidos"]), (8, 2))
        for completo in (False, True):
            b.mudar_situacao([_lead(1)["processo"]], "em_analise")  # o que sobrou ainda muda: o dia e o mês fechados não
            self._atualizar(b, completo=completo)
            self.assertEqual(_total(b, "2024-11-04"), 10, f"completo={completo}")
            self.assertEqual(_foto(b), antes, f"completo={completo}")

    def test_limpar_agora_fecha_com_os_totais_em_dia(self):
        b = self._banco()
        b.mudar_situacao([_lead(3)["processo"]], "descartado")  # ainda fora dos totais por mês
        radar.limpar_banco(b, {"resumir_meses": 6, "apagar_meses": 24}, "Limpar agora")
        self.assertIn(("2024-11", "TRT2", "trabalhista", "situacao", "descartado", 1), _foto(b)[1])

    def test_conta_de_outra_etapa_no_meio_nao_deixa_total_velho(self):
        """Revisor: a etapa do CNJ e uma leitura nova contando o mesmo dia; a que contou antes gravava por cima da que contou depois."""
        for conta in ("dia", "leve"):
            pasta = tempfile.mkdtemp()
            b, outro = _novo(pasta), _novo(pasta)
            self.addCleanup(b.con.close)
            self.addCleanup(outro.con.close)
            b.guardar_leads([_lead(1)])
            vez = []

            def no_meio(sql):
                if sql.startswith("BEGIN IMMEDIATE") and not vez:
                    vez.append(1)
                    outro.guardar_leads([_lead(2)])
                    self._atualizar(outro)
            b.con.set_trace_callback(no_meio)
            b.atualizar_estatisticas() if conta == "dia" else b.atualizar_estatisticas_leves(radar.setor_do_lead)
            b.con.set_trace_callback(None)
            self.assertTrue(vez)
            self._atualizar(b)
            self.assertEqual(_total(b, "2026-12-21"), 2, conta)
            self.assertEqual(b.con.execute("SELECT sum(n) FROM estatisticas_leves WHERE dimensao = 'situacao'").fetchone()[0], 2, conta)

    def test_pessoa_marcando_processos_no_meio_nao_faz_a_conta_prender_o_banco(self):
        """Volume: contar de novo a cada gravação da pessoa acabava contando com a gravação aberta, e a tela esperava 433 ms."""
        pasta = tempfile.mkdtemp()
        b, tela = _novo(pasta), _novo(pasta)
        self.addCleanup(b.con.close)
        self.addCleanup(tela.con.close)
        b.guardar_leads([_lead(1), _lead(2)])
        ordem, sit = [], iter(["em_contato", "visto"] * 20)

        def ver(sql):
            if sql.startswith("BEGIN IMMEDIATE"):
                ordem.append("grava")
                tela.mudar_situacao([_lead(1)["processo"]], next(sit))
            elif sql.startswith("SELECT rowid"):
                ordem.append("conta")
            elif sql.startswith("COMMIT"):
                ordem.append("fim")
        b.con.set_trace_callback(ver)
        b.atualizar_estatisticas_leves(radar.setor_do_lead)
        b.con.set_trace_callback(None)
        self.assertEqual(ordem.count("conta"), 1, ordem)

    def test_chave_dos_totais_vale_tambem_na_limpeza(self):
        b = _novo()
        self.addCleanup(b.con.close)
        radar.limpar_banco(b, {"totais_parciais": False}, "teste")
        self.assertFalse(b.totais_parciais)

    def test_parcial_igual_ao_completo_depois_de_cada_mudanca(self):
        b = self._banco()

        def cnj_tira():
            b.con.execute("UPDATE leads SET fora_criterio = 1 WHERE processo = ?", (_lead(12)["processo"],))
            b.con.commit()
        mudancas = {"leitura": lambda: b.guardar_leads([_lead(k, "2026-12-22", "TRT15") for k in range(20, 25)]),
                    "mais do mesmo dia": lambda: b.guardar_lead(_lead(30)),
                    "o CNJ tira da Lista": cnj_tira,
                    "valor digitado": lambda: b.completar(_lead(13)["processo"], "valor_causa", 900000.0, "digitado"),
                    "situação": lambda: b.mudar_situacao([_lead(14)["processo"]], "descartado"),
                    "limpeza": lambda: b.limpeza_automatica(6, 24, hoje=dt.date(2026, 12, 23))}
        for nome, mudar in mudancas.items():
            antes = _foto(b)
            mudar()
            self._atualizar(b)
            parcial = _foto(b)
            if nome != "limpeza":
                self.assertNotEqual(parcial, antes, nome)
            self._atualizar(b, completo=True)
            self.assertEqual(parcial, _foto(b), nome)

    def test_so_le_os_dias_que_mudaram(self):
        b = self._banco()
        b.con.execute("UPDATE estatisticas_diarias SET novas = 77 WHERE data = '2024-11-04'")  # marca: se recalcular, some
        b.con.commit()
        b.guardar_lead(_lead(31))
        b.atualizar_estatisticas()
        self.assertEqual(_total(b, "2026-12-21"), 6)
        self.assertGreaterEqual(_total(b, "2024-11-04"), 77)

    def test_ultimo_processo_do_dia_que_sai_zera_o_dia(self):
        b = _novo()
        b.guardar_lead(_lead(1))
        self._atualizar(b)
        b.con.execute("UPDATE leads SET fora_criterio = 1")
        b.con.commit()
        self._atualizar(b)
        self.assertEqual((_total(b, "2026-12-21"), _foto(b)), (0, ([], [])))

    def test_mudanca_feita_durante_a_conta_fica_para_a_proxima(self):
        b = self._banco()
        b.guardar_lead(_lead(32))
        outra, feito = bd.Banco(b.caminho), []

        def setor(lead):  # no meio da conta do mês, a pessoa muda uma situação
            if not feito:
                feito.append(outra.mudar_situacao([_lead(15)["processo"]], "descartado"))
            return radar.setor_do_lead(lead)
        b.atualizar_estatisticas_leves(setor)
        self._atualizar(b)
        parcial = _foto(b)
        self._atualizar(b, completo=True)
        self.assertEqual(parcial, _foto(b))
        self.assertIn(("2026-12", "TRT2", "trabalhista", "situacao", "descartado", 1), parcial[1])

    def test_dia_lido_so_para_estatistica_nao_perde_o_total(self):
        """Dia contado pela busca dos meses anteriores (sem processos guardados): um processo trazido de outro computador não troca o total."""
        b = _novo()
        b.con.execute("INSERT INTO historico VALUES ('TRT2', '2026-11-03', 'lido', 50, '')")
        historico._somar(b, "TRT2", "2026-11-03", [_lead(k, "2026-11-03") for k in range(1, 51)])
        b.con.commit()
        b.guardar_lead(_lead(90, "2026-11-03"))
        for completo in (False, True):
            b.atualizar_estatisticas(completo=completo)
            self.assertEqual(_total(b, "2026-11-03"), 50)

    def test_banco_da_versao_anterior_refaz_tudo_uma_vez(self):
        b = self._banco()
        for sql in ("DROP TABLE estatisticas_refazer", "DROP TABLE estatisticas_fechadas", "DELETE FROM estatisticas_diarias",
                    "INSERT INTO processos_apagados VALUES ('0000099-11.2024.5.15.0001', '2026-12-20', '2024-10-07')",
                    "INSERT INTO estatisticas_diarias VALUES ('2024-10-07', 'TRT15', '', 'trabalhista', '', 'sem', 40, 0, '')"):
            b.con.execute(sql)
        for (nome,) in b.con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
            b.con.execute(f"DROP TRIGGER {nome}")
        b.con.commit()
        b2 = bd.Banco(b.caminho)
        b2.guardar_lead(_lead(95, "2024-10-07", "TRT15"))
        self._atualizar(b2)
        self.assertEqual((_total(b2, "2024-11-04"), _total(b2, "2026-12-21")), (10, 5))
        self.assertEqual(_total(b2, "2024-10-07", "TRT15"), 40, "o dia de que a limpeza antiga já apagou nasce fechado")
        self.assertEqual(b2.con.execute("SELECT count(*) FROM estatisticas_refazer WHERE tipo <> 'carimbo'").fetchone()[0], 0)

    def test_chave_volta_aos_totais_de_todos_os_dias(self):
        b = self._banco()
        b.con.execute("DELETE FROM estatisticas_diarias")
        b.con.commit()
        b.totais_parciais = False
        b.atualizar_estatisticas()
        self.assertEqual((_total(b, "2024-11-04"), _total(b, "2026-12-21")), (10, 5))


class TamanhoSemContar(ServidorTeste):
    def test_dados_nao_conta_a_tabela(self):
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k) for k in range(1, 6)])
        b.con.close()
        with mock.patch.object(bd.Banco, "espaco", side_effect=AssertionError("o /dados contou a tabela")):
            d = self.pedir("GET", "/dados?dias=1")
        self.assertGreater(d["espaco"]["bytes"], 0)
        self.assertIs(d["espaco"]["tem"], True)
        self.assertNotIn("acoes", d["espaco"])
        self.assertGreater(d["armazenamento"]["banco"]["bytes"], 0)

    def test_a_contagem_tem_pedido_proprio(self):
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k) for k in range(1, 6)])
        d = self.pedir("GET", "/armazenamento")
        self.assertEqual((d["espaco"]["acoes"], d["espaco"]["desde"], d["armazenamento"]["banco"]["acoes"]), (5, "2026-12-21", 5))
        with mock.patch.object(bd.Banco, "espaco", side_effect=AssertionError("contou de novo")):
            self.assertEqual(self.pedir("GET", "/armazenamento")["espaco"]["acoes"], 5)
        b.guardar_lead(_lead(7))
        self.srv.invalidar_fixo()  # o fim de uma leitura ou de uma limpeza refaz
        self.assertEqual(self.pedir("GET", "/armazenamento")["espaco"]["acoes"], 6)


class CopiaDoBanco(unittest.TestCase):
    def _antigo(self, versao, n=1):
        """Banco FICTÍCIO de uma versão que ainda precisa mudar dado (até a 0.7.17) ou só ganhar índices (719)."""
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, n + 1)])
        b.con.execute(f"PRAGMA user_version = {versao}")
        for nome, _ in bd.INDICES_0756:
            b.con.execute(f"DROP INDEX {nome}")
        b.con.commit()
        b.con.close()
        bd.PREPARO_FALHOU.clear()
        self.addCleanup(bd.PREPARO_FALHOU.clear)
        return b.caminho

    @staticmethod
    def _copias(arq):
        return sorted(n for n in os.listdir(os.path.dirname(arq)) if ".antes-" in n)

    def test_so_acrescimo_nao_copia(self):
        arq = self._antigo(719)
        b = bd.Banco(arq)
        self.assertTrue(b.tem_indices)
        self.assertEqual(self._copias(arq), [])

    def test_mudanca_de_dado_copia_e_confere(self):
        arq = self._antigo(714)
        b = bd.Banco(arq)
        self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 756)
        self.assertEqual(len(self._copias(arq)), 1)
        c = sqlite3.connect(os.path.join(os.path.dirname(arq), self._copias(arq)[0]))
        self.assertEqual((c.execute("SELECT count(*) FROM leads").fetchone()[0], c.execute("PRAGMA user_version").fetchone()[0]), (1, 714))
        c.close()

    def test_copia_com_outro_processo_gravando(self):
        b = _novo()
        p = subprocess.Popen([sys.executable, "-c", _GRAVADOR.format(robo=_ROBO_, arq=b.caminho, segundos=30)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        p.stdout.readline()
        n = lambda con: con.execute("SELECT count(*) FROM leads").fetchone()[0]
        try:
            self.assertTrue(_espera(lambda: n(b.con) >= 400))
            antes = n(b.con)
            self.assertTrue(b._copia_antes(b.caminho, "9.9.9"))
        finally:
            p.kill()
            p.wait()
        c = sqlite3.connect(os.path.join(os.path.dirname(b.caminho), self._copias(b.caminho)[0]))
        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertGreaterEqual(n(c), antes)
        self.assertEqual(n(c) % 200, 0)
        c.close()

    def _nao_muda(self, arq):
        b = bd.Banco(arq)
        self.assertEqual(b.con.execute("PRAGMA user_version").fetchone()[0], 714)
        self.assertEqual(self._copias(arq), [])
        self.assertEqual(len(b.todos_leads()), 1, "o programa abre")
        self.assertIn("espaço" if self.motivo == "disco" else "leitura", json.dumps(b.execucoes("saude", 1), ensure_ascii=False))
        b.con.close()
        bd.PREPARO_FALHOU.clear()

    def test_sem_disco_nao_muda_o_banco_e_avisa(self):
        arq, self.motivo = self._antigo(714), "disco"
        with mock.patch.object(bd.shutil, "disk_usage", return_value=mock.Mock(free=10)):
            self._nao_muda(arq)
        self.assertEqual(bd.Banco(arq).con.execute("PRAGMA user_version").fetchone()[0], 756)

    def test_copia_que_nao_passa_na_conferencia_nao_vale(self):
        arq = self._antigo(714)
        with mock.patch.object(bd, "_confere_copia", return_value=False):
            b = bd.Banco(arq)
        self.assertEqual((b.con.execute("PRAGMA user_version").fetchone()[0], self._copias(arq)), (714, []))

    def test_com_leitura_andando_nao_muda_o_banco(self):
        arq, self.motivo = self._antigo(714), "leitura"
        with mock.patch.object(app, "leitura_em_outro_processo", return_value={"pid": 1}):
            self._nao_muda(arq)

    def test_no_maximo_duas_copias_e_as_velhas_saem(self):
        b, hoje = _novo(), dt.date(2026, 12, 23)
        pasta = os.path.dirname(b.caminho)
        for nome in ("0.7.18-2026-11-09", "0.7.56-2026-12-20", "0.7.80-2026-12-22"):
            open(b.caminho + ".antes-" + nome, "w").close()
        bd.limpar_copias_antes(b.caminho, hoje)
        self.assertEqual(self._copias(b.caminho), ["lexsuite.db.antes-0.7.56-2026-12-20", "lexsuite.db.antes-0.7.80-2026-12-22"])
        with mock.patch.object(bd, "_confere_copia", return_value=False):
            bd.limpar_copias_antes(b.caminho, hoje + dt.timedelta(days=91))
        self.assertEqual(len(self._copias(b.caminho)), 2, "o banco de hoje não passou na conferência: as cópias ficam")
        bd.limpar_copias_antes(b.caminho, hoje + dt.timedelta(days=88))
        self.assertEqual(self._copias(b.caminho), ["lexsuite.db.antes-0.7.80-2026-12-22"])
        self.assertTrue(os.path.exists(os.path.join(pasta, "lexsuite.db")))


class Compactacao(ServidorTeste):
    def _cheio_e_apagado(self):
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k, texto_curto="FICTÍCIO " * 2000) for k in range(1, 2001)])
        b.con.execute("DELETE FROM leads WHERE processo > ?", (_lead(100)["processo"],))
        b.con.commit()
        return b

    def test_recusada_com_pouco_disco(self):
        b = self._cheio_e_apagado()
        antes = b.tamanho()
        with mock.patch.object(bd.shutil, "disk_usage", return_value=mock.Mock(free=antes)):
            self.assertFalse(b.compactar())
        self.assertEqual(b.tamanho(), antes)
        self.assertTrue(b.compactar())
        self.assertLess(b.tamanho(), antes)

    def test_so_vale_a_pena_com_bastante_espaco_vazio(self):
        b = self._cheio_e_apagado()
        self.assertTrue(b.vale_compactar())
        b.compactar()
        self.assertFalse(b.vale_compactar())

    def test_nunca_dentro_de_um_pedido_da_tela(self):
        b = self._cheio_e_apagado()
        b.con.execute("UPDATE leads SET primeira_vez = '2020-01-01'")
        b.con.commit()
        with mock.patch.object(bd.Banco, "compactar", side_effect=AssertionError("compactou dentro do programa da tela")):
            self.assertTrue(self.pedir("POST", "/limpar", {"meses": 12})["ok"])
            self.assertTrue(self.pedir("POST", "/limpeza/agora")["ok"])
            self.assertTrue(_espera(lambda: not self.pedir("POST", "/limpeza/estado")["rodando"]))
            self.assertNotIn("erro", self.pedir("POST", "/limpeza/estado")["resultado"])

    def test_limpar_agora_em_processo_a_parte_compacta(self):
        b = self._cheio_e_apagado()
        antes = b.tamanho()
        b.con.close()
        cfg = {"radar": {"resumir_meses": 6, "apagar_meses": 24}}
        app.processo_limpeza(self.srv.pasta, cfg)
        with open(self.srv.arquivo_limpeza, encoding="utf-8") as f:
            fim = json.load(f)
        self.assertIs(fim["rodando"], False)
        self.assertEqual(fim["resultado"]["bytes_antes"], antes)
        self.assertLess(fim["resultado"]["bytes_depois"], antes)

    def test_na_leitura_so_a_agendada_e_de_noite(self):
        b = self._cheio_e_apagado()
        for origem, hora, esperado in (("botão", 21, False), ("à mão (RODAR.bat)", 21, False), ("fora do horário", 21, False), ("agendamento", 8, False), ("agendamento", 20, True)):
            with mock.patch.object(bd.Banco, "compactar", return_value=True) as c:
                radar.manter_o_banco(b, origem, dt.datetime(2026, 12, 22, hora, 0), lambda *_: None)
            self.assertEqual(c.called, esperado, (origem, hora))

    def test_limpeza_grava_em_partes(self):
        """O que a limpeza faz num dia de São Paulo não segura a tela: nenhuma gravação passa de 200 processos."""
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k, "2024-11-04", texto_curto="x") for k in range(1, 1001)], "2024-11-05")
        for k in range(1, 1001):
            b.con.execute("INSERT INTO publicacoes (chave, processo) VALUES (?, ?)", (str(k), _lead(k)["processo"]))
        b.con.commit()
        por_gravacao, abertas, vistos = [], [0], set()

        def ver(sql):
            if sql.startswith("COMMIT"):
                por_gravacao.append(abertas[0])
                abertas[0] = 0
                vistos.clear()
            if sql in vistos:  # 0.7.60: com gatilhos, o SQLite avisa o mesmo comando mais uma vez por gatilho e por processo
                return
            vistos.add(sql)
            if sql.startswith("DELETE FROM leads"):
                abertas[0] += sql.count("5.02.0001")
            elif sql.startswith("UPDATE leads SET dados"):
                abertas[0] += 1
        b.con.set_trace_callback(ver)
        lp = b.limpeza_automatica(6, 24, hoje=dt.date(2026, 12, 23))
        b.con.set_trace_callback(None)
        self.assertEqual(lp["apagados"], 1000)
        self.assertLessEqual(max(por_gravacao), 200)
        self.assertEqual(b.con.execute("SELECT count(*) FROM publicacoes").fetchone()[0], 0)


class LimpezaELeituraNaoSeCruzam(ServidorTeste):
    """Compactar ocupa o banco: nada começa a ler enquanto "Limpar o banco agora" anda; o que estava na fila espera."""

    def test_ler_agora_espera_a_limpeza(self):
        self.srv.limpando = True
        with mock.patch.object(self.srv, "rodar", return_value=True) as rodar:
            r = self.pedir("POST", "/rodar", {})
            self.assertFalse(r["ok"])
            self.assertIn("limp", r["motivo"])
            self.assertIn("clean", r["motivo_en"])
            self.srv.enfileirar("leitura")
            app.conferir_fila(self.srv)
            rodar.assert_not_called()
            self.srv.limpando = False
            app.conferir_fila(self.srv)
            rodar.assert_called_once()

    def test_estatisticas_esperam_a_limpeza(self):
        self.srv.limpando = True
        r = self.pedir("POST", "/estatisticas/ler", {})
        self.assertFalse(r["ok"])
        self.assertIn("limp", r["motivo"])


class WalPreparadoEDesligado(unittest.TestCase):
    def test_versoes_do_sqlite(self):
        for v, ok in (((3, 45, 3), False), ((3, 50, 4), False), ((3, 51, 2), False), ((3, 6, 0), False), ((3, 44, 5), False), ((3, 49, 9), False),
                      ((3, 44, 6), True), ((3, 50, 7), True), ((3, 51, 3), True), ((3, 53, 1), True)):
            self.assertEqual(bd.wal_seguro(v), ok, v)

    def test_desligado_por_padrao(self):
        b = _novo()
        bd.ajustar_wal(b.caminho, {})
        self.assertEqual(b.con.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        self.assertEqual(b.execucoes("wal"), [])

    def test_chave_ligada_em_sqlite_antigo_nao_liga_e_diz_por_que(self):
        b = _novo()
        with mock.patch.object(bd.sqlite3, "sqlite_version_info", (3, 50, 4)):
            self.assertFalse(bd.ajustar_wal(b.caminho, {"wal": True}))
        self.assertEqual(b.con.execute("PRAGMA journal_mode").fetchone()[0], "delete")
        self.assertIn("SQLite", b.execucoes("wal", 1)[0]["motivo"])

    def test_pasta_sincronizada_ou_de_rede_nao_liga(self):
        for pasta in ("C:\\Users\\x\\OneDrive\\LexSuiteONE", "G:\\Meu Drive\\LexSuiteONE", "\\\\servidor\\lexsuite", "C:\\Users\\x\\Dropbox\\a"):
            self.assertTrue(bd.pasta_nao_local(pasta), pasta)
        self.assertFalse(bd.pasta_nao_local("C:\\LexSuiteONE"))

    def test_liga_e_volta(self):
        b = _novo()
        caminho = b.caminho
        b.con.close()
        with mock.patch.object(bd.sqlite3, "sqlite_version_info", (3, 53, 0)):
            self.assertTrue(bd.ajustar_wal(caminho, {"wal": True}))
            b = bd.Banco(caminho)
            self.assertEqual(b.con.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            b.con.close()  # só volta ao modo comum sem outra conexão aberta
        bd.ajustar_wal(caminho, {})
        self.assertEqual(bd.Banco(caminho).con.execute("PRAGMA journal_mode").fetchone()[0], "delete")


class NumerosParaOSuporte(ServidorTeste):
    def _com_fila(self):
        b = bd.Banco(self.srv.caminho_db)
        hoje = dt.date.today()
        for k in range(1, 7):
            b.guardar_lead(_lead(k, trib="TRT2" if k < 5 else "TRT15"), (hoje - dt.timedelta(days=5)).isoformat())
        agora = dt.datetime.combine(hoje, dt.time(8))
        b.marcar_fonte(_lead(1)["processo"], "cnj", "ok", agora)
        b.marcar_fonte(_lead(2)["processo"], "cnj", "ok", agora, causa="não se aplica")
        for _ in range(3):
            b.marcar_fonte(_lead(3)["processo"], "cnj", "aguardando", agora)
        b.marcar_fonte(_lead(5)["processo"], "cnj", "falhou", agora, causa="o CNJ pediu para esperar")
        return b

    def test_fila_do_cnj_so_com_contagens(self):
        d = diagnostico.fila_do_cnj(self._com_fila())
        self.assertEqual(d["por_estado"], {"achado": 1, "aguardando": 1, "falhou": 1, "nunca consultado": 2, "não se aplica": 1})
        self.assertEqual(d["por_tribunal"], {"TRT15": {"falhou": 1, "nunca consultado": 1},
                                             "TRT2": {"achado": 1, "aguardando": 1, "nunca consultado": 1, "não se aplica": 1}})
        self.assertEqual(d["dias_ate_achar"], {"4 a 7": 1})
        self.assertEqual(d["tentativas"], {"0 ou 1": 1, "2 a 3": 1})
        self.assertEqual(d["causas"], {"o CNJ pediu para esperar": 1})
        texto = json.dumps(d, ensure_ascii=False) + "\n".join(diagnostico.linhas_do_programa(self.srv.caminho_db, d))
        for proibido in ("2026.5.02", "Ficticia", "Vara"):
            self.assertNotIn(proibido, texto)

    def test_versoes_no_sobre_este_computador(self):
        self._com_fila().con.close()
        p = self.pedir("GET", "/dados?dias=1")["app"]["computador"]["programa"]
        self.assertEqual((p["sqlite"], p["python"]), (sqlite3.sqlite_version, sys.version.split()[0]))
        self.assertTrue(p["sistema"])
        self.assertEqual(self.pedir("GET", "/diagnostico/cnj")["por_estado"]["achado"], 1)

    def test_erro_do_processo_da_leitura_fica_em_arquivo_com_rodizio(self):
        arq = os.path.join(self.srv.pasta, "saida", "leitura.log")
        with open(os.path.join(self.srv.pasta, "lexsuite_robo.py"), "w", encoding="utf-8") as f:
            f.write("raise RuntimeError('fictício: não abriu')\n")
        self.srv._abrir_processo(["radar"]).wait()
        with open(arq, encoding="utf-8", errors="replace") as f:
            self.assertIn("RuntimeError", f.read())
        with open(arq, "a", encoding="utf-8") as f:
            f.write("x" * 1_000_001)
        self.srv._abrir_processo(["radar"]).wait()
        self.assertLess(os.path.getsize(arq), 5000)
        self.assertGreater(os.path.getsize(arq + ".1"), 1_000_000)


if __name__ == "__main__":
    unittest.main()
