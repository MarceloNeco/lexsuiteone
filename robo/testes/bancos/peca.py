"""Faz UMA versão do programa (a de agora ou uma já publicada) trabalhar numa pasta, passo a passo, e conta o que ela respondeu.
Usada por `test_situacoes_ruins.py` e por `gerar.py`; não vai no pacote. Dados FICTÍCIOS, sem internet, com o dia parado em `HOJE`.
Uso: python peca.py <pasta do programa (robo)> <pasta de trabalho>   (os passos entram pela entrada padrão, em JSON)."""

import datetime
import json
import os
import shutil
import sqlite3
import sys
import threading
import time
from unittest import mock

HOJE = datetime.datetime(2026, 12, 24, 10, 0)  # quinta-feira; o mesmo dia em todos os bancos, para a Lista não mudar com o tempo
CNPJ_A, CNPJ_B = "11222333000181", "11444777000161"  # números de teste conhecidos, sem dono
TRIBS = ("TRT2", "TRT15", "TRT9")
_Data, _Momento, _ligar = datetime.date, datetime.datetime, sqlite3.connect


class Data(_Data):
    @classmethod
    def today(cls):
        return cls(HOJE.year, HOJE.month, HOJE.day)


class Momento(_Momento):
    @classmethod
    def now(cls, tz=None):
        agora = cls(HOJE.year, HOJE.month, HOJE.day, HOJE.hour, HOJE.minute)  # parado: a hora de chegada não difere entre duas rodadas
        return agora.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=-3))).astimezone(tz) if tz else agora


