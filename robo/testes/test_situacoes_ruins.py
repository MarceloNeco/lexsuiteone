"""BATERIA DE SITUAÇÕES RUINS (decisão do dono, 24/Dez/2026; causa e provas em `documentacao/CAUSA-RAIZ-2026-12-24.md`). Trava a versão.

Para o banco FICTÍCIO de cada versão publicada (`robo/testes/bancos/`), o programa de agora abre, responde e não perde nada com: disco cheio,
banco ocupado, versão pulada, volta à versão anterior, queda no meio, banco restaurado, arquivo pela metade ou fora de ordem e duas coisas ao
mesmo tempo. A versão antiga roda de verdade (o pacote de `releases/`), sobre o mesmo banco: o que ela mostrava é a resposta certa.

TODO BLOQUEIO NOVO DA OPERAÇÃO VIRA UMA LINHA DAQUI, no mesmo envio do conserto.
`@defeito_no_ar` = defeito que esta bateria achou numa versão já publicada, para corrigir na próxima (lista em `robo/PENDENCIAS.md`). Aparece
como "skipped" com o motivo; qualquer outra falha do mesmo teste trava, e quando a correção chega o teste manda tirar a marca. Só entra
aqui defeito que já está no ar: versão nova não sai com marca nova.

Para rodar contra uma versão já publicada, ou contra a pasta `robo` de outro envio:
    RADAR_ALVO=0.7.59 python robo/testes/test_situacoes_ruins.py
O que esta bateria NÃO cobre: o CNJ e a Receita de verdade, o antivírus, muito volume (`volume_0760.py`) e a queda de energia no meio de uma
gravação do disco (o processo é morto entre um comando e outro; dentro do comando, quem garante é o SQLite)."""

import concurrent.futures
import functools
import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "bancos"))

import gerar  # noqa: E402

ALVO = os.environ.get("RADAR_ALVO", "")  # vazio = o programa desta pasta
BASE = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
unittest.addModuleCleanup(BASE.cleanup)
MARCADO, NOVOS = "0000394-11.2026.5.02.0001", 9001  # um processo da Lista de 30 dias; o primeiro número dos que chegam depois


def _ordem(versao):
    return tuple(int(x) for x in versao.split("."))


def _versao_do_alvo():
    if ALVO and not os.path.isdir(ALVO):
        return ALVO
    with open(os.path.join(ALVO or os.path.dirname(AQUI), "lexsuite", "__init__.py"), encoding="utf-8") as f:
        return re.search(r'VERSAO = "([\d.]+)"', f.read()).group(1)


BANCOS = {v: arq for v, arq in sorted((re.search(r"radar-([\d.]+)-ficticio\.gz$", a).group(1), a) for a in glob.glob(os.path.join(AQUI, "bancos", "radar-*-ficticio.gz")))
          if _ordem(v) <= _ordem(_versao_do_alvo())}
ULTIMO = max(BANCOS, key=_ordem)


@functools.lru_cache(maxsize=None)
def programa(versao):
    return gerar.programa(versao, tempfile.mkdtemp(dir=BASE.name))


def alvo():
    return os.path.dirname(AQUI) if not ALVO else ALVO if os.path.isdir(ALVO) else programa(ALVO)


def pasta_com(versao=None):
    """Uma pasta de trabalho nova com o banco daquela versão (sem versão: programa recém-instalado, sem banco)."""
    return gerar.pasta_nova(BASE.name, os.path.basename(tempfile.mktemp(dir=BASE.name)), BANCOS[versao] if versao else None)  # nosec B306 - só o nome


def rodar(robo, pasta, *passos):
    codigo, r, erro = gerar.rodar(robo, pasta, list(passos))
    if r is None:
        raise AssertionError(f"o programa parou (código {codigo}): {erro[-1500:]}")
    return r


def em_paralelo(tarefa, itens):
    """[(item, resultado)]; cada tarefa é um processo à parte, então quatro andam juntas."""
    itens = list(itens)
    with concurrent.futures.ThreadPoolExecutor(4) as grupo:
        return list(zip(itens, grupo.map(tarefa, itens)))


@functools.lru_cache(maxsize=None)
def foto_da_epoca(versao):
    """O que a própria versão mostrava com o banco dela."""
    return rodar(programa(versao), pasta_com(versao), ["foto"])[0]


# --- A foto: o que a pessoa vê, comparado com o que via ------------------------------------------------------------------
# Muda por desenho, e não é dado da pessoa: a versão, o tamanho do arquivo, a hora da página e a contagem que saiu do /dados na 0.7.58.
FORA_DA_FOTO = {"versao", "espaco", "armazenamento", "app", "gerado_em", "amostras", "formato"}


def _cabe_em(menor, maior):
    if isinstance(menor, dict) and isinstance(maior, dict):
        return all(k in maior and _cabe_em(v, maior[k]) for k, v in menor.items())
    return menor == maior


