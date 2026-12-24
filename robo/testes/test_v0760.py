"""0.7.60 (Lista leve): nenhum teto corta calado; a linha pronta igual ao item de hoje, campo a campo; o Arquivo por blocos de chegada.
Dados FICTÍCIOS, sem internet."""

import json
import os
import sqlite3
import sys
import unittest
from unittest import mock

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lexsuite import banco as bd  # noqa: E402
from test_v0758 import ServidorTeste, _lead, _novo  # noqa: E402


def _nums(n, inicio=1):
    return [_lead(k)["processo"] for k in range(inicio, inicio + n)]


def _situacoes(b):
    return dict(b.con.execute("SELECT status, count(*) FROM leads GROUP BY status"))


class NovoTetosNoBanco(unittest.TestCase):
    """Fatia 1: ou o programa faz tudo, em gravações curtas, ou recusa dizendo o número."""

    def test_25_mil_marcados_mudam_todos_e_desfazem_todos(self):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, 25001)])
        r = b.mudar_situacao(_nums(25000), "em_contato")
        self.assertEqual((r["quantos"], r["pedidos"], len(r["antes"])), (25000, 25000, 25000))
        self.assertEqual(_situacoes(b), {"em_contato": 25000})
        self.assertEqual([tuple(x) for x in b.con.execute("SELECT acao, quantos FROM acoes")], [("situacao", 25000)])  # um registro só, com o total
        self.assertEqual(b.desfazer_situacao(r["antes"]), 25000)
        self.assertEqual(_situacoes(b), {"novo": 25000})

    def test_outra_gravacao_entra_entre_um_lote_e_outro(self):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, 1601)])
        arq, vezes, respirar = b.con.execute("PRAGMA database_list").fetchone()[2], [], bd._respirar

        def no_meio(inicio):
            outro = bd.Banco(arq, espera=0.2)
            outro.registrar_acao("", "teste", "", "", "", 1)
            outro.con.commit()
            outro.con.close()
            vezes.append(1)
            respirar(inicio)
        with mock.patch.object(bd, "_respirar", no_meio):
            r = b.mudar_situacao(_nums(1600), "visto", por="Ana (fictícia)")
            self.assertGreaterEqual(len(vezes), 3)
            b.desfazer_situacao(r["antes"])
            self.assertGreaterEqual(len(vezes), 6)

    def _travar_depois_de(self, b, lotes, fazer):
        """Outro programa prende o banco depois de `lotes` gravações; `fazer` roda com espera curta."""
        arq = b.con.execute("PRAGMA database_list").fetchone()[2]
        outro, vezes = bd.Banco(arq, espera=0.2), []
        b.con.execute("PRAGMA busy_timeout = 100")

        def prender(_inicio):
            vezes.append(1)
            if len(vezes) == lotes:
                outro.con.execute("BEGIN IMMEDIATE")
        try:
            with mock.patch.object(bd, "_respirar", prender):
                return fazer()
        finally:
            outro.con.rollback()
            outro.con.close()

    def test_parada_no_meio_diz_n_de_m_e_o_desfazer_cobre_os_n(self):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, 1601)])
        r = self._travar_depois_de(b, 2, lambda: b.mudar_situacao(_nums(1600), "em_contato"))
        self.assertEqual((r["quantos"], r["pedidos"], r["parou"]), (1000, 1600, True))
        self.assertEqual(_situacoes(b), {"em_contato": 1000, "novo": 600})
        self.assertEqual([tuple(x) for x in b.con.execute("SELECT acao, quantos FROM acoes")], [("situacao", 1000)])
        d = self._travar_depois_de(b, 1, lambda: b.desfazer_em_lotes(r["antes"]))
        self.assertEqual((d["quantos"], d["pedidos"], d["parou"], len(d["restam"])), (500, 1000, True, 500))
        self.assertEqual(_situacoes(b), {"em_contato": 500, "novo": 1100})
        self.assertEqual(b.desfazer_situacao(d["restam"]), 500)
        self.assertEqual(_situacoes(b), {"novo": 1600})

    def _falhar_no_lote(self, b, qual, erro):
        """`registrar_acao`/a soma do registro levanta `erro` no lote `qual` (1 = o primeiro)."""
        vezes, certo = [], b._acao_em_lotes

        def as_vezes(*a):
            vezes.append(1)
            if len(vezes) == qual:
                raise erro
            return certo(*a)
        return mock.patch.object(b, "_acao_em_lotes", as_vezes)

    def test_disco_cheio_no_meio_tambem_diz_n_de_m(self):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, 1601)])
        with self._falhar_no_lote(b, 3, sqlite3.OperationalError("database or disk is full")):
            r = b.mudar_situacao(_nums(1600), "em_contato")
        self.assertEqual((r["quantos"], r["parou"], b.con.in_transaction), (1000, True, False))
        self.assertEqual(_situacoes(b), {"em_contato": 1000, "novo": 600})

    def test_erro_inesperado_nao_deixa_gravacao_aberta(self):
        b = _novo()
        b.guardar_leads([_lead(1)])
        with self._falhar_no_lote(b, 1, ZeroDivisionError()), self.assertRaises(ZeroDivisionError):
            b.mudar_situacao(_nums(1), "visto")
        self.assertFalse(b.con.in_transaction)
        self.assertEqual(_situacoes(b), {"novo": 1})

    def test_registro_tem_os_numeros_mesmo_se_o_primeiro_lote_nao_existe(self):
        b = _novo()
        b.guardar_leads([_lead(1)])
        b.mudar_situacao([f"x{k}" for k in range(500)] + _nums(1), "visto")
        self.assertEqual(tuple(b.con.execute("SELECT alvo, quantos FROM acoes").fetchone()), (_nums(1)[0], 1))

    def test_banco_ocupado_desde_o_comeco_continua_sendo_erro(self):
        b = _novo()
        b.guardar_leads([_lead(1)])
        outro = bd.Banco(b.con.execute("PRAGMA database_list").fetchone()[2])
        outro.con.execute("BEGIN IMMEDIATE")
        b.con.execute("PRAGMA busy_timeout = 50")
        with self.assertRaises(sqlite3.OperationalError):
            b.mudar_situacao(_nums(1), "visto")
        outro.con.rollback()
        self.assertFalse(b.con.in_transaction)
        self.assertEqual(b.mudar_situacao(_nums(1), "visto")["quantos"], 1)

    def test_acima_de_200_mil_recusa_com_o_numero_e_nada_muda(self):
        b = _novo()
        b.guardar_leads([_lead(1)])
        for fazer in (lambda: b.mudar_situacao(_nums(1) + [f"x{k}" for k in range(200000)], "visto"),
                      lambda: b.desfazer_situacao(dict({_nums(1)[0]: "visto"}, **{f"x{k}": "novo" for k in range(200000)}))):
            with self.assertRaises(ValueError) as e:
                fazer()
            self.assertIn("200.001", str(e.exception))
            self.assertIn(" / ", str(e.exception))
        self.assertEqual(_situacoes(b), {"novo": 1})

    def test_repetido_conta_uma_vez_e_o_que_nao_existe_aparece_na_diferenca(self):
        b = _novo()
        b.guardar_leads([_lead(1), _lead(2)])
        r = b.mudar_situacao(_nums(2) + _nums(2) + ["9999999-11.2026.5.02.0001"], "visto")
        self.assertEqual((r["quantos"], r["pedidos"], r["parou"]), (2, 3, False))

    def test_funcoes_de_apoio_sem_corte(self):
        b = _novo()
        b.guardar_leads([_lead(k) for k in range(1, 5202)])
        self.assertEqual(len(b.todos_leads(processos=_nums(5201))), 5201)
        with b.con:
            b.con.executemany("INSERT INTO contatos (processo, canal, valor, origem) VALUES (?, 'telefone', '11 0000-0000', 'copiado')", [(p,) for p in _nums(5201)])
        self.assertEqual(len(b.contatos_de(_nums(5201))), 5201)
        ids = [r[0] for r in b.con.execute("SELECT id FROM contatos")]
        self.assertEqual(b.desfazer_copia(ids), 5201)
        self.assertEqual(b.con.execute("SELECT count(*) FROM contatos").fetchone()[0], 0)
        self.assertEqual(b.pedir_de_novo([]), 0)
        b.con.executemany("INSERT INTO fontes (processo, fonte, estado, proxima_em) VALUES (?, 'cnj', 'erro', '2999-01-01')", [(p,) for p in _nums(5201)])
        b.con.commit()
        self.assertEqual(b.pedir_de_novo(_nums(5201)), 5201)


