"""Gera o banco FICTÍCIO de uma versão publicada, com o programa dela (o pacote de `releases/`, o mesmo que o escritório instalou).
Uso, ao começar uma versão nova:  python robo/testes/bancos/gerar.py 0.7.60
O banco fica compactado em `robo/testes/bancos/radar-<versão>-ficticio.gz` e entra na bateria `test_situacoes_ruins.py` sozinho."""

import gzip
import json
import os
import subprocess
import sys
import tempfile
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
CONFIG = {"escritorio": "Escritório Fictício", "usuario": {"nome": "Ana (fictícia)", "email": "ana@exemplo.invalid"},
          "conta": {"instalacao": "0123456789abcdef", "resposta": "ok", "ok": True, "ultima_ok": "2099-01-01"},
          "radar": {"tribunais": ["TRT2", "TRT15"], "dias_na_pagina": 30}}


def programa(versao, destino):
    """Abre o pacote publicado da versão em `destino` e devolve a pasta do programa."""
    with zipfile.ZipFile(os.path.join(RAIZ, "releases", f"LexSuiteONE-RADAR-{versao}.zip")) as z:
        z.extractall(destino)
    return os.path.join(destino, "LexSuiteONE")


def rodar(robo, pasta, passos, limite=300):
    """Os passos em `pasta`, com o programa de `robo`: (código de saída, [resposta de cada passo] ou None, o que saiu de erro)."""
    p = subprocess.run([sys.executable, "-B", os.path.join(AQUI, "peca.py"), robo, pasta], input=json.dumps(passos).encode("utf-8"), capture_output=True, timeout=limite)
    fim = p.stdout.rpartition(b"\n@@")
    return p.returncode, json.loads(fim[2]) if fim[1] else None, p.stderr.decode("utf-8", "replace")


def pasta_nova(base, nome, banco=None, config=None):
    """Uma pasta de trabalho com a Configuração fictícia e, se pedido, uma cópia do banco."""
    pasta = os.path.join(base, nome)
    os.makedirs(os.path.join(pasta, "saida"))
    with open(os.path.join(pasta, "config.json"), "w", encoding="utf-8") as f:
        json.dump(config or CONFIG, f)
    if banco:
        with gzip.open(banco, "rb") as de, open(os.path.join(pasta, "lexsuite.db"), "wb") as para:
            para.write(de.read())
    return pasta


def gerar(versao):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as base:
        robo, pasta = programa(versao, os.path.join(base, "programa")), pasta_nova(base, "trabalho")
        codigo, r, erro = rodar(robo, pasta, [["gerar"]])
        if codigo or not r:
            raise SystemExit(f"{versao}: não gerou.\n{erro}")
        with open(os.path.join(pasta, "lexsuite.db"), "rb") as f:
            dados = f.read()
    destino = os.path.join(AQUI, f"radar-{versao}-ficticio.gz")
    with open(destino, "wb") as f:
        f.write(gzip.compress(dados, 9, mtime=0))
    print(f"{versao}: {r[0]} processos fictícios, {len(dados) // 1024} KB, compactado {os.path.getsize(destino) // 1024} KB")


if __name__ == "__main__":
    for v in sys.argv[1:]:
        gerar(v)