def diferencas(antes, depois, recomecou=False):
    """O que a pessoa via em `antes` e não vê igual em `depois` (vazio = a mesma foto). `recomecou`: a leitura rodou mais de uma vez, então
    o `retorno` (as quantidades do instante em que a última leitura começou) é outro, por desenho."""
    if depois.get("erro") or antes.get("erro"):
        return [f"não respondeu: {antes.get('erro')} / {depois.get('onde')}: {depois.get('erro')}"]
    ruins, inteiro = [], lambda foto, i: dict(foto["fichas"].get(i["processo"]) or {}, **{k: v for k, v in i.items() if not isinstance(v, dict)})
    partes = [(f"Lista de {d} dias", antes["lista"][d], depois["lista"][d]) for d in antes["lista"]] + [(n, antes[n], depois[n]) for n in ("arquivo", "busca")]
    for onde, a, b in partes:
        pa, pb = [i["processo"] for i in a], [i["processo"] for i in b]
        if pa != pb:
            ruins.append(f"{onde}: {len(pa)} processos viraram {len(pb)}" if sorted(pa) != sorted(pb) else f"{onde}: a ordem mudou")
            continue
        for x, y in zip(a, b):
            x, linha, y = inteiro(antes, x), y, inteiro(depois, y)
            for k in x:
                if k in ("ficha", "fontes_em"):
                    continue
                if k not in y or x[k] != y[k]:
                    ruins.append(f"{onde}, {x['processo']}, {k}: {x[k]!r} virou {y.get(k)!r}"[:260])
            ruins += [f"{onde}, {x['processo']}: a linha diz {k} diferente da ficha" for k, v in linha.items() if isinstance(v, dict) and k in y and not _cabe_em(v, y[k])]
    for n in ("arquivo_total", "busca_total"):
        if antes[n] != depois[n]:
            ruins.append(f"{n}: {antes[n]} virou {depois[n]}")
    for d, a in antes["pagina"].items():
        b = depois["pagina"][d]
        for k in set(a) - FORA_DA_FOTO - ({"retorno"} if recomecou else set()):
            va, vb = a[k], b.get(k)
            if k == "historico":  # os dias úteis do mês passaram a descontar o recesso na 0.7.57; os totais, não
                va, vb = ([(m["mes"], m["novas"], m["por_tribunal"]) for m in x.get("por_mes") or []] + [x.get("meses")] for x in (va, vb or {}))
            if va != vb:
                ruins.append(f"página de {d} dias, {k} [antes, depois]: {_so_o_que_mudou(va, vb)}"[:400])
    return ruins[:12]


