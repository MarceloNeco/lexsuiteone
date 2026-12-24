"""Os números que o texto promete são os números do programa (plano da causa raiz, 24/Dez/2026: "texto que não bate" explicou 6 dos 17 defeitos).

Cada linha de `TABELA` diz: o que é, o valor tirado DO CÓDIGO, e as frases (com `N` no lugar do número) em que o manual e a tela o citam.
- a frase tem de existir: texto reescrito sem atualizar a tabela falha;
- todo número achado na frase tem de ser o do código;
- número com unidade no manual, na ajuda da tela ou nas Novidades da versão, que não está na tabela nem em `SEM_CONSTANTE` falha: é número novo, sem conferência.
O teste confere números do manual, da ajuda e das Novidades. Não lê o LEIA-ME, o site nem as mensagens de erro do programa, e frase sem número
(promessa de comportamento) continua com quem revisa."""

import html
import os
import re
import sys
import unittest

_ROBO_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROBO_)

from lexsuite import VERSAO, agendar, app, armazenamento, banco, conta, contatos, cnpj, monitor, preferencias, radar, tribunais  # noqa: E402

N = r"(\d+(?:\.\d{3})*(?: mil| thousand)?)"


def _ler(*nome):
    with open(os.path.join(_ROBO_, *nome), encoding="utf-8") as f:
        return f.read()


TELA = _ler("radar_modelo.html")
MANUAL = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(style|script).*?</\1>", "", _ler("MANUAL-DO-ESCRITORIO.html")))))


def valor(texto):
    """"5 mil" e "5.000" são 5000."""
    n = int(re.match(r"[\d.]+", texto).group(0).replace(".", ""))
    return n * 1000 if re.search("mil|thousand", texto) else n


def codigo(texto, padrao):
    """Número que o programa usa escrito direto no código (sem constante com nome)."""
    achados = {int(x) for x in re.findall(padrao, texto)}
    assert len(achados) == 1, f"o código mudou: {padrao} achou {achados}"
    return achados.pop()


def opcoes(padrao):
    """As opções de uma lista da tela ([30, 90, 180, 365]); se a lista aparece mais de uma vez, têm de ser iguais."""
    achadas = {tuple(int(x) for x in m.split(",")) for m in re.findall(padrao, TELA)}
    assert len(achadas) == 1, f"o código mudou: {padrao} achou {achadas}"
    return list(achadas.pop())


_APP, _MONITOR = _ler("lexsuite", "app.py"), _ler("lexsuite", "monitor.py")
_FILA = radar.REGRAS_DA_FILA
RESUMIR, APAGAR = radar.prazos_limpeza({})
_MENOR, _MAIOR = radar.prazos_limpeza({"resumir_meses": 1, "apagar_meses": 1}), radar.prazos_limpeza({"resumir_meses": 9999, "apagar_meses": 9999})

