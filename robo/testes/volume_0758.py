"""Teste de volume da 0.7.58 (desenho da gravação, 23/Dez/2026): as mesmas pastas e processos FICTÍCIOS do `volume_0756.py`, medindo a
gravação curta com outro programa (a "tela") gravando ao mesmo tempo. Não vai no pacote nem roda na bateria. Uso:

    python testes/volume_0758.py 600000 /pasta/vazia
    python testes/volume_0758.py 1400000 /pasta/vazia
    python testes/volume_0758.py 1400000 /pasta/vazia fila     (só a fila do CNJ, com as respostas simuladas)

Limites da folha com 1,4 milhão: gravação aberta mais longa 100 ms; espera da tela para gravar 300 ms no pior caso, sem recusa; parte fixa
do /dados na 1ª vez 1 s; totais do fim da leitura 2 s; 1ª abertura 1 s; gravar 16 mil novos 5 s."""

import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import time
from unittest import mock

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "testes"))

from lexsuite import banco as bd, radar  # noqa: E402
from volume_0756 import TEXTO, gerar  # noqa: E402

TELA = """
import sqlite3, sys, time, os
con = sqlite3.connect(sys.argv[1], timeout=30)
procs = [r[0] for r in con.execute("SELECT processo FROM leads ORDER BY data DESC LIMIT 200")]
esperas, erros, k = [], 0, 0
print("pronto", flush=True)
while not os.path.exists(sys.argv[2]):
    t = time.perf_counter()
    try:
        con.execute("UPDATE leads SET status = ? WHERE processo = ?", (("visto", "novo")[k // 200 % 2], procs[k % 200])); con.commit()
    except sqlite3.Error:
        erros += 1; con.rollback()
    esperas.append((time.perf_counter() - t) * 1000); k += 1; time.sleep(0.03)
esperas.sort()
print(f"{len(esperas)} gravações da tela: metade em até {esperas[len(esperas) // 2]:.0f} ms, 99% em até {esperas[int(len(esperas) * .99)]:.0f} ms, pior {esperas[-1]:.0f} ms, recusadas {erros}")
"""


class Cronometro(sqlite3.Connection):
    """Mede quanto tempo cada gravação fica aberta (do BEGIN até o fim do COMMIT)."""
    aberta, piores = None, []

    def ligar(self):
        def ver(sql):
            if sql.startswith("BEGIN"):
                self.aberta = time.perf_counter()
        self.set_trace_callback(ver)

    def commit(self):
        super().commit()
        if self.aberta:
            self.piores.append((time.perf_counter() - self.aberta) * 1000)
            self.aberta = None


def medir(rotulo, f, caminho=None):
    """Com `caminho`, a "tela" grava ao mesmo tempo, noutro processo."""
    tela, sinal = None, ""
    if caminho:
        sinal = caminho + ".parar"
        tela = subprocess.Popen([sys.executable, "-c", TELA, caminho, sinal], stdout=subprocess.PIPE, text=True)
        tela.stdout.readline()
    Cronometro.piores = []
    t = time.perf_counter()
    r = f()
    ms = (time.perf_counter() - t) * 1000
    print(f"{rotulo}: {ms:.0f} ms" + (f"; gravação mais longa {max(Cronometro.piores):.0f} ms ({len(Cronometro.piores)} gravações)" if Cronometro.piores else ""), flush=True)
    if tela:
        open(sinal, "w").close()
        print("   ao mesmo tempo, " + tela.communicate()[0].strip(), flush=True)
        os.remove(sinal)
    return r


def novos(n, dia, base):
    return [{"processo": f"{base + k:07d}-{k % 99:02d}.2026.5.15.{k % 9999:04d}", "tribunal": "TRT15", "vara": f"{k % 40 + 1}ª Vara do Trabalho (fictícia)",
             "empresas": [f"Empresa Ficticia {k % 50000} Ltda"], "data_publicacao": dia, "texto_curto": TEXTO, "tipo": "Intimação"} for k in range(n)]