def _so_o_que_mudou(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return {k: _so_o_que_mudou(a.get(k), b.get(k)) for k in sorted({*a, *b}, key=str) if a.get(k) != b.get(k)}
    return [a, b]


def tabelas(pasta):
    con = sqlite3.connect(os.path.join(pasta, "lexsuite.db"))
    try:
        return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
    finally:
        con.close()


def integro(pasta):
    con = sqlite3.connect(os.path.join(pasta, "lexsuite.db"))
    try:
        return con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()


def defeito_no_ar(trecho, oque):
    """O teste falha hoje exatamente com `trecho`: mostra o defeito sem travar. Falhou de outro jeito: trava. Passou: tire a marca."""
    def marcar(teste):
        @functools.wraps(teste)
        def com_a_marca(self):
            try:
                teste(self)
            except AssertionError as e:
                if trecho not in str(e):
                    raise
                raise unittest.SkipTest("DEFEITO NO AR: " + oque) from None
            self.fail("corrigido: tire a marca @defeito_no_ar e a linha de robo/PENDENCIAS.md")
        return com_a_marca
    return marcar


LOTE = 200  # processos que uma leitura grava de cada vez (`banco.LOTE_GRAVACAO`)
CHEGARAM = "SELECT count(*) FROM leads WHERE processo >= '0009001'"


def lote_partido(chegaram, total):
    """A leitura parou: no banco só pode haver lotes inteiros (ou tudo). Até a 0.7.57 a leitura gravava um processo por vez."""
    return [] if _ordem(_versao_do_alvo()) < _ordem("0.7.58") or chegaram == total or chegaram % LOTE == 0 else [f"lote gravado pela metade: {chegaram} processos de {total}"]


class Bateria(unittest.TestCase):
    maxDiff = 3000

    def conferir(self, tarefa, itens):
        """`tarefa(item)` devolve a lista do que está errado (vazia = certo)."""
        for item, ruins in em_paralelo(tarefa, itens):
            with self.subTest(item):
                self.assertEqual(ruins, [])


class BancosGuardados(unittest.TestCase):
    def test_ha_um_banco_para_cada_versao_publicada(self):
        """Ao começar uma versão, o banco da última publicada entra na pasta (`python robo/testes/bancos/gerar.py <versão>`)."""
        publicadas = {re.search(r"RADAR-([\d.]+)\.zip$", a).group(1) for a in glob.glob(os.path.join(gerar.RAIZ, "releases", "LexSuiteONE-RADAR-[0-9]*.zip"))}
        faltam = [v for v in publicadas if _ordem("0.7.56") <= _ordem(v) < _ordem(_versao_do_alvo()) and v not in BANCOS]
        self.assertEqual(sorted(faltam), [])


class MesmaListaAntesEDepois(Bateria):
    """Versão pulada e volta: cada banco direto para a versão de agora, e a anterior abrindo o banco depois."""

    def test_a_foto_e_a_mesma_ao_atualizar_ao_reabrir_e_ao_voltar(self):
        def tarefa(v):
            pasta, epoca = pasta_com(v), foto_da_epoca(v)
            primeira, segunda = rodar(alvo(), pasta, ["foto"], ["foto"])
            ruins = [f"ao atualizar: {x}" for x in diferencas(epoca, primeira)] + [f"ao reabrir: {x}" for x in diferencas(primeira, segunda)]
            volta, _marca, _leu, usou = rodar(programa(v), pasta, ["foto"], ["pedir", "POST", "/situacao", {"processos": [MARCADO], "situacao": "em_contato"}],
                                              ["ler", NOVOS, 5], ["foto"])
            ruins += [f"na volta à {v}: {x}" for x in diferencas(epoca, volta)]
            de_novo = rodar(alvo(), pasta, ["foto"])[0]  # o que foi feito na versão antiga aparece na de agora
            ruins += [f"atualizando de novo: {x}" for x in diferencas(usou, de_novo)]
            if {i["processo"]: i["situacao"] for i in de_novo["lista"]["30"]}.get(MARCADO) != "em_contato" or len(de_novo["arquivo"]) != len(epoca["arquivo"]) + 5:
                ruins.append("o que foi marcado e lido na versão antiga não apareceu")
            return ruins + ([] if integro(pasta) == "ok" else ["banco com defeito"])
        self.conferir(tarefa, BANCOS)


class DiscoCheio(Bateria):
    """Sem espaço, o programa abre, responde com os mesmos processos e se completa quando houver espaço (bloqueios da 0.7.56 e da 0.7.60)."""

    def test_na_primeira_abertura(self):
        completas = {v: self._completo(v) for v in BANCOS}

        def tarefa(item):
            v, folga = item
            pasta = pasta_com(v)
            cheio, de_novo, _x, depois = rodar(alvo(), pasta, ["limite", {"folga": folga}], ["foto"], ["foto"], ["limite", {"folga": None}], ["foto"])[1:]
            ruins = [f"{quando}: {x}" for quando, f in (("cheio", cheio), ("cheio, de novo", de_novo), ("com espaço", depois)) for x in diferencas(foto_da_epoca(v), f)]
            faltam = completas[v] - tabelas(pasta)
            return ruins + ([f"com espaço, não se completou: {sorted(faltam)}"] if faltam else []) + ([] if integro(pasta) == "ok" else ["banco com defeito"])
        self.conferir(tarefa, [(v, folga) for v in BANCOS for folga in (0, 1, 3, 10)])

    @staticmethod
    def _completo(v):
        pasta = pasta_com(v)
        rodar(alvo(), pasta, ["foto"])
        return tabelas(pasta)

    def test_no_meio_da_leitura_nada_fica_pela_metade_e_a_seguinte_completa(self):
        def tarefa(item):
            v, folga = item
            pasta, certa = pasta_com(v), pasta_com(v)
            rodar(alvo(), pasta, ["foto"])
            esperado = rodar(alvo(), certa, ["foto"], ["ler", NOVOS, 900], ["foto"])[2]
            cheia, [[n]], durante, _x, seguinte, depois = rodar(alvo(), pasta, ["limite", {"folga": folga}], ["ler", NOVOS, 900], ["sql", CHEGARAM], ["foto"],
                                                                ["limite", {"folga": None}], ["ler", NOVOS, 900], ["foto"])[1:]
            ruins = [] if cheia != "ok" else ["a leitura disse que deu certo com o disco cheio"]
            ruins += lote_partido(n, 900)
            ruins += [f"com o disco cheio, a tela não respondeu: {durante['erro']}"] if durante.get("erro") else []
            ruins += [] if seguinte == "ok" else [f"a leitura seguinte: {seguinte}"]
            return ruins + diferencas(esperado, depois, True) + ([] if integro(pasta) == "ok" else ["banco com defeito"])
        self.conferir(tarefa, [(min(BANCOS, key=_ordem), 40), (ULTIMO, 40), (ULTIMO, 90)])

    def test_marcar_muitos_para_num_lote_inteiro_e_diz_quantos(self):
        """1.200 processos, em lotes de 500: com o disco enchendo no meio de um lote, o que ficou marcado é o que o programa disse."""
        muitos = [f"{k:07d}-11.2026.5.02.0001" for k in range(NOVOS, NOVOS + 1200)]
        corpo, contar = {"processos": muitos, "situacao": "arquivado", "motivo": "x" * 200}, ["sql", "SELECT count(*) FROM leads WHERE status = 'arquivado' AND processo >= '0009001'"]
        modelo = pasta_com(ULTIMO)
        rodar(alvo(), modelo, ["ler", NOVOS, 1200], ["foto"])
        [[tem]] = rodar(alvo(), modelo, ["sql", CHEGARAM])[0]
        self.assertEqual(tem, 1200)

        def tarefa(entram):
            pasta = pasta_com()
            shutil.copy(os.path.join(modelo, "lexsuite.db"), pasta)
            (st, r), [[n]], _x, (st2, r2), [[fim]] = rodar(alvo(), pasta, ["foto"], ["limite", {"falhar": entram}], ["pedir", "POST", "/situacao", corpo], contar,
                                                           ["limite", {"falhar": None}], ["pedir", "POST", "/situacao", corpo], contar)[2:]
            disse = r.get("quantos", 0) if st == 200 and isinstance(r, dict) else 0
            ruins = [] if n == disse and n % 500 == 0 else [f"marcados {n}, e o programa disse {disse}"]
            return n, ruins + ([] if st2 == 200 and r2.get("ok") and fim == 1200 else [f"com espaço de novo: {fim} marcados, {str(r2)[:120]}"])
        casos = em_paralelo(tarefa, (1, 300, 700, 1300, 1700, 2100))
        self.assertEqual([(f, ruins) for f, (_n, ruins) in casos if ruins], [])
        self.assertEqual({n for _f, (n, _r) in casos}, {0, 500, 1000}, "o cenário não parou em pontos diferentes")

    GRAVACOES = (("marcar", "/situacao", {"processos": [MARCADO], "situacao": "em_contato"}),
                 ("marcar muitos", "/situacao", {"processos": [f"{k:07d}-11.2026.5.02.0001" for k in range(200, 400)], "situacao": "arquivado", "motivo": "x" * 60}),
                 ("valor", "/valor", {"processo": MARCADO, "valor": "123456"}))

    @classmethod
    @functools.lru_cache(maxsize=None)
    def _gravar_com_o_disco_cheio(cls):
        """[(nome, respostas com o disco cheio, resposta com espaço de novo, banco íntegro)]"""
        def tarefa(item):
            _nome, rota, corpo = item
            pasta = pasta_com(ULTIMO)
            encher = "CREATE TABLE enche (x)", "INSERT INTO enche VALUES (zeroblob(3000))"
            r = rodar(alvo(), pasta, ["foto"], *[["sql", s] for s in encher], ["limite", {"folga": 0}], *[["pedir", "POST", rota, corpo] for _ in range(30)],
                      ["limite", {"folga": None}], ["pedir", "POST", rota, corpo], ["foto"])
            return r[4:34], r[35], integro(pasta)
        return [(item[0], *x) for item, x in em_paralelo(tarefa, cls.GRAVACOES)]

    def test_gravar_volta_a_funcionar_quando_ha_espaco(self):
        for nome, cheio, depois, banco in self._gravar_com_o_disco_cheio():
            with self.subTest(nome):
                self.assertTrue(any(not (p[0] == 200 and p[1].get("ok")) for p in cheio), "o cenário não encheu o disco")
                self.assertTrue(depois[0] == 200 and depois[1].get("ok"), depois)
                self.assertEqual(banco, "ok")

    @defeito_no_ar("o programa não respondeu", "com o disco cheio, marcar situação ou valor derruba a conexão; a tela diz que o programa pode ter sido encerrado")
    def test_gravacao_da_tela_diz_o_motivo(self):
        mudos = [f"{nome}: o programa não respondeu ({p[1]})" for nome, cheio, _d, _b in self._gravar_com_o_disco_cheio() for p in cheio if p[0] == 0]
        self.assertEqual(sorted(set(mudos)), [])


class BancoOcupado(Bateria):
    """Outro processo gravando: cada rota de leitura responde o certo ou diz que está ocupado; nunca vazio nem zero (bloqueio B3 da 0.7.56)."""

    ROTAS = ("/dados?dias=30", "/dados?dias=30&visao=arquivo", "/dados?dias=30&visao=arquivo&q=bebidas", "/ficha?processo=" + MARCADO, "/armazenamento",
             "/diagnostico/cnj", "/estimativa?tribunais=TRT2&periodo=ultimo_util", "/historico", "/estatisticas")
    DESDE = {"/ficha": "0.7.60", "/estimativa": "0.7.57", "/armazenamento": "0.7.58", "/diagnostico/cnj": "0.7.58"}  # rota que versões mais velhas não tinham
    # achados desta bateria em versões já publicadas, para corrigir na próxima (cada um tem o seu teste marcado abaixo)
    CONHECIDOS = ("/historico", "/estatisticas")

    def _ocupado(self, v, rotas):
        pasta = pasta_com(v)
        livres = rodar(alvo(), pasta, *[["pedir", "GET", r] for r in rotas])
        con = sqlite3.connect(os.path.join(pasta, "lexsuite.db"), isolation_level=None)
        try:
            con.execute("BEGIN EXCLUSIVE")
            presos = rodar(alvo(), pasta, ["limite", {"espera": 0.2}], *[["pedir", "GET", r] for r in rotas])[1:]
        finally:
            con.close()
        ruins = []
        for r, (sl, livre), (st, preso) in zip(rotas, livres, presos):
            if sl != 200:
                if sl != 404 or _ordem(_versao_do_alvo()) >= _ordem(self.DESDE.get(r.split("?")[0], "0.0.0")):
                    ruins.append(f"{r}: com o banco livre, [{sl}] {str(livre)[:120]}")
                continue
            disse = st == 503 and isinstance(preso, dict) and preso.get("ocupado") and preso.get("motivo")
            if not disse and not (st == 200 and self._util(preso) == self._util(livre)):
                ruins.append(f"{r}: [{st}] {str(preso)[:120]}")
        return ruins

    @staticmethod
    def _util(r):
        return {k: v for k, v in r.items() if k not in ("gerado_em", "app")} if isinstance(r, dict) else r

    def test_leituras_da_tela(self):
        self.conferir(lambda v: self._ocupado(v, [r for r in self.ROTAS if r not in self.CONHECIDOS]), BANCOS)

    @defeito_no_ar("/historico: [200] {'tentativas': []}", "com o banco ocupado, o Histórico de leituras aparece vazio")
    def test_historico_de_leituras_nao_fica_vazio(self):
        self.assertEqual(self._ocupado(ULTIMO, ["/historico"]), [])

    @defeito_no_ar("/estatisticas: [200] {'rodando': {}, 'ultimo': {}", "com o banco ocupado, o andamento das estatísticas aparece vazio")
    def test_estatisticas_nao_ficam_vazias(self):
        self.assertEqual(self._ocupado(ULTIMO, ["/estatisticas"]), [])

    def test_gravar_diz_que_esta_ocupado(self):
        pasta = pasta_com(ULTIMO)
        rodar(alvo(), pasta, ["foto"])
        con = sqlite3.connect(os.path.join(pasta, "lexsuite.db"), isolation_level=None)
        try:
            con.execute("BEGIN IMMEDIATE")  # a gravação de uma leitura: quem só lê passa, quem grava espera
            lista, marcar = rodar(alvo(), pasta, ["limite", {"espera": 0.2}], ["pedir", "GET", "/dados?dias=30"],
                                  ["pedir", "POST", "/situacao", {"processos": [MARCADO], "situacao": "em_contato"}])[1:]
        finally:
            con.close()
        self.assertEqual((lista[0], len(lista[1]["itens"])), (200, len(foto_da_epoca(ULTIMO)["lista"]["30"])))
        self.assertTrue(marcar[1].get("ocupado") and marcar[1].get("motivo") and not marcar[1].get("ok"), marcar)


class QuedaNoMeio(Bateria):
    """O processo morre entre um comando e outro, em pontos espalhados por cada etapa: banco íntegro e, ao rodar de novo, o mesmo resultado."""

    ETAPAS = {"abrir e montar a Lista": [["foto"]], "ler o Diário": [["ler", NOVOS, 450]], "limpar o banco": [["limpar"]]}
    PONTOS = 5

    def _etapa(self, nome, versoes):
        passos, casos = self.ETAPAS[nome], []
        for v, (n, certa) in em_paralelo(lambda v: self._inteira(v, passos), versoes):
            pontos = sorted({1, 2, n} | {1 + round(k * (n - 1) / (self.PONTOS - 1)) for k in range(self.PONTOS)})
            casos += [(v, p, n, certa) for p in pontos if 1 <= p <= n]
        self.assertGreater(len(casos), 3, "a etapa não gravou nada: o teste não exercita a queda")

        def tarefa(caso):
            v, ponto, n, certa = caso
            pasta = pasta_com(v)
            codigo, r, _e = gerar.rodar(alvo(), pasta, [["limite", {"morrer": ponto}]] + passos)
            if codigo != 9:
                return [f"não morreu na gravação {ponto} de {n} (código {codigo})"]
            ruins = [] if integro(pasta) == "ok" else ["banco com defeito depois da queda"]
            ruins += lote_partido(rodar(alvo(), pasta, ["sql", CHEGARAM])[0][0][0], 450)
            logo, *_, depois = rodar(alvo(), pasta, ["foto"], *passos, ["foto"])
            ruins += [f"logo depois da queda, a tela não respondeu: {logo['erro']}"] if logo.get("erro") else []
            return ruins + [f"morto na gravação {ponto} de {n}: {x}" for x in diferencas(certa, depois, True)]
        for caso, ruins in em_paralelo(tarefa, casos):
            with self.subTest(etapa=nome, banco=caso[0], ponto=caso[1]):
                self.assertEqual(ruins, [])

    @staticmethod
    def _inteira(v, passos):
        """(quantas gravações a etapa faz, a foto de quem não caiu)."""
        pasta = pasta_com(v)
        r = rodar(alvo(), pasta, ["limite", {"morrer": 10 ** 9}], *passos, ["gravacoes"], ["foto"])
        return r[-2], r[-1]

    def test_na_primeira_abertura(self):
        self._etapa("abrir e montar a Lista", BANCOS)

    def test_na_leitura(self):
        self._etapa("ler o Diário", [min(BANCOS, key=_ordem), ULTIMO])

    def test_na_limpeza(self):
        self._etapa("limpar o banco", [min(BANCOS, key=_ordem), ULTIMO])


class BancoRestaurado(Bateria):
    """A pessoa volta um banco guardado, ou reinstala: a tela mostra o que o banco tem e a troca entre computadores não perde nada."""

    def test_com_a_tela_aberta_vale_o_banco_restaurado(self):
        def tarefa(v):
            pasta, guardado = pasta_com(ULTIMO), os.path.join(pasta_com(v), "lexsuite.db")
            usado, trocou, logo, _x, volta = rodar(alvo(), pasta, ["ler", NOVOS, 5], ["foto"], ["por_banco", guardado], ["foto"], ["passar_5_minutos"], ["foto"])[1:]
            if not trocou:
                return ["o Windows não deixou trocar o arquivo com a tela aberta"]
            na_hora = [x for x in diferencas(foto_da_epoca(v), logo) if not x.startswith("página de")]  # os totais levam até 5 minutos; a Lista, não
            return na_hora + diferencas(foto_da_epoca(v), volta) + ([] if len(usado["arquivo"]) == len(volta["arquivo"]) + 5 else ["o cenário não exercita a troca"])
        self.conferir(tarefa, BANCOS)

    def test_banco_apagado_o_programa_cria_outro_e_segue_trocando(self):
        """O banco de A some (reinstalou, apagou a pasta): a tela abre vazia, recebe o que os outros têm, e o que A ler depois chega a eles."""
        comum, a, b = tempfile.mkdtemp(dir=BASE.name), pasta_com(ULTIMO), pasta_com()
        ia, ib = "aaaa1111aaaa1111", "bbbb2222bbbb2222"
        rodar(alvo(), a, ["ler", NOVOS, 5], ["exportar", ia, comum])
        rodar(alvo(), b, ["juntar", ib, comum], ["ler", NOVOS + 50, 5], ["exportar", ib, comum])
        for arq in glob.glob(os.path.join(a, "lexsuite.db*")):
            os.remove(arq)
        vazia, _j, cheia = rodar(alvo(), a, ["foto"], ["juntar", ia, comum], ["foto"])
        self.assertEqual((vazia.get("erro"), vazia["arquivo_total"]), (None, 0))
        self.assertIsNone(cheia.get("erro"))
        rodar(alvo(), a, ["ler", NOVOS + 100, 5], ["exportar", ia, comum])
        rodar(alvo(), b, ["juntar", ib, comum])
        tem_a, tem_b = ({p for p, in rodar(alvo(), x, ["sql", "SELECT processo FROM leads"])[0]} for x in (a, b))
        faltam = lambda tem, inicio: [k for k in range(inicio, inicio + 5) if f"{k:07d}-11.2026.5.02.0001" not in tem]  # noqa: E731
        self.assertEqual(faltam(tem_a, NOVOS + 50), [], "o que B tinha não chegou ao banco novo de A")
        self.assertEqual(faltam(tem_b, NOVOS + 100), [], "o que A leu com o banco novo não chegou a B")
        self.assertEqual((integro(a), integro(b)), ("ok", "ok"))

    def test_o_que_foi_feito_depois_da_copia_chega_aos_outros(self):
        """Computador A: guarda o banco, trabalha, manda para a pasta; volta o banco guardado, trabalha de novo e manda. B recebe tudo."""
        comum, a, b = tempfile.mkdtemp(dir=BASE.name), pasta_com(ULTIMO), pasta_com()
        guardado = os.path.join(a, "guardado.db")
        shutil.copy(os.path.join(a, "lexsuite.db"), guardado)
        ia, ib = "aaaa1111aaaa1111", "bbbb2222bbbb2222"
        rodar(alvo(), a, ["ler", NOVOS, 5], ["pedir", "POST", "/situacao", {"processos": [MARCADO], "situacao": "em_contato"}], ["exportar", ia, comum])
        rodar(alvo(), b, ["juntar", ib, comum])
        rodar(alvo(), a, ["por_banco", guardado], ["ler", NOVOS + 100, 5], ["exportar", ia, comum])
        rodar(alvo(), b, ["juntar", ib, comum])
        tem = {p: s for p, s in rodar(alvo(), b, ["sql", "SELECT processo, status FROM leads"])[0]}
        self.assertEqual([k for k in [*range(NOVOS, NOVOS + 5), *range(NOVOS + 100, NOVOS + 105)] if f"{k:07d}-11.2026.5.02.0001" not in tem], [])
        self.assertEqual(tem[MARCADO], "em_contato")


class ArquivoPelaMetade(Bateria):
    """A pasta do escritório sincroniza aos pedaços e fora de ordem, e cada computador pode estar numa versão (bloqueio da 0.7.53)."""

    ESTADO = "SELECT processo, status, coalesce(motivo, '') FROM leads ORDER BY processo", "SELECT processo, canal, valor FROM contatos ORDER BY 1, 2, 3"

    def _mandar(self, robo, versao, comum):
        """Três arquivos: o que o banco tinha, uma leitura e uma marcação."""
        pasta, inst = pasta_com(versao), "aaaa1111aaaa1111"
        rodar(robo, pasta, ["exportar", inst, comum], ["ler", NOVOS, 5], ["exportar", inst, comum],
              ["pedir", "POST", "/situacao", {"processos": [f"{NOVOS:07d}-11.2026.5.02.0001"], "situacao": "em_contato"}], ["exportar", inst, comum])
        return sorted(glob.glob(os.path.join(comum, "**", "troca", inst, "*.gz"), recursive=True))

    def _receber(self, robo, comum, arquivos, aos_pedacos):
        pasta, inst, juntar = pasta_com(), "bbbb2222bbbb2222", []
        if aos_pedacos:
            for a in arquivos:
                os.replace(a, a + ".inteiro")
            for a, parte in ((arquivos[2], 1), (arquivos[0], 0.5), (arquivos[1], 1), (arquivos[0], 0), (arquivos[0], 1)):
                juntar += [["chegou", a + ".inteiro", a, parte], ["juntar", inst, comum]]
        return rodar(robo, pasta, ["abrir"], *juntar, ["juntar", inst, comum], *[["sql", s] for s in self.ESTADO], ["juntar", inst, comum])[-3:]

    def test_fora_de_ordem_entre_versoes(self):
        def tarefa(item):
            quem_manda, quem_recebe, v = item
            robos = {"antes": programa(v), "agora": alvo()}
            fotos, comum = [], tempfile.mkdtemp(dir=BASE.name)
            arquivos = self._mandar(robos[quem_manda], v, comum)
            if len(arquivos) != 3:
                return [f"esperava 3 arquivos na pasta, há {len(arquivos)}"]
            for aos_pedacos in (False, True):
                *estado, repetido = self._receber(robos[quem_recebe], comum, arquivos, aos_pedacos)
                fotos.append(estado)
                if repetido:
                    return [f"juntar de novo mudou {repetido} itens"]
            certos, aos_poucos = fotos
            ruins = [] if len(certos[0]) > 50 and [f"{NOVOS:07d}-11.2026.5.02.0001", "em_contato", ""] in certos[0] else [f"não chegou tudo: {len(certos[0])} processos"]
            return ruins + ([] if certos == aos_poucos else ["aos pedaços e fora de ordem, o resultado é outro"])
        self.conferir(tarefa, [(m, r, v) for v in BANCOS for m, r in (("antes", "agora"), ("agora", "antes"))])

    def test_arquivo_de_andamento_cortado_nao_derruba_a_tela(self):
        def tarefa(conteudo):
            pasta = pasta_com(ULTIMO)
            for nome in ("leitura", "estatisticas", "fontes", "limpeza", "parar", "parar-estatisticas"):
                with open(os.path.join(pasta, "saida", nome + ".json"), "w", encoding="utf-8") as f:
                    f.write(conteudo)
            foto, *rotas = rodar(alvo(), pasta, ["foto"], *[["pedir", "GET", r] for r in ("/estado", "/estatisticas", "/historico")])
            return diferencas(foto_da_epoca(ULTIMO), foto) + [f"{r}" for r in rotas if r[0] != 200]
        self.conferir(tarefa, ['{"rodando": true, "pid": 12', "", "[]", "null", '{"rodando": true}'])


class DuasCoisasAoMesmoTempo(Bateria):
    def test_duas_aberturas_atualizando_o_mesmo_banco(self):
        def tarefa(v):
            pasta = pasta_com(v)
            ja = os.path.join(pasta, "ja")
            with concurrent.futures.ThreadPoolExecutor(2) as dois:
                feitas = [dois.submit(rodar, alvo(), pasta, ["avisar", ja + str(i)], ["esperar", ja + str(1 - i)], ["foto"]) for i in (0, 1)]
                fotos = [f.result()[2] for f in feitas]
            return [x for f in fotos for x in diferencas(foto_da_epoca(v), f)] + ([] if integro(pasta) == "ok" else ["banco com defeito"])
        for v in BANCOS:  # um banco por vez: a disputa é entre os dois processos
            with self.subTest(v):
                self.assertEqual(tarefa(v), [])

    def test_a_segunda_leitura_nao_comeca(self):
        """Bloqueio B2 da 0.7.56, pelo comando que o Agendador do Windows chama."""
        pasta = pasta_com(ULTIMO)
        comecou, pode = os.path.join(pasta, "comecou"), os.path.join(pasta, "pode")
        with concurrent.futures.ThreadPoolExecutor(1) as outro:
            primeira = outro.submit(rodar, alvo(), pasta, ["leitura_do_windows", comecou, pode])
            try:
                fim = time.monotonic() + 60
                while not os.path.exists(comecou) and time.monotonic() < fim and not primeira.done():
                    time.sleep(0.02)
                segunda = rodar(alvo(), pasta, ["leitura_do_windows", comecou, pode])[0]
            finally:
                open(pode, "w").close()
            self.assertEqual(primeira.result()[0][0], 1)
        self.assertEqual(segunda[0], 0, "duas leituras ao mesmo tempo")
        self.assertIn("Já há uma leitura", segunda[1])

    def test_duas_leituras_do_mesmo_dia_nao_repetem_nem_perdem(self):
        """Se as duas começarem no mesmo instante, o banco fica como com uma só."""
        pasta, certa = pasta_com(ULTIMO), pasta_com(ULTIMO)
        esperado = rodar(alvo(), certa, ["ler", NOVOS, 600], ["foto"])[1]
        ja = os.path.join(pasta, "ja")
        with concurrent.futures.ThreadPoolExecutor(2) as dois:
            feitas = [dois.submit(rodar, alvo(), pasta, ["avisar", ja + str(i)], ["esperar", ja + str(1 - i)], ["ler", NOVOS, 600]) for i in (0, 1)]
            self.assertEqual([f.result()[2] for f in feitas], ["ok", "ok"])
        self.assertEqual(diferencas(esperado, rodar(alvo(), pasta, ["foto"])[0], True), [])
        self.assertEqual(integro(pasta), "ok")

    def test_ler_enquanto_a_pessoa_usa_a_tela(self):
        pasta = pasta_com(ULTIMO)
        ja, fim = os.path.join(pasta, "ja"), os.path.join(pasta, "fim")
        antigos = [i["processo"] for i in foto_da_epoca(ULTIMO)["lista"]["90"]]
        with concurrent.futures.ThreadPoolExecutor(2) as dois:
            tela = dois.submit(rodar, alvo(), pasta, ["avisar", ja + "0"], ["esperar", ja + "1"], ["usar_tela", antigos, fim])
            leitura = dois.submit(rodar, alvo(), pasta, ["avisar", ja + "1"], ["esperar", ja + "0"], ["ler", NOVOS, 3000], ["avisar", fim])
            self.assertEqual(leitura.result()[2], "ok")
            estranhas, marcados = tela.result()[2]
        self.assertEqual(estranhas, [])
        self.assertTrue(marcados, "o cenário não exercita a disputa")
        n, tem = rodar(alvo(), pasta, ["sql", "SELECT count(*) FROM leads WHERE processo >= '0009001'"], ["sql", "SELECT processo FROM leads WHERE status = 'em_contato'"])
        self.assertEqual(n, [[3000]])
        self.assertEqual(sorted(set(marcados) - {p for p, in tem}), [], "situação marcada que se perdeu")


class NenhumTetoCortaCalado(Bateria):
    """Pedido da Arquitetura (24/Dez): acima do teto, o programa faz tudo ou diz o número. Cortes antigos, de antes da 0.7.60."""

    def test_poucas_situacoes_do_navegador_entram(self):
        pasta = pasta_com(ULTIMO)
        (st, r), linhas = rodar(alvo(), pasta, ["pedir", "POST", "/migrar-situacoes", {"itens": {MARCADO: "em_contato"}}],
                                ["sql", "SELECT status FROM leads WHERE processo = ?", MARCADO])
        self.assertEqual((st, r.get("levados"), linhas), (200, 1, [["em_contato"]]))

    @defeito_no_ar("'levados': 0", "acima de 20.000 situações trazidas do navegador, o resto fica de fora sem aviso")
    def test_situacoes_guardadas_no_navegador(self):
        itens = dict({f"{k:07d}-99.2026.5.02.0001": "em_contato" for k in range(20000)}, **{MARCADO: "em_contato"})
        st, r = rodar(alvo(), pasta_com(ULTIMO), ["pedir", "POST", "/migrar-situacoes", {"itens": itens}])[0]
        self.assertTrue(st == 200 and (r.get("levados") == 1 or r.get("motivo") or r.get("aviso")), (st, r))

    def _colar(self, texto, rota="/contatos/colar"):
        """A última linha do que foi colado traz um contato: entra, ou o programa diz que não leu tudo."""
        st, r = rodar(alvo(), pasta_com(ULTIMO), ["pedir", "POST", rota, {"texto": texto + f"\n| {MARCADO} | Empresa Fictícia | telefone | 11 3333-4444 | não | PJe | 2026-12-01 | |\n"}])[0]
        self.assertTrue(st == 200 and (r.get("aceitas") == 1 or r.get("motivo") or r.get("aviso")), (st, str(r)[:200]))

    def test_resposta_colada_pequena_entra(self):
        for rota in ("/contatos/colar", "/area-logada/resposta"):
            with self.subTest(rota):
                self._colar("linha", rota)

    @defeito_no_ar("'aceitas': 0", "resposta colada acima de 200.000 caracteres é cortada sem aviso")
    def test_resposta_colada_com_muito_texto(self):
        self._colar("\n".join("x" * 1000 for _ in range(201)))

    @defeito_no_ar("'aceitas': 0", "resposta colada acima de 2.000 linhas é cortada sem aviso")
    def test_resposta_colada_com_muitas_linhas(self):
        self._colar("\n".join("linha" for _ in range(2000)))

    @defeito_no_ar("'nao_achou': True", "arquivo de resposta da área logada acima de 2.000 linhas (formato antigo) é cortado sem aviso")
    def test_arquivo_de_resposta_com_muitas_linhas(self):
        self._colar("\n".join("linha" for _ in range(2000)), "/area-logada/resposta")


if __name__ == "__main__":
    unittest.main()