# (o que é, [valores do código, na ordem em que a frase os cita], [frases do manual], [frases da tela, PT e EN])
TABELA = [
    ("tela fechada: o programa se encerra", [app.FECHAR_SEM_TELA_S // 60], ["encerra sozinho N minutos depois"], []),
    ("dias devidos por tribunal", [codigo(_MONITOR, r"candidatas = dias_uteis\(hoje, (\d+)\)")], ["até N dias úteis para trás"], []),
    ("bloco do Arquivo", [radar.ARQUIVO_POR_VEZ], ["O Arquivo abre com os N processos", "Mostrar mais N"],
     ["A tela abre com os N mais recentes", "“Mostrar mais N”", "opens with the N most recent", "“Show N more”"]),
    ("busca do Arquivo com os textos incompletos", [app.ARQUIVO_NA_TELA], ["a busca mostra até N processos"], ["a busca mostra até N processos", "the search shows up to N cases"]),
    ("busca do Arquivo: letras", [codigo(TELA, r"carregarArquivo\(q\.length >= (\d)")], ["a busca começa com N letras"], []),
    ("lupa: letras", [codigo(TELA, r"if \(q\.length >= (\d) \|\| /")], ["Com menos de N letras, só aparecem telas"], []),
    ("mudar situação de muitos", [banco.MAXIMO_POR_PEDIDO], ["até N de uma vez"], []),
    ("fila do CNJ: volta aos que faltam", [*_FILA["voltar"], _FILA["depois"]], ["espera N, N, N e N dias entre uma consulta e outra e, depois, N"], []),
    ("fila do CNJ: tempo e pedidos", [_FILA["minutos"], _FILA["pedidos_dia"]], ["no máximo N minutos por leitura e N pedidos por dia"], []),
    ("pausa que o CNJ pede", list(radar.PAUSAS_DO_CNJ), ["a consulta para por N, N ou N horas"], []),
    ("processo novo", [preferencias.PADRAO["dias_processo_novo"]], ["o processo ajuizado há até N dias"], ["ajuizado há até N dias", "filed up to N days ago"]),
    ("anteriores da empresa", [radar.ALCANCES["hibrido"][1], round(radar.ALCANCES["hibrido"][0] / 30.5)], ["até N dos últimos N meses \\(padrão\\)"],
     ["padrão: até N dos últimos N meses", "até N processos dos últimos N meses", "up to N from the last N months", "up to N cases from the last N months"]),
    ("anteriores: as outras opções", [radar.ALCANCES["30d"][0], round(radar.ALCANCES["6m"][0] / 30.5), round(radar.ALCANCES["12m"][0] / 30.5), radar.ALCANCES["10"][1],
                                      radar.ALCANCES["50"][1]], ["últimos N dias, N ou N meses, os últimos N ou N processos, ou todos"], []),
    ("período da Lista (o 1 é o último dia útil)", opcoes(r"\[([\d, ]+)\]\.forEach\(function \(d\) \{\s*var o = el\(\"option\", null, t\(\"data_op\"")[1:],
     ["dos últimos N, N, N, N, N ou N dias"], []),
    ("período da Lista: os que desligam o Último mês", opcoes(r"\[([\d, ]+)\]\.forEach\(function \(d\) \{\s*var o = el\(\"option\", null, t\(\"data_op\"")[-2:],
     ["Escolher N ou N dias em"], []),
    ("copiar o contato", opcoes(r"\[([\d, ]+)\]\.forEach\(function \(d\) \{ var o = el\(\"option\", null, t\(\"cc_dias\"") + [codigo(TELA, r't\("cc_dias".*?sel\.value = "(\d+)"')],
     ["escolha N, N, N ou N dias; padrão N"], []),
    ("tribunais do trabalho", [len(tribunais.TRTS)], ["Os N TRTs já vêm", "Lê \\d+ de N tribunais", "\\(\\d+ de N tribunais\\)"], []),
    ("blocos recolhidos", [codigo(TELA, r"recolher_ = lista_g\.length > (\d+)"), codigo(TELA, r"recolher_ \|\| g\.itens\.length > (\d+)")],
     ["com mais de N empresas, ou mais de N processos no bloco"], []),
    ("filtro do primeiro acesso com muitos tribunais", [codigo(TELA, r"var trib_ = esc_\.length > (\d+)")], ["se ele lê mais de N tribunais"], []),
    ("área logada: processos na conta", [app.AREA_NA_CONTA], ["Com mais de N processos marcados", "entram na conta os N primeiros"], []),
    ("área logada: tamanho do arquivo", [contatos.ARQ_MAX // 1024 ** 2], ["até N MB; o programa só lê"], []),
    ("planilha aberta: tenta de novo", [codigo(_APP, r"def planilha_depois\(self, intervalo=(\d+)") // 60], ["tenta de novo a cada N minutos e grava"], []),
    ("planilha: aba Radar", [armazenamento.RADAR_DIAS_PLANILHA], ["processos da Lista dos últimos N dias"], []),
    ("planilha: aba Arquivo", [preferencias.PADRAO["dias_arquivo"]], ["aba Arquivo , os últimos N dias", "o que não está na aba Radar: os últimos N dias", "aba Arquivo da planilha \\(N dias\\)"], []),
    ("planilha: linhas", [preferencias.PADRAO["limite_linhas"]], ["limite de linhas \\(N"], []),
    ("planilha: dias e linhas", [preferencias.PADRAO["dias_arquivo"], preferencias.PADRAO["limite_linhas"]], ["a planilha usa N dias e N linhas"], []),
    ("planilha cheia", [armazenamento.DIAS_DEPOIS_DE_LIMPAR, armazenamento.COPIAS_GUARDADAS],
     ["a aba Arquivo fica com os últimos N dias e os trabalhados. Ficam as N cópias"], []),
    ("disco baixo", [armazenamento.DISCO_BAIXO_GB, armazenamento.DISCO_BAIXO_PCT], ["Com menos de N GB \\(ou N%\\) livres"], []),
    ("disco crítico", [armazenamento.DISCO_CRITICO_GB], ["menos de N GB livre", "com menos de N GB, guarda só"], []),
    ("limpeza: resumir", [RESUMIR], ["Resumir depois de N meses \\(padrão", "resume com N meses", "Depois de N meses \\(ajustável em"], ["resumir após N meses", "summarise after N months"]),
    ("limpeza: apagar", [APAGAR], ["Apagar depois de N meses \\(padrão", "apaga com N", "Depois de N meses \\(ajustável; 0"], ["apagar após N", "delete after N"]),
    ("limpeza: os dois prazos", [RESUMIR, APAGAR], [], ["resumir N, apagar N meses", "summarise N, delete N months"]),
    ("limpeza: limites de resumir", [_MENOR[0], _MAIOR[0]], ["Resumir depois de \\d+ meses \\(padrão; de N a N\\)"], []),
    ("limpeza: limites de apagar", [_MENOR[1], _MAIOR[1]], ["0 = nunca, ou de N a N, e nunca menos que Resumir"], []),
    ("planilha: aviso de linhas", [armazenamento.AVISO_PCT], ["A partir de N%: aviso no alto da tela", "já passa de N%, o aviso continua"], []),
    ("limpeza: memória dos apagados", [codigo(_ler("lexsuite", "banco.py"), r"processos_apagados WHERE apagado_em < \?\", \(\(hoje - dt\.timedelta\(days=(\d+)\)") // 30],
     ["fica guardado por N meses para não voltar"], []),
    ("versão nova: confere de novo", [codigo(TELA, r"ultimaVerif_ < (\d+) \* 60000")], ["confere ao abrir e de novo a cada N minutos", "com ela aberta, a cada N minutos"], []),
    ("CNJ fora: a tela confere", [app.VIGIAR_CNJ_S // 60, app.VIGIAR_CNJ_S // 60], ["confere o CNJ de N em N minutos"], []),
    ("CNJ fora: pergunta à SolverONE", [conta.INTERVALO_ESTADO_CNJ // 60], ["no máximo uma vez a cada N minutos"], []),
    ("pedido na fila", [app.FILA_HORAS], ["O pedido vale por N horas"], []),
    ("licença sem internet", [conta.DIAS_SEM_RESPOSTA], ["segue lendo por até N dias"], []),
    ("Diário suspeito", [monitor.A_CONFERIR_VEZES], ["nas próximas leituras \\(até N vezes\\)"], []),
    ("CNPJ sem suporte", [cnpj.SEM_SUPORTE_DIAS], ["tenta de novo em N dias"], []),
    ("horários da rotina", [int(h[:2]) for h in agendar.PADRAO], ["de segunda a sexta às Nh .{0,220}? e às Nh"], []),
]

# Números do manual que não vêm de uma constante do programa, com o motivo.
SEM_CONSTANTE = {
    "horário ou prazo do CNJ, não do programa": ["só é liberado às 3h", "entre meia-noite e 3h", "volta das 19h"],
    "medida ou estimativa, dita como tal": ["leva de 30 a 60 minutos", "12 meses com 3 tribunais são cerca de 760 Diários", "de 20 a 40 minutos", "uns 10 minutos depois da hora"],
    "regra que roda na nuvem da SolverONE, fora deste programa": ["fora por mais de 4 horas em dia útil"],
    "exemplo de tela ou opção escolhida pela pessoa": ["Últimos 7 dias", "prazos de 7 e 24 meses", "\\(7 dias\\)",
                                                    "até 90 dias, até 12 meses",
                                                    "Leitura longa \\(4 dias úteis", "com 0 processos", "Preparando a lista… 40 %"],
    "não é quantidade": ["a etapa \\(1 Diários", "A 100%: o RADAR"],
    "o mesmo período do interruptor \"Último mês\"": ["só os processos dos últimos 30 dias"],
    "quantidades mandadas à SolverONE": ["por dia nos últimos 31 dias"],
    "site": ["pacote completo \\(11 MB\\)"],
}
# As frases com número das Novidades de cada versão, com o valor que a versão tem no código. Versão nova: escreva a dela e tire a anterior.
NOVIDADES = {"0.7.60": [([radar.ARQUIVO_POR_VEZ], ["Arquivo em blocos de N processos", "Archive in blocks of N cases"])]}
SEM_CONSTANTE_NA_AJUDA = ["só os últimos 30 dias", "last 30 days only", "últimos 7 dias", "last 7 days"]  # opções escolhidas pela pessoa
COM_UNIDADE = re.compile(r"\d[\d.]*(?: mil)?(?: a \d+| ou \d+)? ?(?:%|h\b|(?:mil|processos|letras|dias|meses|minutos|segundos|horas|GB|MB|pedidos|linhas|tribunais|cópias|Diários|vezes|empresas"
                         r"|thousand|cases|letters|days|months|minutes|seconds|hours|requests|lines|courts|copies|times)\b)")


def _frase(modelo):
    """`N` sozinho vira o número; o N de "CNJ" ou de "Nh" não se confunde porque só vale antes de espaço, vírgula, %, h, ) ou no fim."""
    return re.compile(re.sub(r"(?<![A-Za-z])N(?![A-Za-gi-z])", lambda _m: N, modelo))


class NumerosDoTexto(unittest.TestCase):
    maxDiff = None

    def test_o_numero_do_texto_e_o_do_programa(self):
        for nome, valores, no_manual, na_tela in TABELA:
            for onde, texto, modelos in (("manual", MANUAL, no_manual), ("tela", TELA, na_tela)):
                for modelo in modelos:
                    with self.subTest(numero=nome, onde=onde, frase=modelo):
                        achados = [m.groups() for m in _frase(modelo).finditer(texto)]
                        self.assertTrue(achados, "a frase não está mais no texto: atualize a tabela junto com ele")
                        for g in achados:
                            self.assertEqual([valor(x) for x in g], valores)

    def test_numero_novo_no_manual_tem_de_entrar_na_tabela(self):
        cobertos = [m.span() for _n, _v, modelos, _t in TABELA for x in modelos for m in _frase(x).finditer(MANUAL)]
        cobertos += [m.span() for frases in SEM_CONSTANTE.values() for x in frases for m in re.finditer(x, MANUAL)]
        soltos = [MANUAL[max(0, m.start() - 60):m.end() + 40] for m in COM_UNIDADE.finditer(MANUAL) if not any(a <= m.start() and m.end() <= b + 12 for a, b in cobertos)]
        self.assertEqual(soltos, [])

    def test_numero_novo_na_ajuda_da_tela_tem_de_entrar_na_tabela(self):
        """As frases da ajuda do AssistONE (tour, ajuda de cada tela e busca), em PT e EN."""
        soltos = []
        for texto in re.findall(r'\b(?:pt|en): "((?:[^"\\]|\\.)*)"', TELA):
            cobertos = [m.span() for _n, _v, _m, modelos in TABELA for x in modelos for m in _frase(x).finditer(texto)]
            cobertos += [m.span() for x in SEM_CONSTANTE_NA_AJUDA for m in re.finditer(x, texto)]
            soltos += [texto[max(0, m.start() - 60):m.end() + 40] for m in COM_UNIDADE.finditer(texto) if not any(a <= m.start() and m.end() <= b + 12 for a, b in cobertos)]
        self.assertEqual(soltos, [])

    def test_excecao_que_saiu_do_texto_sai_da_lista(self):
        self.assertEqual([x for frases in SEM_CONSTANTE.values() for x in frases if not re.search(x, MANUAL)], [])
        self.assertEqual([x for x in SEM_CONSTANTE_NA_AJUDA if not re.search(x, TELA)], [])

    def test_novidades_da_versao(self):
        bloco = re.search(r'"' + re.escape(VERSAO) + r'": \{(.*?)\n    \}', TELA, re.S).group(1)
        cobertos = []
        for valores, modelos in NOVIDADES.get(VERSAO, []):
            for modelo in modelos:
                achados = list(_frase(modelo).finditer(bloco))
                self.assertTrue(achados, modelo)
                for m in achados:
                    self.assertEqual([valor(x) for x in m.groups()], valores, modelo)
                    cobertos.append(m.span())
        self.assertEqual([bloco[max(0, m.start() - 60):m.end() + 20] for m in COM_UNIDADE.finditer(bloco) if not any(a <= m.start() and m.end() <= b + 12 for a, b in cobertos)], [])


if __name__ == "__main__":
    unittest.main()