def main(n, pasta):
    hoje = dt.date.today()
    caminho = os.path.join(pasta, "lexsuite.db")
    t = time.perf_counter()
    gerar(caminho, n, hoje)
    con = sqlite3.connect(caminho)  # como o da 0.7.57: sem os gatilhos nem o que a 0.7.58 acrescenta
    for g in ("estat_novo", "estat_mudou", "estat_situacao"):
        con.execute(f"DROP TRIGGER {g}")  # nosec B608 - nomes fixos
    for tab in ("estatisticas_refazer", "estatisticas_fechadas", "estatisticas_leves_dia"):
        con.execute(f"DELETE FROM {tab}")  # nosec B608
    con.commit()
    con.close()
    print(f"gerar {n} processos fictícios: {time.perf_counter() - t:.0f} s; arquivo {os.path.getsize(caminho) // 2 ** 20} MB", flush=True)
    medir("1ª abertura, vinda da 0.7.55 (três índices, sem cópia)", lambda: bd.Banco(caminho).con.close())
    con = sqlite3.connect(caminho)
    for g in ("estat_novo", "estat_mudou", "estat_situacao"):
        con.execute(f"DROP TRIGGER {g}")  # nosec B608
    con.commit()
    con.close()
    medir("1ª abertura, vinda da 0.7.57", lambda: bd.Banco(caminho).con.close())
    real = sqlite3.connect
    with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=Cronometro, **k)):
        b = bd.Banco(caminho)
    b.con.ligar()
    medir("totais completos, uma vez só depois de atualizar: por dia", b.atualizar_estatisticas, caminho)
    medir("totais completos, uma vez só depois de atualizar: situação e setor", lambda: b.atualizar_estatisticas_leves(radar.setor_do_lead), caminho)
    lote = novos(16000, hoje.isoformat(), 3000000)

    def gravar():
        q = bd.LoteDeLeads(b, hoje.isoformat())
        for x in lote:
            q.por(x)
        q.fechar()
    medir("gravar 16.000 processos novos", gravar, caminho)
    medir("totais do fim da leitura: por dia", b.atualizar_estatisticas, caminho)
    medir("totais do fim da leitura: situação e setor", lambda: b.atualizar_estatisticas_leves(radar.setor_do_lead), caminho)
    from lexsuite import app
    srv = app.Servidor(("127.0.0.1", 0), pasta)
    cfg = srv.config()
    fixo = medir("parte fixa do /dados, 1ª vez", lambda: srv.parte_fixa(cfg, b))
    c = medir("contagem do Armazenamento (só ao abrir a seção)", lambda: srv.contagem(cfg, b))
    print("  ", json.dumps({"bytes": fixo["espaco"]["bytes"], "processos": c["espaco"]["acoes"]}))
    srv.server_close()
    lp = medir("limpeza: resumir mais de 6 meses e apagar mais de 24", lambda: b.limpeza_automatica(6, 24), caminho)
    print("  ", json.dumps(lp))
    medir("fila do CNJ, só contagens", lambda: __import__("lexsuite.diagnostico", fromlist=["x"]).fila_do_cnj(b))


def fila(n, pasta):
    """A fila do CNJ com o banco cheio: metade já achada, um terço à espera de nova tentativa, o resto nunca consultado."""
    hoje, caminho = dt.date.today(), os.path.join(pasta, "lexsuite.db")
    gerar(caminho, n, hoje)
    b = bd.Banco(caminho)
    ontem = (hoje - dt.timedelta(days=1)).isoformat()
    for fonte in ("cnj", "diario_hist"):
        b.con.execute("INSERT INTO fontes (processo, fonte, estado, proxima_em) SELECT processo, ?, CASE WHEN rowid % 6 < 3 THEN 'ok' ELSE 'aguardando' END, "
                      "CASE WHEN rowid % 6 < 3 THEN '' ELSE ? END FROM leads WHERE rowid % 6 < 5", (fonte, ontem))
    b.con.commit()
    b.guardar_leads(novos(16000, hoje.isoformat(), 3000000), hoje.isoformat())
    b.con.close()
    real = sqlite3.connect
    with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=Cronometro, **k)):
        b = bd.Banco(caminho)
    b.con.ligar()
    agora, fraco = dt.datetime.now(), lambda d: radar.sinal_texto(d) != "lista de distribuição"
    f = medir("montar a fila (24.000 mais úteis)", lambda: b.fila_fonte("cnj", agora, fraco, 24000), caminho)
    print("  ", len(f), "na fila")
    nada = lambda *a: {}
    est = medir("600 pedidos ao CNJ e o histórico, com respostas simuladas em 50 e 10 ms (de verdade, 1 pedido por segundo)", lambda: radar.completar_fontes(
        b, agora, consultar=lambda *a: time.sleep(0.05) or {}, historico=lambda *a: time.sleep(0.01) or {}, aviso=nada, regras=radar.regras_da_fila({"historico_minutos_por_leitura": 1})), caminho)
    print("  ", json.dumps({k: v for k, v in est.items() if v}, ensure_ascii=False))


if __name__ == "__main__":
    (fila if sys.argv[3:] == ["fila"] else main)(int(sys.argv[1]), sys.argv[2])