LIMITE = {"folga": None, "espera": None, "morrer": None, "falhar": None, "gravacoes": 0}
_GRAVA = ("INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "DROP", "ALTER", "COMMIT", "BEGIN IMMEDIATE", "VACUUM")


class Conexao(sqlite3.Connection):
    """Disco cheio (o arquivo só cresce `folga` páginas), espera curta pelo banco ocupado, morte do processo numa gravação escolhida e disco
    que enche no meio de um lote (`falhar`: as linhas de `executemany` que ainda entram; a seguinte dá erro)."""

    def __init__(self, *a, **k):
        if LIMITE["espera"] is not None:
            k["timeout"] = min(float(k.get("timeout", 5)), LIMITE["espera"])
        super().__init__(*a, **k)
        self.execute("PRAGMA synchronous = OFF")  # não espera o disco: aqui o processo morre, a energia não cai
        if LIMITE["folga"] is not None:
            self.execute("PRAGMA max_page_count = %d" % (self.execute("PRAGMA page_count").fetchone()[0] + LIMITE["folga"]))
        if LIMITE["morrer"] is not None:
            self.set_trace_callback(_contar)

    def executemany(self, sql, linhas):
        if LIMITE["falhar"] is None:
            return super().executemany(sql, linhas)
        linhas = list(linhas)
        cabem, LIMITE["falhar"] = linhas[:LIMITE["falhar"]], max(0, LIMITE["falhar"] - len(linhas))
        r = super().executemany(sql, cabem)
        if len(cabem) < len(linhas):
            raise sqlite3.OperationalError("database or disk is full")
        return r


def _contar(sql):
    if str(sql).lstrip().upper().startswith(_GRAVA):
        LIMITE["gravacoes"] += 1
        if LIMITE["gravacoes"] == LIMITE["morrer"]:
            os._exit(9)  # como o computador que desliga: nada é fechado nem desfeito pelo programa


def numero(k):
    return f"{k:07d}-11.2026.5.02.0001"


def processo(k, dia):
    """Um processo FICTÍCIO; o tipo dele depende só de `k`."""
    nomes, cnpj = [(["Padaria Fictícia do João Ltda"], None), (["Bebidas Fictícias S.A.", "Outra Fictícia ME"], CNPJ_A), (["Bebidas Ficticias S/A"], CNPJ_B),
                   (["Metalúrgica Fictícia Ltda"], CNPJ_B), ([], None), (["Construtora Fictícia Eireli", "Bebidas Fictícias S.A."], None),
                   ([f"Empresa Fictícia {k} Ltda"], None)][k % 7]
    d = {"processo": numero(k), "tribunal": TRIBS[k % 3], "vara": "5ª Turma (fictícia)" if k % 11 == 0 else f"{k % 5 + 1}ª Vara (fictícia)", "empresas": nomes,
         "data_publicacao": dia if k % 13 else "", "valor_causa": (None, 1000 * (k % 6), 150000.5)[k % 3], "visto_em": f"{dia}T{8 + k % 3:02d}:00:00",
         "tipo": "Lista de distribuição" if k % 4 == 0 else "Edital", "texto_curto": "Texto \"fictício\" com ação", "classe": "Ação Trabalhista", "rito": "Ordinário",
         "link": "https://example.com/x", "cnpjs": [CNPJ_A] if k % 17 == 0 else []}
    if cnpj:
        d["empresa_receita"] = {"cnpj": cnpj, "razao_social": nomes[0], "nome_fantasia": "Fantasia", "porte": ("ME", "DEMAIS")[k % 2], "capital_social": (60000000, 1000)[k % 2],
                                "uf": "SP", "municipio": "São Paulo", "telefone": "11 0000-0000", "email": "x@example.com", "atividade": "Comércio varejista", "cnae": "4711302",
                                "socios": [{"nome": "Sócia Fictícia", "qualificacao": "Administradora"}], "logradouro": "Rua Fictícia"}
    return d


class Peca:
    def __init__(self, robo, pasta):
        self.robo, self.pasta, self.srv = robo, pasta, None
        self.db = os.path.join(pasta, "lexsuite.db")
        from lexsuite import VERSAO, app, banco, radar, troca
        self.versao, self.app, self.bd, self.radar, self.troca = VERSAO, app, banco, radar, troca

    def config(self):
        from lexsuite import config
        return config.carregar(os.path.join(self.pasta, "config.json"), aviso=lambda *_: None)

    # --- passos ---------------------------------------------------------------------------------------------------------
    def gerar(self, dias=100, por_dia=4):
        b, k = self.bd.Banco(self.db), 0
        for n in range(dias, 0, -1):
            dia = (HOJE.date() - datetime.timedelta(days=n)).isoformat()
            for _ in range(por_dia):
                k += 1
                b.guardar_lead(processo(k, dia), dia + "T07:00:00")
            for t in TRIBS:
                b.guardar_caderno(t, dia, "v1")
        b.con.commit()
        b.con.execute("UPDATE leads SET fora_criterio = 1 WHERE rowid % 23 = 0")
        b.con.execute("UPDATE leads SET frente = 'tributario' WHERE rowid % 9 = 0")
        b.con.commit()
        for i in range(1, k, 10):
            b.mudar_situacao([numero(i)], ("arquivado", "em_contato", "descartado", "visto")[i // 10 % 4], motivo="sem interesse", por="Ana (fictícia)")
        for i in range(3, k, 14):
            b.guardar_contato({"processo": numero(i), "canal": ("telefone", "site")[i % 2], "valor": "11 0000-0001", "fonte": "PJe", "data": "2026-12-01"})
        for i in range(5, k - 1, 21):
            b.completar(numero(i), "valor_causa", 99000 + i)
            b.completar(numero(i + 1), "data_ajuizamento", "2026-10-0%d" % (i % 9 + 1))
        for i in range(6, k, 8):
            b.gravar_no_lead(numero(i), "cnj", {"ajuizado": "2026-11-%02d" % (i % 28 + 1), "andamento": ("sentenca", "")[i % 2], "classe": "Ação",
                                                "marcos": [["2026-11-01", "x"]], "pub1": "2026-11-02"})
            b.marcar_fonte(numero(i), "cnj", "ok", HOJE)
        for i in range(7, k, 12):
            b.gravar_no_lead(numero(i), "diario_hist", {"pub1": "2026-11-05", "distribuicao": "2026-11-04" if i % 2 else ""})
        b.area_registrar_pedido("p1", {numero(2): ["valor"], numero(4): ["socio"]}, 1, "x.md")
        b.area_registrar_resposta([{"processo": numero(8), "dado": "valor", "resultado": "encontrado"}])
        for t in TRIBS:
            b.registrar("tentativa", {"tribunal": t, "resultado": "ok", "dia": "2026-12-23", "quando_local": "2026-12-23T07:00:00"})
        b.registrar("radar", {"resultado": "ok", "novas": 4, "dias": ["2026-12-23"], "tribunais": list(TRIBS)})
        for mes in ("2026-07", "2026-08"):
            b.con.execute("INSERT OR IGNORE INTO historico VALUES ('TRT2', ?, 'ok', 12, ?)", (mes + "-10", "2026-12-20T03:00:00"))
        b.con.commit()
        b.atualizar_estatisticas()
        b.atualizar_estatisticas_leves(self.radar.setor_do_lead)
        b.con.commit()
        b.con.close()
        self.foto()  # o que a versão deixa pronto na primeira abertura da tela também faz parte do banco dela
        con = _ligar(self.db, isolation_level=None)
        con.execute("VACUUM")  # sem página livre: é o pior caso do disco cheio
        n = con.execute("SELECT count(*) FROM leads").fetchone()[0]
        con.close()
        return n

    def pedir(self, metodo, caminho, corpo=None, espera=60):
        """[código, resposta]; código 0 = o programa derrubou a conexão sem responder (a tela só vê "falha")."""
        import http.client
        if self.srv is None:
            for f in ("radar_modelo.html", "marca.json", "MANUAL-DO-ESCRITORIO.html"):
                if os.path.exists(os.path.join(self.robo, f)):
                    os.path.exists(os.path.join(self.pasta, f)) or shutil.copy(os.path.join(self.robo, f), self.pasta)
            self.srv = self.app.Servidor(("127.0.0.1", 0), self.pasta)
            self.srv.handle_error = lambda *a: None
            threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=espera)
        try:
            c.request(metodo, caminho, body=json.dumps(corpo) if corpo is not None else None, headers={"Content-Type": "application/json", "X-LexSuite": "1"})
            r = c.getresponse()
            return [r.status, json.loads(r.read())]
        except (OSError, http.client.HTTPException, ValueError) as e:
            return [0, e.__class__.__name__]
        finally:
            c.close()

    def foto(self, dias=(1, 7, 30, 90)):
        """O que a pessoa vê: a Lista de cada período, o Arquivo inteiro, uma busca no Arquivo e os números da página."""
        saida = {"versao": self.versao, "lista": {}, "pagina": {}}
        for d in dias:
            st, p = self.pedir("GET", f"/dados?dias={d}")
            if st != 200:
                return {"erro": [st, p], "onde": f"Lista de {d} dias"}
            saida["lista"][str(d)] = p.pop("itens")
            saida["pagina"][str(d)] = p
        for nome, q in (("arquivo", ""), ("busca", "&q=bebidas")):
            itens, cursor = [], ""
            while True:
                st, p = self.pedir("GET", f"/dados?dias=30&visao=arquivo{q}" + (f"&cursor={cursor}" if cursor else ""))
                if st != 200:
                    return {"erro": [st, p], "onde": nome}
                itens += p["itens"]
                saida.setdefault(nome + "_total", p.get("arquivo_total"))
                if not p.get("cursor"):
                    break
                from urllib.parse import quote
                cursor = quote(p["cursor"])
            saida[nome] = itens
        todos, fichas = sorted({i["processo"] for i in saida["arquivo"] + saida["lista"][str(dias[-1])]}), {}
        if any("classe" not in i for i in saida["arquivo"]):  # 0.7.60: a linha é enxuta e o cartão aberto pede o processo inteiro
            for i in range(0, len(todos), 500):
                st, p = self.pedir("POST", "/fichas", {"processos": todos[i:i + 500]})
                if st != 200 or not p.get("ok"):
                    return {"erro": [st, p], "onde": "fichas"}
                fichas.update({x["processo"]: x for x in p["itens"]})
        saida["fichas"] = fichas
        return saida

    def limite(self, **k):
        LIMITE.update(k)
        if k.get("morrer") is not None:
            LIMITE["gravacoes"] = 0
        return True

    def gravacoes(self):
        return LIMITE["gravacoes"]

    def abrir(self):
        b = self.bd.Banco(self.db)
        n = b.con.execute("SELECT count(*) FROM leads").fetchone()[0]
        b.con.close()
        return n

    def ler(self, de, quantos, dia="2026-12-24", tribunal="TRT2"):
        """Uma leitura inteira do Diário (as publicações são fictícias; a internet fica de fora), do download à gravação dos totais."""
        radar, novos = self.radar, [dict(processo(k, dia), tribunal=tribunal, data_publicacao=dia) for k in range(de, de + quantos)]

        def coletar(*_a, lidos=None, **_k):
            lidos.append((tribunal, dia, "v1"))
            return [{"processo": n["processo"]} for n in novos]
        cfg = {"radar": {"tribunais": [tribunal], "receita": False, "fontes_publicas": False}, "conta": {}}
        b = self.bd.Banco(self.db)
        try:
            with mock.patch.object(radar.monitor, "coletar_caderno", coletar), mock.patch.object(radar, "acoes_do_dia", lambda *_a: novos), \
                    mock.patch.object(radar.conta, "verificar", lambda *_a, **_k: None), mock.patch.object(radar.conta, "bloqueio", lambda *_a: ""):
                radar.executar(cfg, b, aviso=lambda *_: None, agora=Momento.now(), versao="teste")
            return "ok"
        except Exception as e:  # noqa: BLE001 - o que a leitura disse é o resultado do passo
            return f"{e.__class__.__name__}: {e}"
        finally:
            b.con.close()
            self._acabou()

    def _acabou(self):
        """No programa, o arquivo de andamento da leitura muda e a tela refaz os totais guardados; aqui a leitura é chamada direto."""
        if self.srv is not None and hasattr(self.srv, "invalidar_fixo"):
            self.srv.invalidar_fixo()

    def limpar(self, resumir=1, apagar=2):
        b = self.bd.Banco(self.db)
        try:
            b.limpeza_automatica(resumir, apagar, hoje=Data.today())
            return "ok"
        except Exception as e:  # noqa: BLE001
            return f"{e.__class__.__name__}: {e}"
        finally:
            b.con.close()
            self._acabou()

    def leitura_do_windows(self, avisar, esperar):
        """O comando que o Agendador do Windows chama (`lexsuite_robo.py radar`); a leitura em si espera o arquivo `esperar` aparecer."""
        import contextlib
        import io
        import lexsuite_robo as robo
        leituras = []

        def executar(*_a, **_k):
            leituras.append(1)
            self.avisar(avisar)
            self.esperar(esperar)
            return {}
        tela = io.StringIO()
        with mock.patch.object(robo, "AQUI", self.pasta), mock.patch.object(robo, "ligar_registro", lambda *_a: None), \
                mock.patch.object(robo.radar, "executar", executar), contextlib.redirect_stdout(tela), \
                mock.patch.object(self.app, "completar_depois", lambda *a, **k: False, create=True), mock.patch.object(self.app.agendar, "notificar", lambda *a: True), \
                mock.patch.object(sys, "argv", ["lexsuite_robo.py", "radar", "--config", os.path.join(self.pasta, "config.json")]):
            robo.main()
        return [len(leituras), tela.getvalue()[-400:]]

    def usar_tela(self, processos, fim):
        """A pessoa marcando e olhando a Lista sem parar, até o arquivo `fim` aparecer: [respostas estranhas, marcados]."""
        estranhas, marcados = [], []
        for p in processos:
            st, r = self.pedir("POST", "/situacao", {"processos": [p], "situacao": "em_contato"})
            if st == 200 and r.get("ok"):
                marcados.append(p)
            elif not (st == 200 and r.get("ocupado")):
                estranhas.append(["marcar", st, r])
            st, r = self.pedir("GET", "/dados?dias=30")
            if not (st == 200 and r.get("itens")) and not (st == 503 and r.get("ocupado")):
                estranhas.append(["olhar", st, str(r)[:200]])
            if os.path.exists(fim):
                break
        return [estranhas, marcados]

    def por_banco(self, copia):
        """Troca o banco pela cópia, com a tela aberta (a pessoa restaurou um banco guardado)."""
        import gc
        gc.collect()
        shutil.copy(copia, self.db + ".novo")
        for _ in range(50):
            try:
                os.replace(self.db + ".novo", self.db)
                return True
            except PermissionError:  # Windows: um pedido ainda está com o arquivo aberto
                time.sleep(0.1)
        return False

    def passar_5_minutos(self):
        """Os totais da página ficam guardados por até 5 minutos; aqui, vencem já."""
        self._acabou()
        return True

    def _troca(self, inst, pasta):
        return {"compartilhar": {"pasta": pasta}, "radar": {"tribunais": list(TRIBS), "dias_na_pagina": 30}, "conta": {"instalacao": inst, "codigo": "LEX-AAAA-BBBB"},
                "usuario": {"nome": "Ana (fictícia)", "email": "ana@exemplo.invalid"}}

    def exportar(self, inst, pasta):
        b = self.bd.Banco(self.db)
        n = self.troca.exportar(b, self._troca(inst, pasta))
        b.con.commit()
        b.con.close()
        return n

    def juntar(self, inst, pasta):
        b = self.bd.Banco(self.db)
        n = self.troca.juntar(b, self._troca(inst, pasta))
        b.con.close()
        return n

    def chegou(self, inteiro, arquivo, parte):
        """A pasta sincronizada recebeu só esta parte do arquivo (1 = inteiro)."""
        with open(inteiro, "rb") as f:
            dados = f.read()
        with open(arquivo, "wb") as f:
            f.write(dados[:int(len(dados) * parte)])
        return True

    def sql(self, texto, *valores):
        con = _ligar(self.db)
        r = [list(x) for x in con.execute(texto, valores).fetchall()]
        con.commit()
        con.close()
        return r

    def esperar(self, arquivo, segundos=60):
        fim = time.monotonic() + segundos
        while not os.path.exists(arquivo) and time.monotonic() < fim:
            time.sleep(0.002)
        return os.path.exists(arquivo)

    def avisar(self, arquivo):
        open(arquivo, "w").close()
        return True


def _sem_internet(*_a, **_k):
    import urllib.error
    raise urllib.error.URLError("sem internet (teste)")


def main():
    robo, pasta = map(os.path.abspath, sys.argv[1:3])
    passos = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    datetime.date, datetime.datetime = Data, Momento
    sqlite3.connect = lambda *a, **k: _ligar(*a, factory=Conexao, **k)
    import urllib.request
    urllib.request.urlopen = _sem_internet
    sys.path.insert(0, robo)
    from lexsuite import agendar
    agendar.agendado = lambda *a, **k: False
    p, saida = Peca(robo, pasta), []
    for nome, *args in passos:
        mais = args.pop() if args and isinstance(args[-1], dict) and nome == "limite" else {}
        saida.append(getattr(p, nome)(*args, **mais))
    sys.stdout.buffer.write(b"\n@@" + json.dumps(saida, ensure_ascii=False).encode("utf-8"))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
