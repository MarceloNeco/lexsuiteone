"""Tela local do Radar: um servidor pequeno só no próprio computador (127.0.0.1), biblioteca padrão.

A página escolhe os tribunais, manda rodar e mostra a lista. A tela não manda nada para fora; o programa fala
com o DJEN, a Receita e a SolverONE (licença, cadastro, totais por situação), como está em SEGURANCA.md. Só aceita pedidos do navegador desta máquina, vindos da
própria página (cabeçalho X-LexSuite); outro site aberto no navegador não consegue mandar rodar.
"""

import datetime as dt
import json
import os
import sqlite3
import subprocess  # nosec B404 - 0.7.56: só o Python do próprio programa (leitura em processo à parte), sem shell
import threading
import re
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import VERSAO, agendar, armazenamento, assinatura, atualizar, banco as bd, cnpj, compartilhar, config, conta, preferencias, radar, rede, tribunais
from . import classificar as cl
from . import planilha as planilha_mod

PORTAS = range(8765, 8776)
PAPEIS = ("Sócio ou sócia", "Advogado ou advogada", "Estagiário ou estagiária", "Equipe administrativa")
SEM_PAPEL = "Prefiro não informar"


def papel_valido(corpo):
    """Função escolhida na tela: uma da lista, "Prefiro não informar" ou, com "Outra", o texto digitado (até 40)."""
    p = corpo.get("papel")
    if p in PAPEIS or p == SEM_PAPEL:
        return p
    if p == "Outra":
        texto = " ".join(str(corpo.get("papel_outro") or "").replace("<", "").replace(">", "").split())[:40]
        return texto
    return ""

# O manual fala com a pessoa pelo papel dela (texto curto; o manual inteiro continua valendo para todos).
PARA_VOCE = {
    "Sócio ou sócia": ["A lista é um catálogo de oportunidades, não uma recomendação: a regra separa processos novos contra empresas e deixa a triagem com você.",
                       "Para saber se o robô está rodando, basta a linha \"Última atualização\" no alto da tela ou a aba oculta Log da planilha.",
                       "O uso dos contatos das empresas e dos nomes de sócios é decisão sua e do compliance; o ajuste \"Mostrar sócios e administradores\" desliga esses nomes.",
                       "Nada aqui usa inteligência artificial nem tem custo por uso: o robô lê fontes públicas e roda no seu computador."],
    "Advogado ou advogada": ["Clique na linha e a ficha abre: vara, rito, data do Diário, empresa, atividade, porte, capital social e contatos do cadastro público.",
                             "O valor da causa fica atrás do captcha do PJe: \"Abrir consulta no PJe\", cole o número, veja o valor e digite na ficha. Ele sai na planilha exportada.",
                             "Use o status (visto, em contato, descartado) para não repassar a mesma empresa duas vezes; o filtro \"Acima de\" segue o valor mínimo de Destaques e exclusões (Configurações).",
                             "Rito ordinário indica causa acima de 40 salários mínimos; sumaríssimo, até 40. É o primeiro corte de valor que o Diário permite."],
    "Estagiário ou estagiária": ["A rotina sugerida: de manhã, abrir a tela, conferir \"Última atualização\" e passar pela lista marcando o status de cada linha.",
                                 "Para as linhas com \"valor a conferir\", abrir a consulta no PJe, resolver o captcha e digitar o valor da causa na ficha.",
                                 "Cadastrar em Configurações → Destaques e exclusões as empresas que a equipe pedir para não aparecer (nome como está no Diário, ou CNPJ, e o motivo).",
                                 "Não é preciso mexer nas abas ocultas da planilha: elas são do suporte."],
    "Equipe administrativa": ["A planilha (LexSuiteONE - Trabalhista.xlsx, na pasta escolhida) é sua, para consultar. Os critérios (valor mínimo, clientes e empresas que não devem aparecer) se mudam em Configurações → Destaques e exclusões.",
                              "O RADAR lê sozinho nos dias e horários de Configurações (numa instalação nova, de segunda a sexta, às 20h e às 8h); se o computador estava desligado, a leitura acontece quando ele ligar.",
                              "Se a planilha estiver aberta e travada na hora de uma rodada, o robô grava na próxima. Nada se perde.",
                              "Avise o suporte quando a tela mostrar \"robô desligado\", \"precisa atualizar\" ou quando a lista vier vazia dois dias úteis seguidos."],
}



def totais_por_dia(banco, dias=90):
    """0.7.40: {data: {tribunal: novos}} dos últimos `dias` dias, das estatísticas já guardadas (não carrega processo por processo)."""
    import datetime as _dt
    desde = (_dt.date.today() - _dt.timedelta(days=dias - 1)).isoformat()
    saida = {}
    try:
        linhas = banco.estatisticas(desde=desde)
    except Exception:  # nosec B110 - sem estatísticas, o gráfico usa os processos carregados
        return {}
    for e in linhas:
        tr = (e.get("tribunal") or "").upper() or "—"
        dia = saida.setdefault(e["data"], {})
        dia[tr] = dia.get(tr, 0) + int(e.get("novas") or 0)
    return saida


def _publicacoes_pt(n):
    return "1 publicação lida" if n == 1 else f"{n or 0} publicações lidas"


def _processos_pt(n):
    """0.7.36: "1 processo novo" / "N processos novos" (o singular certo, fora da f-string)."""
    return "1 processo novo" if n == 1 else f"{n or 0} processos novos"


def _publicacoes_en(n):
    """0.7.37 (revisão da Operação): o inglês também no singular certo."""
    return "1 notice read" if n == 1 else f"{n or 0} notices read"


def _processos_en(n):
    return "1 new case" if n == 1 else f"{n or 0} new cases"

ETAPAS = ("diarios", "receita", "cnj", "historico", "gravacao")  # 0.7.57: as etapas de uma leitura, na ordem
FAIXAS = {"diarios": (5, 50), "receita": (50, 60), "cnj": (60, 80), "historico": (81, 92), "gravacao": (93, 98)}  # % da barra em cada etapa
# 0.7.58 (decisão 77): com a fila do CNJ depois da leitura, ela tem três etapas
FAIXAS_SEM_CNJ = {"diarios": (5, 68), "receita": (68, 88), "gravacao": (89, 98)}
ETAPA_DO_PLANO = {"diarios": "diarios", "receita": "receita", "cnj": "fontes", "historico": "fontes", "gravacao": "gravacao"}


