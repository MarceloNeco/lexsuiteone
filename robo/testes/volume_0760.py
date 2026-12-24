"""Teste de volume da 0.7.60 (Lista leve): 60 mil processos FICTÍCIOS nos últimos 30 dias, com ficha da Receita e contatos, sobre um banco
com muitos processos antigos. Não vai no pacote nem roda na bateria. Uso:

    python testes/volume_0760.py 200000 /pasta/vazia      (menos de 1 minuto)
    python testes/volume_0760.py 1460000 /pasta/vazia
    python testes/volume_0760.py medir /pasta/com/o/banco  (só mede de novo)
    python testes/volume_0760.py arquivo /pasta/com/o/banco  (só o Arquivo e a busca)

Limites do desenho: Lista de 30 dias 1,5 s; 7 e 1 dia 0,5 s; ficha 0,3 s; Arquivo e busca 1,5 s; gravação aberta mais longa 100 ms;
linha de até 1 KB em média; espera de quem grava ao mesmo tempo abaixo de 300 ms."""

import datetime as dt
import json
import os
import sqlite3
import sys
import time
from unittest import mock

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "testes"))

from lexsuite import banco as bd, preferencias, radar  # noqa: E402
from volume_0756 import TEXTO, gerar  # noqa: E402
from volume_0758 import Cronometro, medir, novos  # noqa: E402

NO_PERIODO = 60000


def recentes(caminho, n, hoje):
    """`n` processos nos últimos 30 dias, como os do escritório: 6 em cada 10 com a ficha da Receita, 1 em cada 5 com contato."""
    b = bd.Banco(caminho)
    b._indices_prontos()
    lote, cont = [], []
    for k in range(n):
        dia = (hoje - dt.timedelta(days=1 + k % 30)).isoformat()
        proc, nome = f"{5000000 + k:07d}-{k % 99:02d}.2026.5.09.{k % 9999:04d}", f"Comércio e Serviços Fictício {k % 20000} Ltda"
        lead = {"processo": proc, "tribunal": "TRT9", "vara": f"{k % 40 + 1}ª Vara do Trabalho de Cidade Fictícia", "empresas": [nome] + ([f"Tomadora Fictícia {k % 700} S.A."] if k % 3 == 0 else []),
                "data_publicacao": dia, "visto_em": dia + "T20:00:00", "texto_curto": TEXTO, "tipo": "Intimação", "sinal": "audiência inicial", "valor_causa": (k % 300) * 1000 or None,
                "classe": "Ação Trabalhista - Rito Ordinário", "rito": "Ordinário", "link": "https://example.com/" + proc, "rodada": dia,
                "cnj": {"ajuizado": dia, "andamento": "", "classe": "Ação Trabalhista", "marcos": [[dia, "Distribuição"]] * 4}}
        if k % 10 < 6:
            lead["empresa_receita"] = {"cnpj": f"{k % 20000:08d}000100", "razao_social": nome, "nome_fantasia": f"Loja Fictícia {k % 20000}", "porte": "DEMAIS", "capital_social": 50000 * (k % 2000),
                                       "uf": "PR", "municipio": "Cidade Fictícia", "telefone": "41 0000-0000", "email": "contato@example.com", "atividade": "Comércio varejista de mercadorias",
                                       "cnae": "4711302", "cnaes_secundarios": ["4712100"] * 8, "socios": [{"nome": f"Pessoa Fictícia {j}", "qualificacao": "Sócio"} for j in range(4)], "logradouro": "Rua Fictícia"}
        lote.append((proc, dia + "T20:00:00", "TRT9", lead["vara"], json.dumps(lead, ensure_ascii=False), "novo", "trabalhista", dia, "", ""))
        if k % 5 == 0:
            cont.append((proc, nome, "telefone", "41 0000-0001", "PJe (fictício)", dia, "alta", "cadastro", dia))
    b.con.executemany("INSERT INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor) VALUES (?,?,?,?,?,?,?,?,?,?)", lote)
    b.con.executemany("INSERT INTO contatos (processo, empresa, canal, valor, fonte, data, confianca, origem, criado_em) VALUES (?,?,?,?,?,?,?,?,?)", cont)
    b.con.commit()
    b.con.close()