class NovoTetosNasRotas(ServidorTeste):
    def test_situacao_e_desfazer_dizem_quantos_de_quantos(self):
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k) for k in range(1, 4)])
        r = self.pedir("POST", "/situacao", {"processos": _nums(3), "situacao": "visto"})
        self.assertEqual((r["ok"], r["quantos"], r["pedidos"], r["parou"]), (True, 3, 3, False))
        d = self.pedir("POST", "/desfazer", {"antes": r["antes"]})
        self.assertEqual((d["ok"], d["quantos"], d["pedidos"], d["restam"]), (True, 3, 3, {}))

    def test_area_logada_avisa_quantos_ficaram_de_fora_da_conta(self):
        b = bd.Banco(self.srv.caminho_db)
        b.guardar_leads([_lead(k) for k in range(1, 5011)])
        r = self.pedir("POST", "/area-logada/simular", {"processos": _nums(5010), "modo": "marcados"})
        self.assertEqual((r["ok"], r["cortados"], r["na_conta"], r["pedidos"]), (True, 10, 5000, 5010))
        r = self.pedir("POST", "/area-logada/simular", {"processos": _nums(10), "modo": "marcados"})
        self.assertEqual(r["cortados"], 0)

    def test_tentar_de_novo_e_desfazer_copia_recusam_com_mensagem(self):
        r = self.pedir("POST", "/completar", {"processos": _nums(201)})
        self.assertFalse(r["ok"])
        self.assertIn("201", r["motivo"])
        self.assertIn("201", r["motivo_en"])
        r = self.pedir("POST", "/contatos/desfazer-copia", {"ids": list(range(200001))})
        self.assertFalse(r["ok"])
        self.assertIn("200.001", r["motivo"])


if __name__ == "__main__":
    unittest.main()