def minutos_que_faltam(previsao, agora=None):
    """0.7.57: minutos até o fim previsto (arredondados para cima, ao menos 1); None sem previsão ou se ela já não vale."""
    agora = agora or dt.datetime.now()
    try:
        if agora > dt.datetime.fromisoformat(previsao["vale_ate"]):
            return None
        return max(1, -int(-(dt.datetime.fromisoformat(previsao["fim"]) - agora).total_seconds() // 60))
    except (TypeError, KeyError, ValueError):
        return None


class Estado:
    """O que a tela pergunta a cada 2 segundos enquanto o robô roda."""

    def __init__(self, eco=None, arquivo=None, origem="botão"):
        self.lock = threading.Lock()
        self.eco = eco  # janela preta: cada passo da leitura aparece também ali, com a hora
        self.arquivo, self.origem = arquivo, origem  # 0.7.14: andamento em arquivo, para a tela ver a leitura agendada
        self.atrasada = ""  # 0.7.15: o horário perdido ("08:00") quando a leitura agendada roda depois da hora

        self.rodando = False
        self.progresso = 0
        self._zerar_andamento()
        self.mensagens = []
        self.inicio = self.fim = None
        self.situacao = None
        self.erro = None
        self.erro_info = None  # 0.7.13: {causa, pt, en, detalhe}: a tela mostra o texto claro e esconde o técnico
        self.consulta = None  # 0.7.48: andamento da leitura pela consulta pública (cena 2 da faixa)
        self.manter_parada = False
        self.cnj_depois = False  # 0.7.58: o CNJ segue depois desta leitura, fora da barra dela

    def _faixas(self):
        return FAIXAS_SEM_CNJ if self.cnj_depois else FAIXAS

    def _zerar_andamento(self):
        """0.7.57: tribunais desta leitura, processos já gravados, etapa e tempo previsto."""
        self.tribunais, self.dias_leitura, self.dias_vistos = [], 1, {}
        self.gravados, self.etapa, self.etapa_desde, self.plano = 0, "", 0.0, None

    def arquivo_parar(self):
        return os.path.join(os.path.dirname(self.arquivo), "parar.json") if self.arquivo else ""

    def parar(self):
        """True se alguém pediu "Interromper" depois que esta leitura começou (vale para a tela e para a agendada)."""
        caminho = self.arquivo_parar()
        if not caminho or not self.rodando:
            return False
        try:
            with open(caminho, encoding="utf-8") as f:
                pedido = json.load(f)
            return self.manter_parada or str(pedido.get("quando") or "") >= str(self.inicio or "")
        except (OSError, ValueError, AttributeError):
            return False

    def aviso(self, msg):
        hora, texto = dt.datetime.now().strftime("%H:%M:%S"), str(msg).strip()
        with self.lock:
            self.mensagens.append({"hora": hora, "texto": texto})
            del self.mensagens[:-80]
            self._progredir(texto)
        self._eco(f"  {hora}  {texto}")
        self._gravar_andamento()

    def _gravar_andamento(self):
        """Grava saida/leitura.json (rodando, progresso, últimas mensagens, pid, origem, batida). Nunca derruba a leitura."""
        if not self.arquivo:
            return
        try:
            with self.lock:
                d = {"rodando": self.rodando, "progresso": self.progresso, "inicio": self.inicio, "fim": self.fim,
                     "mensagens": self.mensagens[-6:], "pid": os.getpid(), "origem": self.origem, "atrasada": self.atrasada,
                     "consulta": getattr(self, "consulta", None), "tribunais": self.tribunais, "gravados": self.gravados,
                     "etapa": self.etapa, "etapas": list(self._faixas()), "previsao": self._previsao(),
                     "batida": dt.datetime.now().isoformat(timespec="seconds")}
                if not self.rodando and self.fim:  # 0.7.56 (parte A): o resultado final, para a tela que abriu a leitura em processo à parte
                    d.update({"situacao": self.situacao, "erro": self.erro, "erro_info": self.erro_info})
            os.makedirs(os.path.dirname(self.arquivo), exist_ok=True)
            tmp = self.arquivo + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            for vez in range(6):  # 0.7.56 (Operação): no Windows, a troca falha enquanto a tela está com o arquivo aberto
                try:
                    os.replace(tmp, self.arquivo)
                    break
                except PermissionError:
                    if vez == 5:
                        raise
                    time.sleep(0.05)
        except (OSError, ValueError):
            pass

    def _progredir(self, texto):
        """Porcentagem estimada a partir dos passos que a leitura já informa. 0.7.57: todas as etapas entram na barra (antes ela
        parava em 60% ou 95% durante o CNJ e o histórico). Não é tempo: o tempo vem do plano (ver `definir_plano`)."""
        import re
        m = re.search(r"Radar: lista de distribuição de (.+?) \((?:últimos (\d+))?", texto)
        if m:
            self.tribunais = [x.strip() for x in m.group(1).split(",") if x.strip()]
            self.dias_leitura = max(1, int(m.group(2) or 1))
            self.dias_vistos, self.progresso, self.etapa = {}, 5, ""
            self._etapa("diarios")
            return
        m = re.search(r"([Cc]aderno) (\S+) (\S+)", texto)
        if m and m.group(2) in self.tribunais:
            sigla, vistos = m.group(2), self.dias_vistos.setdefault(m.group(2), set())
            vistos.add(m.group(3))
            feitos = len(vistos) - (0.5 if m.group(1) == "caderno" else 0)  # "Baixando o caderno…": está no meio deste dia
            fracao = (self.tribunais.index(sigla) + min(1, feitos / self.dias_leitura)) / len(self.tribunais)
            self._etapa("diarios", fracao)
            return
        m = re.search(r"Lendo pela consulta pública: (\S+) (\S+)", texto)  # 0.7.48, cena 2: andamento da consulta pública
        if m:
            self.consulta = {"tribunal": m.group(1), "dia": m.group(2), "vara": 0, "varas": 0, "lidas": 0, "total": 0, "fim": False}
            return
        m = re.search(r"Consulta pública (\S+) \S+: vara (\d+) de (\d+)", texto)
        if m and getattr(self, "consulta", None):
            self.consulta.update({"vara": int(m.group(2)), "varas": int(m.group(3))})
            return
        m = re.search(r"Consulta pública (\S+) \S+: (\d+) de (\d+) comunicações", texto)
        if m and getattr(self, "consulta", None):
            self.consulta.update({"lidas": int(m.group(2)), "total": int(m.group(3))})
            return
        if re.search(r"Consulta pública \S+ \S+: \d+ comunicações em", texto) and getattr(self, "consulta", None):
            self.consulta["fim"] = True
            return
        if texto.startswith("Consultando a Receita"):
            self._etapa("receita")
            return
        m = re.search(r"Processos gravados: (\d+)", texto)
        if m:
            self.gravados = int(m.group(1))
            self._etapa("receita", 1)
            return
        for padrao, etapa in ((r"Receita: (\d+) de (\d+)", "receita"), (r"Consultando o CNJ: (\d+) de (\d+)", "cnj"),
                              (r"Histórico do Diário: (\d+) de até (\d+)", "historico")):
            m = re.search(padrao, texto)
            if m and int(m.group(2)):
                self._etapa(etapa, min(1, int(m.group(1)) / int(m.group(2))))
                return
        if texto.startswith("Limpando os dados"):
            self._etapa("gravacao")
        elif "publicações lidas" in texto or "Nada novo" in texto or "Planilha" in texto or "planilha" in texto:
            self._etapa("gravacao", 0.4)

    def _etapa(self, nome, fracao=0.0):
        """0.7.57: entra na etapa `nome` (nunca volta para uma anterior) e anda a barra dentro da faixa dela."""
        if ETAPAS.index(nome) < (ETAPAS.index(self.etapa) if self.etapa else 0):
            return
        if nome != self.etapa:
            if ETAPA_DO_PLANO[nome] != ETAPA_DO_PLANO.get(self.etapa):
                self.etapa_desde = time.monotonic()
            self.etapa = nome
        de, ate = self._faixas().get(nome) or FAIXAS[nome]
        self.progresso = max(self.progresso, de + int((ate - de) * fracao))

    def definir_plano(self, plano):
        """0.7.57: segundos previstos de cada etapa, pelas leituras anteriores deste computador (`radar.estimar_tempo`)."""
        with self.lock:
            self.plano = dict(plano)
        self._gravar_andamento()

    def _previsao(self):
        """0.7.57: {fim, vale_ate}: a hora prevista do fim e até quando essa previsão vale; None sem plano. Se a etapa passar
        muito do previsto, a previsão deixa de valer e a tela não mostra tempo."""
        if not self.rodando or not self.plano or not self.etapa:
            return None
        atual = ETAPA_DO_PLANO[self.etapa]
        ordem = ["diarios", "receita", "fontes", "gravacao"]
        nesta = self.plano[atual]
        resta = nesta - (time.monotonic() - self.etapa_desde)
        depois = sum(self.plano[k] for k in ordem[ordem.index(atual) + 1:])
        agora = dt.datetime.now()
        return {"fim": (agora + dt.timedelta(seconds=resta + depois)).isoformat(timespec="seconds"),
                "vale_ate": (agora + dt.timedelta(seconds=resta + max(30, nesta / 4))).isoformat(timespec="seconds")}

    def _eco(self, linha):
        if self.eco:
            try:
                self.eco(linha)
            except (OSError, ValueError, UnicodeError):  # a janela preta nunca derruba a leitura
                pass

    def como_dict(self):
        with self.lock:
            return {"rodando": self.rodando, "progresso": min(99, self.progresso) if self.rodando else (100 if self.fim else 0),
                    "mensagens": list(self.mensagens[-15:]), "inicio": self.inicio,
                    "fim": self.fim, "situacao": self.situacao, "erro": self.erro, "erro_info": self.erro_info,
                    "origem": self.origem, "atrasada": self.atrasada, "parando": self.parar() if self.rodando else False,
                    "consulta": dict(self.consulta) if self.rodando and getattr(self, "consulta", None) else None,
                    "tribunais": list(self.tribunais), "gravados": self.gravados, "etapa": self.etapa, "etapas": list(self._faixas()),
                    "faltam_min": minutos_que_faltam(self._previsao())}

    def comecar(self, manter_parada=False):
        """`manter_parada` (0.7.56, Operação): na leitura aberta pela tela, quem limpa o pedido antigo é a tela, antes de abrir o
        processo; o "Interromper" clicado nos primeiros segundos continua valendo."""
        with self.lock:
            if self.rodando:
                return False
            self.rodando, self.mensagens, self.erro, self.erro_info = True, [], None, None
            self.manter_parada = bool(manter_parada)
            self.progresso = 1
            self._zerar_andamento()
            self.consulta = None
            self.inicio, self.fim = dt.datetime.now().isoformat(timespec="seconds"), None
        try:  # um pedido de parada antigo não vale para esta leitura
            if not manter_parada and self.arquivo_parar() and os.path.exists(self.arquivo_parar()):
                os.remove(self.arquivo_parar())
        except OSError:
            pass
        self._eco("")
        self._eco(f"  ===== Leitura começou às {dt.datetime.now():%H:%M} =====")
        self._gravar_andamento()
        return True

    def resultado_externo(self, d):
        """0.7.56 (parte A): a leitura do botão rodou em processo à parte; a tela mostra o resultado dela como se fosse daqui
        (sem regravar o arquivo de andamento, que é do processo da leitura)."""
        with self.lock:
            self.rodando = False
            self.inicio, self.fim = d.get("inicio") or self.inicio, d.get("fim") or dt.datetime.now().isoformat(timespec="seconds")
            self.situacao = d.get("situacao") or self.situacao
            self.erro, self.erro_info = d.get("erro"), d.get("erro_info")
            self.mensagens = list(d.get("mensagens") or self.mensagens)[-80:]
            self.progresso = 100

    def terminar(self, situacao=None, erro=None, info=None):
        with self.lock:
            self.rodando = False
            self.fim = dt.datetime.now().isoformat(timespec="seconds")
            if situacao:
                self.situacao = situacao
            self.erro = erro
            self.erro_info = info
        self._gravar_andamento()
        fim = f"  ===== Leitura terminou às {dt.datetime.now():%H:%M}"
        interrompida = (info or {}).get("causa") == "interrompida"
        self._eco(fim + (": interrompida a pedido =====" if interrompida else (f" com erro: {erro} =====" if erro else (f": {situacao.get('pt', '')} =====" if situacao else " ====="))))


def processo_vivo(pid):
    """True se o processo existe. No Windows usa OpenProcess (os.kill no Windows ENCERRARIA o processo)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False
            codigo = ctypes.c_ulong()
            k.GetExitCodeProcess(h, ctypes.byref(codigo))
            k.CloseHandle(h)
            return codigo.value == 259  # STILL_ACTIVE
        except Exception:  # noqa: BLE001 - na dúvida, considera vivo e deixa a batida decidir
            return True
    try:
        os.kill(pid, 0)  # nosec - sinal 0 só confere se existe (fora do Windows)
        return True
    except PermissionError:  # existe, mas é de outro usuário
        return True
    except OSError:
        return False


# --- 0.7.33: chamados pelo AssistONE (desenho da Arquitetura, seção 2) -----------------------------------------------
# Decisão do dono (12/Nov): o chamado fica implementado, mas ESCONDIDO na 0.7.33 (o escritório não abre chamado).
# Uma chave só: desligada, a tela não mostra o chamado, as rotas recusam e a fila não é enviada.
CHAMADO_LIGADO = False
_TRAVA_CHAMADOS = threading.Lock()
MOTIVOS_CHAMADO = {
    "limite": ("Limite de chamados de hoje atingido (5 por computador). Tente amanhã ou escreva para judicial@solverone.com.br.",
               "Today's ticket limit was reached (5 per computer). Try tomorrow or write to judicial@solverone.com.br."),
    "codigo_invalido": ("Para abrir um chamado, o código de cliente precisa estar conferido (Configurações → Licença e termos).",
                        "To open a ticket, the client code must be confirmed (Settings → Licence and terms)."),
    "desativado": ("A licença está desativada. Escreva para judicial@solverone.com.br.", "The licence is deactivated. Write to judicial@solverone.com.br."),
    "dados_invalidos": ("Pedido incompleto: escolha o assunto e escreva a mensagem.", "Incomplete request: choose the subject and write the message."),
}
MOTIVOS_CHAMADO["codigo_desconhecido"] = MOTIVOS_CHAMADO["codigo_invalido"]


def _lista_json(arq):
    try:
        with open(arq, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _gravar_lista_json(arq, lista):
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    tmp = arq + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(lista[-200:], f, ensure_ascii=False, indent=1)
    os.replace(tmp, arq)


def guardar_chamado(pasta, dados, numero):
    """Meus chamados: número, data, assunto e o começo do texto, só neste computador (saida/chamados.json)."""
    arq = os.path.join(pasta, "saida", "chamados.json")
    lista = _lista_json(arq)
    lista.append({"numero": numero, "quando": dt.datetime.now().astimezone().isoformat(timespec="minutes"),
                  "categoria": dados.get("categoria", ""), "resumo": str(dados.get("texto", ""))[:80]})
    _gravar_lista_json(arq, lista)


def enviar_pendentes(pasta, cfg, enviar=None):
    """Chamados que ficaram sem internet saem quando houver conexão, com o mesmo cliente_id (nunca duplicam).
    Devolve quantos ainda faltam."""
    arq = os.path.join(pasta, "saida", "chamados-pendentes.json")
    with _TRAVA_CHAMADOS:
        fila = _lista_json(arq)
        if not fila:
            return 0
        resto = []
        for i, dados in enumerate(fila):
            r = (enviar or conta.enviar_chamado)(cfg, VERSAO, dados)
            if r.get("ok"):
                guardar_chamado(pasta, dados, r.get("numero"))
            elif r.get("sem_internet"):
                resto = fila[i:]
                break
            # recusado (limite, licença): sai da fila; a pessoa vê o motivo ao abrir outro chamado
        _gravar_lista_json(arq, resto)
        return len(resto)


# 0.7.56 (parte A): quanto a tela espera o processo da leitura começar antes de ler do jeito de antes. Só conta quando o processo
# fica vivo sem dar notícia (se ele sai, a tela sabe na hora); 5 s era pouco num computador lento com antivírus (Operação)
ESPERA_PROCESSO_S = 20.0
SAIDA_OUTRA_LEITURA = 75  # o processo aberto pela tela saiu sem ler porque já havia outra leitura (a agendada)


def _pode_processo():
    """0.7.56 (parte A): leitura em processo à parte só no programa; nos testes automáticos, só quando o teste pede."""
    import sys as _sys
    return not ("unittest" in _sys.modules and not os.environ.get("LEXSUITE_PROCESSO_NOS_TESTES"))


def _leitura_ativa(servidor):
    """0.7.56 (revisão): `Servidor.leitura_ativa()`; para objetos sem o método (testes antigos), o jeito de antes."""
    f = getattr(servidor, "leitura_ativa", None)
    if callable(f):
        return f()
    return bool(getattr(servidor, "estado", None) and servidor.estado.rodando) or bool(leitura_em_outro_processo(getattr(servidor, "arquivo_andamento", "")))


def _matar(proc):
    try:
        proc.kill()
    except OSError:
        pass


class _NaoAbriu:
    """0.7.56: ocupa o lugar do processo que o computador não deixou abrir, até a leitura começar aqui (sem segundo clique no meio)."""
    pid, returncode = 0, None


class _SemBatida:
    """0.7.56: o processo da leitura está pendurado? Conta as esperas seguidas (de `passo_s`) em que a batida do arquivo de
    andamento não mudou; não usa o relógio: um computador que dormiu horas acorda com a batida velha e a leitura viva."""

    def __init__(self, arquivo, pid, limite_s=45 * 60, passo_s=30):
        self.arquivo, self.pid, self.limite, self.ultima, self.esperas = arquivo, pid, limite_s // passo_s, None, 0

    def passou_do_limite(self):
        batida = _andamento_do(self.arquivo, self.pid).get("batida")
        self.esperas = self.esperas + 1 if batida == self.ultima else 1
        self.ultima = batida
        return self.esperas >= self.limite


def _andamento_do(arquivo, pid):
    """O conteúdo de saida/leitura.json se foi escrito pelo processo `pid`; {} se não."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) and int(d.get("pid") or 0) == int(pid or -1) else {}


def leitura_em_outro_processo(arquivo, minutos=45):
    """A leitura que está rodando em OUTRO processo (a agendada pelo Windows, por exemplo), ou None."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not d.get("rodando") or int(d.get("pid") or 0) == os.getpid():
        return None
    try:
        batida = dt.datetime.fromisoformat(str(d.get("batida")))
    except ValueError:
        return None
    if (dt.datetime.now() - batida).total_seconds() > minutos * 60 or not processo_vivo(d.get("pid")):
        return None
    return d


def _trocar_arquivo(novo, arquivo):
    """`os.replace` com insistência curta: no Windows ele falha se outro processo está lendo o arquivo naquele instante."""
    for falta in (4, 3, 2, 1, 0):
        try:
            return os.replace(novo, arquivo)
        except OSError:
            if not falta:
                raise
            time.sleep(0.05)


def gravar_andamento_estatisticas(arquivo, d, pid=None):
    """0.7.57: andamento da busca de estatísticas em processo à parte (saida/estatisticas.json), lido pela tela."""
    try:
        os.makedirs(os.path.dirname(arquivo), exist_ok=True)
        with open(arquivo + ".tmp", "w", encoding="utf-8") as f:
            json.dump(dict(d, pid=pid or os.getpid(), batida=dt.datetime.now().isoformat(timespec="seconds")), f, ensure_ascii=False)
        _trocar_arquivo(arquivo + ".tmp", arquivo)
    except (OSError, ValueError):
        pass


def ler_estatisticas(caminho_db, cfg, parar, guardar):
    """Lê a fila inteira das estatísticas dos meses anteriores (em lotes, com a pausa entre Diários); Pausar para e guarda o resto.
    `guardar(dict)` recebe o andamento, o resultado e o erro. Usada na tela e no processo à parte (0.7.57)."""
    from . import historico as _hist
    try:
        por_vez = int((cfg.get("radar") or {}).get("estatisticas_por_vez") or _hist.POR_VEZ)
        r_ = _hist.processar_tudo(bd.Banco(caminho_db), aviso=print, parar=parar, lote=por_vez,
                                  andamento=lambda k, total, trib, data: guardar({"k": k, "total": total, "tribunal": trib, "data": data}))
        guardar({"ultimo": r_})
    except Exception as e:  # noqa: BLE001 - a tela mostra a mensagem certa, no idioma dela (4.1)
        causa_, msg = _hist._causa(e)
        if causa_ == "erro_do_programa":
            # 0.7.21 (revisão da 0.7.20): a tela recebe na hora um texto sem promessa; só depois de o aviso
            # técnico chegar à SolverONE o texto passa a dizer que ela foi avisada (sem internet, não diz)
            import traceback
            detalhe = traceback.format_exc()[-1800:]
            guardar({"erro": dict(_ERRO_HIST_NEUTRO), "rodando": False})
            if conta.registrar_erro(cfg, VERSAO, "estatisticas antigas", detalhe):
                guardar({"erro": msg})
        else:
            guardar({"erro": msg})
    finally:
        guardar({"rodando": False})


def processo_estatisticas(pasta, cfg, pai=None):
    """0.7.57: a busca de estatísticas em processo à parte (`lexsuite_robo.py estatisticas`). Para quando a tela pede (Pausar) ou
    quando o programa que a abriu deixa de existir; o que falta fica na fila, no banco."""
    arquivo, pedido = (os.path.join(pasta, "saida", x) for x in ("estatisticas.json", "parar-estatisticas.json"))
    d = {"rodando": True, "k": 0, "total": 0, "tribunal": "", "data": ""}

    def guardar(novo):
        d.update(novo)
        gravar_andamento_estatisticas(arquivo, d)
    guardar({})
    ler_estatisticas(os.path.join(pasta, "lexsuite.db"), cfg, lambda: os.path.exists(pedido) or bool(pai and not processo_vivo(pai)), guardar)
    guardar({"fim": dt.datetime.now().isoformat(timespec="seconds")})


# --- 0.7.58 (decisão 77 do dono): a etapa do CNJ e do histórico do Diário, depois da leitura ---
ESPERA_FONTES_S = 40.0  # quanto Atualizar e Limpar esperam a etapa ceder a vez (o pedido em andamento leva até 30 s)


def _arquivos_fontes(pasta):
    return os.path.join(pasta, "saida", "fontes.json"), os.path.join(pasta, "saida", "parar-fontes.json")


def etapa_fontes(pasta):
    """O andamento da etapa do CNJ (saida/fontes.json), deste processo ou de outro; `rodando` só se quem escreveu está vivo e deu
    notícia nos últimos 5 minutos."""
    try:
        with open(_arquivos_fontes(pasta)[0], encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return {}
        parada = (dt.datetime.now() - dt.datetime.fromisoformat(str(d.get("batida")))).total_seconds() > 300
    except (OSError, ValueError):
        return {}
    d["rodando"] = bool(d.get("rodando")) and not parada and processo_vivo(d.get("pid"))
    return d


def etapa_fontes_aqui(pasta):
    """A etapa anda neste programa (a leitura foi feita na própria tela)? Fechar a janela cortaria a etapa."""
    d = etapa_fontes(pasta)
    return bool(d.get("rodando")) and int(d.get("pid") or 0) == os.getpid()


def parar_fontes(pasta, ceder):
    """Pede à etapa do CNJ que pare antes do próximo pedido. `ceder`: outra tarefa precisa da vez (ela não grava a planilha);
    senão é o Interromper (grava a planilha com o que já veio)."""
    arq = _arquivos_fontes(pasta)[1]
    try:
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        with open(arq + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"quando": dt.datetime.now().isoformat(), "ceder": bool(ceder)}, f)
        _trocar_arquivo(arq + ".tmp", arq)
    except OSError:
        pass


def _pedido_de_parar(pasta, desde):
    """O pedido feito de `desde` para cá, ou None."""
    try:
        with open(_arquivos_fontes(pasta)[1], encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and str(d.get("quando") or "") >= str(desde or "") else None
    except (OSError, ValueError):
        return None


def esperar_fontes(pasta, limite_s=None):
    """Pede a vez e espera a etapa parar. Devolve False se ela ainda anda depois do limite."""
    fim = time.monotonic() + (ESPERA_FONTES_S if limite_s is None else limite_s)
    parar_fontes(pasta, ceder=True)
    while etapa_fontes(pasta).get("rodando"):
        if time.monotonic() >= fim:
            return False
        time.sleep(0.2)
    return True


def completar_depois(pasta, cfg, banco, aviso=print, desde=None, situacao=None, consultar=None, historico=None):
    """A etapa do CNJ e, no fim, as linhas prontas da Lista (0.7.60). Devolve True se cedeu a vez a outra tarefa. Nunca levanta."""
    inicio = desde or dt.datetime.now().isoformat()
    cedeu = _completar_com_cnj(pasta, cfg, banco, aviso, inicio, situacao, consultar, historico)
    if not cedeu:
        try:
            radar.preparar_linhas(cfg, banco, parar=lambda: bool(_pedido_de_parar(pasta, inicio)))
        except Exception as e:  # noqa: BLE001 - só adianta trabalho: sem isto, a primeira abertura monta
            banco.con.rollback()  # disco cheio no meio: a gravação não fica aberta
            aviso(f"  Lista: a preparação ficou para a próxima abertura ({e.__class__.__name__}).")
    return cedeu


def _completar_com_cnj(pasta, cfg, banco, aviso=print, desde=None, situacao=None, consultar=None, historico=None):
    """A leitura já terminou e a tela está livre: completa os processos com o CNJ e o histórico do Diário, com o andamento em
    saida/fontes.json, e no fim grava a planilha de novo com o que veio. Para no Interromper e cede a vez a outra tarefa (o que falta
    fica na fila). `desde`: a hora em que a leitura terminou. Devolve True se cedeu a vez. Nunca levanta."""
    r = cfg.get("radar") or {}
    regras = radar.regras_da_fila(r) if r.get("fontes_publicas", True) else None
    if not regras:
        return False
    inicio = desde or dt.datetime.now().isoformat()
    d, arquivo, pedido = {"rodando": True, "etapa": "cnj", "feitos": 0, "total": 0, "inicio": inicio, "completados": 0}, _arquivos_fontes(pasta)[0], {}

    def guardar(**novo):
        d.update(novo)
        gravar_andamento_estatisticas(arquivo, d)

    def parar():
        pedido.update(_pedido_de_parar(pasta, inicio) or {})
        return bool(pedido)
    if parar():  # pediram a vez entre o fim da leitura e agora: nem monta a fila
        return bool(pedido.get("ceder"))
    try:
        guardar()
        est = radar.completar_fontes(banco, dt.datetime.now(), aviso=aviso, parar=parar, regras=regras, consultar=consultar, historico=historico,
                                     andamento=lambda etapa, feitos, total: guardar(etapa=etapa, feitos=feitos, total=total))
        guardar(completados=est.get("cnj_ok", 0) + est.get("hist_achados", 0))
        if est.get("fora_classe"):  # o que saiu da Lista pela classe também sai dos totais
            banco.atualizar_estatisticas()
            banco.atualizar_estatisticas_leves(radar.setor_do_lead)
        if d["completados"] and not (parar() and pedido.get("ceder")):
            guardar(etapa="gravacao")
            pagina = radar.gravar_saida(cfg, banco, os.path.join(pasta, "saida", "radar"), dt.datetime.now(), situacao, aviso, VERSAO)
            if compartilhar.pasta_base(cfg) and (cfg.get("compartilhar") or {}).get("planilha", True):
                guardar(planilha_pendente=not radar.gravar_planilha(cfg, pagina, banco, VERSAO, pasta, aviso))
    except Exception as e:  # noqa: BLE001 - as fontes extras nunca derrubam nada: a próxima leitura continua a fila
        aviso(f"  Fontes públicas: não completei agora ({e.__class__.__name__}); a próxima leitura tenta de novo.")
    finally:
        guardar(rodando=False, fim=dt.datetime.now().isoformat(timespec="seconds"))
    return bool(pedido.get("ceder"))


def processo_limpeza(pasta, cfg):
    """0.7.58: "Limpar o banco agora" em processo à parte (`lexsuite_robo.py limpeza`): é onde compactar pode ocupar o banco sem
    prender um pedido da tela."""
    arquivo = os.path.join(pasta, "saida", "limpeza.json")
    gravar_andamento_estatisticas(arquivo, {"rodando": True})
    try:
        banco = bd.Banco(os.path.join(pasta, "lexsuite.db"))
        try:
            r = radar.limpar_banco(banco, cfg.get("radar") or {}, "Limpar agora", compactar=True)
        finally:
            banco.con.close()
    except Exception as e:  # noqa: BLE001 - a tela mostra que não deu
        r = {"erro": e.__class__.__name__}
    gravar_andamento_estatisticas(arquivo, {"rodando": False, "resultado": r})


def esperar_limpeza(pasta, limite_s=900):
    """0.7.58: a leitura agendada não começa no meio de um "Limpar o banco agora" (compactar ocupa o banco)."""
    fim, arquivo = time.monotonic() + limite_s, os.path.join(pasta, "saida", "limpeza.json")
    while os.path.exists(arquivo) and leitura_em_outro_processo(arquivo, minutos=30) and time.monotonic() < fim:
        time.sleep(2)


REGISTRO_LEITURA_MAX = 1_000_000  # 0.7.58: bytes de cada saida/leitura.log (fica o atual e o anterior)


def _registro_leitura(pasta):
    """0.7.58: arquivo que recebe o erro técnico do processo da leitura (antes ia para o nada); None se não der para abrir."""
    arq = os.path.join(pasta, "saida", "leitura.log")
    try:
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        if os.path.exists(arq) and os.path.getsize(arq) > REGISTRO_LEITURA_MAX:
            os.replace(arq, arq + ".1")
    except OSError:  # outro processo está com ele aberto (Windows): troca na próxima
        pass
    try:
        return open(arq, "ab")
    except OSError:
        return None


FILA_HORAS = 12  # 0.7.57: quanto vale um pedido que ficou na fila


def conferir_fila(s):
    """0.7.57: com o programa livre, começa o que ficou na fila, um por vez: primeiro a leitura, depois as estatísticas."""
    limite = (dt.datetime.now() - dt.timedelta(hours=FILA_HORAS)).isoformat(timespec="seconds")
    with s.fila_trava:
        for k in [k for k, p in s.fila.items() if p["quando"] < limite]:
            s.fila.pop(k)
        if not s.fila or s.leitura_ativa() or s.hist.get("rodando") or getattr(s, "limpando", False):  # 0.7.58: nem durante a limpeza
            return
        item = "leitura" if "leitura" in s.fila else "estatisticas"
        pedido = s.fila[item]
    if s.rodar() if item == "leitura" else s.buscar_estatisticas():
        with s.fila_trava:
            if s.fila.get(item) is pedido:  # um pedido novo, feito neste instante, continua na fila
                s.fila.pop(item)


def vigiar_fila(s, passo_s=3):
    while True:
        time.sleep(passo_s)
        try:
            conferir_fila(s)
        except Exception:  # noqa: BLE001 - tenta de novo no próximo passo
            pass


_TRAVA_REGRAS = radar.TRAVA_REGRAVAR  # revisão da 0.7.29: a mesma trava de toda regravação da planilha (RLock)


class Servidor(ThreadingHTTPServer):
    def handle_error(self, request, client_address):  # 0.7.50: conexão fechada pela tela não vira rastro assustador no registro
        import sys as _sys
        if isinstance(_sys.exc_info()[1], (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, endereco, pasta):
        super().__init__(endereco, Tratador)
        self.pasta = pasta
        self.arquivo_andamento = os.path.join(pasta, "saida", "leitura.json")
        self.estado = Estado(eco=print, arquivo=self.arquivo_andamento, origem="botão")
        self.versao_cache = None
        self.caminho_config = os.path.join(pasta, "config.json")
        self.caminho_db = os.path.join(pasta, "lexsuite.db")
        self.modelo = os.path.join(pasta, "radar_modelo.html")
        self.hist = {}  # 0.7.18: andamento das estatísticas dos meses anteriores
        self.cnj = None  # 0.7.44 (dono): a conferência automática do CNJ ({"situacao": "fora"|"voltou", "testado", ...})
        self.cnj_solverone = None  # 0.7.47: o que o observador da SolverONE vê ({fora, total, desde, pt, en}) ou None
        self.sinais = {}  # 0.7.47: sinais de bloqueio do antivírus nesta abertura (a tela mostra com o link dos passos)
        self._ultima_cache = None  # 0.7.19: (data do arquivo do banco, última leitura) para a tela
        self.hist_trava = threading.Lock()
        self.medidas = {}  # {(dias, visão): quando medir de novo}
        self.arquivo_estatisticas = os.path.join(pasta, "saida", "estatisticas.json")  # 0.7.57: a busca em processo à parte
        self.arquivo_fontes = _arquivos_fontes(pasta)[0]  # 0.7.58: a etapa do CNJ, depois da leitura
        self.arquivo_limpeza = os.path.join(pasta, "saida", "limpeza.json")  # 0.7.58: "Limpar o banco agora" em processo à parte
        self._contagem = None  # 0.7.58: a contagem do Armazenamento, até uma leitura ou limpeza mudar
        self.arquivo_parar_estatisticas = os.path.join(pasta, "saida", "parar-estatisticas.json")
        self.fila, self.fila_trava = {}, threading.Lock()  # 0.7.57: uma leitura e uma busca de estatísticas que esperam a leitura de agora
        self._fixo, self.fixo_versao, self._fixo_trava = None, 0, threading.Lock()  # 0.7.56 (parte D): o que não depende do período
        self.processo_leitura = None  # 0.7.56 (parte A): a leitura do botão em processo à parte
        import time as _t
        self.ultimo_pedido = _t.monotonic()  # 0.7.16: a janela preta fecha sozinha quando a tela some (ver vigiar_tela)

    def config(self):
        return config.carregar(self.caminho_config, aviso=lambda *_: None)

    def leitura_ativa(self):
        """0.7.56 (revisão): há leitura andando, desta tela, do processo à parte aberto por ela (desde o clique) ou agendada?"""
        return bool(self.estado.rodando or self.processo_leitura is not None or leitura_em_outro_processo(self.arquivo_andamento))

    def enfileirar(self, item):
        """0.7.57 (dono): "Ler em seguida" e "Buscar estatísticas" durante uma leitura: começa quando ela terminar (ver `conferir_fila`)."""
        with self.fila_trava:
            self.fila[item] = {"quando": dt.datetime.now().isoformat(timespec="seconds"),
                               "tribunais": tribunais.validar(self.config()["radar"].get("tribunais"))}

    def tirar_da_fila(self, item=None):
        """Tira um item da fila, ou todos (interromper a leitura cancela a fila)."""
        with self.fila_trava:
            for k in [item] if item else list(self.fila):
                self.fila.pop(k, None)

    def invalidar_fixo(self):
        """0.7.56 (parte D): algo mudou (Configuração, limpeza, leitura, estatísticas, junção): a parte fixa é refeita."""
        with self._fixo_trava:
            self.fixo_versao += 1

    def _chave_fixa(self):
        """Muda quando algo gravado muda: Configuração, leitura (daqui ou de outro processo), estatísticas, limpeza."""
        fora = {}
        try:
            with open(self.arquivo_andamento, encoding="utf-8") as f_:
                fora = json.load(f_)
        except (OSError, ValueError):
            pass
        fora = fora if isinstance(fora, dict) else {}
        return (self.fixo_versao, self.estado.fim, fora.get("inicio"), fora.get("fim"), bool(fora.get("rodando")),
                bool(self.hist.get("rodando")), bool(getattr(self, "limpando", False)))

    def contagem(self, cfg, banco):
        """0.7.58: quantos processos há e desde quando, com o retrato do armazenamento. Varre a tabela inteira, então só é feita quando a
        pessoa abre o Armazenamento ou o Arquivo, e fica guardada até algo mudar."""
        chave = self._chave_fixa()
        with self._fixo_trava:
            if self._contagem and self._contagem[0] == chave:
                return self._contagem[1]
        esp = banco.espaco()
        d = {"espaco": esp, "armazenamento": _armazenamento(self, cfg, banco, esp)}
        with self._fixo_trava:
            self._contagem = (chave, d)
        return d

    def parte_fixa(self, cfg, banco):
        """0.7.56 (parte D): o que o /dados manda e não depende do período (armazenamento, tamanho do banco, sazonalidade, totais
        de 90 dias, última tentativa, Agendador do Windows), guardado 5 minutos ou até mudar. Chave `radar.dados_fixos_guardados`
        (ligada por padrão) para o suporte desligar."""
        import time as _tm
        chave = self._chave_fixa()
        guardar = (cfg.get("radar") or {}).get("dados_fixos_guardados", True) is not False
        with self._fixo_trava:
            if guardar and self._fixo and self._fixo[0] == chave and _tm.monotonic() - self._fixo[1] < 300:
                return self._fixo[2]
        fixo = _montar_parte_fixa(self, cfg, banco)
        with self._fixo_trava:
            self._fixo = (chave, _tm.monotonic(), fixo)
        return fixo

    def computador(self):
        """0.7.47: antivírus e firewall deste computador (lidos uma vez por dia)."""
        from . import computador
        return computador.guardado(self.pasta)  # quem lê do Windows é a thread "ler-computador" (a tela nunca espera)

    def antivirus_nome(self):
        from . import computador
        return computador.principal(self.computador())

    def estado_cnj_solverone(self):
        """0.7.47: a SolverONE também vê o CNJ fora? Guarda em `self.cnj_solverone` (a tela mostra a linha). Nunca trava."""
        try:
            self.cnj_solverone = conta.estado_cnj(self.config(), VERSAO)
        except Exception:  # noqa: BLE001
            self.cnj_solverone = None
        return self.cnj_solverone

    def estado_atual(self):
        """O estado desta tela; se ela não está lendo, mas há leitura agendada (ou outra janela) rodando agora noutro
        processo, mostra essa leitura (a tela exibe a barra e desliga "Ler o Diário agora")."""
        d = self.estado.como_dict()
        if not d["rodando"] and self.processo_leitura is not None and not leitura_em_outro_processo(self.arquivo_andamento):
            d.update({"rodando": True, "externa": False, "origem": "botão", "progresso": 1,
                      "parando": os.path.exists(os.path.join(os.path.dirname(self.arquivo_andamento), "parar.json")), "inicio": getattr(self.estado, "inicio_externo", None),
                      "mensagens": [{"hora": dt.datetime.now().strftime("%H:%M:%S"), "texto": "Começando a leitura… / Starting the reading…"}]})
        if not d["rodando"]:
            fora = leitura_em_outro_processo(self.arquivo_andamento)
            if fora:
                # 0.7.56 (Operação, B1): "externa" = "Leitura automática em andamento": nem a que esta tela abriu, nem a do botão de outra janela
                minha = self.processo_leitura is not None and int(fora.get("pid") or 0) == int(getattr(self.processo_leitura, "pid", 0) or 0)
                d.update({"rodando": True, "externa": not minha and fora.get("origem") != "botão", "origem": fora.get("origem", ""), "inicio": fora.get("inicio"),
                          "atrasada": fora.get("atrasada", ""), "parando": os.path.exists(os.path.join(os.path.dirname(self.arquivo_andamento), "parar.json")),
                          "progresso": min(99, int(fora.get("progresso") or 1)), "mensagens": fora.get("mensagens") or [],
                          "consulta": fora.get("consulta") if isinstance(fora.get("consulta"), dict) else None,
                          "tribunais": fora.get("tribunais") or [], "gravados": int(fora.get("gravados") or 0),
                          "etapa": fora.get("etapa") or "", "etapas": fora.get("etapas") or list(ETAPAS), "faltam_min": minutos_que_faltam(fora.get("previsao"))})
        ft = etapa_fontes(self.pasta)  # 0.7.58: a etapa do CNJ: só o andamento, com a tela e o "Ler agora" livres
        if ft:
            d["fontes"] = {k: ft.get(k) for k in ("rodando", "etapa", "feitos", "total", "completados", "inicio", "fim")}
            d["fontes"]["parando"] = bool(ft["rodando"] and _pedido_de_parar(self.pasta, ft.get("inicio")))
        fila = dict(self.fila)
        if fila:
            if "leitura" in fila:  # a leitura da fila usa a configuração da hora em que começar
                fila["leitura"] = dict(fila["leitura"], tribunais=tribunais.validar(self.config()["radar"].get("tribunais")))
            d["fila"] = fila
        if bd.PREPARANDO:
            d["preparando"] = True  # 0.7.56: 1ª abertura (cópia e índices); a tela de abertura diz "Preparando o banco…"
        if self.cnj:
            d["cnj"] = dict(self.cnj)
        if self.cnj_solverone:
            d["cnj_solverone"] = dict(self.cnj_solverone)
        if self.sinais:
            d["sinais"] = list(self.sinais.values())
        if not d["rodando"] and not d.get("situacao") and not d.get("erro"):
            ult = self.ultima_do_banco()
            if ult:
                d["situacao"] = ult
        return d

    def ultima_do_banco(self):
        """0.7.19: depois de reiniciar (atualização), a última leitura vem do banco, não "Ainda não leu". Consulta só
        leitura, guardada até o banco mudar (a tela pergunta o estado a cada poucos segundos)."""
        import pathlib
        import sqlite3
        try:
            marca_ = os.path.getmtime(self.caminho_db)
        except OSError:
            return None
        if self._ultima_cache and self._ultima_cache[0] == marca_:
            return self._ultima_cache[1]
        sql = "SELECT quando, resumo FROM execucoes WHERE tipo = 'radar' ORDER BY quando DESC LIMIT 10"
        linhas = None
        # 1º só leitura pela URI (caminho com # ou ? vai codificado); 0.7.21: pasta em rede (\\servidor\...) não vira URI
        # que o SQLite aceite, então tenta o jeito comum (o arquivo já existe, nada é criado)
        for abrir in (lambda: sqlite3.connect(pathlib.Path(self.caminho_db).resolve().as_uri() + "?mode=ro", uri=True, timeout=1),
                      lambda: sqlite3.connect(self.caminho_db, timeout=1)):
            try:
                con = abrir()
                try:
                    linhas = con.execute(sql).fetchall()
                finally:
                    con.close()
                break
            except (sqlite3.Error, ValueError, OSError):
                continue
        if linhas is None:
            return None
        achou = None
        for quando, dados in linhas:
            try:
                e = json.loads(dados or "{}")
            except ValueError:
                continue
            if e.get("resultado") == "ok" or e.get("lidas"):
                achou = {"quando": quando or "", "pt": f"{_publicacoes_pt(e.get('lidas', 0))}; {_processos_pt(e.get('novas', 0))} contra empresas.",
                         "en": f"{_publicacoes_en(e.get('lidas', 0))}; {_processos_en(e.get('novas', 0))} against companies."}
                if e.get("nada_novo"):  # 0.7.36 (dono): leitura sem nada novo não parece falha (revisão 2: só quando a leitura marcou)
                    achou.update({"pt": "Nada novo: os Diários já publicados tinham sido lidos. O Diário de hoje entra na próxima leitura, quando estiver liberado.",
                                  "en": "Nothing new: the Court Journals already published had been read. Today's Court Journal comes in the next reading, once released."})
                break
        self._ultima_cache = (marca_, achou)
        return achou

    def planilha_depois(self, intervalo=120, limite_s=7200, primeira=5):
        """0.7.14: regrava a planilha em segundo plano; se ela estiver aberta (travada), tenta de novo a cada 2 minutos
        por até 2 horas e grava sozinho quando o Excel fechar. Uma tentativa por vez."""
        if getattr(self, "_planilha_tentando", False) or not compartilhar.pasta_base(self.config()):
            return False
        self._planilha_tentando = True

        def alvo():
            import time as _t
            inicio = _t.time()
            _t.sleep(primeira)
            try:
                while _t.time() - inicio < limite_s:
                    try:
                        if self.leitura_ativa():  # a leitura em andamento grava a planilha no fim (0.7.56: também a do processo à parte)
                            _t.sleep(intervalo)
                            continue
                        if radar.regravar_planilha(self.config(), bd.Banco(self.caminho_db), self.pasta, VERSAO, lambda *_: None):
                            if self.estado.situacao:
                                self.estado.situacao.pop("aviso_planilha", None)
                                self.estado.situacao["planilha_gravada_em"] = dt.datetime.now().isoformat(timespec="minutes")
                            return
                    except Exception:  # noqa: BLE001 - tenta de novo no próximo intervalo
                        pass
                    _t.sleep(intervalo)
            finally:
                self._planilha_tentando = False

        threading.Thread(target=alvo, daemon=True, name="planilha").start()
        return True

    def rodar(self, dias=None, origem="botão"):
        """Começa uma rodada. Devolve False se já há uma rodando (aqui, em processo à parte ou agendada).
        0.7.56 (desenho, parte A; pergunta 72 do dono): a leitura roda num processo à parte, com prioridade abaixo do normal,
        para a tela continuar livre; se o processo não começar em 20 s ou terminar sem resultado (antivírus), a leitura é feita
        do jeito de antes, aqui (sinal "processo_morto"). Chave `radar.leitura_em_processo` (ligada por padrão)."""
        if not _TRAVA_REGRAS.acquire(blocking=False):  # 0.7.29: não começa enquanto as regras estão sendo gravadas
            return False
        parar_fontes(self.pasta, ceder=True)  # 0.7.58: a etapa do CNJ da leitura anterior cede a vez; ela continua depois desta
        try:  # dentro da trava: o "Salvar regras" não pode passar entre a conferência e o começo da leitura
            if leitura_em_outro_processo(self.arquivo_andamento) or self.estado.rodando or self.processo_leitura is not None:
                return False
            if (self.config().get("radar") or {}).get("leitura_em_processo", True) is not False and _pode_processo():
                return self._rodar_em_processo(dias, origem)
            if not self.estado.comecar():
                return False
        finally:
            _TRAVA_REGRAS.release()
        self._rodar_aqui(dias, origem)
        return True

    def _abrir_processo(self, argumentos):
        """0.7.56: abre `lexsuite_robo.py <argumentos>` sem janela e com prioridade abaixo do normal. Levanta OSError se não abrir."""
        import sys as _sys
        cmd = [agendar.executavel_oculto(self.pasta) or _sys.executable, os.path.join(self.pasta, "lexsuite_robo.py")] + argumentos
        erros = _registro_leitura(self.pasta)
        opcoes = {"cwd": self.pasta, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": erros or subprocess.DEVNULL, "close_fds": True}
        if os.name == "nt":
            opcoes["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x4000)
        try:
            return subprocess.Popen(cmd, **opcoes)  # nosec B603 - lista fixa, sem shell
        finally:
            if erros:
                erros.close()  # o processo aberto tem a cópia dele

    def limpar_agora(self, r):
        """0.7.58: "Limpar o banco agora" (os prazos em `r`), em processo à parte, que também compacta. Se ele não abrir ou parar sem
        resultado, limpa aqui, sem compactar."""
        self.limpando, self.limpeza_resultado = True, None
        parar_fontes(self.pasta, ceder=True)
        threading.Thread(target=self._limpar_agora, args=(r,), daemon=True, name="limpeza").start()

    def _limpar_agora(self, r):
        res = None
        try:
            esperar_fontes(self.pasta)  # 0.7.58: compactar precisa do banco só para ela
            if (r.get("leitura_em_processo", True) is not False) and _pode_processo():
                res = self._limpeza_em_processo(r)
            if res is None:
                banco = bd.Banco(self.caminho_db)
                try:
                    res = radar.limpar_banco(banco, r, "Limpar agora")
                finally:
                    banco.con.close()
        except Exception as e:  # noqa: BLE001 - a tela mostra que não deu
            res = {"erro": e.__class__.__name__}
        finally:
            self.limpeza_resultado, self.limpando = res, False

    def _limpeza_em_processo(self, r):
        resumir, apagar = radar.prazos_limpeza(r)
        try:
            proc = self._abrir_processo(["limpeza", "--resumir", str(resumir), "--apagar", str(apagar)])
        except OSError:
            return None
        inicio = time.monotonic()
        while proc.poll() is None:
            if time.monotonic() - inicio > ESPERA_PROCESSO_S and not _andamento_do(self.arquivo_limpeza, proc.pid):
                _matar(proc)  # não começou (antivírus)
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        return _andamento_do(self.arquivo_limpeza, proc.pid).get("resultado")

    def buscar_estatisticas(self):
        """Começa a busca das estatísticas dos meses anteriores (a fila inteira). Devolve False se já há uma. 0.7.57: em processo à
        parte, como a leitura do Diário, para a tela continuar livre; se ele não começar ou parar sem resultado, busca aqui."""
        with self.hist_trava:
            # a busca de uma abertura anterior ainda termina o Diário em que estava: duas juntas contariam o mesmo dia duas vezes
            if self.hist.get("rodando") or leitura_em_outro_processo(self.arquivo_estatisticas):
                return False
            self.hist.clear()
            self.hist_n = getattr(self, "hist_n", 0) + 1  # 0.7.21: cada leitura tem número; a antiga não mexe na nova
            n = self.hist_n
            self.hist.update({"rodando": True, "k": 0, "total": 0, "tribunal": "", "data": "", "n": n})
        cfg = self.config()
        em_processo = (cfg.get("radar") or {}).get("leitura_em_processo", True) is not False and _pode_processo()
        alvo = self._estatisticas_em_processo if em_processo else self._estatisticas_aqui
        threading.Thread(target=alvo, args=(cfg, n), daemon=True, name="estatisticas-antigas").start()
        return True

    def _estatisticas_aqui(self, cfg, n):
        """A busca dentro do programa da tela (o jeito de até a 0.7.56; volta automática da 0.7.57)."""
        def guardar(d):  # esta busca ainda é a da tela? (um envio de erro lento não pode sujar a busca seguinte)
            with self.hist_trava:
                if self.hist.get("n") == n:
                    self.hist.update(d)
                    if d.get("rodando") is False:
                        self.hist.pop("parar", None)
        ler_estatisticas(self.caminho_db, cfg, lambda: bool(self.hist.get("n") == n and self.hist.get("parar")), guardar)

    def _estatisticas_em_processo(self, cfg, n):
        import time as _tm
        try:
            os.remove(self.arquivo_parar_estatisticas)
        except OSError:
            pass
        try:
            proc = self._abrir_processo(["estatisticas", "--pai", str(os.getpid())])
        except OSError:
            return self._estatisticas_aqui(cfg, n)
        t0, comecou, pendurado = _tm.monotonic(), False, _SemBatida(self.arquivo_estatisticas, proc.pid, passo_s=1)
        while proc.poll() is None:
            d = _andamento_do(self.arquivo_estatisticas, proc.pid)
            comecou = comecou or bool(d)
            if d.get("rodando"):
                with self.hist_trava:
                    self.hist.update({k: d.get(k) for k in ("k", "total", "tribunal", "data")})
            if (not comecou and _tm.monotonic() - t0 > ESPERA_PROCESSO_S) or (comecou and pendurado.passou_do_limite()):
                _matar(proc)
                break
            try:
                proc.wait(timeout=0.2 if not comecou else 1)
            except subprocess.TimeoutExpired:
                pass
        fim = _andamento_do(self.arquivo_estatisticas, proc.pid)
        if not fim.get("fim"):  # não começou ou parou sem resultado (antivírus): a fila está no banco, continua daqui
            return self._estatisticas_aqui(cfg, n)
        with self.hist_trava:
            self.hist.update({"ultimo": fim.get("ultimo") or {}, "erro": fim.get("erro") or "", "rodando": False})
            self.hist.pop("parar", None)

    def _rodar_em_processo(self, dias, origem):
        """0.7.56 (parte A): abre `lexsuite_robo.py radar --origem …` sem janela e acompanha; a tela mostra o andamento pelo
        arquivo saida/leitura.json, como já faz com a leitura agendada."""
        import time as _tm
        try:  # um pedido de parada antigo não vale para esta leitura
            os.remove(os.path.join(os.path.dirname(self.arquivo_andamento), "parar.json"))
        except OSError:
            pass
        try:
            proc = self._abrir_processo(["radar", "--origem", str(origem or "botão")] + (["--dias", str(int(dias))] if dias is not None else []))
        except OSError:
            # fora da trava das regras (o `rodar` está com ela): o sinal vai pela internet e não pode segurar o "Salvar regras"
            self.estado.inicio_externo = dt.datetime.now().isoformat(timespec="seconds")
            self.processo_leitura = _NaoAbriu()
            threading.Thread(target=self._volta_para_aqui, args=(dias, origem), daemon=True, name="radar-volta").start()
            return True
        self.processo_leitura = proc
        self.estado.inicio_externo = dt.datetime.now().isoformat(timespec="seconds")

        def acompanhar():
            comecou, travou, t0 = False, False, _tm.monotonic()
            try:
                while _tm.monotonic() - t0 < ESPERA_PROCESSO_S:
                    and_ = _andamento_do(self.arquivo_andamento, proc.pid)
                    if and_.get("rodando") or and_.get("fim"):  # começou (ou já terminou, se foi rápida)
                        comecou = True
                        break
                    if proc.poll() is not None:
                        break
                    _tm.sleep(0.2)
                if not comecou and proc.poll() is None:
                    _matar(proc)
                pendurado = _SemBatida(self.arquivo_andamento, proc.pid)
                voltas = 0
                while comecou and proc.poll() is None:  # revisão: processo pendurado (45 min acordado sem batida nova) é encerrado
                    if _andamento_do(self.arquivo_andamento, proc.pid).get("fim"):
                        break  # 0.7.58: a leitura acabou; o processo segue com a etapa do CNJ e a tela fica livre
                    try:
                        proc.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        voltas += 1
                        if voltas % 30 == 0 and pendurado.passou_do_limite():
                            travou = True
                            _matar(proc)
                            break
                fim = _andamento_do(self.arquivo_andamento, proc.pid)
                if travou:
                    msg = "A leitura parou de responder e foi encerrada. Clique em Ler o Diário agora para tentar de novo."
                    self.estado.resultado_externo({"erro": msg, "erro_info": {"causa": "travou", "pt": msg, "detalhe": "",
                                                                              "en": "The reading stopped responding and was ended. Click Read the Court Journal now to try again."}})
                    self.processo_leitura = None
                    return
                if not comecou or fim.get("rodando") or not fim.get("fim"):
                    self._volta_para_aqui(dias, origem, proc, comecou)  # revisão: libera o processo só depois de a volta começar (sem segundo clique no meio)
                    return
                self.estado.resultado_externo(fim)
            finally:
                self.processo_leitura = None
            sit_, info_ = fim.get("situacao") or {}, fim.get("erro_info") or {}
            if sit_.get("aviso_planilha"):
                self.planilha_depois()
            if info_.get("causa") == "governo_fora" or info_.get("origem") in ("cnj_aplicacao", "cnj_borda", "caderno_fora"):
                self.estado_cnj_solverone()
            try:
                proc.wait(timeout=2 * 3600)  # 0.7.58: espera a etapa do CNJ
            except subprocess.TimeoutExpired:
                return
            if _andamento_do(self.arquivo_fontes, proc.pid).get("planilha_pendente"):  # aberta no Excel: grava quando fechar
                self.planilha_depois()
        threading.Thread(target=acompanhar, daemon=True, name="radar-processo").start()
        return True

    def _volta_para_aqui(self, dias, origem, proc=None, comecou=False):
        """0.7.56 (parte A): o processo à parte não começou ou parou sem resultado: avisa (sinal com o antivírus) e lê aqui.
        Operação, B2: se ele saiu porque outra leitura (a agendada) começou antes, não há falha: não lê em paralelo nem avisa."""
        outra = leitura_em_outro_processo(self.arquivo_andamento)
        if (outra and int(outra.get("pid") or 0) != int(getattr(proc, "pid", 0) or 0)) or getattr(proc, "returncode", None) == SAIDA_OUTRA_LEITURA:
            self.processo_leitura = None
            return
        try:
            sinal_do_computador(self, "leitura_parou" if comecou else "leitura_processo")
        except Exception:  # noqa: BLE001 - o aviso nunca impede a leitura
            pass
        ok_ = self.estado.comecar(manter_parada=True)
        self.processo_leitura = None
        if ok_:
            self._rodar_aqui(dias, origem)

    def _rodar_aqui(self, dias, origem):
        """A leitura numa thread desta tela (o jeito de até a 0.7.55; volta automática da 0.7.56)."""

        def alvo():
            try:
                cfg = self.config()
                banco = bd.Banco(self.caminho_db)
                self.estado.cnj_depois = bool(radar.regras_da_fila(cfg["radar"]))
                situacao = radar.executar(cfg, banco, self.estado.aviso, self.pasta, dias=dias, versao=VERSAO, plano=self.estado.definir_plano,
                                          caminho_config=self.caminho_config, parar=self.estado.parar, origem=origem)
                acabou = dt.datetime.now().isoformat()
                self.estado.terminar(situacao)
                if situacao.get("aviso_planilha"):
                    self.planilha_depois()
                if cfg["radar"].get("avisar_ao_terminar", True):
                    agendar.notificar(marca(self.pasta).get("nome", "RADAR JUDICIAL"), agendar.texto_aviso(situacao, marca(self.pasta).get("curto", "RADAR")))
                completar_depois(self.pasta, cfg, banco, desde=acabou, situacao=situacao)
                if _andamento_do(self.arquivo_fontes, os.getpid()).get("planilha_pendente"):  # aberta no Excel: grava quando fechar
                    self.planilha_depois()
            except radar.RoboDesligado as e:
                self.estado.aviso(str(e))
                self.estado.terminar(erro=str(e), info={"causa": "desligado", "pt": str(e), "en": str(e), "detalhe": ""})
            except radar.Interrompida as e:
                from . import causas
                self.estado.aviso(causas.mensagem("interrompida"))
                sit = getattr(e, "situacao", None)
                self.estado.terminar(sit, erro=causas.mensagem("interrompida"), info={"causa": "interrompida", "pt": causas.mensagem("interrompida"),
                                                                                     "en": causas.mensagem("interrompida", "en"), "detalhe": ""})
                if sit and sit.get("aviso_planilha"):
                    self.planilha_depois()
            except Exception as e:  # a tela precisa saber que parou, qualquer que seja o motivo; em palavras claras
                from . import causas
                causa = causas.classificar(e)
                org_ = getattr(e, "origem", "") or causas.origem(e)  # 0.7.47: "é do CNJ ou é daqui"
                info = {"causa": causa, "pt": causas.mensagem(causa, "pt"), "en": causas.mensagem(causa, "en"),
                        "detalhe": (getattr(e, "tecnico", "") or f"{e.__class__.__name__}: {e}")[:1500], "origem": org_}
                if org_:
                    av_ = self.antivirus_nome()
                    info.update({"origem_pt": causas.mensagem_origem(org_, "pt", av_), "origem_en": causas.mensagem_origem(org_, "en", av_)})
                    if org_ == "bloqueio_local":  # 0.7.47 (2.4): rede recusada só para os nossos endereços: os passos do antivírus
                        from . import computador
                        info.update({"antivirus_link": computador.link(av_, "pt"), "antivirus_link_en": computador.link(av_, "en")})
                if causa == "governo_fora" or org_ in ("cnj_aplicacao", "cnj_borda", "caderno_fora"):
                    self.estado_cnj_solverone()  # 0.7.47: a SolverONE também vê o CNJ fora? (1 pedido a cada 5 minutos, no máximo)
                self.estado.aviso(info["pt"])
                self.estado.terminar(erro=info["pt"], info=info)
                if causa in ("erro_do_programa", "bloqueio_fora_do_brasil"):  # site do governo fora não é defeito nosso
                    import traceback
                    conta.registrar_erro(self.config(), VERSAO, "leitura pela tela" if causa == "erro_do_programa" else "leitura: fora do Brasil",
                                         traceback.format_exc()[-1800:])

        threading.Thread(target=alvo, daemon=True, name="radar").start()


class Tratador(BaseHTTPRequestHandler):
    server_version = "LexSuiteONE"

    def log_message(self, *args):  # a janela preta fica só com as mensagens do robô
        pass

    def _responder(self, corpo, tipo="application/json; charset=utf-8", status=200):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self._tamanho_resposta = len(corpo)  # 0.7.56: tamanho do /dados no registro técnico (só o número)
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if tipo.startswith("text/html"):  # 0.7.20 (sugestão da revisão): o navegador impõe "nenhum pedido externo"
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                             "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; "
                             "form-action 'self'; frame-ancestors 'none'")
        try:
            self.end_headers()
            self.wfile.write(corpo)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            # 0.7.50 (dono): a tela fechou a conexão antes da resposta (recarregou, trocou de aba, saiu; WinError 10053/10054).
            # Não é falha do programa: nada de rastro técnico no registro.
            self.close_connection = True

    def _host_local(self):
        """Só 127.0.0.1 ou localhost nesta porta: um site malicioso com DNS rebinding não passa."""
        host = self.headers.get("Host", "").lower()
        porta = self.server.server_address[1]
        return host in {f"127.0.0.1:{porta}", f"localhost:{porta}", "127.0.0.1", "localhost"}

    def _da_propria_pagina(self):
        host = self.headers.get("Host", "")
        origem = self.headers.get("Origin") or self.headers.get("Referer") or ""
        return self.headers.get("X-LexSuite") == "1" and (origem == "" or origem.startswith("http://" + host))

    def do_GET(self):
        """0.7.56: a leitura dos dados espera o banco até 30 s (a espera curta é só das gravações, no `do_POST`); se ainda assim
        estiver ocupado, responde 503 com o motivo, e a tela mantém o que mostrava e tenta de novo."""
        try:
            return self._do_get()
        except sqlite3.OperationalError as e:
            if "locked" not in str(e).lower() and "busy" not in str(e).lower():
                raise
            return self._responder({"ok": False, "ocupado": True, "motivo": "A leitura está gravando; tente de novo em instantes. "
                                                                            "/ The reading is saving; try again in a moment."}, status=503)
        finally:
            bd.ESPERA.segundos = None

    def _do_get(self):
        if not self._host_local():
            return self._responder({"erro": "pedido recusado"}, status=403)
        import time as _t
        if self.headers.get("X-LexSuite-Sonda") != "1":  # 0.7.28: a sonda do segundo clique não conta como tela aberta
            self.server.ultimo_pedido = _t.monotonic()
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        s = self.server
        if u.path in ("/", "/index.html"):
            with open(s.modelo, "rb") as f:
                return self._responder(f.read(), "text/html; charset=utf-8")
        if u.path == "/dados":
            import time as _tm
            t_dados = _tm.perf_counter()  # 0.7.56 (Operação, B3): espera o banco até 30 s, como antes (5 s davam erro com a leitura gravando)
            cfg = s.config()
            r = cfg["radar"]
            dias = config.inteiro(qs.get("dias", [r.get("dias_na_pagina", 1)])[0], 1, 1, 90)  # 0.7.25: Infinity não derruba
            if qs.get("max"):  # 0.7.40 (dono): interruptor "Último mês" na 1ª carga: nunca carrega mais que 30 dias de processos
                dias = min(dias, config.inteiro(qs.get("max", ["90"])[0], 90, 1, 90))
            banco = bd.Banco(s.caminho_db)
            visao = "arquivo" if qs.get("visao", [""])[0] == "arquivo" else "lista"
            q = cl.sem_acento(str(qs.get("q", [""])[0] or "")).lower().strip()[:80] if visao == "arquivo" else ""
            pagina = None
            if radar.lista_leve(cfg):  # 0.7.60: linhas prontas; a ficha vem quando a pessoa abre o cartão
                respirar = s.leitura_ativa() or bool(etapa_fontes(s.pasta).get("rodando"))
                if visao == "lista":
                    pagina = radar.montar_lista(cfg, banco, situacao=s.estado.situacao, dias=dias, respirar=respirar)
                else:  # None: os textos da busca ainda não estão completos
                    pagina = radar.montar_arquivo(cfg, banco, q, qs.get("cursor", [""])[0], situacao=s.estado.situacao, dias=dias, respirar=respirar)
            leve = pagina is not None
            if not leve:
                pagina = radar.montar_radar(cfg, banco, situacao=s.estado.situacao, dias=dias, visao=visao)
            prontos, lidos = pagina.pop("itens_prontos", None), pagina.pop("lidos", set())
            if visao == "arquivo" and not leve:  # 0.7.16: com dezenas de milhares de ações, a tela recebe até 5 mil; a busca vai ao programa
                if q:
                    pagina["itens"] = [i for i in pagina["itens"] if q in radar.texto_de_busca(i)]
                pagina["arquivo_total"], pagina["arquivo_busca"] = len(pagina["itens"]), q
                pagina["itens"] = pagina["itens"][:ARQUIVO_NA_TELA]
                if radar.lista_leve(cfg):  # 0.7.60: a tela diz por que ainda não há "Mostrar mais"
                    pagina["arquivo_preparando"] = True
            pedido_dias = dias  # `dias` é usado de novo abaixo (os dias da semana da tarefa do Windows)
            pagina["versao"] = VERSAO
            fixo = s.parte_fixa(cfg, banco)  # 0.7.56 (parte D): guardada 5 minutos ou até algo mudar
            for k_, v_ in fixo.items():
                if not k_.startswith("_"):
                    pagina[k_] = v_
            pagina["armazenamento"] = dict(pagina.get("armazenamento") or {})
            if pagina["armazenamento"]:
                pagina["armazenamento"]["limpeza"] = dict(pagina["armazenamento"].get("limpeza") or {}, rodando=bool(getattr(s, "limpando", False)))
            pagina["historico"] = dict(pagina.get("historico") or {}, rodando=dict(s.hist) if s.hist.get("rodando") else {})
            if visao == "lista":  # 0.7.57 (dono): tribunal escolhido que ainda não foi lido é dito pelo nome (fora da parte guardada: muda na hora)
                lidos_ = banco.tribunais_lidos() | lidos | {i.get("tribunal") for i in pagina["itens"]}
                pagina["nunca_lidos"] = [x for x in tribunais.validar(r.get("tribunais")) if x not in lidos_]
            pagina["area_logada"] = {"tem_resposta": banco.area_tem_resposta(), "pendente": banco.area_pedido()}  # 0.7.46
            comp = cfg["compartilhar"]
            base = compartilhar.pasta_base(cfg)
            chave = atualizar.chave_publica(s.pasta)
            horarios, dias = agendar.do_config(cfg)
            agendado, proxima = fixo["_agendado"], agendar.proxima(horarios, dias)
            pagina["app"] = {
                "usuario": {"nome": cfg["usuario"].get("nome", ""), "papel": cfg["usuario"].get("papel", ""), "email": cfg["usuario"].get("email", "")},
                "papeis": list(PAPEIS), "documento_escritorio": cfg.get("documento_escritorio") or {},
                "tribunais": [x for x in tribunais.TRIBUNAIS if x["ramo"] in FRENTES], "ramos": [r for r in tribunais.RAMOS if r in FRENTES], "regioes": tribunais.REGIOES, "ufs": tribunais.UFS,
                "config": {"tribunais": tribunais.validar(r.get("tribunais")), "escritorio": cfg.get("escritorio", ""),
                           "valor_minimo": _finito(r.get("valor_minimo")), "dias_na_pagina": config.inteiro(r.get("dias_na_pagina", 1), 1, 1, 90),
                           "dias_para_tras": _dias_para_tras(r),
                           "periodo_botao": r.get("periodo_botao") if r.get("periodo_botao") in radar.PERIODOS else "ultimo_util",
                           "periodo_rotina": r.get("periodo_rotina") if r.get("periodo_rotina") in radar.PERIODOS else "ultimo_util",
                           "ultima_leitura_ok": fixo["_ultima_ok"], "retomar_de": fixo["_retomar_de"], "ultima_leitura_em": fixo["_ultima_em"], "primeira_leitura": fixo["_primeira"],
                           "teto_capital_gigante": _finito(r.get("teto_capital_gigante")),  # 0.7.27: Infinity/NaN não quebram o JSON
                           "pasta": comp.get("pasta", ""), "subpasta": comp.get("subpasta", "LexSuiteONE"), "pasta_base": base,
                           "pasta_ok": bool(base and os.path.isdir(base)),
                           "planilha": preferencias.caminho(base) if base and os.path.exists(preferencias.caminho(base)) else "",
                           "planilha_prevista": preferencias.caminho(base) if base else "", "no_drive": compartilhar.no_google_drive(comp.get("pasta", "")),
                           "agendavel": agendar.disponivel(), "chamado": CHAMADO_LIGADO, "agendado": agendado,
                           "horarios": horarios, "dias": dias, "tem_noite": agendar.tem_noite(horarios),
                           "proxima": proxima.isoformat(timespec="minutes") if (agendado and proxima) else "",
                           "avisar_ao_terminar": bool(r.get("avisar_ao_terminar", True)),
                           "avisar_cnj": bool(r.get("avisar_cnj")),  # 0.7.47 (decisão 35), desligada por padrão
                           "consulta_publica": bool(r.get("consulta_publica", True)),  # 0.7.48 (decisão 37), ligada por padrão
                           "area_logada_por_dia": config.inteiro(r.get("area_logada_por_dia", 30), 30, 1, 365),
                           "area_logada_por_pedido": limite_por_pedido(r),  # 0.7.46: cada pedido é uma sessão do PJe
                           "abrir_em_aba": bool(r.get("abrir_em_aba")),
                           "guardar_meses": config.inteiro(r.get("guardar_meses", 12), 12, 1, 120),
                           "resumir_meses": radar.prazos_limpeza(r)[0], "apagar_meses": radar.prazos_limpeza(r)[1]},  # 0.7.48
                "atualizacao": {"chave": bool(chave), "impressao": assinatura.impressao(chave) if chave else "",
                                "url": cfg["atualizacao"].get("url", ""), "pasta": compartilhar.pasta_atualizacao(cfg)},
                "versao": VERSAO, "estado": s.estado_atual(), "pasta_robo": s.pasta,
                "conta": conta.situacao(cfg), "marca": marca(s.pasta),
                "computador": _computador_para_tela(s),  # 0.7.47: Configuração → Sobre este computador
            }
            if leve:  # as linhas já são texto: entram na resposta sem virar objeto e voltar
                del pagina["itens"]
                self._responder((json.dumps(pagina, ensure_ascii=False)[:-1] + ', "itens": [' + ",".join(prontos) + "]}").encode("utf-8"))
            else:
                self._responder(pagina)
            _medir_dados(s, banco, pedido_dias, visao, t_dados, getattr(self, "_tamanho_resposta", 0), len(prontos if leve else pagina.get("itens") or []))
            return None
        if u.path == "/ficha":  # 0.7.60: o processo inteiro, para o cartão aberto
            p = str(qs.get("processo", [""])[0] or "")[:40]
            item = radar.fichas(s.config(), bd.Banco(s.caminho_db), [p]).get(p)
            return self._responder({"ok": True, "item": item} if item else {"ok": False, "motivo": "apagado"})
        if u.path == "/armazenamento":  # 0.7.58: a contagem dos processos, só quando a pessoa abre a seção
            return self._responder(s.contagem(s.config(), bd.Banco(s.caminho_db)))
        if u.path == "/diagnostico/cnj":  # 0.7.58: Sobre este computador → números da fila do CNJ (só contagens)
            from . import diagnostico
            return self._responder(diagnostico.fila_do_cnj(bd.Banco(s.caminho_db)))
        if u.path == "/cnpj":
            # Preenche o nome do escritório pelo CNPJ (cadastro público da Receita, pelas mesmas fontes da ficha).
            numero = conta.limpar_cnpj((qs.get("n") or [""])[0])
            if not conta.cnpj_valido(numero):
                return self._responder({"ok": False, "motivo": "cnpj_invalido"})
            try:  # revisão (0.7.36): usa o cache do banco (o mesmo CNPJ não volta à internet) e uma tentativa curta
                d = cnpj.consultar(numero, banco=bd.Banco(self.server.caminho_db), rapido=True)
            except Exception:
                d = None
            if d and d.get("situacao") == "sem_resposta":
                return self._responder({"ok": False, "motivo": "sem_internet"})
            if d and d.get("situacao") == "fonte_sem_suporte":  # 0.7.36: CNPJ novo (com letras) que as fontes ainda não conhecem
                return self._responder({"ok": False, "motivo": "fonte_sem_suporte"})
            if not d or not d.get("razao_social"):
                return self._responder({"ok": False, "motivo": "nao_encontrado"})
            return self._responder({"ok": True, "razao_social": d.get("razao_social", ""), "nome_fantasia": d.get("nome_fantasia", ""),
                                    "situacao": d.get("situacao", ""), "municipio": d.get("municipio", ""), "uf": d.get("uf", "")})
        if u.path == "/historico":  # 0.7.13: as últimas tentativas de leitura, uma por tribunal
            try:
                banco = bd.Banco(self.server.caminho_db)
                lista_ = _com_origem(s, banco.execucoes("tentativa", 120)) + banco.execucoes("limpeza", 30) + banco.execucoes("consulta", 30) + banco.execucoes("conferencia", 30)
                lista_.sort(key=lambda x: str(x.get("quando_local") or x.get("quando") or ""), reverse=True)  # 0.7.48: limpeza e consulta na ordem do tempo
                return self._responder({"tentativas": lista_})
            except Exception:  # noqa: BLE001 - banco ausente ou ilegível: lista vazia
                return self._responder({"tentativas": []})
        if u.path == "/estimativa":  # 0.7.57: quanto a leitura pode demorar, pelas anteriores deste computador (null = sem histórico)
            tribs_ = tribunais.validar((qs.get("tribunais") or [""])[0].split(","))
            per_ = (qs.get("periodo") or [""])[0]
            banco = bd.Banco(s.caminho_db)
            plano = radar.estimar_tempo(banco, tribs_, radar.dias_do_periodo(per_ if per_ in radar.PERIODOS else "ultimo_util", banco, dt.date.today()))
            if plano and radar.regras_da_fila(s.config()["radar"]):  # 0.7.58: o CNJ segue depois, com a tela livre
                plano = dict(plano, fontes=0)
            return self._responder({"minutos": max(1, -int(-sum(plano.values()) // 60)) if plano else None})
        if u.path == "/estatisticas":  # 0.7.18: andamento das estatísticas dos meses anteriores
            from . import historico as _hist
            try:
                sit = _hist.situacao(bd.Banco(s.caminho_db))
            except Exception:  # noqa: BLE001
                sit = {}
            sit["rodando"] = dict(s.hist) if s.hist.get("rodando") else {}
            sit["ultimo"] = s.hist.get("ultimo") or {}
            sit["erro"] = s.hist.get("erro", "")
            return self._responder(sit)
        if u.path == "/estado":
            d = s.estado_atual()
            d["tela_ativa"] = _t.monotonic() - s.ultimo_pedido < 25  # a tela pergunta a cada 10 s
            if self.headers.get("X-LexSuite-Sonda") == "1":
                d["pid"] = os.getpid()  # 0.7.29: o "Encerrar o RADAR" só encerra o processo que respondeu por esta porta
                d["pasta"] = s.pasta  # ...e só o desta pasta (outra instalação no mesmo computador fica)
                d["chamado_pendente"] = bool(getattr(s, "chamado", 0))  # 0.7.29: a tela ainda não atendeu o "já estava aberto"
            if self.headers.get("X-LexSuite-Sonda") != "1" and getattr(s, "chamado", 0):
                d["chamado"] = True; s.chamado = 0  # 0.7.28: alguém clicou no atalho de novo; a tela avisa e vem para a frente
            return self._responder(d)
        if u.path == "/chamar" and self.headers.get("X-LexSuite-Sonda") == "1":
            s.chamado = 0 if "cancelar" in (u.query or "") else _t.monotonic()  # revisão da 0.7.29: chamado sem tela não fica pendente
            return self._responder({"ok": True})
        if u.path == "/manual":
            manual = os.path.join(s.pasta, "MANUAL-DO-ESCRITORIO.html")
            if not os.path.exists(manual):
                return self._responder({"erro": "manual não encontrado"}, status=404)
            with open(manual, encoding="utf-8") as f:
                html = f.read()
            return self._responder(personalizar_manual(html, s.config()).encode("utf-8"), "text/html; charset=utf-8")
        if u.path == "/versao-nova":
            # Ao abrir a tela: há versão nova no site? (só pergunta; instalar é com o botão). Guarda por 30 minutos.
            import time
            if not s.versao_cache or time.monotonic() - s.versao_cache[0] > 1800:
                try:
                    r = atualizar.atualizar(s.pasta, s.config(), VERSAO, lambda *_: None, instalar_agora=False)
                except Exception:  # sem internet ou site fora: a tela segue sem o aviso
                    r = {"ok": False, "disponivel": False}
                s.versao_cache = (time.monotonic(), {"disponivel": bool(r.get("disponivel") and r.get("ok")), "versao": r.get("versao", ""),
                                                     "atual": VERSAO})
            return self._responder(s.versao_cache[1])
        if u.path == "/regras":  # 0.7.33 (dono): critérios desta pessoa, neste computador, por área (criterios.json)
            cfg = s.config()
            area = ((parse_qs(u.query).get("area") or [""])[0] or "").strip()
            if area not in preferencias.AREAS:
                area = "trabalhista"
            if not os.path.exists(preferencias.caminho_criterios(s.pasta)):
                preferencias.migrar(s.pasta, compartilhar.pasta_base(cfg), cfg.get("radar"), banco=bd.Banco(s.caminho_db))
            erro = (preferencias.ler_criterios(s.pasta) or {}).get("erro", "")
            valores, exc = preferencias.criterios_da_area(s.pasta, area)
            em_uso = [a for a in preferencias.AREAS if any(cl.sem_acento(f).lower() == a for f in FRENTES)]  # 0.7.36 (dono): copiar só aparece com mais de uma
            return self._responder({"ok": True, "area": area, "areas": list(preferencias.AREAS), "areas_em_uso": em_uso, "valores": valores, "exclusoes": exc,
                                    "limites": preferencias.LIMITES, "max_exclusoes": preferencias.MAX_EXCLUSOES, "erro_leitura": erro})
        if u.path == "/chamados":  # 0.7.33: Meus chamados (lista local) e envio dos que ficaram sem internet
            if not CHAMADO_LIGADO:
                return self._responder({"ok": False, "desligado": True, "chamados": [], "pendentes": 0})
            faltam = enviar_pendentes(s.pasta, s.config())
            return self._responder({"ok": True, "chamados": list(reversed(_lista_json(os.path.join(s.pasta, "saida", "chamados.json"))))[:30],
                                    "pendentes": faltam})
        if u.path == "/registro":  # 0.7.29 (sem janela preta): o que ia para a janela preta, na Configuração → Ver registro
            arq = os.path.join(s.pasta, "saida", "registro.txt")
            try:
                with open(arq, "rb") as f:
                    f.seek(max(0, os.path.getsize(arq) - 60000))
                    texto = f.read().decode("utf-8", "replace")
            except OSError:
                texto = ""
            linhas_ = texto.splitlines()[-400:]
            # 0.7.50 (dono): "Enviar ao suporte" monta o e-mail com o que a SolverONE precisa para achar o escritório, sem a licença
            # inteira (só os 4 últimos) e sem a pasta do usuário do Windows (que traz o nome da pessoa)
            import platform
            cfg_ = s.config()
            cod_ = conta.normalizar((cfg_.get("conta") or {}).get("codigo"))
            suporte_ = {"versao": VERSAO, "windows": f"{platform.system()} {platform.release()}"[:60],
                        "email": str((cfg_.get("usuario") or {}).get("email") or "")[:120],
                        "instalacao": str((cfg_.get("conta") or {}).get("instalacao") or "")[:40],
                        "licenca": ("LEX-\u2022\u2022\u2022\u2022-" + cod_[-4:]) if conta.valido(cod_) else "",
                        "escritorio": str(cfg_.get("escritorio") or (cfg_.get("conta") or {}).get("escritorio_licenca") or "")[:80],
                        "endereco": "judicial@solverone.com.br"}
            return self._responder({"ok": True, "texto": "\n".join(linhas_), "caminho": arq, "suporte": suporte_,
                                    "texto_suporte": conta._sem_caminho_pessoal("\n".join(linhas_))})
        if u.path == "/pastas":
            cfg = s.config()
            cand = compartilhar.candidatas()
            return self._responder({"candidatas": cand, "nuvens": compartilhar.nuvens(cand), "atual": cfg["compartilhar"].get("pasta", ""), "drive": bool(cand),
                                    "pasta_programa": s.pasta, "subpasta": compartilhar.subpasta_para(cfg, marca(s.pasta)["nome"]),
                                    "escolher": os.name == "nt"})
        return self._responder({"erro": "não existe"}, status=404)

    def do_POST(self):
        """0.7.56 (parte B): a tela espera até 5 s pela vez no banco; se a leitura estiver gravando, diz isso em vez do erro técnico."""
        bd.ESPERA.segundos = 5
        caminho_ = urlparse(self.path).path
        try:
            return self._do_post()
        except sqlite3.OperationalError as e:
            if "locked" not in str(e).lower() and "busy" not in str(e).lower():
                raise
            return self._responder({"ok": False, "ocupado": True, "motivo": "A leitura está gravando; tente de novo em instantes. "
                                                                            "/ The reading is saving; try again in a moment."})
        finally:
            bd.ESPERA.segundos = None
            if caminho_ not in _NAO_MUDA_FIXO and hasattr(self.server, "invalidar_fixo"):
                self.server.invalidar_fixo()  # Operação: um /dados montado no meio da gravação não fica guardado

    def _do_post(self):
        caminho = urlparse(self.path).path
        if not self._host_local() or not self._da_propria_pagina():
            return self._responder({"erro": "pedido recusado"}, status=403)
        import time as _t
        if caminho == "/tela-fechada":  # 0.7.29 (dono): fechou a janela no X; o próximo clique no atalho abre a tela de novo
            self.server.ultimo_pedido = min(self.server.ultimo_pedido, _t.monotonic() - 30)
            return self._responder({"ok": True})
        self.server.ultimo_pedido = _t.monotonic()
        if caminho == "/sair":  # 0.7.16: "Sair do RADAR" fecha a tela e a janela preta (se não houver leitura nesta janela)
            if self.server.estado.rodando or self.server.hist.get("rodando") or self.server.processo_leitura is not None:  # 0.7.56: também a do processo à parte
                return self._responder({"ok": False, "motivo": "Há uma leitura em andamento: espere terminar ou clique em Interromper. "
                                                                "/ A reading is in progress."})
            self._responder({"ok": True})
            threading.Timer(0.5, self.server.shutdown).start()
            return None
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
            if tamanho > 40 * 1024 * 1024:  # 0.7.46 (revisão): o maior pedido é a resposta da área logada em arquivo (20 MB em base64)
                return self._responder({"ok": False, "motivo": "Pedido grande demais. / Request too large."}, status=413)
            corpo = json.loads(self.rfile.read(tamanho) or b"{}")
        except ValueError:
            return self._responder({"erro": "JSON inválido"}, status=400)
        if not isinstance(corpo, dict):
            corpo = {}
        s = self.server
        if caminho not in _NAO_MUDA_FIXO and hasattr(s, "invalidar_fixo"):  # 0.7.56 (parte D): mudou algo: a parte fixa é refeita
            s.invalidar_fixo()
        if caminho == "/conta/conferir":  # 0.7.34 (dono): depois do aceite dos termos a tela confere na hora, sem esperar a leitura
            cfg = s.config()
            if not conta.valido(conta.normalizar((cfg.get("conta") or {}).get("codigo"))):
                return self._responder({"ok": False, "conta": conta.situacao(cfg)})
            if s.leitura_ativa():  # 0.7.36 (revisão da Operação): a leitura em andamento confere sozinha; a tela diz isso
                return self._responder({"ok": False, "ocupado": True, "conta": conta.situacao(cfg)})
            import copy as _copy
            antes_conta = _copy.deepcopy(cfg.get("conta") or {})
            c = conta.verificar(cfg, VERSAO)
            if c.get("resposta") == "sem_resposta":  # sem internet: nada muda (não troca "falta aceitar" por "última confirmação")
                cfg["conta"] = antes_conta
                return self._responder({"ok": False, "sem_internet": True, "conta": conta.situacao(cfg)})
            novo = s.config()  # revisão: a conferência pode levar segundos; grava só a licença sobre o config de agora
            novo["conta"] = cfg["conta"]
            if not s.leitura_ativa():
                try:
                    config.salvar(s.caminho_config, novo)
                except OSError:
                    pass
            return self._responder({"ok": True, "conta": conta.situacao(novo)})
        if caminho == "/config":
            cfg = s.config()
            r = cfg["radar"]
            if "tribunais" in corpo:
                r["tribunais"] = tribunais.validar(corpo["tribunais"])
            limites = (("valor_minimo", float, 0, 1e12), ("dias_na_pagina", int, 1, 90),
                       ("teto_capital_gigante", float, 0, 1e15), ("dias_para_tras", int, 0, 10),
                       ("area_logada_por_pedido", int, 1, 50))  # 0.7.46
            for chave, tipo, minimo, maximo in limites:
                if chave in corpo:
                    try:
                        r[chave] = min(maximo, max(minimo, tipo(corpo[chave])))
                    except (TypeError, ValueError, OverflowError):
                        pass
            for chave_ in ("periodo_botao", "periodo_rotina"):  # 0.7.51 (dono, itens 22 e 26): período de cada leitura
                if corpo.get(chave_) in radar.PERIODOS:
                    r[chave_] = corpo[chave_]
            if "resumir_meses" in corpo or "apagar_meses" in corpo:  # 0.7.48 (decisão 42): prazos da limpeza, com as regras
                try:
                    res_ = int(corpo.get("resumir_meses", r.get("resumir_meses", 6)))
                    apa_ = int(corpo.get("apagar_meses", r.get("apagar_meses", 24)))
                except (TypeError, ValueError, OverflowError):
                    return self._responder({"ok": False, "motivo": "Os prazos da limpeza precisam ser números de meses.",
                                            "motivo_en": "The clean-up periods must be numbers of months."})
                if not (1 <= res_ <= 120) or not (apa_ == 0 or (6 <= apa_ <= 240 and apa_ >= res_)):
                    return self._responder({"ok": False, "motivo": "Prazos da limpeza: resumir de 1 a 120 meses; apagar 0 (nunca) ou de 6 a 240 meses, e nunca menor que resumir.",
                                            "motivo_en": "Clean-up periods: summarise from 1 to 120 months; delete 0 (never) or from 6 to 240 months, never less than summarise."})
                r["resumir_meses"], r["apagar_meses"] = res_, apa_
            if "escritorio" in corpo:
                cfg["escritorio"] = str(corpo["escritorio"] or "").strip()[:80]
            if "codigo" in corpo:
                # Código de cliente: confere na hora com a SolverONE; código errado não é salvo.
                import copy as _copy
                antes_conta = _copy.deepcopy(cfg.get("conta") or {})
                novo_cod = conta.normalizar(corpo["codigo"])
                mudou_cod = novo_cod != conta.normalizar(antes_conta.get("codigo"))
                cfg.setdefault("conta", {})["codigo"] = novo_cod
                if mudou_cod:  # revisão da 0.7.32 ("Trocar licença"): a confirmação do código antigo não vale para o novo
                    for k_ in ("ultima_ok", "resposta", "mensagem", "aceite", "termos", "escritorio_licenca", "validade"):
                        cfg["conta"].pop(k_, None)
                c = conta.verificar(cfg, VERSAO)
                if c.get("resposta") not in ("ok", "sem_resposta"):
                    resp_ = {"ok": False, "motivo": conta.bloqueio(cfg), "motivo_en": conta.bloqueio_en(cfg), "conta": conta.situacao(cfg)}
                    if mudou_cod and antes_conta.get("codigo"):
                        cfg["conta"] = antes_conta  # o código bom continua (o disco não foi tocado: cada pedido relê o config)
                        resp_["conta"] = conta.situacao(cfg)
                    return self._responder(resp_)
                if c.get("resposta") == "sem_resposta" and not c.get("ultima_ok"):
                    if mudou_cod and antes_conta.get("codigo"):
                        cfg["conta"] = antes_conta
                    return self._responder({"ok": False, "motivo": "Não consegui falar com a SolverONE para confirmar o código. "
                                                                    "Confira a internet e tente de novo.",
                                            "motivo_en": "I could not reach SolverONE to confirm the code. Check the internet and try again.",
                                            "conta": conta.situacao(cfg)})
                if c.get("escritorio_licenca") and not cfg.get("escritorio"):
                    cfg["escritorio"] = c["escritorio_licenca"]
            if "email" in corpo:
                # Cadastro de quem usa: o e-mail é a chave (um e-mail, um escritório). Vai para a licença na SolverONE.
                if "escritorio" in corpo:
                    cfg["escritorio"] = str(corpo["escritorio"] or "").strip()[:80]
                doc_atual = cfg.get("documento_escritorio") or {}
                ok, motivo = conta.cadastrar(cfg, VERSAO, corpo.get("email"), corpo.get("nome") or cfg["usuario"].get("nome"),
                                             corpo.get("documento") or doc_atual.get("numero"),
                                             papel_valido(corpo) if "papel" in corpo else cfg["usuario"].get("papel"),
                                             doc_tipo=corpo.get("doc_tipo") or doc_atual.get("tipo") or "cnpj",
                                             aceite_uso=corpo.get("aceite_uso") if isinstance(corpo.get("aceite_uso"), dict) else None)
                if not ok:
                    return self._responder({"ok": False, "motivo": motivo, "conta": conta.situacao(cfg)})
            if "horarios" in corpo and corpo["horarios"]:  # revisão da 0.7.31: lista vazia não troca os horários pelo padrão
                r["horarios"] = agendar.validar(corpo["horarios"])
            if "dias" in corpo:
                r["dias"] = agendar.validar_dias(corpo["dias"])
            if "avisar_ao_terminar" in corpo:
                r["avisar_ao_terminar"] = bool(corpo["avisar_ao_terminar"])
            if "avisar_cnj" in corpo:  # 0.7.47 (decisão 35): vai à SolverONE na próxima conferência da licença
                r["avisar_cnj"] = bool(corpo["avisar_cnj"])
            if "consulta_publica" in corpo:  # 0.7.48 (decisão 37): leitura pela consulta pública quando o caderno cai
                r["consulta_publica"] = bool(corpo["consulta_publica"])
            if "abrir_em_aba" in corpo:
                r["abrir_em_aba"] = bool(corpo["abrir_em_aba"])
            if "nome" in corpo:
                cfg["usuario"]["nome"] = str(corpo["nome"] or "").strip()[:60]
            if "papel" in corpo:
                cfg["usuario"]["papel"] = papel_valido(corpo)
            if "pasta" in corpo:
                pasta = str(corpo["pasta"] or "").strip()
                if pasta and not os.path.isdir(pasta) and corpo.get("criar"):
                    try:
                        os.makedirs(pasta, exist_ok=True)
                    except OSError as e:
                        return self._responder({"ok": False, "motivo": f"Não consegui criar a pasta ({e.__class__.__name__})."})
                if pasta and not os.path.isdir(pasta):
                    return self._responder({"ok": False, "motivo": "Essa pasta ainda não existe neste computador.", "nao_existe": True})
                cfg["compartilhar"]["subpasta"] = compartilhar.subpasta_para(cfg, marca(s.pasta)["nome"])
                cfg["compartilhar"]["pasta"] = pasta
                if pasta:
                    ok, msg = compartilhar.testar(pasta, cfg["compartilhar"]["subpasta"])
                    if not ok:
                        return self._responder({"ok": False, "motivo": msg})
                    try:
                        compartilhar.criar_se_faltar(cfg, VERSAO, s.pasta, s.estado.aviso)
                    except Exception as e:
                        return self._responder({"ok": False, "motivo": f"Não consegui criar a planilha ({e.__class__.__name__})."})
            if "agendar" in corpo:  # 0.7.45: a escolha "Ler sozinho" fica guardada (a tela lê sozinha se o Windows não rodar)
                r["agendar_quer"] = bool(corpo["agendar"])
            config.salvar(s.caminho_config, cfg)
            base_nova = compartilhar.pasta_base(cfg)
            resposta = {"ok": True, "radar": r, "escritorio": cfg.get("escritorio", ""), "pasta": cfg["compartilhar"].get("pasta", ""),
                        "planilha": preferencias.caminho(base_nova) if base_nova else "", "subpasta": cfg["compartilhar"].get("subpasta", ""),
                        "no_drive": compartilhar.no_google_drive(cfg["compartilhar"].get("pasta", "")),
                        "conta": conta.situacao(cfg)}
            mudou_horario = "horarios" in corpo or "dias" in corpo
            if agendar.disponivel() and ("agendar" in corpo or (mudou_horario and agendar.agendado())):
                ligar = corpo["agendar"] if "agendar" in corpo else True
                ligar = ligar and bool(agendar.dias_da_semana(r.get("dias")))  # 0.7.32 (dono): nenhum dia marcado = desligada
                ok, msg = agendar.agendar(s.pasta, *agendar.do_config(cfg)) if ligar else agendar.desagendar()
                resposta.update({"agendado": agendar.agendado(), "agendar_msg": msg, "agendar_ok": bool(ok)})
                if ligar and not ok:
                    try:
                        resposta["sinal"] = sinal_do_computador(s, "tarefa_nao_criada")  # 0.7.47: histórico da saúde e registro técnico
                    except Exception:  # noqa: BLE001
                        pass  # 0.7.36: a tela em EN traduz pelo estado
            return self._responder(resposta)
        if caminho == "/limpeza/agora":  # 0.7.48: "Limpar o banco agora" (em segundo plano; a tela continua livre)
            if s.leitura_ativa() or getattr(s, "limpando", False):
                return self._responder({"ok": False, "motivo": "Há uma leitura ou limpeza em andamento; a limpeza roda sozinha no fim dela.",
                                        "motivo_en": "A reading or clean-up is running; the clean-up runs by itself at its end."})
            r_lp = dict(s.config().get("radar") or {})
            for k_ in ("resumir_meses", "apagar_meses"):  # os prazos que estão na tela (ainda sem Salvar), com as mesmas regras
                if k_ in corpo:
                    try:
                        r_lp[k_] = int(corpo[k_])
                    except (TypeError, ValueError, OverflowError):
                        pass
            prazos_salvos_ = None
            if corpo.get("salvar_prazos"):  # 0.7.50 (dono): limpar com prazos novos já os grava; a janela não fica com nada pendente
                res_, apa_ = r_lp.get("resumir_meses"), r_lp.get("apagar_meses")
                if not (isinstance(res_, int) and isinstance(apa_, int) and 1 <= res_ <= 120 and (apa_ == 0 or (6 <= apa_ <= 240 and apa_ >= res_))):
                    return self._responder({"ok": False, "motivo": "Prazos da limpeza: resumir de 1 a 120 meses; apagar 0 (nunca) ou de 6 a 240 meses, e nunca menor que resumir.",
                                            "motivo_en": "Clean-up periods: summarise from 1 to 120 months; delete 0 (never) or from 6 to 240 months, never less than summarise."})
                cfg_lp = s.config()
                cfg_lp.setdefault("radar", {})["resumir_meses"], cfg_lp["radar"]["apagar_meses"] = res_, apa_
                try:
                    config.salvar(s.caminho_config, cfg_lp)
                    prazos_salvos_ = [res_, apa_]
                except OSError:
                    return self._responder({"ok": False, "motivo": "Não consegui gravar os prazos novos; nada foi limpo.",
                                            "motivo_en": "Could not save the new periods; nothing was cleaned."})
            s.limpar_agora(r_lp)
            return self._responder({"ok": True, "iniciado": True, "prazos_salvos": prazos_salvos_})
        if caminho == "/limpeza/estado":
            return self._responder({"ok": True, "rodando": bool(getattr(s, "limpando", False)), "resultado": getattr(s, "limpeza_resultado", None)})
        if caminho == "/fila/cancelar":  # 0.7.57
            s.tirar_da_fila(corpo.get("item") if corpo.get("item") in ("leitura", "estatisticas") else None)
            return self._responder({"ok": True})
        if caminho == "/interromper":  # 0.7.15: pede para a leitura (desta tela ou a agendada) parar no próximo ponto seguro
            if not s.leitura_ativa() and etapa_fontes(s.pasta).get("rodando"):  # 0.7.58: só a etapa do CNJ está andando
                parar_fontes(s.pasta, ceder=False)
                return self._responder({"ok": True})
            if not s.leitura_ativa():
                return self._responder({"ok": False, "motivo": "Nenhuma leitura em andamento."})
            s.tirar_da_fila()  # 0.7.57: interromper cancela também o que esperava esta leitura
            os.makedirs(os.path.dirname(s.arquivo_andamento), exist_ok=True)
            with open(os.path.join(os.path.dirname(s.arquivo_andamento), "parar.json"), "w", encoding="utf-8") as f:
                json.dump({"quando": dt.datetime.now().isoformat(timespec="seconds"), "quem": s.config()["usuario"].get("email", "")}, f)
            try:
                b = bd.Banco(s.caminho_db)
                try:
                    b.registrar_acao(s.config()["usuario"].get("email", ""), "interromper", "leitura", "", "", 1)
                    b.con.commit()
                finally:
                    b.con.close()  # nunca deixar a trava de escrita presa (a leitura em andamento precisa gravar)
            except Exception:  # noqa: BLE001 - o registro é extra; o pedido de parada já está no parar.json
                pass
            return self._responder({"ok": True})
        if caminho == "/abrir-em-aba":  # 0.7.14: a mesma tela numa aba comum do navegador (junto das outras abas)
            webbrowser.open(f"http://127.0.0.1:{s.server_address[1]}/")
            return self._responder({"ok": True})
        if caminho == "/situacao":  # 0.7.14: muda a situação de um ou muitos processos (lote); devolve o "antes" para desfazer
            try:
                from . import troca as _tr
                r = bd.Banco(s.caminho_db).mudar_situacao(corpo.get("processos") or [], corpo.get("situacao"),
                                                          perfil=s.config()["usuario"].get("email", ""), motivo=str(corpo.get("motivo") or ""),
                                                          por=_tr.quem(s.config()))
            except ValueError as e:
                return self._responder({"ok": False, "motivo": str(e)}, status=400)
            s.planilha_depois()
            return self._responder({"ok": True, **r})
        if caminho == "/desfazer":
            try:
                r = bd.Banco(s.caminho_db).desfazer_em_lotes(corpo.get("antes") if isinstance(corpo.get("antes"), dict) else {}, perfil=s.config()["usuario"].get("email", ""))
            except ValueError as e:
                return self._responder({"ok": False, "motivo": str(e)}, status=400)
            s.planilha_depois()
            return self._responder({"ok": True, **r})
        if caminho == "/migrar-situacoes":  # uma vez: o que estava guardado no navegador vai para o banco do computador
            banco = bd.Banco(s.caminho_db)
            atuais = {l["processo"]: l["status"] for l in banco.todos_leads()}
            grupos = {}
            itens = corpo.get("itens") if isinstance(corpo.get("itens"), dict) else {}
            for proc, st in list(itens.items())[:20000]:
                st = bd.situacao_valida(st)
                if st and atuais.get(proc) == "novo" and st != "novo":
                    grupos.setdefault(st, []).append(proc)
            levados = 0
            for st, procs in grupos.items():  # uma mudança (e um registro) por situação, não por processo
                levados += banco.mudar_situacao(procs, st, perfil="migração do navegador")["quantos"]
            return self._responder({"ok": True, "levados": levados})
        if caminho == "/limpar":
            banco = bd.Banco(s.caminho_db)
            try:
                meses = max(1, min(120, int(corpo.get("meses") or 12)))
            except (TypeError, ValueError):
                return self._responder({"ok": False, "motivo": "meses inválido"}, status=400)
            feitas = banco.limpar_detalhe(meses, perfil=s.config()["usuario"].get("email", ""))  # 0.7.58: não compacta aqui
            return self._responder({"ok": True, "resumidas": feitas, "espaco": banco.espaco()})
        if caminho in ("/armazenamento/limpar", "/armazenamento/copia", "/armazenamento/exportar"):  # 0.7.16
            if s.leitura_ativa():
                return self._responder({"ok": False, "motivo": "Espere a leitura terminar. / Wait for the reading to finish."})
            cfg, banco, recados = s.config(), bd.Banco(s.caminho_db), []
            if caminho.endswith("limpar"):
                ok, msg = armazenamento.limpar(cfg, banco, s.pasta, VERSAO, recados.append)
            else:
                ok, msg = armazenamento.copia_seguranca(cfg, banco, "exportação" if caminho.endswith("exportar") else "feita à mão",
                                                        recados.append, so_csv=caminho.endswith("exportar"))
                if ok:
                    abrir_no_windows(msg)
            return self._responder({"ok": ok, "mensagem" if ok else "motivo": msg, "armazenamento": armazenamento.situacao(cfg, banco, s.pasta)})
        if caminho in ("/estatisticas/pedir", "/estatisticas/ler", "/estatisticas/parar"):  # 0.7.18
            from . import historico as _hist
            if caminho.endswith("parar"):
                s.tirar_da_fila("estatisticas")  # 0.7.58 (Operação): "Continuar à noite" com a busca ainda na fila
                s.hist["parar"] = True
                if s.hist.get("rodando"):  # 0.7.57: a busca pode estar em processo à parte
                    _pedir_parada_estatisticas(s.arquivo_parar_estatisticas)
                return self._responder({"ok": True})
            if getattr(s, "limpando", False):  # 0.7.58
                return self._responder({"ok": False, "motivo": "Os dados do programa estão sendo limpos e compactados: tente de novo em instantes. / The program data is being cleaned up and compacted: try again in a moment."})
            depois = bool(corpo.get("em_seguida")) and s.leitura_ativa()  # 0.7.57 (dono): a busca espera a leitura do Diário terminar
            if depois and caminho.endswith("ler"):
                s.enfileirar("estatisticas")
                return self._responder({"ok": True, "na_fila": True})
            with s.hist_trava:  # 0.7.18 (revisão): dois cliques não abrem duas leituras de estatísticas
                if (s.leitura_ativa() and not depois) or s.hist.get("rodando"):
                    return self._responder({"ok": False, "motivo": "Espere a leitura em andamento terminar. / Wait for the reading in progress."})
            try:
                cfg, banco = s.config(), bd.Banco(s.caminho_db)
            except Exception as e:  # noqa: BLE001 - revisão da 0.7.18 (4.4): nunca deixa a marca "rodando" presa
                return self._responder({"ok": False, "motivo": f"Não consegui abrir os dados do programa ({e.__class__.__name__}). / Could not open the program data."})
            if caminho.endswith("pedir"):
                try:
                    meses = max(1, min(24, int(corpo.get("meses") or _hist.MESES_PADRAO)))
                except (TypeError, ValueError):
                    return self._responder({"ok": False, "motivo": "meses inválido"}, status=400)
                n = _hist.pedir(banco, meses, tribunais.validar(cfg["radar"].get("tribunais")), perfil=cfg["usuario"].get("email", ""))
                return self._responder({"ok": True, "na_fila": n, "historico": _hist.situacao(banco)})

            if not s.buscar_estatisticas():
                return self._responder({"ok": False, "motivo": "A busca de estatísticas anterior ainda está terminando. Tente de novo em alguns minutos. / "
                                                               "The previous statistics fetch is still finishing. Try again in a few minutes."})
            return self._responder({"ok": True})
        if caminho == "/regras":  # 0.7.33 (dono): grava os critérios desta pessoa (criterios.json), por área
            area, valores, exc, todas = corpo.get("area") or "trabalhista", corpo.get("valores"), corpo.get("exclusoes"), bool(corpo.get("todas"))
            destinos = [a for a in (corpo.get("destinos") or []) if a in preferencias.AREAS]  # 0.7.36 (dono): copiar para as áreas escolhidas
            modo = "acrescentar" if corpo.get("modo") == "acrescentar" else "substituir"
            partes = [p_ for p_ in (corpo.get("partes") or ["valores", "exclusoes"]) if p_ in ("valores", "exclusoes")]
            if not isinstance(valores, dict) or not isinstance(exc, list) or area not in preferencias.AREAS:
                return self._responder({"ok": False, "motivo": "Pedido incompleto: abra os critérios de novo.",
                                        "motivo_en": "Incomplete request: open the criteria again."}, status=400)
            if len(exc) > preferencias.MAX_EXCLUSOES:
                return self._responder({"ok": False, "motivo": f"São {len(exc)} empresas excluídas; o limite é {preferencias.MAX_EXCLUSOES}. Tire algumas e salve de novo.",
                                        "motivo_en": f"There are {len(exc)} excluded companies; the limit is {preferencias.MAX_EXCLUSOES}. Remove some and save again."})
            ruins = [str(e.get("nome") or "") for e in exc if isinstance(e, dict) and str(e.get("nome") or "").strip()
                     and not preferencias.exclusao_valida(e.get("nome"))]
            if ruins:  # 0.7.33 (dono): CPF ou CNPJ digitado tem de ser válido
                return self._responder({"ok": False, "motivo": "CPF ou CNPJ inválido: " + ", ".join(ruins[:3]) + ". Confira os números e salve de novo.",
                                        "motivo_en": "Invalid CPF or CNPJ: " + ", ".join(ruins[:3]) + ". Check the numbers and save again."})
            cortadas = 0
            with _TRAVA_REGRAS:
                try:
                    preferencias.salvar_area(s.pasta, area, valores, exc, todas=todas)
                    if destinos and partes:
                        cortadas = preferencias.copiar_area(s.pasta, area, destinos, modo=modo, partes=partes)
                except ValueError:  # revisão da 0.7.33: criterios.json ilegível e sem cópia boa: não grava uma área por cima
                    return self._responder({"ok": False, "motivo": "O arquivo dos critérios deste computador está danificado e não há cópia boa. Escreva para judicial@solverone.com.br antes de salvar.",
                                            "motivo_en": "This computer's criteria file is damaged and there is no good copy. Write to judicial@solverone.com.br before saving."})
                except OSError:
                    return self._responder({"ok": False, "motivo": "Não consegui gravar os critérios neste computador (pasta do programa sem permissão).",
                                            "motivo_en": "Could not save the criteria on this computer (no permission in the program folder)."})
            return self._responder({"ok": True, "area": area, "todas": todas, "cortadas": cortadas})
        if caminho == "/chamado":  # 0.7.33 (dono): chamado pelo AssistONE, para a central de feedback do RootifyONE
            if not CHAMADO_LIGADO:
                return self._responder({"ok": False, "desligado": True, "motivo": "O chamado pelo programa ainda não está disponível. Escreva para judicial@solverone.com.br.",
                                        "motivo_en": "Tickets from the program are not available yet. Write to judicial@solverone.com.br."}, status=403)
            import uuid
            cat, texto = str(corpo.get("categoria") or ""), str(corpo.get("texto") or "").strip()
            if cat not in conta.CATEGORIAS_CHAMADO or not texto:
                m_ = MOTIVOS_CHAMADO["dados_invalidos"]
                return self._responder({"ok": False, "motivo": m_[0], "motivo_en": m_[1]}, status=400)
            trilha = corpo.get("trilha") if isinstance(corpo.get("trilha"), list) else []
            dados = {"categoria": cat, "texto": texto[:4000], "pode_responder": bool(corpo.get("pode_responder")),
                     "com_sistema": corpo.get("com_sistema", True) is not False, "trilha": trilha if corpo.get("com_tela", True) is not False else [],
                     "cliente_id": uuid.uuid4().hex, "quando_cliente": dt.datetime.now().astimezone().isoformat(timespec="seconds")}
            for k in ("tela", "titulo_tela", "funcao", "idioma", "fuso"):
                if corpo.get("com_tela", True) is not False or k in ("idioma", "fuso"):
                    dados[k] = str(corpo.get(k) or "")[:200]
            r = conta.enviar_chamado(s.config(), VERSAO, dados)
            if not r.get("sem_internet"):  # com internet, os que ficaram na fila saem junto (sem internet, não espera duas vezes)
                enviar_pendentes(s.pasta, s.config())
            if r.get("ok"):
                guardar_chamado(s.pasta, dados, r.get("numero"))
                return self._responder({"ok": True, "numero": r.get("numero")})
            if r.get("sem_internet"):
                with _TRAVA_CHAMADOS:
                    arq = os.path.join(s.pasta, "saida", "chamados-pendentes.json")
                    _gravar_lista_json(arq, _lista_json(arq) + [dados])
                return self._responder({"ok": False, "fila": True,
                                        "motivo": "Sem internet: o chamado não foi enviado. Ele fica guardado e sai sozinho quando o programa abrir com internet.",
                                        "motivo_en": "No internet: the ticket was not sent. It is kept and goes out by itself when the program opens with internet."})
            m_ = MOTIVOS_CHAMADO.get(r.get("motivo"), ("A SolverONE não respondeu agora. Tente de novo em alguns minutos.",
                                                      "SolverONE did not answer now. Try again in a few minutes."))
            return self._responder({"ok": False, "motivo": m_[0], "motivo_en": m_[1]})
        if caminho == "/copia-planilha":
            cfg = s.config()
            ok, resultado = compartilhar.gerar_copia(cfg)
            if ok:
                s.ultima_copia = resultado  # 0.7.18: a tela oferece "Abrir a cópia" e "Abrir a pasta"
            if ok and corpo.get("abrir", False):
                abrir_no_windows(resultado)
            return self._responder({"ok": ok, "caminho" if ok else "motivo": resultado})
        if caminho in ("/area-logada/preparar", "/area-logada/simular"):  # 0.7.46: passo 1 (simular) e passo 2 (preparar)
            from . import contatos as ct
            cfg = s.config()
            banco = bd.Banco(s.caminho_db)
            pedidos_ = list(dict.fromkeys(str(x) for x in (corpo.get("processos") or []) if isinstance(x, (str, int))))
            total_pedido, pedidos_ = len(pedidos_), pedidos_[:AREA_NA_CONTA]  # 0.7.60: o teto fica, e a tela diz quantos ficaram de fora
            por_id = radar.itens_de(cfg, banco, pedidos_)  # 0.7.48: só os escolhidos (antes remontava o Arquivo inteiro)
            ordem = [x for x in pedidos_ if x in por_id]
            limite = limite_por_pedido(cfg["radar"])
            modo = corpo.get("modo") if corpo.get("modo") in ("marcados", "primeiros", "proximos") else "marcados"
            n = config.inteiro(corpo.get("n", limite), limite, 1, limite) if modo != "marcados" else limite
            dados = corpo.get("dados") if isinstance(corpo.get("dados"), dict) else None
            area = banco.area_por_processo()
            nada = {(p_, d_) for p_, d_ in banco.con.execute("SELECT processo, dado FROM area_logada WHERE resultado = 'nao_consta'")}
            faltas, total_falta = {}, 0
            for pid in ordem:
                if modo == "proximos" and (area.get(pid) or {}).get("estado") not in (None, "", "tentar"):
                    continue
                f = [d for d in ct.filtrar_falta(ct.faltando(por_id[pid]), dados) if (pid, d) not in nada]  # o que não existe no processo não se pede de novo
                if f:
                    total_falta += 1
                    if len(faltas) < n:
                        faltas[pid] = f
            q = len(faltas)
            resumo = {"ok": True, "quantos": q, "lotes": ct.lotes_de(q), "limite": limite, "com_falta": total_falta,
                      "fora_do_limite": max(0, total_falta - q), "minutos": max(1, round(q * 20 / 60)) if q else 0, "pedidos": total_pedido, "na_conta": len(pedidos_), "cortados": total_pedido - len(pedidos_)}
            if caminho == "/area-logada/simular" or not q:
                return self._responder(resumo)
            import uuid
            ident = dt.datetime.now().strftime("%H%M%S") + uuid.uuid4().hex[:4]
            itens = [por_id[p_] for p_ in faltas]
            caminho_md, q, texto = ct.preparar_v1(itens, s.pasta, marca(s.pasta)["nome"], limite, faltas=faltas, ident=ident)
            banco.area_registrar_pedido(ident, ct.preparar_v1.ultimo["faltas"], ct.preparar_v1.ultimo["lotes"], caminho_md, str(corpo.get("ferramenta") or ""))
            banco.registrar_acao(cfg["usuario"].get("email", ""), "area_logada:pedido", ident, "", f"{q} processos", q)
            banco.con.commit()
            return self._responder(dict(resumo, id=ident, caminho=caminho_md, texto=texto, quantos=q, pendente=banco.area_pedido(ident)))
        if caminho == "/empresas/processos":  # 0.7.49 (dono): agrupar por empresa traz também os processos anteriores de cada empresa
            banco = bd.Banco(s.caminho_db)
            try:
                emp_ = corpo.get("empresas") if isinstance(corpo.get("empresas"), list) else []
                if len(emp_) > 40:  # 0.7.60: a tela pede em blocos; nada é cortado sem dizer
                    return self._responder({"ok": False, "motivo": f"São {len(emp_)} empresas de uma vez; o máximo é 40.", "motivo_en": f"That is {len(emp_)} companies at once; the maximum is 40."})
                chaves = [c for c in emp_ if isinstance(c, dict)]
                return self._responder({"ok": True, "empresas": radar.processos_das_empresas(s.config(), banco, chaves, str(corpo.get("alcance") or "hibrido"))})
            finally:
                banco.con.close()
        if caminho in ("/empresas/cnpj-provavel", "/empresas/usar-cnpj", "/empresas/copiar-contato", "/contatos/desfazer-copia"):  # 0.7.50
            banco = bd.Banco(s.caminho_db)
            try:
                quem = s.config()["usuario"].get("email", "")
                nome_, cnpj_ = str(corpo.get("nome") or "")[:200], str(corpo.get("cnpj") or "")[:20]
                if caminho == "/empresas/cnpj-provavel":
                    return self._responder({"ok": True, "sugestao": radar.cnpj_provavel(banco, nome_)})
                if caminho == "/empresas/usar-cnpj":
                    from . import documento
                    if not documento.valido(cnpj_):
                        return self._responder({"ok": False, "motivo": "CNPJ inválido.", "motivo_en": "Invalid tax ID."})
                    return self._responder({"ok": True, "processos": radar.usar_cnpj(banco, nome_, cnpj_, quem)})
                if caminho == "/empresas/copiar-contato":
                    try:
                        dias_ = max(1, min(3660, int(corpo.get("dias") or 90)))
                    except (TypeError, ValueError):
                        dias_ = 90
                    return self._responder(dict(radar.copiar_contato_empresa(s.config(), banco, str(corpo.get("chave") or "")[:120], dias_, cnpj_, nome_, quem), ok=True))
                ids_ = corpo.get("ids") if isinstance(corpo.get("ids"), list) else []
                try:
                    bd.recusar_acima(len(ids_))
                except ValueError as e:
                    return self._responder({"ok": False, "motivo": str(e)})
                return self._responder({"ok": True, "desfeitos": banco.desfazer_copia(ids_)})
            finally:
                banco.con.close()
        if caminho == "/troca/estado":  # 0.7.53 (decisão 64): o botão "Trazer do escritório (N)"; aproveita e manda o que este fez
            from . import troca  # revisão (L1): é POST com o cabeçalho X-LexSuite, porque grava na pasta
            try:
                b_ = bd.Banco(s.caminho_db)
                with _TRAVA_TROCA:
                    troca.exportar(b_, s.config())
                return self._responder(dict(troca.pendentes(b_, s.config()), ok=True))
            except Exception:  # noqa: BLE001 - pasta fora do ar: o botão simplesmente não aparece
                return self._responder({"ok": True, "n": 0, "de": [], "ate": ""})
        if caminho == "/troca/juntar":  # 0.7.53 (decisão 64): "Trazer do escritório"
            from . import troca
            if s.leitura_ativa():  # 0.7.56 (revisão): também a leitura em processo à parte
                return self._responder({"ok": False, "motivo": "Espere a leitura terminar. / Wait for the reading to finish."})
            try:
                parar_fontes(s.pasta, ceder=True)  # 0.7.58
                b_ = bd.Banco(s.caminho_db)
                with _TRAVA_TROCA:
                    n = troca.juntar(b_, s.config())
                if n:
                    s.planilha_depois()
                return self._responder({"ok": True, "n": n})
            except Exception as e:  # noqa: BLE001 - pasta fora do ar
                return self._responder({"ok": False, "motivo": f"A pasta do escritório não respondeu ({e.__class__.__name__}). / The office folder did not answer."})
        if caminho == "/completar":  # 0.7.51 (decisão do dono): "Tentar de novo" de uma fonte pública (CNJ, histórico do Diário)
            procs_ = [str(x)[:40] for x in (corpo.get("processos") or []) if x]
            if len(procs_) > 200:  # 0.7.60: recusa com o número, em vez de fazer só uma parte
                return self._responder({"ok": False, "motivo": f"São {len(procs_)} processos de uma vez; o máximo é 200.",
                                        "motivo_en": f"That is {len(procs_)} cases at once; the maximum is 200."})
            if not procs_:
                return self._responder({"ok": False, "motivo": "Nenhum processo.", "motivo_en": "No case."})
            banco, regras_ = bd.Banco(s.caminho_db), radar.regras_da_fila(s.config()["radar"])
            try:
                banco.pedir_de_novo(procs_)
                esp_ = radar.espera_do_cnj(banco, dt.datetime.now(), regras_, procs_)
            finally:
                banco.con.close()
            extra_ = {"espera": esp_[0], "espera_en": esp_[1]} if esp_ else {}  # 0.7.58: o histórico do Diário é consultado mesmo assim
            if s.leitura_ativa():
                return self._responder(dict(extra_, ok=True, na_leitura=True))  # a leitura em andamento pega o pedido
            if not _TRAVA_FONTES.acquire(blocking=False):
                return self._responder(dict(extra_, ok=True, na_fila=True))

            def _completar():
                try:
                    b_ = bd.Banco(s.caminho_db)
                    try:
                        radar.completar_fontes(b_, dt.datetime.now(), procs_, aviso=lambda *_: None, tempo_max=60,
                                               regras=regras_, so=procs_)
                    finally:
                        b_.con.close()
                except Exception:  # noqa: BLE001 - fica para a próxima leitura
                    pass
                finally:
                    _TRAVA_FONTES.release()
            threading.Thread(target=_completar, daemon=True).start()
            return self._responder(dict(extra_, ok=True, comecou=True))
        if caminho == "/regras/excluir-uma":  # 0.7.50 (decisão 49): "Excluir esta empresa" no cabeçalho do bloco
            area_ = corpo.get("area") if corpo.get("area") in preferencias.AREAS else "trabalhista"
            nome_, cnpj_ = str(corpo.get("nome") or "").strip()[:200], str(corpo.get("cnpj") or "").strip()[:20]
            if not nome_ and not cnpj_:
                return self._responder({"ok": False, "motivo": "Empresa sem nome.", "motivo_en": "Company without a name."})
            with _TRAVA_REGRAS:
                try:
                    vals_, exc_ = preferencias.criterios_da_area(s.pasta, area_)
                    exc_ = list(exc_) + [{"nome": nome_ or cnpj_, "cnpj": cnpj_ or None, "motivo": "Excluída pelo agrupamento por empresa"}]
                    preferencias.salvar_area(s.pasta, area_, vals_, exc_)
                except (ValueError, OSError):
                    return self._responder({"ok": False, "motivo": "Não consegui gravar a exclusão neste computador.", "motivo_en": "Could not save the exclusion on this computer."})
            return self._responder({"ok": True})
        if caminho == "/area-logada/cancelar":
            banco = bd.Banco(s.caminho_db)
            banco.area_cancelar(str(corpo.get("id") or "")[:40])
            return self._responder({"ok": True, "pendente": banco.area_pedido()})
        if caminho == "/area-logada/estado":
            banco = bd.Banco(s.caminho_db)
            pend_, texto_ = banco.area_pedido(), ""
            arq_ = (pend_ or {}).get("arquivo") or ""
            pasta_ok = os.path.realpath(os.path.join(s.pasta, "saida", "contatos"))
            if arq_ and os.path.realpath(arq_).startswith(pasta_ok + os.sep):  # 0.7.48: o círculo 2 mostra o pedido de novo (só da pasta do programa)
                try:
                    with open(arq_, encoding="utf-8") as f_:
                        texto_ = f_.read(2_000_000)
                except OSError:
                    texto_ = ""
            return self._responder({"ok": True, "pendente": pend_, "tem_resposta": banco.area_tem_resposta(), "texto": texto_,
                                    "historico": banco.area_pedidos(5), "limite": limite_por_pedido(s.config()["radar"])})
        if caminho == "/area-logada/resposta":  # 0.7.46: passo 3 → passo 4 (texto colado ou arquivo .md/.txt/.zip)
            from . import contatos as ct
            import base64
            texto, nome_arq = str(corpo.get("texto") or ""), str(corpo.get("arquivo_nome") or "")[:120]
            if corpo.get("arquivo_b64"):
                try:
                    texto = ct.ler_arquivo(nome_arq, base64.b64decode(str(corpo["arquivo_b64"])[: ct.ARQ_MAX * 2], validate=False))
                except (ValueError, TypeError) as e:
                    return self._responder({"ok": False, "motivo": str(e)})
            return self._responder(ler_resposta_area(s, texto[:5_000_000], nome_arq))
        if caminho == "/fichas":  # 0.7.60: "Baixar a lista" pede os processos inteiros em blocos
            lista = [str(x)[:40] for x in (corpo.get("processos") if isinstance(corpo.get("processos"), list) else []) if isinstance(x, (str, int))]
            if len(lista) > radar.FICHAS_POR_PEDIDO:
                return self._responder({"ok": False, "motivo": f"São {len(lista)} processos de uma vez; o máximo é 2.000 por pedido.",
                                        "motivo_en": f"That is {len(lista)} cases at once; the maximum is 2,000 per request."})
            achadas = radar.fichas(s.config(), bd.Banco(s.caminho_db), lista)
            return self._responder({"ok": True, "itens": [achadas[p] for p in dict.fromkeys(lista) if p in achadas]})
        if caminho == "/contatos/preparar":
            from . import contatos as ct
            cfg = s.config()
            pagina = radar.montar_radar(cfg, bd.Banco(s.caminho_db), dias=90)
            quero = {str(x) for x in (corpo.get("processos") or []) if isinstance(x, (str, int))}
            itens = [i for i in pagina["itens"] if not quero or i["processo"] in quero]
            # 0.7.16: o pedido traz, em cada processo, só o que falta, e pede a "RESPOSTA PARA O RADAR v1" (qualquer extensão de IA)
            caminho_md, n, texto = ct.preparar_v1(itens, s.pasta, marca(s.pasta)["nome"], config.inteiro(cfg["radar"].get("area_logada_por_dia", 30), 30, 1, 365))
            if corpo.get("abrir_pasta", not quero):
                abrir_no_windows(os.path.dirname(caminho_md))
            return self._responder({"ok": True, "caminho": caminho_md, "quantos": n, "texto": texto})
        if caminho == "/valor":  # 0.7.16: valor da causa digitado no cartão fica no programa (antes, só no navegador)
            banco = bd.Banco(s.caminho_db)
            proc = str(corpo.get("processo") or "")[:40]
            bruto = str(corpo.get("valor") if corpo.get("valor") is not None else "").strip()
            valor = None
            if bruto:
                try:
                    valor = float(bruto.replace("R$", "").replace(" ", "").replace(".", "").replace(",", ".")) if "," in bruto else float(bruto)
                except ValueError:
                    return self._responder({"ok": False, "motivo": "Valor fora do formato. / Invalid value."}, status=400)
                if not 0 < valor < 1e11:
                    return self._responder({"ok": False, "motivo": "Valor fora do formato. / Invalid value."}, status=400)
            ok = banco.completar(proc, "valor_causa", valor, "digitado", perfil=s.config()["usuario"].get("email", ""))
            if ok:
                s.planilha_depois()
            return self._responder({"ok": ok, "valor": valor})
        if caminho == "/contatos/colar":
            from . import contatos as ct
            banco = bd.Banco(s.caminho_db)
            empresas = {}
            for l in banco.todos_leads():
                emp = (l.get("empresa_receita") or {}).get("razao_social") or (l.get("empresas") or [""])[0]
                empresas[l["processo"]] = emp
            texto = str(corpo.get("texto") or "")[:200000]
            extra = {}
            if ct.e_resposta_v1(texto):  # 0.7.46: o leitor novo (vários blocos, lotes, relatório)
                return self._responder(ler_resposta_area(s, texto, str(corpo.get("arquivo") or "")[:120]))
            aceitas, recusadas = ct.colar(texto, empresas)
            novas = sum(1 for c in aceitas if banco.guardar_contato(_autoria(s, c)))
            banco.registrar_colagem(s.config()["usuario"].get("email", ""), str(corpo.get("arquivo") or "")[:120], novas, len(recusadas),
                                    "; ".join(f"linha {r['linha']}: {r['motivo']}" for r in recusadas)[:2000])
            s.planilha_depois()
            return self._responder(dict({"ok": True, "aceitas": novas, "repetidas": len(aceitas) - novas, "recusadas": recusadas[:200]}, **extra))
        if caminho == "/abrir":
            cfg = s.config()
            base = compartilhar.pasta_base(cfg)
            planilha = preferencias.caminho(base) if base else ""
            if corpo.get("o_que") == "pasta_mae":  # a pasta escolhida, onde aparece a pasta da planilha (para compartilhar)
                alvo = os.path.dirname(base) if base else ""
            elif corpo.get("o_que") == "ultima_copia":  # 0.7.18: a cópia que acabou de ser gerada (só ela)
                alvo = getattr(s, "ultima_copia", "") or ""
            elif corpo.get("o_que") == "pasta_copias":
                alvo = os.path.dirname(getattr(s, "ultima_copia", "") or "") or (os.path.join(base, compartilhar.PASTA_COPIAS_TRABALHO) if base else "")
            elif corpo.get("o_que") == "registro":  # 0.7.29: o arquivo do registro (abre no Bloco de Notas)
                alvo = os.path.join(s.pasta, "saida", "registro.txt")
                if not os.path.exists(alvo):
                    return self._responder({"ok": False, "motivo": "Ainda não há registro.", "motivo_en": "There is no log yet."})
            elif corpo.get("o_que") == "copias":  # 0.7.16: a pasta das cópias de segurança
                alvo = armazenamento.pasta_copias(base)
                if alvo:
                    os.makedirs(alvo, exist_ok=True)
            else:
                alvo = planilha if corpo.get("o_que") == "planilha" else (os.path.dirname(planilha) if planilha else "")
            em_uso = False
            if corpo.get("o_que") == "planilha" and alvo and os.path.exists(alvo):
                em_uso = not planilha_mod.marcar_se_livre(alvo)  # 0.7.25: aberta para editar noutro lugar? não marca agora
                if abrir_so_leitura(alvo):
                    return self._responder({"ok": True, "so_leitura": True, "em_uso": em_uso})
            if abrir_no_windows(alvo):
                return self._responder({"ok": True, "em_uso": em_uso})
            return self._responder({"ok": False, "motivo": "A planilha ainda não existe. Confira a pasta das planilhas em Configurações e faça uma leitura.",
                                    "motivo_en": "The spreadsheet does not exist yet. Check the spreadsheet folder in Settings and run a reading.", "falta": True,
                                    "caminho": planilha})
        if caminho == "/testar-pasta":
            cfg = s.config()
            pasta = str(corpo.get("pasta") or "").strip()
            sub_ = compartilhar.subpasta_para(cfg, marca(s.pasta)["nome"])
            ok, msg = compartilhar.testar(pasta, sub_, criar=bool(corpo.get("criar")), leve=bool(corpo.get("leve")))
            return self._responder({"ok": ok, "mensagem": msg, "nao_existe": bool(pasta) and not os.path.isdir(pasta),
                                    "alvo": os.path.join(pasta, sub_) if pasta else "",
                                    "no_drive": compartilhar.no_google_drive(pasta)})
        if caminho == "/gravar-planilha":
            if not compartilhar.pasta_base(s.config()):
                return self._responder({"ok": False, "motivo": "Escolha a pasta da planilha em Configurações."})
            recados = []
            ok = radar.regravar_planilha(s.config(), bd.Banco(s.caminho_db), s.pasta, VERSAO, recados.append)
            if not ok:
                s.planilha_depois()
            if ok and s.estado.situacao:
                s.estado.situacao.pop("aviso_planilha", None)
            return self._responder({"ok": ok, "motivo": " ".join(x.strip() for x in recados)[-300:]})
        if caminho == "/reiniciar":
            return self._responder({"ok": reiniciar_depois(s, s.pasta)})
        if caminho == "/escolher-pasta":
            pasta = escolher_pasta(str(corpo.get("inicio") or ""))
            return self._responder({"ok": bool(pasta), "pasta": pasta})
        if caminho == "/atualizar":
            if s.leitura_ativa():  # 0.7.56 (revisão): também a leitura em processo à parte
                return self._responder({"ok": False, "motivo": "espere a rodada terminar"})
            if not esperar_fontes(s.pasta):  # 0.7.58: não troca os arquivos com a etapa do CNJ andando
                return self._responder({"ok": False, "motivo": "O CNJ ainda está respondendo a um pedido: tente de novo em instantes.",
                                        "motivo_en": "The CNJ is still answering a request: try again in a moment."})
            recados = []
            resultado = atualizar.atualizar(s.pasta, s.config(), VERSAO, recados.append, instalar_agora=bool(corpo.get("instalar", True)))
            resultado["recados"] = recados
            return self._responder(resultado)
        if caminho == "/rodar":
            em_seguida = bool(corpo.get("em_seguida")) and s.leitura_ativa()
            if s.hist.get("rodando") and not em_seguida:  # 0.7.18 (revisão): não lê o Diário de hoje com as estatísticas antigas baixando
                return self._responder({"ok": False, "motivo": "As estatísticas dos meses anteriores estão sendo lidas: clique em Parar no Painel "
                                                                "ou espere terminar. / Previous months' statistics are being read: stop them or wait."})
            if getattr(s, "limpando", False):  # 0.7.58: "Limpar o banco agora" compacta, e a leitura não teria como gravar
                return self._responder({"ok": False, "motivo": "Os dados do programa estão sendo limpos e compactados: tente de novo em instantes.",
                                        "motivo_en": "The program data is being cleaned up and compacted: try again in a moment."})
            if not tribunais.validar(s.config()["radar"].get("tribunais")):
                return self._responder({"ok": False, "motivo": "nenhum tribunal escolhido", "motivo_en": "no court chosen"})
            try:
                dias = config.inteiro(corpo["dias"], None, 0, 10) if corpo.get("dias") is not None else None
            except (TypeError, ValueError, OverflowError):
                dias = None
            if not _TRAVA_REGRAS.acquire(blocking=False):  # 0.7.29: o motivo certo, em vez de "já está rodando"
                return self._responder({"ok": False, "motivo": "A planilha está sendo gravada agora: tente de novo em instantes.",
                                        "motivo_en": "The spreadsheet is being saved right now: try again in a moment."})
            _TRAVA_REGRAS.release()
            if em_seguida:  # 0.7.57 (dono): "Ler em seguida": começa quando a leitura de agora terminar
                s.enfileirar("leitura")
                return self._responder({"ok": True, "na_fila": True})
            comecou = s.rodar(dias)
            return self._responder({"ok": comecou, "motivo": "" if comecou else "já está rodando", "motivo_en": "" if comecou else "already running"})
        return self._responder({"erro": "não existe"}, status=404)


_TRAVA_FONTES = threading.Lock()  # 0.7.51: um "Tentar de novo" por vez
_TRAVA_TROCA = threading.Lock()  # 0.7.53: uma junção ou exportação da troca por vez neste computador


# Ramos oferecidos na tela: só a frente trabalhista por enquanto (os TJs e TRFs são de outras frentes).
FRENTES = ("Trabalhista",)
ARQUIVO_NA_TELA = 5000  # 0.7.16: quantas ações do Arquivo vão à tela de uma vez (a busca vai ao programa)
AREA_NA_CONTA = 5000  # processos olhados num pedido à área logada (cada pedido leva até 50)
MARCA_PADRAO = {"nome": "RADAR JUDICIAL", "curto": "RADAR", "destaque": "IA"}


def marca(pasta):
    """Nome do produto (marca.json do pacote, gerado de docs/marca.json): exatamente como o dono escreveu."""
    try:
        with open(os.path.join(pasta, "marca.json"), encoding="utf-8") as f:
            m = json.load(f)
        nome = " ".join(str(m.get("nome") or "").split())[:40]
        if nome:
            return {"nome": nome, "curto": " ".join(str(m.get("curto") or "").split())[:40] or nome.split(" ")[0],
                    "destaque": str(m.get("destaque") or "")[:10]}
    except (OSError, ValueError, AttributeError):
        pass
    return dict(MARCA_PADRAO)


def excel_exe():
    """Caminho do Excel pelo registro do Windows (App Paths), ou ''."""
    if os.name != "nt":
        return ""
    try:
        import winreg
        for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(raiz, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe") as k:
                    valor = winreg.QueryValue(k, None)
                    if valor and os.path.exists(valor.strip('"')):
                        return valor.strip('"')
            except OSError:
                continue
    except ImportError:
        pass
    return ""


def abrir_so_leitura(caminho):
    """0.7.14: abre a planilha no Excel em modo somente leitura (/r), para quem olha não travar a gravação do robô.
    Sem Excel (ou fora do Windows), devolve False e quem chamou abre do jeito normal."""
    exe = excel_exe()
    if not exe or not caminho or not os.path.exists(caminho):
        return False
    import subprocess  # nosec B404 - só abre o Excel do próprio Windows com a planilha do programa
    subprocess.Popen([exe, "/r", caminho], close_fds=True)  # nosec B603 - lista fixa, sem shell
    return True


def abrir_no_windows(caminho):
    """Abre um arquivo ou pasta com o programa padrão do Windows (Excel, Explorador). Só caminhos que o próprio
    programa conhece: a planilha e a pasta dela."""
    if os.name != "nt" or not caminho or not os.path.exists(caminho):
        return False
    os.startfile(caminho)  # nosec B606 - caminho vem do config (planilha do próprio programa), nunca do pedido
    return True


def personalizar_manual(html, cfg):
    """Troca os marcadores do manual pelo bloco do papel da pessoa (texto escapado); sem saudação com nome."""
    import html as h
    u = cfg.get("usuario") or {}
    papel = u.get("papel", "")
    ola = ""  # teste do dono (0.7.30): o manual é genérico, sem o nome da pessoa nem do escritório
    bloco = ""
    if papel in PARA_VOCE:
        itens = "".join(f"<li>{h.escape(t)}</li>" for t in PARA_VOCE[papel])
        bloco = f"<div class=\"caixa\"><b>Para você, {h.escape(papel.lower())}</b><ul>{itens}</ul></div>"
    return html.replace("<!--OLA-->", ola, 1).replace("<!--PARA_VOCE-->", bloco, 1)


def _finito(v):
    """0.7.27 (revisão): número finito ou None (Infinity e NaN escritos à mão no config.json gerariam JSON inválido)."""
    import math
    try:
        f = float(v)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(f) and not isinstance(v, bool) else None


def _retomar_de(banco):
    """0.7.59: {tribunal: dia} de onde a próxima leitura recomeça, para a faixa escrever o mesmo que o programa faz."""
    try:
        return radar.a_retomar(banco)
    except Exception:  # noqa: BLE001 - só texto da tela
        return {}


# 0.7.56 (parte D): pedidos que não mudam o que o /dados guarda por 5 minutos (situação, valor e abrir só mexem nos processos)
_NAO_MUDA_FIXO = {"/situacao", "/fila/cancelar", "/desfazer", "/valor", "/abrir", "/abrir-em-aba", "/chamado", "/testar-pasta", "/area-logada/estado",
                  "/limpeza/estado", "/estatisticas/parar", "/interromper", "/troca/estado", "/fichas"}


def _armazenamento(s, cfg, banco, esp):
    try:
        sit = armazenamento.situacao(cfg, banco, s.pasta, esp=esp)
        ult_ = banco.execucoes("limpeza", 1)  # 0.7.48: a última limpeza (automática ou "Limpar o banco agora")
        sit["limpeza"] = {"ultima": ult_[0] if ult_ else {}, "rodando": bool(getattr(s, "limpando", False))}
        return sit
    except Exception:  # noqa: BLE001 - o retrato do armazenamento nunca derruba a tela
        return {}


def _montar_parte_fixa(s, cfg, banco):
    """0.7.56 (parte D): a parte do /dados que não depende do período (o mesmo conteúdo de antes, montado num lugar só)."""
    from . import historico as _hist
    r = cfg["radar"]
    fixo = {"totais_dia": totais_por_dia(banco, 90)}  # 0.7.40 (dono): "Processos por dia" com o "Último mês"
    # 0.7.58: só o tamanho do arquivo; contar a tabela (1,4 milhão de processos) fica para quem abre o Armazenamento ou o Arquivo
    fixo["espaco"] = {"bytes": banco.tamanho(), "tem": bool(banco.con.execute("SELECT 1 FROM leads LIMIT 1").fetchone())}
    fixo["armazenamento"] = _armazenamento(s, cfg, banco, fixo["espaco"])
    hs = _hist.situacao(banco)  # 0.7.18: estatísticas dos meses anteriores (sazonalidade)
    escolhidos = tribunais.validar(r.get("tribunais"))
    hs.update({"por_mes": _hist.por_mes(banco, escolhidos), "por_semana": _hist.por_dia_da_semana(banco, escolhidos),
               "outros_tribunais": _hist.outros_tribunais(banco, escolhidos), "rodando": {}})
    fixo["historico"] = hs
    crit = banco.execucoes("criterio", 1)
    fixo["criterio"] = crit[0] if crit else {}
    ultimo = banco.execucoes("retorno", 1)
    fixo["retorno"] = ultimo[0] if ultimo else {}
    try:  # 0.7.53 (decisão 60): a última amostra de formato de cada fonte, exatamente como vai à SolverONE
        from . import amostras as _am
        fixo["amostras"] = _am.previa(banco)
    except Exception:  # noqa: BLE001
        fixo["amostras"] = {}
    # 0.7.36 (dono): a faixa do Painel avisa quando a última leitura falhou; uma leitura grava uma linha por tribunal com a
    # mesma hora, então olha todas as linhas dessa hora e mostra a que falhou (revisão)
    tent = banco.execucoes("tentativa", 300)  # revisão: cabe uma leitura de todos os tribunais
    ult = [x for x in tent if tent and (x.get("quando_local") or x.get("quando")) == (tent[0].get("quando_local") or tent[0].get("quando"))]
    ruins = [x for x in ult if x.get("causa") not in ("ok", "ainda_nao_liberado_3h", "nao_publicado", "interrompida")]
    fixo["ultima_tentativa"] = _com_origem(s, [dict((ruins or ult or [{}])[0])])[0]
    if ruins:  # 0.7.44 (dono): a faixa vermelha diz até que dia aquele tribunal já foi lido (nada se perdeu)
        boa = next((x for x in tent if x.get("tribunal") == ruins[0].get("tribunal") and x.get("causa") == "ok" and x.get("leu_ate")), None)
        if boa:
            fixo["ultima_tentativa"]["ok_ate"] = boa["leu_ate"]
    fixo.update({"_agendado": agendar.agendado(), "_ultima_ok": radar.ultima_leitura_ok(banco), "_retomar_de": _retomar_de(banco), "_ultima_em": _ultima_em(s, banco),
                 "_primeira": radar.primeira_leitura(banco)})
    return fixo


def _medir_dados(s, banco, dias, visao, t0, tamanho, itens):
    """0.7.56 (desenho, parte D): tempo de montagem e tamanho de cada /dados no registro técnico (só números), para desenhar a
    0.7.58 com dado real. Gravação ocupada não atrapalha a tela: fica sem a medida. No máximo uma a cada 10 minutos por período
    e visão (Arquitetura, 23/Dez), para o registro técnico não crescer a cada pedido."""
    import time as _tm
    if _tm.monotonic() < s.medidas.get((dias, visao), 0):
        return
    s.medidas[(dias, visao)] = _tm.monotonic() + 600
    try:
        banco.con.execute("PRAGMA busy_timeout = 1000")
        banco.registrar("dados_medida", {"dias": dias, "visao": visao, "ms": round((_tm.perf_counter() - t0) * 1000),
                                         "kb": round(tamanho / 1024), "itens": itens})
    except Exception:  # noqa: BLE001
        pass


def _ultima_em(s, banco=None):
    """0.7.55 (dono): data e hora da última leitura que deu certo, para o "Atualizado em" dos quadros do Painel.
    0.7.56 (ressalva 2 da Operação): só leitura completa; a interrompida no meio não conta."""
    try:
        if banco is not None:
            return next((str(e.get("quando") or "")[:19] for e in banco.execucoes("radar", 30) if e.get("resultado") == "ok"), "")
        return str((s.ultima_do_banco() or {}).get("quando") or "")[:19]
    except Exception:  # noqa: BLE001 - só texto da tela
        return ""


def _dias_para_tras(r):
    """0.7.21 (revisão): o mesmo limite do POST /config (0 a 10); texto ou lista no config.json não derruba a tela."""
    return config.inteiro(r.get("dias_para_tras", 1), 1, 0, 10)


# 0.7.21: texto do erro das estatísticas antigas antes de o aviso técnico chegar à SolverONE (sem promessa de aviso)
_ERRO_HIST_NEUTRO = {"pt": "As estatísticas dos meses anteriores pararam por um problema no programa. O que já foi lido ficou guardado; "
                           "tente de novo mais tarde e, se continuar, fale com judicial@solverone.com.br.",
                     "en": "Previous months statistics stopped because of a program problem. What was already read is saved; "
                           "try again later and, if it persists, contact judicial@solverone.com.br."}

_ESCOLHER_PS = ("Add-Type -AssemblyName System.Windows.Forms; [Console]::OutputEncoding = [Text.Encoding]::UTF8; "
                "$f = New-Object System.Windows.Forms.Form; $f.TopMost = $true; $f.ShowInTaskbar = $true; $f.Opacity = 0; "
                "$f.StartPosition = 'CenterScreen'; $f.Text = $env:LEXSUITE_TITULO; $f.Show(); $f.Activate(); $f.BringToFront(); "
                "$d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = $env:LEXSUITE_TITULO; "
                "$d.ShowNewFolderButton = $true; if ($env:LEXSUITE_INICIO) { $d.SelectedPath = $env:LEXSUITE_INICIO }; "
                "if ($d.ShowDialog($f) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }; $f.Close()")


def escolher_pasta(inicio=""):
    """Abre a janela de pastas do Windows e devolve a pasta escolhida ("" se cancelou ou fora do Windows)."""
    if os.name != "nt":
        return ""
    import subprocess  # nosec B404 - só powershell, sem shell, comando fixo; o texto vai por variável de ambiente
    env = dict(os.environ, LEXSUITE_TITULO="Escolha a pasta das planilhas / Choose the spreadsheet folder",
               LEXSUITE_INICIO=inicio if os.path.isdir(inicio) else "")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command", _ESCOLHER_PS],  # nosec B603 B607
                           capture_output=True, stdin=subprocess.DEVNULL, env=env, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        pasta = r.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    return pasta if pasta and os.path.isdir(pasta) else ""


def titulo_janela(texto):
    """Título da janela preta no Windows (lembra que ela precisa ficar aberta)."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(str(texto)[:80])
        except (OSError, AttributeError):
            pass


def navegador_app():
    """Chrome ou Edge deste computador, para abrir a tela como janela de aplicativo (sem barra de endereço)."""
    if os.name != "nt":
        return ""
    bases = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
        for b in bases:
            exe = os.path.join(b, rel) if b else ""
            if exe and os.path.isfile(exe):
                return exe
    return ""


def abrir_janela(url, aba=False):
    """Abre a tela numa janela própria, com o nome e o ícone do produto e sem o endereço 127.0.0.1 à vista.
    Sem Chrome nem Edge, abre no navegador padrão. 0.7.14: aba=True abre numa aba comum do navegador (opção do escritório)."""
    if aba:
        webbrowser.open(url)
        return True
    exe = navegador_app()
    if exe:
        try:
            import subprocess  # nosec B404 - só o navegador, sem shell, argumentos fixos
            subprocess.Popen([exe, f"--app={url}", "--window-size=1320,900"], close_fds=True)  # nosec B603
            return True
        except OSError:
            pass
    webbrowser.open(url)
    return False


_ATALHO_PS = ("$w = New-Object -ComObject WScript.Shell; "
              "foreach ($p in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) { "
              "$f = Join-Path $p ($env:LEXSUITE_NOME + '.lnk'); if (Test-Path $f) { $s = $w.CreateShortcut($f); "
              "$s.Description = $env:LEXSUITE_DESC; "
              # 0.7.29 (dono: sem janela preta): o atalho DESTA pasta passa a abrir o pythonw direto, sem o ABRIR.bat
              "if ($env:LEXSUITE_ALVO -and ($s.WorkingDirectory -eq $env:LEXSUITE_PASTA -or $s.TargetPath -like ($env:LEXSUITE_PASTA + '\\*'))) { "
              "$s.TargetPath = $env:LEXSUITE_ALVO; $s.Arguments = $env:LEXSUITE_ARGS; $s.WorkingDirectory = $env:LEXSUITE_PASTA; $s.WindowStyle = 1 }; "
              "$s.Save() } }")


def atualizar_atalho(pasta):
    """Dica do atalho (ao passar o mouse) com o nome e a versão: "RADAR JUDICIAL 0.7.11". O nome do atalho não muda, para
    não deixar atalhos velhos na área de trabalho a cada versão."""
    if os.name != "nt":
        return False
    import subprocess  # nosec B404 - só powershell, sem shell, comando fixo; nome e versão vão por variável de ambiente
    m = marca(pasta)
    oculto = agendar.executavel_oculto(pasta) if os.path.isfile(os.path.join(pasta, "python", "pythonw.exe")) else ""
    env = dict(os.environ, LEXSUITE_NOME=m["nome"], LEXSUITE_DESC=f"{m['nome']} {VERSAO} - LexSuiteONE",
               LEXSUITE_ALVO=oculto, LEXSUITE_ARGS=f'"{os.path.join(pasta, "lexsuite_robo.py")}" app', LEXSUITE_PASTA=os.path.normpath(pasta))
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _ATALHO_PS], env=env, timeout=30,  # nosec B603 B607
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def tela_atendeu(url, espera_s=13, dormir=None):
    """0.7.29 (dono): a tela pergunta a cada 10 s; se em 13 s ninguém atendeu o "já estava aberto", a janela foi fechada
    (no X, sem "Sair") e quem chamou abre a tela de novo."""
    import time as _t
    dormir = dormir or _t.sleep
    try:
        p = int(url.rstrip("/").rsplit(":", 1)[1])
    except (ValueError, IndexError):
        return False
    for _ in range(int(espera_s * 2)):
        dormir(0.5)
        if not _estado_sonda(p).get("chamado_pendente", True):
            return True
    return False


def chamar_tela(url, cancelar=False):
    """0.7.28: pede à tela já aberta que mostre "O RADAR já estava aberto aqui" e venha para a frente. Com `cancelar`,
    desfaz o pedido (a tela tinha sido fechada no X; a janela nova não deve dizer "já estava aberto")."""
    import http.client
    try:
        p = int(url.rstrip("/").rsplit(":", 1)[1])
        c = http.client.HTTPConnection("127.0.0.1", p, timeout=1)
        c.request("GET", "/chamar?cancelar=1" if cancelar else "/chamar", headers={"X-LexSuite": "1", "X-LexSuite-Sonda": "1", "Host": f"127.0.0.1:{p}"})
        c.getresponse().read(); c.close()
        return True
    except (OSError, ValueError, IndexError):
        return False


def procurar_aberto(portas=None, detalhe=False):
    """Endereço de uma tela do RADAR que já está aberta neste computador ("" se nenhuma). Evita a segunda janela preta
    quando a pessoa clica de novo no atalho."""
    import http.client
    for p in portas or PORTAS:
        try:
            c = http.client.HTTPConnection("127.0.0.1", p, timeout=0.6)
            c.request("GET", "/estado", headers={"X-LexSuite": "1", "X-LexSuite-Sonda": "1", "Host": f"127.0.0.1:{p}"})
            r = c.getresponse()
            d = json.loads(r.read() or b"{}")
            ok = r.status == 200 and "LexSuiteONE" in (r.getheader("Server") or "") and "rodando" in d
            c.close()
            if ok:
                return (f"http://127.0.0.1:{p}/", bool(d.get("tela_ativa"))) if detalhe else f"http://127.0.0.1:{p}/"
        except (OSError, ValueError):
            continue
    return ("", False) if detalhe else ""


def _arquivo_pid(pasta):
    return os.path.join(pasta, "saida", "programa.pid")


def gravar_pid(pasta, porta):
    """0.7.29: sem janela preta, o "Encerrar o RADAR" precisa saber qual processo é a tela (se ela travar)."""
    try:
        os.makedirs(os.path.join(pasta, "saida"), exist_ok=True)
        with open(_arquivo_pid(pasta), "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "porta": int(porta), "pasta": os.path.abspath(pasta)}, f)  # 0.7.30: e de qual pasta
    except OSError:
        pass


def apagar_pid(pasta, porta):
    try:
        with open(_arquivo_pid(pasta), encoding="utf-8") as f:
            d = json.load(f)
        if int(d.get("pid") or 0) == os.getpid() and int(d.get("porta") or 0) == int(porta):
            os.remove(_arquivo_pid(pasta))
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def _pedir_local(porta, rota, metodo="POST"):
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", int(porta), timeout=5)
        c.request(metodo, rota, body="{}" if metodo == "POST" else None,
                  headers={"X-LexSuite": "1", "Host": f"127.0.0.1:{porta}", "Content-Type": "application/json"})
        d = json.loads(c.getresponse().read() or b"{}"); c.close()
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return None


def _pid_na_porta(porta):
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", int(porta), timeout=2)
        c.request("GET", "/estado", headers={"X-LexSuite": "1", "X-LexSuite-Sonda": "1", "Host": f"127.0.0.1:{porta}"})
        d = json.loads(c.getresponse().read() or b"{}"); c.close()
        return int(d.get("pid") or 0) if isinstance(d, dict) else 0
    except (OSError, ValueError, TypeError):
        return 0


def _encerrar_processo(pid):
    import signal
    try:
        if int(pid) in (0, os.getpid()):  # nunca a si mesmo
            return False
        os.kill(int(pid), signal.SIGTERM)  # no Windows: TerminateProcess
        return True
    except (OSError, ValueError, TypeError):
        return False


def _imagem_do_processo(pid):
    """Caminho do executável do processo (Windows: QueryFullProcessImageNameW; Linux: /proc), ou "" se não souber."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return ""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.windll.kernel32
            h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return ""
            try:
                buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
                return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
            finally:
                k.CloseHandle(h)
        except (OSError, AttributeError, ValueError):
            return ""
    try:
        return os.path.realpath(f"/proc/{pid}/exe")
    except OSError:
        return ""


def _e_python(pid):
    """Revisão da 0.7.29 (bloqueio): só se encerra à força um processo cujo executável é o Python."""
    nome = str(_imagem_do_processo(pid) or "").replace("\\", "/").rsplit("/", 1)[-1].lower()  # caminho do Windows ou não
    return nome in ("python.exe", "pythonw.exe") or (os.name != "nt" and nome.startswith("python"))


def _dono_da_porta(porta):
    """Windows: o pid que escuta em 127.0.0.1:porta (netstat -ano), ou 0. Serve para a tela travada que não responde."""
    if os.name != "nt":
        return 0
    import subprocess  # nosec B404 - só o netstat do Windows, lista fixa, sem shell
    try:
        r = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, timeout=20, shell=False,  # nosec B603 B607
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return 0
    return pid_no_netstat((r.stdout or b"").decode("ascii", "replace"), porta)


def pid_no_netstat(texto, porta):
    """O pid que escuta em 127.0.0.1:porta na saída do `netstat -ano` (igual em qualquer idioma: só números e endereços)."""
    for linha in str(texto or "").splitlines():
        partes = linha.split()
        if len(partes) >= 5 and partes[1] == f"127.0.0.1:{int(porta)}" and partes[2] in ("0.0.0.0:0", "*:*"):
            try:
                return int(partes[-1])
            except ValueError:
                return 0
    return 0


def _ler_pid(pasta):
    try:
        with open(_arquivo_pid(pasta), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("pasta") and not _mesma_pasta(d["pasta"], pasta):  # revisão da 0.7.29: programa.pid copiado de outra pasta
            return 0, 0
        return int(d.get("pid") or 0), int(d.get("porta") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0, 0


def _mesma_pasta(a, b):
    return os.path.normcase(os.path.abspath(str(a or ""))) == os.path.normcase(os.path.abspath(str(b or "")))


def encerrar_aberto(pasta, aviso=print, espera_s=15, dormir=None, portas=None):
    """0.7.29 (dono: sem janela preta): "Encerrar o RADAR" do DIAGNOSTICO.bat. Pede à tela DESTA pasta para interromper
    a leitura e sair; se ela não sair, encerra à força só o processo que a própria tela informou, que é o do
    programa.pid e é o Python. A tela travada (não responde) só é encerrada se o Windows confirmar que é ela quem
    escuta na porta do programa.pid. Leitura agendada noutro processo: pede para parar (parar.json) e espera; nunca é
    encerrada à força (o número do processo pode ter sido reaproveitado pelo Windows). Devolve True se havia algo."""
    import time as _t
    dormir = dormir or _t.sleep
    achou = False
    pid_arq, porta_arq = _ler_pid(pasta)
    url = procurar_aberto(portas or ([porta_arq] + [p for p in PORTAS if p != porta_arq] if porta_arq else None))
    porta = int(url.rstrip("/").rsplit(":", 1)[1]) if url else 0
    pasta_tela = _estado_sonda(porta).get("pasta") if url else ""
    if url and not (pasta_tela and _mesma_pasta(pasta_tela, pasta)):
        url = ""  # é o RADAR de outra pasta (ou não disse qual): não é este que se pediu para encerrar
    if url:
        achou = True
        _pedir_local(porta, "/interromper")
        for _ in range(int(espera_s)):
            r = _pedir_local(porta, "/sair")
            if r is None or r.get("ok"):
                break
            dormir(1)
        saiu = False
        for _ in range(12):  # o programa sai meio segundo depois de responder ao /sair
            dormir(0.5)
            saiu = not procurar_aberto([porta])
            if saiu:
                break
        if not saiu:
            pid_tela = _pid_na_porta(porta)
            if pid_tela and pid_tela == pid_arq and porta == porta_arq and processo_vivo(pid_tela) and _e_python(pid_tela):
                saiu = _encerrar_processo(pid_tela)
        aviso("  Tela do RADAR encerrada. / RADAR screen closed." if saiu else MSG_NAO_ENCERROU)
    elif pid_arq and processo_vivo(pid_arq) and _e_python(pid_arq) and not _estado_sonda(porta_arq):  # tela travada (não responde)
        achou = True
        if porta_arq and _dono_da_porta(porta_arq) == pid_arq and _encerrar_processo(pid_arq):
            aviso("  Tela do RADAR (travada) encerrada. / Stuck RADAR screen closed.")
        else:
            aviso(MSG_NAO_ENCERROU)
    outra = leitura_em_outro_processo(os.path.join(pasta, "saida", "leitura.json"))
    if outra and int(outra.get("pid") or 0) != os.getpid():
        achou = True
        try:
            os.makedirs(os.path.join(pasta, "saida"), exist_ok=True)
            with open(os.path.join(pasta, "saida", "parar.json"), "w", encoding="utf-8") as f:
                json.dump({"quando": dt.datetime.now().isoformat(timespec="seconds"), "quem": "encerrar"}, f)
        except OSError:
            pass
        parou = False
        for _ in range(30):
            dormir(1)
            if not leitura_em_outro_processo(os.path.join(pasta, "saida", "leitura.json")):
                parou = True
                break
        aviso("  Leitura em andamento interrompida. / Reading in progress stopped." if parou else
              "  Pedi para a leitura parar: ela para no próximo ponto seguro (pode levar alguns minutos). / The reading will stop at the next safe point.")
    # 0.7.58 (Operação): a etapa do CNJ e a busca das estatísticas rodam em processos próprios e seguram os arquivos do programa
    saida, noite = os.path.join(pasta, "saida"), _arquivos_noite(pasta)
    parar_fontes(pasta, ceder=True)  # sempre: a leitura pode ter acabado agora, e a etapa ainda não começou
    for arquivo, pedir in ((_arquivos_fontes(pasta)[0], lambda: None),
                           (os.path.join(saida, "estatisticas.json"), lambda: _pedir_parada_estatisticas(os.path.join(saida, "parar-estatisticas.json"))),
                           (noite[0], lambda: _pedir_parada_estatisticas(noite[1]))):  # 0.7.59: as da leitura agendada
        if not leitura_em_outro_processo(arquivo):
            continue
        achou = True
        pedir()
        for _ in range(int(ESPERA_FONTES_S)):
            dormir(1)
            if not leitura_em_outro_processo(arquivo):
                break
        else:
            aviso("  O programa ainda termina uma consulta: espere um minuto e tente de novo. / Still finishing a lookup: wait a minute and try again.")
    return achou


def _arquivos_noite(pasta):
    return os.path.join(pasta, "saida", "estatisticas-noite.json"), os.path.join(pasta, "saida", "parar-estatisticas-noite.json")


def estatisticas_da_noite(pasta, banco, parar, lote):
    """0.7.59: as estatísticas antigas depois da leitura agendada, com andamento próprio (a tela não o mostra) para "Encerrar o RADAR" e
    o instalador saberem que elas rodam e pedirem para parar. O que faltar fica na fila."""
    from . import historico
    arquivo, pedido = _arquivos_noite(pasta)
    try:
        os.remove(pedido)  # um pedido antigo não vale para esta busca
    except OSError:
        pass
    gravar_andamento_estatisticas(arquivo, {"rodando": True})
    try:
        return historico.processar_tudo(banco, aviso=print, parar=lambda: os.path.exists(pedido) or parar(), lote=lote,
                                        andamento=lambda *_: gravar_andamento_estatisticas(arquivo, {"rodando": True}))
    finally:
        gravar_andamento_estatisticas(arquivo, {"rodando": False})


def _pedir_parada_estatisticas(arquivo):
    try:
        os.makedirs(os.path.dirname(arquivo), exist_ok=True)
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write("{}")
    except OSError:
        pass


MSG_NAO_ENCERROU = ("  Não consegui encerrar o RADAR por aqui. Abra o Gerenciador de Tarefas (Ctrl+Shift+Esc), procure \"Python\" "
                    "e clique em Finalizar tarefa; ou reinicie o computador. / Could not close RADAR: end \"Python\" in Task Manager.")


def _estado_sonda(porta):
    import http.client
    try:
        c = http.client.HTTPConnection("127.0.0.1", int(porta), timeout=2)
        c.request("GET", "/estado", headers={"X-LexSuite": "1", "X-LexSuite-Sonda": "1", "Host": f"127.0.0.1:{porta}"})
        d = json.loads(c.getresponse().read() or b"{}"); c.close()
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def reiniciar_depois(servidor, pasta):
    """Depois de atualizar: abre o programa novo (outra janela preta, sem abrir outra tela) e encerra este. A tela
    aberta no navegador espera o novo responder e recarrega sozinha."""
    import subprocess  # nosec B404 - só o próprio programa, sem shell, argumentos fixos
    import sys
    porta = servidor.server_address[1]
    exe = agendar.executavel_oculto(pasta) or sys.executable  # 0.7.29: o programa novo também sem janela preta
    args = [exe, os.path.join(pasta, "lexsuite_robo.py"), "app", "--sem-navegador", "--espera", "--porta", str(porta)]
    sem_janela = os.path.basename(exe).lower().startswith("pythonw")
    try:
        subprocess.Popen(args, cwd=pasta, close_fds=True,  # nosec B603
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW" if sem_janela else "CREATE_NEW_CONSOLE", 0))
    except OSError:
        return False
    threading.Timer(0.8, servidor.shutdown).start()
    return True


def criar(pasta, porta=None, espera=0):
    import time
    limite = time.monotonic() + espera
    while True:
        for p in ([int(porta)] if porta else list(PORTAS)):
            try:
                return Servidor(("127.0.0.1", p), pasta)
            except OSError:
                continue
        if time.monotonic() >= limite:
            break
        time.sleep(0.5)  # reinício depois de atualizar: espera o programa antigo liberar a porta
    raise SystemExit("  Nenhuma porta livre entre 8765 e 8775. Feche outra janela do LexSuiteONE e tente de novo.")


def _prefere_aba(pasta):
    try:
        return bool(config.carregar(os.path.join(pasta, "config.json"), aviso=lambda *_: None)["radar"].get("abrir_em_aba"))
    except Exception:  # noqa: BLE001 - na dúvida, a janela própria de sempre
        return False


VIGIAR_CNJ_S = 15 * 60  # 0.7.44 (dono): de 15 em 15 minutos, um pedido só, e só quando falta ler algum Diário


def alvo_cnj(servidor, hoje=None):
    """0.7.44 (dono, 13/Nov: "de tempos em tempos verifique... para dizer quando aquilo tá bom"): o (tribunal, dia) a
    conferir no CNJ. O Diário pendente mais antigo dos tribunais escolhidos (0.7.42); sem pendente, se a última leitura
    desta tela parou com o CNJ fora, o último dia útil antes de hoje do primeiro tribunal. None: nada a conferir."""
    from . import monitor
    trib = tribunais.validar(servidor.config()["radar"].get("tribunais")) or []
    pend = []
    try:
        b = bd.Banco(servidor.caminho_db)
        try:
            pend = sorted((d, t) for t in trib for d in b.cadernos_pendentes(t))
        finally:
            b.con.close()
    except Exception:  # noqa: BLE001 - banco ocupado ou antigo: só não confere desta vez
        pend = []
    if pend:
        return pend[0][1], pend[0][0]
    info = servidor.estado.erro_info or {}
    if info.get("causa") == "governo_fora" and trib:
        hoje = hoje or dt.date.today()
        antes = [x for x in monitor.dias_uteis(hoje, 1) if x != hoje]
        return trib[0], antes[-1].isoformat()
    return None


def conferir_cnj(servidor, meta=None, agora=None, hoje=None):
    """Um pedido ao CNJ, com uma tentativa: erro 5xx, 429 ou sem resposta = ainda fora; ficha, 404 ou o 403 das 3h = o
    CNJ respondeu. Quando volta (depois de ter sido visto fora) e a leitura automática está ligada, lê os Diários que
    faltaram. Devolve o que a tela mostra (`servidor.cnj`)."""
    from . import djen
    alvo = alvo_cnj(servidor, hoje=hoje)
    if not alvo:
        if servidor.cnj and servidor.cnj.get("situacao") == "fora":
            servidor.cnj = None  # a leitura já trouxe o que faltava
        return servidor.cnj
    trib, dia = alvo
    try:
        (meta or djen.meta_caderno)(trib, dia, aviso=lambda *_: None, tentativas=1)
        voltou = True
    except rede.ErroHTTP as e:
        voltou = not (e.codigo >= 500 or e.codigo == 429)
    except Exception:  # noqa: BLE001 - sem resposta, tempo esgotado: continua fora
        voltou = False
    antes = servidor.cnj or {}
    agora = agora or dt.datetime.now()
    # revisão: se a leitura não pôde começar na volta (outra leitura rodando), tenta de novo na conferência seguinte
    quer_ler = voltou and (antes.get("situacao") == "fora" or antes.get("ler_pendente"))
    novo = {"situacao": "voltou" if voltou else "fora", "testado": agora.isoformat(timespec="minutes"),
            "tribunal": trib, "dia": dia, "lendo": False}
    if quer_ler:
        try:
            ligada = agendar.disponivel() and agendar.agendado()
        except Exception:  # noqa: BLE001
            ligada = False
        if ligada:
            if not _leitura_ativa(servidor) and servidor.rodar():
                novo["lendo"] = True
            else:
                novo["ler_pendente"] = True
    servidor.cnj = novo
    if not voltou and hasattr(servidor, "estado_cnj_solverone"):
        servidor.estado_cnj_solverone()  # 0.7.47: a linha "A SolverONE também vê o CNJ fora…"
    elif voltou:
        servidor.cnj_solverone = None
    return servidor.cnj


def vigiar_cnj(servidor, passo_s=VIGIAR_CNJ_S, primeiro_s=60, dormir=None, vezes=None):
    """Thread da tela aberta: confere o CNJ um minuto depois de abrir e depois de 15 em 15 minutos (só quando há motivo;
    ver `alvo_cnj`). `vezes` só para os testes."""
    import time as _t
    dormir = dormir or _t.sleep
    n = 0
    while vezes is None or n < vezes:
        dormir(primeiro_s if n == 0 else passo_s)
        n += 1
        try:  # revisão: nem durante a leitura desta tela nem durante a agendada (outro processo)
            if not _leitura_ativa(servidor):
                conferir_cnj(servidor)
        except Exception:  # noqa: BLE001 - a conferência nunca derruba o programa
            pass


def horario_perdido(cfg, ultima, agora=None, folga_min=10, janela_h=12):
    """0.7.45 (dono, 13/Nov; KR Law: o antivírus pode impedir a tarefa do Windows de rodar): o horário marcado mais recente
    que já passou há pelo menos `folga_min` minutos (e há menos de `janela_h` horas) sem leitura depois dele; senão None.
    `ultima`: quando terminou a última leitura (texto ISO local), ou ''."""
    agora = agora or dt.datetime.now()
    horarios, dias = agendar.do_config(cfg)
    semana = agendar.dias_da_semana(dias)
    vagas = []
    for atras in (0, 1):
        dia = (agora - dt.timedelta(days=atras)).date()
        if dia.weekday() not in semana:
            continue
        for h in horarios or []:
            try:
                hh, mm = (int(x) for x in str(h).split(":")[:2])
            except ValueError:
                continue
            vaga = dt.datetime.combine(dia, dt.time(hh, mm))
            if agora - dt.timedelta(hours=janela_h) <= vaga <= agora - dt.timedelta(minutes=folga_min):
                vagas.append(vaga)
    if not vagas:
        return None
    vaga = max(vagas)
    if ultima and str(ultima)[:19] >= vaga.isoformat(timespec="seconds"):
        return None
    return vaga


# ---------- 0.7.47 (desenho "CNJ fora e antivírus", 2.4): sinais de bloqueio no programa instalado ----------
TEXTOS_SINAL = {
    "leitura_processo": ("processo_morto",  # 0.7.56 (parte A)
        "A leitura em segundo plano não começou neste computador. {quem} pode ter impedido. O programa leu do jeito de antes "
        "(a tela pode ficar mais lenta durante a leitura). Cadastre a exceção da pasta {pasta}.",
        "The background reading did not start on this computer. {quem_en} may have blocked it. The program read the old way "
        "(the screen may be slower during the reading). Add the exception for the folder {pasta}."),
    "leitura_parou": ("processo_morto",  # 0.7.56 (Operação): começou e parou no meio, sem resultado
        "A leitura em segundo plano parou no meio neste computador. {quem} pode ter encerrado o programa da leitura. O programa leu o "
        "que faltava do jeito de antes (a tela pode ficar mais lenta durante a leitura). Cadastre a exceção da pasta {pasta}.",
        "The background reading stopped halfway on this computer. {quem_en} may have ended the reading program. The program read what "
        "was missing the old way (the screen may be slower during the reading). Add the exception for the folder {pasta}."),
    "tarefa_nao_criada": ("tarefa_falhou",
        "A leitura automática não foi criada neste computador. {quem} pode ter impedido. Cadastre a exceção da pasta {pasta} e, "
        "depois, em Configurações → Leitura do Diário, clique em Salvar. Enquanto isso, o programa lê sozinho com a tela aberta.",
        "The automatic reading was not created on this computer. {quem_en} may have blocked it. Add the exception for the folder "
        "{pasta} and then, in Settings → Court Journal reading, click Save. Meanwhile, the program reads by itself while the screen is open."),
    "tarefa_nunca": ("tarefa_falhou",
        "A leitura automática das {h} não rodou, embora a tarefa exista. {quem} pode estar impedindo. Cadastre a exceção da pasta "
        "{pasta}. Enquanto isso, o programa lê sozinho com a tela aberta.",
        "The automatic reading at {h} did not run, although the task exists. {quem_en} may be blocking it. Add the exception for "
        "the folder {pasta}. Meanwhile, the program reads by itself while the screen is open."),
    "pythonw_sumiu": ("bloqueio_gravacao",
        "O arquivo python\\pythonw.exe sumiu da pasta do programa. {quem} pode tê-lo posto em quarentena. Restaure o item, "
        "cadastre a exceção da pasta {pasta} e rode o instalador de novo.",
        "The file python\\pythonw.exe disappeared from the program folder. {quem_en} may have quarantined it. Restore the item, "
        "add the exception for the folder {pasta} and run the installer again."),
    "db_sumiu": ("bloqueio_gravacao",
        "Os dados do programa (lexsuite.db) sumiram da pasta. {quem} pode tê-los posto em quarentena. Restaure o item e cadastre a "
        "exceção da pasta {pasta}; até lá, o programa começa do zero, sem os dados antigos.",
        "The program data (lexsuite.db) disappeared from the folder. {quem_en} may have quarantined it. Restore the item and "
        "add the exception for the folder {pasta}; until then, the program starts from scratch, without the old data."),
}


def sinal_do_computador(servidor, chave, h=""):
    """Um sinal de bloqueio: a mensagem nomeia o antivírus e aponta os passos (tela), vai para o histórico da saúde e, uma
    vez por dia por sinal, para o registro técnico da SolverONE (só o nome do antivírus e o sinal; nada de pessoa)."""
    from . import computador
    sinal, pt, en = TEXTOS_SINAL[chave]
    info = computador.guardado(servidor.pasta)
    av = computador.principal(info)
    quem, quem_en = (f"O {av}", av) if av else ("O antivírus", "The antivirus")
    campos = {"quem": quem, "quem_en": quem_en, "pasta": servidor.pasta, "h": h}
    item = {"sinal": sinal, "chave": chave, "pt": pt.format(**campos), "en": en.format(**campos),
            "link": computador.link(av, "pt"), "link_en": computador.link(av, "en"), "quando": dt.datetime.now().isoformat(timespec="minutes")}
    if not hasattr(servidor, "sinais") or servidor.sinais is None:
        servidor.sinais = {}
    novo = chave not in servidor.sinais
    servidor.sinais[chave] = item
    if not novo or not _sinal_novo_hoje(servidor, chave):
        return item
    try:
        b = bd.Banco(servidor.caminho_db)
        try:
            b.registrar("saude", {"fonte": "Este computador", "situacao": "atenção", "detalhe": item["pt"], "sinal": sinal, "antivirus": av})
        finally:
            b.con.close()
    except Exception:  # noqa: BLE001
        pass
    try:
        cfg = servidor.config()
        if conta.valido(conta.normalizar((cfg.get("conta") or {}).get("codigo"))):
            conta.registrar_erro(cfg, VERSAO, f"sinal: {chave}", item["pt"], antivirus=av, antivirus_ligado=computador.ligado_principal(info), sinal=sinal)
    except Exception:  # noqa: BLE001
        pass
    return item


def _sinal_novo_hoje(servidor, chave, hoje=None):
    """Cada sinal vai ao histórico da saúde e à SolverONE uma vez por dia (guardado em saida/sinais.json), mesmo com a tela
    aberta e fechada várias vezes."""
    hoje = (hoje or dt.date.today()).isoformat()
    arq = os.path.join(servidor.pasta, "saida", "sinais.json")
    try:
        with open(arq, encoding="utf-8") as f:
            vistos = json.load(f)
        vistos = vistos if isinstance(vistos, dict) else {}
    except (OSError, ValueError):
        vistos = {}
    if vistos.get(chave) == hoje:
        return False
    vistos[chave] = hoje
    try:
        os.makedirs(os.path.dirname(arq), exist_ok=True)
        with open(arq, "w", encoding="utf-8") as f:
            json.dump(vistos, f)
    except OSError:
        pass
    return True


def conferir_arquivos(servidor, db_existia=True, tinha_saida=False):
    """Ao abrir: arquivo do programa que sumiu (python\\pythonw.exe; o banco, quando já houve leitura) e a leitura automática
    que a pessoa ligou e não existe mais."""
    if os.path.isfile(os.path.join(servidor.pasta, "python", "python.exe")) and not os.path.isfile(os.path.join(servidor.pasta, "python", "pythonw.exe")):
        sinal_do_computador(servidor, "pythonw_sumiu")
    if not db_existia and tinha_saida:
        sinal_do_computador(servidor, "db_sumiu")
    try:
        if agendar.disponivel() and (servidor.config().get("radar") or {}).get("agendar_quer") and not agendar.agendado():
            sinal_do_computador(servidor, "tarefa_nao_criada")
    except Exception:  # noqa: BLE001
        pass


def conferir_agenda(servidor, agora=None):
    """Com a tela aberta: se a hora marcada passou sem leitura (a do Windows não rodou), lê uma vez por horário.
    Devolve o horário lido ou None."""
    if _leitura_ativa(servidor):
        return None
    cfg = servidor.config()
    ultima = ""
    try:
        b = bd.Banco(servidor.caminho_db)
        try:
            ex = b.execucoes("radar", 1)
        finally:
            b.con.close()
        ultima = ex[0]["quando"] if ex else ""
    except Exception:  # noqa: BLE001 - banco ocupado: tenta no próximo minuto
        return None
    if not ultima:  # revisão: instalação nova (nenhuma leitura ainda) não dispara leitura ao abrir
        return None
    vaga = horario_perdido(cfg, ultima, agora)
    if not vaga or vaga == getattr(servidor, "_vaga_lida", None):
        return None
    servidor._vaga_lida = vaga  # revisão: um horário é conferido uma vez só (sem chamar o schtasks a cada minuto)
    try:
        ligada = bool(cfg["radar"].get("agendar_quer")) or (agendar.disponivel() and agendar.agendado())
    except Exception:  # noqa: BLE001
        ligada = False
    if not ligada:
        return None
    try:  # 0.7.47 (2.4): a tarefa existe e não rodou (ou sumiu): o antivírus pode estar impedindo
        if agendar.disponivel() and hasattr(servidor, "pasta"):
            sinal_do_computador(servidor, "tarefa_nunca" if agendar.agendado() else "tarefa_nao_criada", vaga.strftime("%H:%M"))
    except Exception:  # noqa: BLE001
        pass
    if servidor.rodar(origem="tela (horário das %s)" % vaga.strftime("%H:%M")):
        return vaga
    return None


def vigiar_agenda(servidor, passo_s=60, primeiro_s=90, dormir=None, vezes=None):
    """Thread da tela aberta: de minuto em minuto, confere se a leitura marcada deixou de rodar (ver `conferir_agenda`)."""
    import time as _t
    dormir = dormir or _t.sleep
    n = 0
    while vezes is None or n < vezes:
        dormir(primeiro_s if n == 0 else passo_s)
        n += 1
        try:
            conferir_agenda(servidor)
        except Exception:  # noqa: BLE001 - nunca derruba o programa
            pass


def _com_origem(s, tentativas):
    """0.7.47: a frase "é do CNJ ou é daqui" de cada tentativa, em PT e EN (com o nome do antivírus, quando há)."""
    from . import causas
    av = ""
    for t in tentativas:
        cod = t.get("origem_falha") if isinstance(t, dict) else ""
        if cod:
            av = av or s.antivirus_nome()
            t["origem_pt"], t["origem_en"] = causas.mensagem_origem(cod, "pt", av), causas.mensagem_origem(cod, "en", av)
            if cod == "bloqueio_local":
                from . import computador
                t["antivirus_link"], t["antivirus_link_en"] = computador.link(av, "pt"), computador.link(av, "en")
    return tentativas


def _computador_para_tela(s):
    from . import computador
    try:
        return dict(computador.para_tela(s.computador()), programa=computador.programa(s.caminho_db))
    except Exception:  # noqa: BLE001
        return {}


def limite_por_pedido(r):
    """0.7.46: processos por pedido à área logada (uma sessão do PJe): padrão 25, máximo 50."""
    return config.inteiro((r or {}).get("area_logada_por_pedido", 25), 25, 1, 50)


def _norm_contato(canal, v):
    from . import classificar as cl
    v = str(v or "")
    if canal == "telefone":
        return re.sub(r"\D", "", v)[-11:]
    return re.sub(r"[^a-z0-9@]", "", cl.sem_acento(v).lower())


def _autoria(s, c):
    """0.7.53 (decisão 65): quem trouxe o contato (nome e computador), para a planilha e os outros computadores."""
    from . import troca
    return dict(c, incluido_por=c.get("incluido_por") or troca.quem(s.config()), computador=c.get("computador") or troca.computador())


def _amostras_em_fundo(s, banco=None):
    """0.7.53 (decisões 59 e 60): grava as amostras observadas e tenta mandar a fila, numa thread, em silêncio."""
    from . import amostras
    try:
        amostras.descarregar(banco or bd.Banco(s.caminho_db))
    except Exception:  # nosec B110 - nunca atrapalha a tela
        pass

    import sys as _sys
    if "unittest" in _sys.modules and not os.environ.get("LEXSUITE_REDE_NOS_TESTES"):
        return  # nos testes automáticos nada sai do computador

    def _enviar():
        try:
            amostras.enviar_pendentes(bd.Banco(s.caminho_db), s.config(), VERSAO)
        except Exception:  # nosec B110 - fica na fila
            pass
    threading.Thread(target=_enviar, daemon=True).start()


def ler_resposta_area(s, texto, nome_arq=""):
    """0.7.46: lê a resposta (todos os blocos v1), aplica no banco sem apagar nada e devolve o relatório do passo 4."""
    from . import contatos as ct
    banco = bd.Banco(s.caminho_db)
    cfg = s.config()
    perfil = cfg["usuario"].get("email", "")
    leads = {l["processo"]: l for l in banco.todos_leads()}
    empresas = {p: (l.get("empresa_receita") or {}).get("razao_social") or (l.get("empresas") or [""])[0] for p, l in leads.items()}
    r = ct.ler_resposta(texto, empresas)
    _amostras_em_fundo(s, banco)  # 0.7.53: guarda a amostra anonimizada e manda o que estiver na fila, sem atrasar a resposta
    if not r["achou"]:
        aceitas, recusadas = ct.colar(texto, empresas)  # o formato antigo de contatos (8 colunas) continua valendo
        if not aceitas and not recusadas:
            return {"ok": False, "nao_achou": True, "inicio": r["inicio"]}
        novas = sum(1 for c in aceitas if banco.guardar_contato(_autoria(s, c), perfil))
        s.planilha_depois()
        return {"ok": True, "aceitas": novas, "repetidas": len(aceitas) - novas, "recusadas": recusadas[:200], "formato": "antigo"}
    pend = banco.area_pedido()
    mudou = {}
    def anota(proc, tipo, item):
        mudou.setdefault(proc, {"acrescentado": [], "alterado": [], "igual": [], "mantido": []})[tipo].append(item)
    for c in r["completar"]:
        sit, antes, depois = banco.completar_fonte(c["processo"], c["campo"], c["valor"], c["fonte"], c["data"], perfil)
        if sit:
            anota(c["processo"], sit, {"dado": c["campo"], "antes": antes, "depois": depois, "fonte": c["fonte"]})
    for c in r["contatos"]:
        l = leads.get(c["processo"]) or {}
        emp = l.get("empresa_receita") or {}
        existentes = [(x["valor"], x["fonte"]) for x in banco.contatos(c["processo"]) if x["canal"] == c["canal"]]
        if c["canal"] == "telefone" and emp.get("telefone"):
            existentes.append((emp.get("telefone"), "Receita"))
        if c["canal"] == "email" and emp.get("email"):
            existentes.append((emp.get("email"), "Receita"))
        if c["canal"] == "endereco" and emp.get("logradouro"):
            existentes.append((radar.endereco(emp), "Receita"))
        novo = _norm_contato(c["canal"], c["valor"])
        if any(_norm_contato(c["canal"], v) == novo for v, _ in existentes):
            anota(c["processo"], "igual", {"dado": c["canal"], "antes": c["valor"], "depois": c["valor"], "fonte": c["fonte"]})
            continue
        banco.guardar_contato(_autoria(s, dict(c, arquivo=nome_arq)), perfil)  # contato nunca é apagado nem trocado: o novo entra junto
        if existentes:
            anota(c["processo"], "alterado", {"dado": c["canal"], "antes": f"{existentes[0][0]} ({existentes[0][1]})", "depois": f"{c['valor']} ({c['fonte']})", "fonte": c["fonte"]})
        else:
            anota(c["processo"], "acrescentado", {"dado": c["canal"], "antes": "", "depois": c["valor"], "fonte": c["fonte"]})
    procs = sorted({l_["processo"] for l_ in r["linhas"]})
    por_proc = {p: [l_ for l_ in r["linhas"] if l_["processo"] == p] for p in procs}
    com_novo = [p for p in procs if (mudou.get(p) or {}).get("acrescentado") or (mudou.get(p) or {}).get("alterado")]
    nada = [p for p in procs if all(l_["resultado"] == "nao_consta" for l_ in por_proc[p])]
    tentar = [p for p in procs if any(l_["resultado"] == "tentar_depois" for l_ in por_proc[p])]
    achados = {}
    for l_ in r["linhas"]:
        a = achados.setdefault(l_["dado"], [0, 0])
        a[1] += 1
        if l_["resultado"] == "encontrado":
            a[0] += 1
    resumo = {"pedidos": (pend or {}).get("processos") or len(procs), "processos": len(procs), "com_dado_novo": len(com_novo),
              "nada": len(nada), "tentar": len(tentar), "recusadas": len(r["recusadas"]), "repetidas": r["repetidas"]}
    banco.area_registrar_resposta(r["linhas"], (pend or {}).get("id"), [b["lote"] for b in r["lotes"]], resumo)
    banco.registrar_colagem(perfil, nome_arq, sum(len(v["acrescentado"]) + len(v["alterado"]) for v in mudou.values()), len(r["recusadas"]),
                            "; ".join(f"linha {x['linha']}: {x['motivo']}" for x in r["recusadas"])[:2000])
    s.planilha_depois()
    return {"ok": True, "resumo": resumo, "lotes": r["lotes"], "achados": achados, "mudou": mudou, "recusadas": r["recusadas"][:200],
            "tentar_lista": tentar, "com_dado_novo_lista": com_novo, "pendente": banco.area_pedido(),
            "pedido": (banco.area_pedido((pend or {}).get("id")) if pend else None),
            # compatível com a janela antiga
            "aceitas": sum(len(v["acrescentado"]) + len(v["alterado"]) for v in mudou.values()), "completados": len(r["completar"]),
            "nao_consta": len(r["nao_consta"]), "tentar_depois": len(r["tentar_depois"])}


FECHAR_SEM_TELA_S = 180  # 0.7.16: a tela pergunta o estado a cada 30 s; sem pergunta por 3 minutos, ela foi fechada


def vigiar_tela(servidor, aviso=print, limite_s=FECHAR_SEM_TELA_S, passo_s=15, relogio=None, dormir=None):
    """Fecha a janela preta quando a tela foi fechada (nenhum pedido por `limite_s`) e não há leitura nem planilha à
    espera nesta janela. Se o computador dormiu (o relógio pulou), recomeça a contar."""
    import time as _t
    relogio, dormir = relogio or _t.monotonic, dormir or _t.sleep
    anterior = relogio()
    while True:
        dormir(passo_s)
        agora = relogio()
        if agora - anterior > max(60, passo_s * 4):  # acordou de repouso: dá tempo de a tela voltar a falar
            servidor.ultimo_pedido = agora
        anterior = agora
        ocupado = _leitura_ativa(servidor) or getattr(servidor, "_planilha_tentando", False) or (getattr(servidor, "hist", {}) or {}).get("rodando") \
            or getattr(servidor, "fila", None) or etapa_fontes_aqui(getattr(servidor, "pasta", ""))  # 0.7.57: o que está na fila ainda vai começar
        if ocupado:
            servidor.ultimo_pedido = agora
            continue
        if agora - servidor.ultimo_pedido > limite_s:
            aviso("  A tela foi fechada: encerro o programa (a leitura automática continua marcada no Windows).")
            servidor.shutdown()
            return True


def servir(pasta, porta=None, abrir=True, aviso=print, espera=False):
    if not espera:
        ja, ativa = procurar_aberto(detalhe=True)
        if ja:
            import time
            atendeu = ativa and chamar_tela(ja) and tela_atendeu(ja)
            if ativa and not atendeu:
                chamar_tela(ja, cancelar=True)
            if atendeu:  # 0.7.28 (dono): a tela já está aberta; não abre outra, ela avisa e vem para a frente
                m_ = marca(pasta)  # revisão da 0.7.28: o nome vem da marca, não fixo
                aviso(f"  O {m_['curto']} já está aberto neste computador. Procure a janela \"{m_['nome']}\" na barra de tarefas;")
                aviso(f"  ela mostra o aviso \"O {m_['curto']} já estava aberto aqui\". Esta janela fecha sozinha.")
                aviso(f"  / {m_['curto']} is already open: look for the {m_['nome']} window on the taskbar.")
                time.sleep(6)
                return
            aviso("  O RADAR já está aberto neste computador: trazendo a tela. Esta janela fecha sozinha.")
            if abrir:
                abrir_janela(ja, aba=_prefere_aba(pasta))
            time.sleep(3)
            return
    db_existia = os.path.exists(os.path.join(pasta, "lexsuite.db"))  # 0.7.47: o antivírus pode ter posto o banco em quarentena
    tinha_saida = os.path.exists(os.path.join(pasta, "saida", "radar", "radar.html"))
    servidor = criar(pasta, porta, espera=20 if espera else 0)
    if db_existia and not leitura_em_outro_processo(servidor.arquivo_andamento):  # 0.7.58: chave `radar.wal`, desligada por padrão
        bd.ajustar_wal(servidor.caminho_db, servidor.config().get("radar"))
    url = f"http://127.0.0.1:{servidor.server_address[1]}/"
    aviso(f"  LexSuiteONE aberto em {url}")
    aviso("  Para encerrar: menu ☰ → Sair (ou feche a tela: o programa se encerra sozinho 3 minutos depois).")
    titulo_janela(f"{marca(pasta).get('nome', 'RADAR JUDICIAL')} - LexSuiteONE")  # só aparece com ABRIR.bat --ver
    gravar_pid(pasta, servidor.server_address[1])
    if abrir:
        threading.Timer(0.6, lambda: abrir_janela(url, aba=_prefere_aba(pasta))).start()

    def migrar():
        try:
            msg = agendar.migrar_antigas(pasta, servidor.config()) or agendar.migrar_para_oculta(pasta, servidor.config())
            if msg:
                aviso("  " + msg)
            atualizar_atalho(pasta)
        except Exception:  # migrar a leitura automática nunca impede a tela de abrir
            pass
        try:
            conferir_arquivos(servidor, db_existia, tinha_saida)  # 0.7.47
        except Exception:  # noqa: BLE001
            pass
        try:  # 0.7.53 (decisão 64): ao abrir, junta o que os outros computadores da pasta fizeram e manda o que este fez
            from . import troca
            b_ = bd.Banco(servidor.caminho_db)
            if troca.juntar(b_, servidor.config()):
                servidor.planilha_depois()
            troca.exportar(b_, servidor.config())
        except Exception:  # noqa: BLE001 - pasta fora do ar: tenta de novo pelo botão ou na próxima leitura
            pass
        _amostras_em_fundo(servidor)  # 0.7.53: o que ficou na fila das amostras de formato vai em silêncio
    threading.Thread(target=migrar, daemon=True, name="migrar-agenda").start()
    threading.Thread(target=vigiar_tela, args=(servidor, aviso), daemon=True, name="vigiar-tela").start()
    threading.Thread(target=vigiar_cnj, args=(servidor,), daemon=True, name="vigiar-cnj").start()  # 0.7.44 (dono)
    threading.Thread(target=vigiar_fila, args=(servidor,), daemon=True, name="vigiar-fila").start()  # 0.7.57
    threading.Thread(target=vigiar_agenda, args=(servidor,), daemon=True, name="vigiar-agenda").start()  # 0.7.45 (dono)
    from . import computador as _comp
    threading.Thread(target=_comp.vigiar, args=(servidor.pasta,), daemon=True, name="ler-computador").start()  # 0.7.47
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        apagar_pid(pasta, servidor.server_address[1])
