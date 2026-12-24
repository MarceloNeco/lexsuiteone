"""0.7.60, disco cheio (bloqueio da Operação, 24/Dez): sem espaço para criar o que a Lista leve usa, o banco abre, a Lista e o Arquivo
respondem pelo caminho antigo e tudo se completa quando houver espaço; preparar não enche o disco. Dados FICTÍCIOS, sem internet."""

import os
import sqlite3
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import app, banco as bd, radar  # noqa: E402
from test_v0758 import ServidorTeste, _novo  # noqa: E402
from test_v0760_lista import AGORA, CENARIOS, CFG, _num, _variado  # noqa: E402

REAL = sqlite3.connect
NOVOS = "SELECT type, name FROM sqlite_master WHERE name LIKE 'linhas%' OR name LIKE 'busca%'"


DA_0758 = ("fontes_controle", "estatisticas_refazer", "estatisticas_fechadas", "estatisticas_leves_dia")


class Cheio(sqlite3.Connection):
    """Disco cheio de verdade para o SQLite: o arquivo não pode passar do tamanho que já tem."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.execute("PRAGMA max_page_count = %d" % self.execute("PRAGMA page_count").fetchone()[0])


def disco_cheio():
    return mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: REAL(*a, factory=Cheio, **k))


def como_na_0759(arq, e_0757=False):
    """Tira do banco tudo o que a 0.7.60 criou (e, se pedido, o que a 0.7.58 criou) e compacta: não sobra página livre."""
    con = REAL(arq, isolation_level=None)
    if e_0757:
        for nome in ("estat_novo", "estat_mudou", "estat_situacao"):
            con.execute(f"DROP TRIGGER {nome}")
        for nome in DA_0758:
            con.execute(f"DROP TABLE {nome}")
    for tipo in ("trigger", "table"):
        for t, nome in con.execute(NOVOS).fetchall():
            if t == tipo:
                con.execute(f"DROP {t} {nome}")
    con.execute("VACUUM")
    assert con.execute(NOVOS).fetchall() == [] and con.execute("PRAGMA freelist_count").fetchone()[0] == 0
    con.close()


class NovoAbreComDiscoCheio(unittest.TestCase):
    def setUp(self):
        b = _novo()
        self.arq = b.caminho
        _variado(b, dias=40)
        b.con.commit()
        b.con.close()
        bd.PREPARO_FALHOU.clear()
        self.addCleanup(bd.PREPARO_FALHOU.clear)
        como_na_0759(self.arq)

    def test_abre_pelo_caminho_antigo_e_completa_quando_ha_espaco(self):
        with disco_cheio():
            for _ in range(2):
                b = bd.Banco(self.arq)
                self.assertFalse(b.tem_lista)
                self.assertEqual(b.con.execute(NOVOS).fetchall(), [], "ou cria tudo, ou nada")
                self.assertFalse(b.con.in_transaction)
                self.assertIsNone(radar.montar_lista(CFG, b, AGORA, prefs=CENARIOS["padrão"]))
                for q in ("", "fict"):
                    self.assertIsNone(radar.montar_arquivo(CFG, b, q, "", AGORA, prefs=CENARIOS["padrão"]))
                self.assertFalse(b.busca_completa())
                self.assertEqual(radar.preparar_linhas(CFG, b, AGORA), 0)
                antes = [i["id"] for i in radar.montar_radar(CFG, b, AGORA, dias=30, prefs=CENARIOS["padrão"])["itens"]]
                self.assertGreater(len(antes), 20)
                b.con.close()
        b = bd.Banco(self.arq)  # liberou espaço: a próxima abertura completa
        self.assertTrue(b.tem_lista)
        self.assertEqual({n for _t, n in b.con.execute(NOVOS)} - {n for _t, n in _novo().con.execute(NOVOS)}, set())
        self.assertEqual(radar.montar_lista(CFG, b, AGORA, dias=30, prefs=CENARIOS["padrão"])["itens_prontos"].__len__(), len(antes))
        radar.preparar_linhas(CFG, b, AGORA)
        self.assertTrue(b.busca_completa())
        b.con.close()

    def test_quem_pula_da_0757_tambem_abre(self):
        """As tabelas da 0.7.58 também não couberam: esta conexão usa vazias, na memória; a próxima, com espaço, cria as de verdade."""
        b = bd.Banco(self.arq)  # recria tudo, para tirar também o da 0.7.58
        b.con.execute("INSERT INTO processos_apagados VALUES ('0000009-11.2026.5.02.0001', '2026-12-01', '2026-10-05')")
        b.con.commit()
        b.con.close()
        como_na_0759(self.arq, e_0757=True)
        with disco_cheio():
            b = bd.Banco(self.arq)
            self.assertGreater(len(radar.montar_radar(CFG, b, AGORA, dias=30, prefs=CENARIOS["padrão"])["itens"]), 20)
            b.atualizar_estatisticas()
            self.assertFalse(b.con.in_transaction)
            b.con.close()
        con = REAL(self.arq)  # nada pela metade: um gatilho sem a sua tabela impediria qualquer gravação em `leads`
        self.assertEqual(con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall(), [])
        con.execute("UPDATE leads SET status = 'visto' WHERE rowid = 1")
        con.commit()
        con.close()
        b = bd.Banco(self.arq)
        self.assertEqual({r[0] for r in b.con.execute("SELECT name FROM main.sqlite_master")} & set(DA_0758), set(DA_0758))
        self.assertEqual(b.con.execute("SELECT count(*) FROM temp.sqlite_master").fetchone()[0], 0)
        self.assertEqual(b.con.execute("SELECT count(*) FROM estatisticas_refazer WHERE data = '*'").fetchone()[0], 2, "pede a conta completa")
        self.assertEqual(b.con.execute("SELECT count(*) FROM estatisticas_fechadas WHERE data = '2026-10-05'").fetchone()[0], 1)
        self.assertEqual(b.con.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'estat!_%' ESCAPE '!' AND type = 'trigger'").fetchone()[0], 3)
        b.con.close()

    def test_o_programa_ja_aberto_completa_no_fim_da_leitura(self):
        with disco_cheio():
            b = bd.Banco(self.arq)
        b.con.execute("PRAGMA max_page_count = 1000000")
        self.assertFalse(b.tem_lista)
        self.assertGreater(radar.preparar_linhas(CFG, b, AGORA), 0)
        self.assertTrue(b.tem_lista and b.busca_completa())
        b.con.close()

    def test_banco_ocupado_na_primeira_abertura_nao_derruba(self):
        outra = REAL(self.arq, isolation_level=None)
        outra.execute("BEGIN IMMEDIATE")
        b = bd.Banco(self.arq, espera=0.2)
        self.assertFalse(b.tem_lista)
        self.assertEqual(b.con.execute("PRAGMA busy_timeout").fetchone()[0], 200)
        outra.execute("ROLLBACK")
        outra.close()
        b.con.close()
        self.assertTrue(bd.Banco(self.arq).tem_lista)


class NovoPrepararNaoEncheODisco(unittest.TestCase):
    def setUp(self):
        self.b = _novo()
        _variado(self.b, dias=40)
        self.b.con.execute("DELETE FROM busca")
        self.b.con.commit()

    def guardados(self):
        return self.b.con.execute("SELECT (SELECT count(*) FROM linhas), (SELECT count(*) FROM busca WHERE texto IS NOT NULL)").fetchone()

    def test_sem_folga_nada_e_gravado_nem_montado_a_toa(self):
        precisas = []
        with mock.patch.object(bd, "_cabe", side_effect=lambda pasta, precisa: precisas.append((pasta, precisa)) and False), \
                mock.patch.object(self.b, "leads_para_linha", side_effect=AssertionError("montou sem poder guardar")):
            self.assertEqual(radar.preparar_linhas(CFG, self.b, AGORA), 0)
        self.assertEqual(self.guardados(), (0, 0))
        self.assertTrue(precisas)
        for pasta, precisa in precisas:  # sempre sobra o 1 GB abaixo do qual o RADAR para de gravar a planilha
            self.assertEqual(pasta, os.path.dirname(self.b.caminho))
            self.assertGreater(precisa, 1024 ** 3)
        self.assertGreater(radar.preparar_linhas(CFG, self.b, AGORA), 0)
        self.assertTrue(self.b.busca_completa())

    def test_sem_folga_e_sem_linhas_prontas_vale_o_caminho_antigo(self):  # achado do revisor: montar tudo sem guardar é mais lento
        with mock.patch.object(bd, "_cabe", return_value=False), \
                mock.patch.object(self.b, "leads_para_linha", side_effect=AssertionError("montou a Lista inteira sem poder guardar")):
            self.assertIsNone(radar.montar_lista(CFG, self.b, AGORA, dias=30, prefs=CENARIOS["padrão"]))
        self.assertEqual(self.guardados()[0], 0)

    def test_sem_folga_com_poucas_por_montar_a_lista_segue_rapida_e_igual(self):
        radar.montar_lista(CFG, self.b, AGORA, dias=30, prefs=CENARIOS["padrão"])
        tinha = self.guardados()[0]
        self.b.con.execute("DELETE FROM linhas WHERE rowid IN (SELECT rowid FROM linhas LIMIT 9)")
        self.b.con.commit()
        com = radar.montar_lista(CFG, _copia(self.b), AGORA, dias=30, prefs=CENARIOS["padrão"])["itens_prontos"]
        with mock.patch.object(bd, "_cabe", return_value=False):
            sem = radar.montar_lista(CFG, self.b, AGORA, dias=30, prefs=CENARIOS["padrão"])["itens_prontos"]
        self.assertEqual((sem, self.guardados()[0]), (com, tinha - 9))
        self.assertGreater(len(com), 20)

    def test_disco_cheio_com_tudo_ja_criado_responde_o_mesmo_sem_guardar(self):
        """As tabelas existem e o disco encheu depois: a gravação falha de verdade e a resposta sai da memória."""
        self.b.preencher_busca(radar.montador_de_busca(self.b))
        self.b.con.execute("UPDATE busca SET texto = NULL WHERE n % 3 = 0")
        self.b.con.commit()
        copia = _copia(self.b)

        def respostas(b):
            lista = radar.montar_lista(CFG, b, AGORA, dias=30, prefs=CENARIOS["padrão"])
            blocos = [radar.montar_arquivo(CFG, b, q, "", AGORA, prefs=CENARIOS["padrão"]) for q in ("", "fict")]
            return [p["itens_prontos"] for p in [lista] + blocos], [p["arquivo_total"] for p in blocos]
        certo = respostas(copia)
        self.b.con.execute("VACUUM")
        self.b.con.execute("PRAGMA max_page_count = %d" % self.b.con.execute("PRAGMA page_count").fetchone()[0])
        self.assertEqual(respostas(self.b), certo)
        self.assertLess(self.guardados()[0], len(certo[0][0]))
        self.assertFalse(self.b.con.in_transaction)

    def test_o_disco_encheu_no_meio_a_gravacao_nao_fica_aberta(self):
        def enche(*_a, **_k):
            self.b.con.execute("DELETE FROM linhas")
            raise sqlite3.OperationalError("database or disk is full")
        avisos = []
        with mock.patch.object(app, "_completar_com_cnj", return_value=False), mock.patch.object(self.b, "limpar_linhas", side_effect=enche):
            app.completar_depois(os.path.dirname(self.b.caminho), CFG, self.b, avisos.append)
        self.assertFalse(self.b.con.in_transaction)
        self.assertIn("ficou para a próxima abertura", " ".join(avisos))


def _copia(b):
    """O mesmo banco noutro arquivo."""
    novo = _novo()
    b.con.commit()
    b.con.backup(novo.con)
    return novo


class NovoTelaComDiscoCheio(ServidorTeste):
    def test_lista_arquivo_e_busca_respondem_e_dizem_que_esta_preparando(self):
        import datetime as dt
        b = bd.Banco(self.srv.caminho_db)
        for k in range(1, 31):
            d = (dt.date.today() - dt.timedelta(days=k % 5)).isoformat()
            b.guardar_leads([{"processo": _num(k), "tribunal": "TRT9", "vara": "1ª", "empresas": [f"Empresa Fictícia {k:02d}"], "data_publicacao": d, "visto_em": d + "T08:00:00",
                              "link": "https://example.com"}], d + "T08:00:00")
        b.con.commit()
        b.con.close()
        como_na_0759(self.srv.caminho_db)
        with disco_cheio():
            lista = self.pedir("GET", "/dados?dias=7")
            self.assertEqual((len(lista["itens"]) > 0, lista.get("formato"), "arquivo_preparando" in lista), (True, None, False))
            arquivo = self.pedir("GET", "/dados?visao=arquivo")
            self.assertEqual((len(arquivo["itens"]), arquivo["arquivo_total"], arquivo["arquivo_preparando"]), (30, 30, True))
            with mock.patch.object(app, "ARQUIVO_NA_TELA", 4):
                busca = self.pedir("GET", "/dados?visao=arquivo&q=fict")
            self.assertEqual((len(busca["itens"]), busca["arquivo_total"], busca["arquivo_preparando"]), (4, 30, True))
        self.assertNotIn("arquivo_preparando", self.pedir("GET", "/dados?visao=arquivo"))


class NovoTotalSoQuandoCerto(unittest.TestCase):
    def test_o_total_do_arquivo_espera_os_textos(self):
        """Antes de completar, a conta incluiria os processos que o Arquivo esconde: a tela mostra sem o "de N"."""
        b = _novo()
        _variado(b, dias=40)
        b.con.execute("DELETE FROM busca")
        b.con.commit()
        with mock.patch.object(radar, "ARQUIVO_POR_VEZ", 30):
            self.assertIsNone(radar.montar_arquivo(CFG, b, "", "", AGORA, prefs=CENARIOS["padrão"])["arquivo_total"])
            b.preencher_busca(radar.montador_de_busca(b))
            self.assertEqual(radar.montar_arquivo(CFG, b, "", "", AGORA, prefs=CENARIOS["padrão"])["arquivo_total"],
                             len(radar.montar_radar(CFG, b, AGORA, prefs=CENARIOS["padrão"], visao="arquivo")["itens"]))


if __name__ == "__main__":
    unittest.main()