def arquivo(b, cfg, agora, prefs, caminho):
    """Os textos da busca, do zero, com a tela gravando ao mesmo tempo; depois o Arquivo por blocos e a busca."""
    b.con.execute("DELETE FROM busca")
    b.con.commit()
    n = medir("textos da busca, todos (no fim da primeira leitura), com a tela gravando", lambda: b.preencher_busca(radar.montador_de_busca(b)), caminho)
    print(f"   {n} textos; em média {b.con.execute('SELECT avg(length(texto)) FROM (SELECT texto FROM busca LIMIT 5000)').fetchone()[0]:.0f} caracteres", flush=True)

    def bloco(q="", cursor=""):
        p = radar.montar_arquivo(cfg, b, q, cursor, agora, prefs=prefs)
        ("[" + ",".join(p["itens_prontos"]) + "]").encode()
        return p
    p = medir("Arquivo: 5 mil mais recentes", bloco)
    p = medir("Arquivo: mais 5 mil", lambda: bloco("", p["cursor"]))
    velho = json.dumps([(agora - dt.timedelta(days=200)).isoformat(), 0])
    medir("Arquivo: 5 mil de 200 dias atrás (montados na hora)", lambda: bloco("", velho))
    for q in ("ficticio 777 ltda", "vara", "nada disso existe", "7654321"):
        p = medir(f'busca "{q}"', lambda q=q: bloco(q))
        print(f"   {p['arquivo_total']} achados, {len(p['itens_prontos'])} na tela", flush=True)
    b.mudar_situacao([json.loads(x)["id"] for x in bloco()["itens_prontos"]], "visto")
    medir("busca depois de mudar 5 mil processos", lambda: bloco("ficticio 777 ltda"))


def main(n, pasta):
    hoje, caminho = dt.date.today(), os.path.join(pasta, "lexsuite.db")
    if n not in ("medir", "arquivo"):
        t = time.perf_counter()
        gerar(caminho, int(n) - NO_PERIODO, hoje - dt.timedelta(days=31))
        recentes(caminho, NO_PERIODO, hoje)
        print(f"gerar {n} processos fictícios: {time.perf_counter() - t:.0f} s; arquivo {os.path.getsize(caminho) // 2 ** 20} MB", flush=True)
    real = sqlite3.connect
    with mock.patch.object(bd.sqlite3, "connect", side_effect=lambda *a, **k: real(*a, factory=Cronometro, **k)):
        b = bd.Banco(caminho)
    b.con.execute("DELETE FROM linhas")
    b.con.commit()
    b.con.ligar()
    agora, cfg = dt.datetime.now(), {"compartilhar": {"pasta": ""}, "radar": {"tribunais": ["TRT9"]}}
    padrao, tres = preferencias.padrao(), dict(preferencias.padrao(), minimo_acoes=3, exclusoes=[{"nome": "Tomadora Fictícia 7 S.A.", "motivo": "x"}])
    if n == "arquivo":
        return arquivo(b, cfg, agora, padrao, caminho)
    antes = medir("Lista de 30 dias, caminho da 0.7.59", lambda: json.dumps(radar.montar_radar(cfg, b, agora, dias=30, prefs=padrao), ensure_ascii=False).encode())

    def lista(dias, prefs=padrao):
        p = radar.montar_lista(cfg, b, agora, dias=dias, prefs=prefs)
        return p, ("[" + ",".join(p["itens_prontos"]) + "]").encode()
    medir("Lista de 30 dias, a primeira vez (monta e guarda tudo)", lambda: lista(30), caminho)
    b.con.execute("DELETE FROM linhas")
    b.con.commit()
    medir("preparar no fim da leitura, com a tela gravando", lambda: radar.preparar_linhas(cfg, b, agora), caminho)
    p, corpo = medir("Lista de 30 dias, pronta", lambda: lista(30))
    print(f"   {len(p['itens_prontos'])} processos; {len(corpo) / 2 ** 20:.0f} MB (antes {len(antes) / 2 ** 20:.0f} MB); {len(corpo) / max(1, len(p['itens_prontos'])):.0f} bytes por linha", flush=True)
    for d in (15, 7, 1):
        medir(f"Lista de {d} dia(s), pronta", lambda d=d: lista(d))
    medir("Lista de 30 dias com mínimo de 3 ações e exclusão", lambda: lista(30, tres))
    procs = [json.loads(x)["id"] for x in p["itens_prontos"][:2000]]
    medir("uma ficha", lambda: radar.fichas(cfg, b, procs[:1], agora, padrao))
    medir("uma ficha com mínimo de 3 ações", lambda: radar.fichas(cfg, b, procs[1:2], agora, tres))
    medir("2.000 fichas (um bloco da Baixar a lista)", lambda: radar.fichas(cfg, b, procs, agora, padrao))

    def gravar():
        q = bd.LoteDeLeads(b, hoje.isoformat())
        for x in novos(4000, hoje.isoformat(), 7000000 + int(time.time()) % 90000 * 10):
            q.por(x)
        q.fechar()
    medir("gravar 4.000 processos novos (com os gatilhos)", gravar, caminho)
    arquivo(b, cfg, agora, padrao, caminho)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
