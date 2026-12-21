"""Teste de volume da 0.7.56 (desenho da Arquitetura, seção 3): banco com processos FICTÍCIOS (cerca de 4 KB cada, como no
escritório), no ritmo da KR Law (2.720 por dia útil), para medir os tempos do orçamento. Não faz parte do pacote nem roda na
bateria (`unittest` não o carrega: o nome não começa por "test_"). Uso:

    python testes/volume_0756.py 600000 /pasta/vazia
    python testes/volume_0756.py 1400000 /pasta/vazia

Mede: criação dos índices na 1ª abertura (com a cópia de antes), consulta do período (7 dias), /dados de 1 dia (montagem,
1ª vez e com a parte fixa guardada), totais diários do fim da leitura. Imprime uma linha por medida, para colar na folha."""

import datetime as dt
import json
import os
import sqlite3
import sys
import time

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)

from lexsuite import banco as bd, prazos, radar  # noqa: E402

TEXTO = ("Intimação FICTÍCIA. Fica a parte reclamada notificada da audiência inicial designada, nos termos do art. 841 da CLT. " * 30)[:3500]


def gerar(caminho, n, hoje):
    """Banco como o da 0.7.55 (sem os índices novos, versão 719) com `n` processos fictícios."""
    b = bd.Banco(caminho)
    for nome, _ in bd.INDICES_0756:
        b.con.execute(f"DROP INDEX IF EXISTS {nome}")  # nosec B608 - nomes fixos
    b.con.execute("PRAGMA user_version = 719")
    b.con.commit()
    dias, d = [], hoje
    while len(dias) * 2720 < n:
        d -= dt.timedelta(days=1)
        if prazos.dia_util(d):
            dias.append(d.isoformat())
    lote, k = [], 0
    for dia in dias:
        for j in range(2720):
            if k >= n:
                break
            k += 1
            proc = f"{k:07d}-{j % 99:02d}.2026.5.09.{k % 9999:04d}"
            dados = json.dumps({"processo": proc, "tribunal": "TRT9", "vara": f"{k % 40 + 1}ª Vara do Trabalho (fictícia)",
                                "empresas": [f"Empresa Ficticia {k % 50000} Ltda"], "data_publicacao": dia, "texto_curto": TEXTO,
                                "tipo": "Intimação", "sinal": "audiência inicial", "valor_causa": (k % 300) * 1000 or None}, ensure_ascii=False)
            lote.append((proc, dia + "T20:00:00", "TRT9", "", dados, "novo", "trabalhista", dia, "", ""))
            if len(lote) >= 20000:
                b.con.executemany("INSERT INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor) "
                                  "VALUES (?,?,?,?,?,?,?,?,?,?)", lote)
                lote = []
    if lote:
        b.con.executemany("INSERT INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?)", lote)
    b.con.executemany("INSERT INTO execucoes VALUES (?,?,?)", [((hoje - dt.timedelta(minutes=m)).isoformat(), ("radar", "tentativa", "caderno_lido")[m % 3],
                                                              json.dumps({"tribunal": "TRT9", "resultado": "ok"})) for m in range(50000)])
    b.con.commit()
    b.con.close()


def medir(rotulo, f):
    t = time.perf_counter()
    r = f()
    print(f"{rotulo}: {round((time.perf_counter() - t) * 1000)} ms", flush=True)
    return r


def main(n, pasta):
    hoje = dt.date.today()
    caminho = os.path.join(pasta, "lexsuite.db")
    t = time.perf_counter()
    gerar(caminho, n, hoje)
    print(f"gerar {n} processos fictícios: {round(time.perf_counter() - t)} s; arquivo {os.path.getsize(caminho) // 2 ** 20} MB", flush=True)
    b = medir("1ª abertura da 0.7.56 (cópia de antes + três índices)", lambda: bd.Banco(caminho))
    medir("abertura seguinte", lambda: bd.Banco(caminho).con.close())
    desde = radar.inicio_periodo(hoje, 7)
    sql_antigo = ("SELECT count(*) FROM leads NOT INDEXED WHERE coalesce(fora_criterio, 0) = 0 AND (CASE WHEN data GLOB "
                  "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*' THEN substr(data, 1, 10) ELSE substr(primeira_vez, 1, 10) END) >= ?")
    medir("consulta do período, 7 dias, filtro antigo (sem índice)", lambda: b.con.execute(sql_antigo, (desde,)).fetchone())
    sql_n, args_n = b.sql_periodo()
    n7 = medir("consulta do período, 7 dias, filtro novo (com índice)", lambda: len(b.con.execute(sql_n, args_n(desde)).fetchall()))
    print(f"  processos em 7 dias: {n7}")
    cfg = {"compartilhar": {"pasta": pasta}, "radar": {"tribunais": ["TRT9"], "dias_na_pagina": 1}}
    from lexsuite import preferencias as pf
    medir("/dados de 1 dia: montar a Lista do período", lambda: radar.montar_radar(cfg, b, dias=1, prefs=pf.padrao()))
    from lexsuite import app
    srv = app.Servidor(("127.0.0.1", 0), pasta)
    cfg_s = srv.config()
    medir("parte fixa do /dados, 1ª vez (armazenamento, sazonalidade, totais de 90 dias)", lambda: srv.parte_fixa(cfg_s, b))
    medir("parte fixa do /dados, guardada (troca de período)", lambda: srv.parte_fixa(cfg_s, b))
    srv.server_close()
    medir("totais diários do fim da leitura (atualizar_estatisticas)", b.atualizar_estatisticas)
    medir("execucoes por tipo (com índice)", lambda: b.execucoes("caderno_lido", 3000))


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
