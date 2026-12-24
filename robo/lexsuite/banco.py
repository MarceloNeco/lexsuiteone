"""Memória do robô (SQLite, um arquivo só: lexsuite.db).

Serve para: não avisar duas vezes o mesmo processo, guardar a situação de cada
ação (novo, visto, em análise, em contato, virou cliente, descartado, arquivado),
os contatos, o registro de quem fez o quê, as estatísticas diárias e não consultar
o mesmo CNPJ toda hora.
"""

import datetime as dt
import threading
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time

# 0.7.13: situações do processo para o escritório (decisão do dono, 09/Nov). A chave fica no banco; o texto, na tela.
SITUACOES = ("novo", "visto", "em_analise", "em_contato", "virou_cliente", "descartado", "arquivado")
_SITUACAO_ANTIGA = {"novo": "novo", "nova": "novo", "visto": "visto", "vista": "visto", "lido": "visto",
                    "em analise": "em_analise", "em análise": "em_analise", "analise": "em_analise", "em_analise": "em_analise",
                    "abordado": "em_contato", "em contato": "em_contato", "contato": "em_contato", "em_contato": "em_contato",
                    "cliente": "virou_cliente", "virou cliente": "virou_cliente", "virou_cliente": "virou_cliente",
                    "contratado": "virou_cliente", "descartado": "descartado", "arquivado": "arquivado", "tratado": "arquivado"}
# Faixas de valor das Estatísticas e do filtro (limite superior aberto); "sem" = o Diário não trouxe o valor.
FAIXAS = ((10000, "ate10k"), (50000, "10k-50k"), (100000, "50k-100k"), (300000, "100k-300k"), (500000, "300k-500k"),
          (1000000, "500k-1mi"), (float("inf"), "1mi+"))
# O que fica de cada ação depois que o dado completo é limpo (sem o trecho do Diário, onde aparece o reclamante).
# 0.7.18: frases de intimação comum que a regra de "ação nova" até a 0.7.15 aceitava (ver classificar._INICIO)
_INTIMACAO_COMUM = re.compile(r"fica\s+.{0,40}notificad|designad[ao]\s+audiencia|citacao|intimad|intimacao", re.I)

_RESUMO = ("processo", "tribunal", "vara", "classe", "rito", "data_publicacao", "ajuizada_em", "empresas", "cnpjs",
           "valor_causa", "fonte", "link", "visto_em", "rodada", "cnpj_a_conferir", "manual", "sinal",
           "manual_historico", "fonte_leitura", "caderno_pendente", "cnj", "diario_hist")  # 0.7.51: datas do CNJ e do histórico do Diário ficam no resumo  # 0.7.48 (revisão): o histórico do que foi digitado não sai no resumo
_RESUMO_RECEITA = ("cnpj", "razao_social", "nome_fantasia", "porte", "capital_social", "cnae", "atividade", "municipio",
                   "uf", "telefone", "telefone2", "email", "logradouro", "numero", "complemento", "bairro", "cep",
                   "situacao", "inicio_atividade", "simples", "socios", "consultado_em")


def situacao_valida(s):
    return _SITUACAO_ANTIGA.get(str(s or "").strip().lower(), "")


def faixa_valor(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "sem"
    if v <= 0:
        return "sem"
    for teto, nome in FAIXAS:
        if v < teto:
            return nome
    return "1mi+"


def agora_utc_e_fuso():
    """(quando em UTC, fuso do computador como '-03:00') para o registro de quem fez o quê."""
    agora = dt.datetime.now(dt.timezone.utc)
    off = dt.datetime.now().astimezone().utcoffset() or dt.timedelta(0)
    m = int(off.total_seconds() // 60)
    return agora.isoformat(timespec="seconds"), f"{'+' if m >= 0 else '-'}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def _tam(caminho):
    try:
        return os.path.getsize(caminho)
    except OSError:
        return 0


# 0.7.56 (desenho, parte B): quem espera a vez no banco. A leitura espera até 30 s; uma gravação da tela (POST) espera até 5 s (ela
# marca a sua thread com ESPERA.segundos = 5) e, se não entrar, a pessoa vê "A leitura está gravando; tente de novo em instantes."
ESPERA = threading.local()

INDICES_0756 = (("leads_data", "leads (data)"), ("leads_primeira_vez", "leads (primeira_vez)"),
                ("execucoes_tipo_quando", "execucoes (tipo, quando)"))
# 0.7.56 (Operação, B4): preparo do banco na 1ª abertura. Falhou (disco cheio)? O programa segue sem os índices e só tenta de
# novo depois de um tempo (a cópia e os índices levam segundos; a tela abre o banco a cada pedido)
PREPARANDO = False
PREPARO_FALHOU = {}  # {caminho do banco: hora (monotonic) a partir da qual tenta de novo}
PREPARO_DE_NOVO_S = 1800
PREPARO_OCUPADO_S = 30  # o banco só estava ocupado (a leitura gravando): tenta logo
_TRAVA_PREPARO = threading.Lock()
FILTRO_POR_DATA = True  # 0.7.56 (parte C): o período pela coluna data, com índice; False volta ao filtro antigo (CASE)
# 0.7.60 (Lista leve): tudo o que ela acrescenta ao banco, criado por `Banco.preparar_lista` numa gravação só: ou tudo, ou nada (disco
# cheio não impede o banco de abrir). NUNCA apagar `linhas` ou `busca` sem apagar antes os gatilhos: gravar em `leads` falharia.
#  - `linhas`: a linha de cada processo já montada; o que muda no processo, nos contatos ou na área logada apaga a dele, e a próxima
#    abertura refaz.
#  - `busca`: só o texto em que a busca do Arquivo procura, de todos os processos. `texto` NULL = a refazer; '' = fora do Arquivo. Um
#    registro por processo, sempre: a contagem igual à de `leads` diz que está completa.
_VELHA, _POR_REFAZER = "DELETE FROM linhas WHERE processo = ", "UPDATE busca SET texto = NULL WHERE processo = "
_DA_LISTA = (
    ("linhas", """CREATE TABLE IF NOT EXISTS linhas (processo TEXT PRIMARY KEY, versao TEXT, dia TEXT, quando TEXT, tribunal TEXT, situacao TEXT,
        some INTEGER, valor REAL, visto TEXT, nomes TEXT, linha TEXT, marca TEXT)"""),
    ("linhas_dia", "CREATE INDEX IF NOT EXISTS linhas_dia ON linhas (dia)"),
    ("busca", "CREATE TABLE IF NOT EXISTS busca (n INTEGER PRIMARY KEY, processo TEXT NOT NULL UNIQUE, quando TEXT, texto TEXT)"),
    ("busca_falta", "CREATE INDEX IF NOT EXISTS busca_falta ON busca (processo) WHERE texto IS NULL"),
    ("busca_regra", "CREATE TABLE IF NOT EXISTS busca_regra (regra INTEGER)"),
    ("busca_leads_insert", """CREATE TRIGGER IF NOT EXISTS busca_leads_insert AFTER INSERT ON leads BEGIN
        UPDATE busca SET texto = NULL, quando = coalesce(new.primeira_vez, '') WHERE processo = new.processo;
        INSERT INTO busca (processo, quando, texto) SELECT new.processo, coalesce(new.primeira_vez, ''), NULL
            WHERE NOT EXISTS (SELECT 1 FROM busca WHERE processo = new.processo); END"""),
    ("busca_leads_update", """CREATE TRIGGER IF NOT EXISTS busca_leads_update AFTER UPDATE ON leads BEGIN
        UPDATE busca SET texto = NULL, quando = coalesce(new.primeira_vez, '') WHERE processo = new.processo;
        DELETE FROM busca WHERE old.processo <> new.processo AND processo = old.processo; END"""),
    ("busca_leads_delete", """CREATE TRIGGER IF NOT EXISTS busca_leads_delete AFTER DELETE ON leads BEGIN
        DELETE FROM busca WHERE processo = old.processo; END"""),
) + tuple(
    (f"{nome}_{t}_{g.lower()}", f"CREATE TRIGGER IF NOT EXISTS {nome}_{t}_{g.lower()} AFTER {g} ON {t} BEGIN {comando}{'old' if g == 'DELETE' else 'new'}.processo; END")
    for nome, comando, tabelas in (("linhas", _VELHA, ("leads", "contatos", "area_logada")), ("busca", _POR_REFAZER, ("contatos",)))
    for t in tabelas for g in ("INSERT", "UPDATE", "DELETE"))
BYTES_POR_LINHA, BYTES_POR_TEXTO = 2048, 512  # 0.7.60: espaço que cada processo pede, com folga, para decidir se cabe guardar
FAIXA_DA_BUSCA = 100000  # 0.7.60: quantos textos a busca do Arquivo lê de cada vez
REGRA_DA_BUSCA = 1  # 0.7.60: aumente quando mudar `radar.texto_de_busca` (ou o que ele lê): os textos guardados são refeitos
LOTE_GRAVACAO = 200  # 0.7.58: processos por gravação (leitura e limpeza); cada gravação dura poucos milésimos de segundo
COPIAS_ANTES = 2  # 0.7.58: cópias "antes" guardadas ao lado do banco, e por quantos dias
COPIAS_ANTES_DIAS = 90
_DATA_OK = "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*"


# --- 0.7.58 (desenho DESENHO-GRAVACAO-2026-12-23.md): gravação curta, cópia conferida e WAL preparado (desligado) ---

def _confere_copia(caminho):
    """O arquivo é um banco inteiro? (PRAGMA quick_check)"""
    try:
        con = sqlite3.connect(caminho, timeout=30)
        try:
            return con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        finally:
            con.close()
    except sqlite3.Error:
        return False


def limpar_copias_antes(caminho, hoje=None):
    """Ao lado do banco ficam no máximo as 2 cópias "antes" mais novas, por até 90 dias. Só apaga depois de o banco de hoje passar
    na conferência. Devolve quantas apagou."""
    hoje, pasta, nome = hoje or dt.date.today(), os.path.dirname(caminho) or ".", os.path.basename(caminho)
    copias = []
    for n in os.listdir(pasta):
        m = re.fullmatch(re.escape(nome) + r"\.antes-.+-(\d{4}-\d{2}-\d{2})", n)
        if m:
            copias.append((m.group(1), n))
    copias.sort()
    corte = (hoje - dt.timedelta(days=COPIAS_ANTES_DIAS)).isoformat()
    sair = copias[:-COPIAS_ANTES] + [c for c in copias[-COPIAS_ANTES:] if c[0] < corte]
    if not sair or not _confere_copia(caminho):
        return 0
    feitas = 0
    for _, n in sair:
        try:
            os.remove(os.path.join(pasta, n))
            feitas += 1
        except OSError:
            pass
    return feitas


def _cabe(pasta, precisa):
    """Há `precisa` bytes livres no disco desta pasta? Sem conseguir saber, vale que sim (a operação avisa se faltar)."""
    try:
        return shutil.disk_usage(pasta or ".").free >= precisa
    except OSError:
        return True


def _respirar(inicio):
    """Entre duas gravações seguidas, deixa a vez para quem espera (a tela): o mesmo tempo que a gravação durou, até 50 ms."""
    time.sleep(min(0.05, max(0.001, time.monotonic() - inicio)))


def wal_seguro(versao=None):
    """O SQLite deste Python tem a correção do defeito do WAL com duas conexões? (3.51.3 em diante; 3.50.7; 3.44.6)"""
    v = tuple(versao or sqlite3.sqlite_version_info)[:3]
    return v >= (3, 51, 3) or (3, 50, 7) <= v < (3, 51, 0) or (3, 44, 6) <= v < (3, 45, 0)


def pasta_nao_local(caminho):
    """Pasta de rede ou sincronizada (Google Drive, OneDrive, Dropbox, iCloud): o WAL não funciona ou estraga o banco nela."""
    c = str(caminho or "").replace("/", "\\").lower()
    if c.startswith("\\\\") or re.search(r"onedrive|dropbox|google ?drive|meu drive|my drive|icloud", c):
        return True
    if os.name == "nt" and re.match(r"[a-z]:", c):  # unidade de rede mapeada numa letra (DRIVE_REMOTE)
        try:
            import ctypes
            return ctypes.windll.kernel32.GetDriveTypeW(c[:2] + "\\") == 4
        except (AttributeError, OSError):
            return False
    return False


def ajustar_wal(caminho, cfg_radar):
    """0.7.58: a chave `radar.wal` (desligada por padrão; nada liga sozinho). Ligada, só vale com SQLite corrigido e pasta local; se
    não der, guarda o motivo. Desligada, um banco em WAL volta ao modo comum. Devolve True se o banco ficou em WAL."""
    con = sqlite3.connect(caminho, timeout=5)
    try:
        em_wal = con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        if not (cfg_radar or {}).get("wal"):
            return em_wal and con.execute("PRAGMA journal_mode = DELETE").fetchone()[0] == "wal"
        motivo = ""
        if not wal_seguro():
            motivo = "SQLite " + ".".join(str(x) for x in sqlite3.sqlite_version_info[:3]) + " sem a correção do WAL"
        elif pasta_nao_local(os.path.abspath(caminho)):
            motivo = "pasta de rede ou sincronizada"
        elif em_wal or con.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal":
            return True
        else:
            motivo = "o banco não aceitou"
        if em_wal:
            con.execute("PRAGMA journal_mode = DELETE")
        ult = con.execute("SELECT resumo FROM execucoes WHERE tipo = 'wal' ORDER BY quando DESC LIMIT 1").fetchone()
        novo = json.dumps({"ligado": False, "motivo": motivo}, ensure_ascii=False)
        if not ult or ult[0] != novo:
            con.execute("INSERT INTO execucoes VALUES (?, 'wal', ?)", (dt.datetime.now().isoformat(timespec="seconds"), novo))
            con.commit()
        return False
    except sqlite3.Error:  # banco ocupado: fica como está; a próxima abertura tenta de novo
        return False
    finally:
        con.close()


class LoteDeLeads:
    """0.7.58: junta os processos na memória e grava de uma vez, com 200 ou 2 segundos depois do primeiro, o que vier antes. Nada fica
    gravando enquanto o programa espera a internet. `ligado=False` (chave `radar.lote_na_memoria`) volta a gravar um a um."""

    def __init__(self, banco, primeira_vez=None, ligado=True, tamanho=LOTE_GRAVACAO, espera_s=2.0, relogio=time.monotonic):
        self.banco, self.primeira_vez, self.tamanho = banco, primeira_vez, tamanho if ligado else 1
        self.espera_s, self.relogio, self.lote, self.desde = espera_s, relogio, [], 0.0

    def por(self, lead):
        if not self.lote:
            self.desde = self.relogio()
        self.lote.append(lead)
        self.conferir()

    def conferir(self):
        """Grava se o lote encheu ou se já esperou demais."""
        if self.lote and (len(self.lote) >= self.tamanho or self.relogio() - self.desde >= self.espera_s):
            self.fechar()

    def fechar(self):
        """Grava o que falta (fim da leitura, interrupção, erro ou mudança de etapa)."""
        if self.lote:
            t0 = time.monotonic()
            self.banco.guardar_leads(self.lote, self.primeira_vez)  # se falhar, o lote continua na memória
            self.lote = []
            _respirar(t0)


# 0.7.58: o que muda os totais fica anotado pelo próprio banco (por qualquer caminho: leitura, CNJ, situação, troca entre computadores)
_GATILHOS = (
    ("estat_novo", """CREATE TRIGGER estat_novo AFTER INSERT ON leads BEGIN
        INSERT INTO estatisticas_refazer (tipo, data, tribunal) VALUES ('dia', new.data, coalesce(new.tribunal, '')),
            ('leve', new.data, coalesce(new.tribunal, '')); END"""),
    ("estat_mudou", """CREATE TRIGGER estat_mudou AFTER UPDATE OF data, tribunal, vara, frente, porte, faixa_valor, fora_criterio ON leads
        WHEN old.data IS NOT new.data OR old.tribunal IS NOT new.tribunal OR old.vara IS NOT new.vara OR old.frente IS NOT new.frente
            OR old.porte IS NOT new.porte OR old.faixa_valor IS NOT new.faixa_valor OR old.fora_criterio IS NOT new.fora_criterio BEGIN
        INSERT INTO estatisticas_refazer (tipo, data, tribunal) VALUES ('dia', old.data, coalesce(old.tribunal, '')),
            ('leve', old.data, coalesce(old.tribunal, '')), ('dia', new.data, coalesce(new.tribunal, '')),
            ('leve', new.data, coalesce(new.tribunal, '')); END"""),
    ("estat_situacao", """CREATE TRIGGER estat_situacao AFTER UPDATE OF status ON leads WHEN old.status IS NOT new.status BEGIN
        INSERT INTO estatisticas_refazer (tipo, data, tribunal) VALUES ('leve', new.data, coalesce(new.tribunal, '')); END"""),
)


# 0.7.58. `fontes_controle` (fila do CNJ): pedidos do dia e a pausa que o CNJ pediu, que ficam entre uma leitura e outra. As outras
# (desenho da gravação, parte C): dias cujos totais mudaram; dias fechados pela limpeza, nunca mais refeitos; e situação e setor por dia
# (o mês é a soma dos dias). 0.7.60: criadas numa gravação só, por `Banco._criar_da_0758`.
_DA_0758 = (
    ("fontes_controle", """CREATE TABLE fontes_controle (fonte TEXT PRIMARY KEY, dia TEXT DEFAULT '', pedidos INTEGER DEFAULT 0,
        pausa_ate TEXT DEFAULT '', pausas INTEGER DEFAULT 0)"""),
    ("estatisticas_refazer", "CREATE TABLE estatisticas_refazer (id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, data TEXT, tribunal TEXT)"),
    ("estatisticas_fechadas", """CREATE TABLE estatisticas_fechadas (tipo TEXT, data TEXT, tribunal TEXT, fechado_em TEXT,
        PRIMARY KEY (tipo, data, tribunal))"""),
    ("estatisticas_leves_dia", """CREATE TABLE estatisticas_leves_dia (data TEXT, tribunal TEXT, frente TEXT, dimensao TEXT, valor TEXT,
        n INTEGER DEFAULT 0, PRIMARY KEY (data, tribunal, frente, dimensao, valor))"""),
)


class Banco:
    totais_parciais = True  # 0.7.58: só os dias que mudaram; False (chave `radar.totais_parciais`) refaz todos, como até a 0.7.57

    def __init__(self, caminho="lexsuite.db", espera=None):
        # 0.7.34 (teste do dono): a busca de estatísticas e a tela gravam no mesmo banco; espera até 30 s pela vez em vez de
        # cair com "database is locked" (o padrão do sqlite3 é 5 s)
        self.con = sqlite3.connect(caminho, timeout=espera or getattr(ESPERA, "segundos", None) or 30)
        self.con.executescript("""
            CREATE TABLE IF NOT EXISTS leads (
                processo TEXT PRIMARY KEY, primeira_vez TEXT, tribunal TEXT, vara TEXT,
                dados TEXT, status TEXT DEFAULT 'Novo');
            CREATE TABLE IF NOT EXISTS cnpj (cnpj TEXT PRIMARY KEY, quando TEXT, dados TEXT);
            CREATE TABLE IF NOT EXISTS execucoes (quando TEXT, tipo TEXT, resumo TEXT);
            CREATE TABLE IF NOT EXISTS publicacoes (
                chave TEXT PRIMARY KEY, visto_em TEXT, data TEXT, processo TEXT,
                dados TEXT, status TEXT DEFAULT 'Nova');
            CREATE TABLE IF NOT EXISTS cadernos (tribunal TEXT, data TEXT, versao TEXT, quando TEXT,
                PRIMARY KEY (tribunal, data));
            CREATE TABLE IF NOT EXISTS rodadas (id TEXT PRIMARY KEY, quando TEXT, modo TEXT,
                conferidas INTEGER, novas_processos INTEGER, novas_acoes INTEGER, detalhes TEXT);
            CREATE TABLE IF NOT EXISTS acoes (quando_utc TEXT, fuso TEXT, perfil TEXT, acao TEXT, alvo TEXT,
                antes TEXT, depois TEXT, quantos INTEGER);
            CREATE TABLE IF NOT EXISTS contatos (id INTEGER PRIMARY KEY AUTOINCREMENT, processo TEXT, empresa TEXT,
                canal TEXT, valor TEXT, de_pessoa INTEGER DEFAULT 0, fonte TEXT, data TEXT, confianca TEXT, origem TEXT,
                observacao TEXT, arquivo TEXT, validacao TEXT DEFAULT '', validado_por TEXT DEFAULT '',
                validado_em TEXT DEFAULT '', criado_em TEXT, UNIQUE (processo, canal, valor));
            CREATE TABLE IF NOT EXISTS contatos_historico (quando_utc TEXT, fuso TEXT, perfil TEXT, arquivo TEXT,
                aceitas INTEGER, recusadas INTEGER, detalhe TEXT);
            CREATE TABLE IF NOT EXISTS estatisticas_diarias (data TEXT, tribunal TEXT, vara TEXT, frente TEXT,
                porte TEXT, faixa_valor TEXT, novas INTEGER DEFAULT 0, encerradas INTEGER DEFAULT 0, atualizado_em TEXT,
                PRIMARY KEY (data, tribunal, vara, frente, porte, faixa_valor));
            CREATE TABLE IF NOT EXISTS estatisticas_leves (mes TEXT, tribunal TEXT, frente TEXT, dimensao TEXT, valor TEXT,
                n INTEGER DEFAULT 0, atualizado_em TEXT, PRIMARY KEY (mes, tribunal, frente, dimensao, valor));
            -- 0.7.53 (revisão): situações mudadas NESTE computador, para a troca exportar sem depender de relógio
            CREATE TABLE IF NOT EXISTS troca_sujos (id INTEGER PRIMARY KEY AUTOINCREMENT, processo TEXT);
            CREATE TABLE IF NOT EXISTS troca_pendentes (processo TEXT, item TEXT, origem TEXT);
            CREATE TABLE IF NOT EXISTS historico (tribunal TEXT, data TEXT, situacao TEXT, novas INTEGER DEFAULT 0,
                quando TEXT, PRIMARY KEY (tribunal, data));
            CREATE TABLE IF NOT EXISTS historico_processos (processo TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS cadernos_pendentes (tribunal TEXT, data TEXT, quando TEXT, PRIMARY KEY (tribunal, data));
            CREATE TABLE IF NOT EXISTS area_logada (processo TEXT, dado TEXT, pedido_em TEXT DEFAULT '', pedido_id TEXT DEFAULT '',
                respondido_em TEXT DEFAULT '', resultado TEXT DEFAULT '', fonte TEXT DEFAULT '', PRIMARY KEY (processo, dado));
            CREATE TABLE IF NOT EXISTS area_pedidos (id TEXT PRIMARY KEY, criado_em TEXT, processos INTEGER, lotes INTEGER,
                ferramenta TEXT DEFAULT '', estado TEXT DEFAULT 'pendente', arquivo TEXT DEFAULT '', recebidos TEXT DEFAULT '[]',
                resumo TEXT DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS processos_apagados (processo TEXT PRIMARY KEY, apagado_em TEXT, diario_data TEXT);
            CREATE TABLE IF NOT EXISTS varas (tribunal TEXT, id_orgao TEXT, nome TEXT, visto_em TEXT, PRIMARY KEY (tribunal, id_orgao));
            CREATE TABLE IF NOT EXISTS consultas_dia (tribunal TEXT, data TEXT, quando TEXT, publicacoes INTEGER DEFAULT 0,
                pedidos INTEGER DEFAULT 0, parcial INTEGER DEFAULT 0, processos TEXT DEFAULT '[]', conferida_em TEXT DEFAULT '',
                a_mais INTEGER DEFAULT 0, PRIMARY KEY (tribunal, data));
            -- 0.7.51 (desenho das datas e fontes): estado de cada fonte pública por processo (fila em disco para o "Tentar de novo")
            CREATE TABLE IF NOT EXISTS fontes (processo TEXT, fonte TEXT, estado TEXT, tentativas INTEGER DEFAULT 0, ultima_em TEXT DEFAULT '',
                proxima_em TEXT DEFAULT '', ok_em TEXT DEFAULT '', causa TEXT DEFAULT '', PRIMARY KEY (processo, fonte));
        """)
        com_totais = self._criar_da_0758()
        colunas = {r[1] for r in self.con.execute("PRAGMA table_info(leads)")}
        for nome, tipo in (("frente", "TEXT DEFAULT ''"), ("motivo", "TEXT DEFAULT ''"), ("status_em", "TEXT DEFAULT ''"),
                           ("bruto_limpo", "INTEGER DEFAULT 0"), ("data", "TEXT DEFAULT ''"), ("porte", "TEXT DEFAULT ''"),
                           ("faixa_valor", "TEXT DEFAULT ''"), ("fora_criterio", "INTEGER DEFAULT 0"),
                           # 0.7.53 (decisão 65): quem marcou a situação e quem viu (nome e computador), para "Visto por"
                           ("status_por", "TEXT DEFAULT ''"), ("visto_por", "TEXT DEFAULT ''"), ("visto_em", "TEXT DEFAULT ''")):
            if nome not in colunas:
                self.con.execute(f"ALTER TABLE leads ADD COLUMN {nome} {tipo}")  # nosec B608 - nomes fixos acima
        col_c = {r[1] for r in self.con.execute("PRAGMA table_info(contatos)")}
        for nome in ("incluido_por", "computador"):  # 0.7.53: quem trouxe cada contato (também de outro computador)
            if nome not in col_c:
                self.con.execute(f"ALTER TABLE contatos ADD COLUMN {nome} TEXT DEFAULT ''")  # nosec B608 - nomes fixos
        self.caminho = caminho
        # 0.7.13 a 0.7.19: mudanças únicas de dado, com cópia antes. 0.7.56: três índices, só acréscimo (sem cópia desde a 0.7.58).
        self.tem_indices = False
        if self._versao() >= 719 or self._mudar_dados(caminho):
            self.tem_indices = self._indices_prontos() or self._preparar_indices(caminho)
        if com_totais:
            self._preparar_totais()
        self.con.commit()
        self.tem_lista = False
        self.preparar_lista()

    def _criar_da_0758(self):
        """As tabelas da 0.7.58, todas ou nenhuma. Não couberam (disco cheio de quem vem da 0.7.57 ou de antes)? Esta conexão usa outras,
        vazias e só na memória, e não liga os gatilhos dos totais; a próxima abertura tenta de novo e pede a conta completa. False = não deu."""
        def faltam():
            tem = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            return [sql for n, sql in _DA_0758 if n not in tem]
        if not faltam():
            return True
        try:
            self.con.execute("BEGIN IMMEDIATE")
            for sql in faltam():
                self.con.execute(sql)
            self.con.commit()
            return True
        except sqlite3.OperationalError:
            self.con.rollback()
        self.con.execute("PRAGMA temp_store = MEMORY")
        for sql in faltam():
            self.con.execute(sql.replace("CREATE TABLE", "CREATE TEMP TABLE", 1))
        self.con.commit()
        return False

    def preparar_lista(self):
        """0.7.60: cria o que a Lista leve usa, numa gravação só. False se não deu (disco cheio, banco ocupado): nada fica pela metade, a
        Lista e o Arquivo seguem pelo caminho antigo e a próxima abertura (ou o fim da próxima leitura) tenta de novo."""
        def pronta():
            nomes = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'index', 'trigger')")}
            return all(n in nomes for n, _ in _DA_LISTA)
        if not self.tem_lista and not pronta():
            espera = self.con.execute("PRAGMA busy_timeout").fetchone()[0]
            try:
                self.con.execute(f"PRAGMA busy_timeout = {min(int(espera), 2000)}")
                self.con.execute("BEGIN IMMEDIATE")
                for _nome, sql in _DA_LISTA:
                    self.con.execute(sql)
                self.con.commit()
            except sqlite3.OperationalError:
                self.con.rollback()
                return False
            finally:
                self.con.execute(f"PRAGMA busy_timeout = {int(espera)}")
        self.tem_lista = True
        return True

    def tem_folga(self, n, bytes_cada=BYTES_POR_LINHA):
        """Cabe guardar mais `n` processos sem o disco chegar ao nível crítico (1 GB livre), em que o RADAR deixa de gravar a planilha?"""
        from . import armazenamento
        return _cabe(os.path.dirname(self.caminho or ""), armazenamento.DISCO_CRITICO_GB * armazenamento.GB + n * bytes_cada)

    def _versao(self):
        return (self.con.execute("PRAGMA user_version").fetchone() or [0])[0] or 0

    def _mudar_dados(self, caminho):
        """As mudanças únicas de dado (situações da 0.7.13, regra de ação nova da 0.7.18 e 0.7.19), numa gravação só. 0.7.58: só depois
        de uma cópia conferida; sem disco para ela ou com uma leitura andando, o banco fica como está, o programa abre e avisa."""
        global PREPARANDO
        chave = os.path.abspath(caminho) if caminho else ""
        with _TRAVA_PREPARO:
            if self._versao() >= 719:  # outro pedido da tela mudou enquanto este esperava
                return True
            if time.monotonic() < PREPARO_FALHOU.get(chave, 0):
                return False
            motivo, espera = "", PREPARO_DE_NOVO_S
            try:
                if caminho and os.path.exists(caminho) and self.con.execute("SELECT 1 FROM leads LIMIT 1").fetchone():
                    PREPARANDO = True
                    from . import app
                    if app.leitura_em_outro_processo(os.path.join(os.path.dirname(caminho), "saida", "leitura.json")):
                        motivo, espera = "há uma leitura em andamento; a atualização dos dados espera ela terminar", PREPARO_OCUPADO_S
                    elif not self._copia_antes(caminho, "0.7.18"):
                        motivo = ("falta espaço livre no disco para a cópia de segurança; os dados continuam como estavam"
                                  if not _cabe(os.path.dirname(caminho), self.tamanho() * 1.1) else "a cópia de segurança não ficou pronta; os dados continuam como estavam")
                if not motivo:
                    self._mudancas_de_dado()
                    PREPARO_FALHOU.pop(chave, None)
                    return True
            except (sqlite3.Error, OSError) as e:
                self.con.rollback()
                ocupado = "locked" in str(e).lower() or "busy" in str(e).lower()
                PREPARO_FALHOU[chave] = time.monotonic() + (PREPARO_OCUPADO_S if ocupado else PREPARO_DE_NOVO_S)
                return False
            finally:
                PREPARANDO = False
            PREPARO_FALHOU[chave] = time.monotonic() + espera
            aviso = {"fonte": "Dados do programa", "situacao": "atenção", "detalhe": motivo}
            try:
                if not any(x.get("detalhe") == motivo for x in self.execucoes("saude", 1)):
                    self.registrar("saude", aviso)
            except sqlite3.Error:  # disco cheio também para o aviso
                self.con.rollback()
            return False

    def _mudancas_de_dado(self):
        versao = self._versao()
        if versao < 714:  # situações antigas (Novo, Visto, Em contato, Descartado) passam para as chaves novas
            for antigo, novo in _SITUACAO_ANTIGA.items():
                self.con.execute("UPDATE leads SET status = ? WHERE lower(status) = ? AND status <> ?", (novo, antigo, novo))
            self.con.execute("UPDATE leads SET status = 'novo' WHERE status IS NULL OR status = ''")
            self._preencher_resumo()
        if versao < 718:
            self._reclassificar_0718()
        else:
            # 0.7.19: quem rodou a 0.7.18 antes da correção tinha turma trabalhada escondida; volta para a lista
            self.con.execute("UPDATE leads SET fora_criterio = 0 WHERE fora_criterio = 1 AND (coalesce(status, 'novo') <> 'novo' "
                             "OR dados LIKE '%\"manual\"%' OR processo IN (SELECT DISTINCT processo FROM contatos))")
        self.con.execute("PRAGMA user_version = 719")
        self.con.commit()

    def _preparar_totais(self):
        """0.7.58: liga os gatilhos que anotam o que muda os totais. Na 1ª vez num banco com processos, pede a conta completa e fecha os
        dias e os meses de que a limpeza (0.7.48 em diante) já apagou processos: o total guardado deles não se refaz."""
        tem = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")}
        if all(n in tem for n, _ in _GATILHOS):
            return
        try:
            self.con.commit()
            self.con.execute("BEGIN IMMEDIATE")
            tem = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")}
            for nome, sql in _GATILHOS:
                if nome not in tem:
                    self.con.execute(sql)
            if self.con.execute("SELECT 1 FROM leads LIMIT 1").fetchone():
                self.con.executemany("INSERT INTO estatisticas_refazer (tipo, data, tribunal) VALUES (?, '*', '*')", [("dia",), ("leve",)])
            quando, fechar = dt.datetime.now().isoformat(timespec="seconds"), set()
            for proc, data in self.con.execute("SELECT processo, coalesce(diario_data, '') FROM processos_apagados"):
                m = re.search(r"\.5\.(\d{2})\.\d{4}$", str(proc))  # o tribunal sai do número (Justiça do Trabalho: a única frente até aqui)
                if m and data:
                    fechar |= {("dia", data, f"TRT{int(m.group(1))}"), ("mes", data[:7], f"TRT{int(m.group(1))}")}
            self.con.executemany("INSERT OR IGNORE INTO estatisticas_fechadas VALUES (?,?,?,?)", [f + (quando,) for f in sorted(fechar)])
            self.con.commit()
        except sqlite3.OperationalError:  # banco ocupado: a próxima abertura liga (e pede a conta completa)
            self.con.rollback()

    def _indices_prontos(self):
        nomes = {r[0] for r in self.con.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        return all(n in nomes for n, _ in INDICES_0756) and (self.con.execute("PRAGMA user_version").fetchone()[0] or 0) >= 756

    def _preparar_indices(self, caminho):
        """Os três índices; a versão 756 só é marcada depois de dar certo. Devolve False se não deu (disco cheio, banco ocupado):
        nenhuma linha muda, o período usa o filtro antigo e a próxima tentativa completa o que faltou. 0.7.58: sem cópia, porque
        índice não muda dado (com 1,4 milhão de processos, a cópia levava mais tempo que os índices)."""
        global PREPARANDO
        chave = os.path.abspath(caminho) if caminho else ""
        with _TRAVA_PREPARO:
            try:
                if self._indices_prontos():  # outro pedido da tela preparou enquanto este esperava
                    return True
                if time.monotonic() < PREPARO_FALHOU.get(chave, 0):
                    return False
                PREPARANDO = True
                for nome_, sql_ in INDICES_0756:
                    self.con.execute(f"CREATE INDEX IF NOT EXISTS {nome_} ON {sql_}")  # nosec B608 - nomes fixos acima
                self.con.execute("PRAGMA user_version = 756")
                self.con.commit()
                PREPARO_FALHOU.pop(chave, None)
                return True
            except (sqlite3.Error, OSError) as e:
                try:
                    self.con.rollback()
                except sqlite3.Error:
                    pass
                ocupado = "locked" in str(e).lower() or "busy" in str(e).lower()
                PREPARO_FALHOU[chave] = time.monotonic() + (PREPARO_OCUPADO_S if ocupado else PREPARO_DE_NOVO_S)
                return False
            finally:
                PREPARANDO = False

    def _copia_antes(self, caminho, versao):
        """Cópia do banco antes de uma mudança única de dado, ao lado dele, com data no nome (lexsuite.db.antes-0.7.18-AAAA-MM-DD).
        0.7.58: pela cópia do próprio SQLite, numa passada só (vale com outro processo gravando), conferida antes de ganhar o nome
        final; cópia pela metade nunca passa por boa. Sem espaço para ela (o banco e mais 10 %), nem começa.
        Devolve True se há cópia pronta, False se não deu."""
        destino = f"{caminho}.antes-{versao}-{dt.date.today().isoformat()}"
        tmp = destino + ".tmp"
        try:
            # revisão da 0.7.19: cópia pela metade (.tmp de uma queda de energia) não conta como pronta
            if any(n.startswith(os.path.basename(caminho) + f".antes-{versao}") and not n.endswith(".tmp")
                   for n in os.listdir(os.path.dirname(caminho) or ".")):
                return True
            self.con.commit()
            if not _cabe(os.path.dirname(caminho), self.tamanho() * 1.1):
                return False
            if os.path.exists(tmp):
                os.remove(tmp)
            origem, copia = sqlite3.connect(caminho, timeout=30), sqlite3.connect(tmp)
            try:
                origem.backup(copia)
            finally:
                copia.close()
                origem.close()
            if _confere_copia(tmp):
                os.replace(tmp, destino)
                limpar_copias_antes(caminho)
                return True
        except (OSError, sqlite3.Error):
            pass
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False

    def _reclassificar_0718(self):
        """0.7.18, uma vez: o que foi guardado pela regra antiga e não é ação nova sai da Lista, do Arquivo, da planilha e
        das estatísticas (fica no banco, marcado `fora_criterio`). Conservador: fica tudo o que tem sinal de distribuição
        ou de começo de ação, o que já foi trabalhado e o que tem dado completado à mão ou contato."""
        from . import classificar as cl
        com_contato = {r[0] for r in self.con.execute("SELECT DISTINCT processo FROM contatos")}
        marcar = []
        for proc, dados, status, vara in self.con.execute("SELECT processo, dados, status, vara FROM leads"):
            try:
                d = json.loads(dados or "{}")
            except ValueError:
                continue
            if (status or "novo") != "novo" or d.get("manual") or proc in com_contato:
                continue  # trabalhado, completado ou com contato: fica sempre (revisão da 0.7.18)
            if cl.segundo_grau(vara or d.get("vara")):
                marcar.append((proc,))
                continue
            if "texto_curto" not in d or d.get("sinal"):
                continue  # trabalhado, completado, com contato, sem texto para conferir, ou já guardado pela regra nova
            texto = cl.sem_acento(" ".join(str(d.get(k) or "") for k in ("tipo", "texto_curto"))).lower()
            if "distribu" in texto or cl.parece_inicio(d.get("texto_curto") or ""):
                continue
            # Só sai o que mostra sinal de intimação comum (a regra antiga aceitava); sem esse sinal, fica (na dúvida, fica)
            if not _INTIMACAO_COMUM.search(cl.sem_acento(d.get("texto_curto") or "")):
                continue
            marcar.append((proc,))
        self.con.executemany("UPDATE leads SET fora_criterio = 1 WHERE processo = ?", marcar)
        if marcar:
            self.con.execute("DELETE FROM estatisticas_diarias")  # refeitas na próxima atualização, já sem os marcados
            self.registrar_acao("automático", "reclassificar:0.7.18", "regra de ação nova da 0.7.16 e 2º grau", "", "", len(marcar))

    def _preencher_resumo(self):
        """Ações guardadas antes da 0.7.13: preenche data, frente, porte e faixa de valor (uma vez)."""
        from . import frentes
        faltam = self.con.execute("SELECT processo, dados, primeira_vez FROM leads WHERE data = '' OR data IS NULL").fetchall()
        for proc, dados, quando in faltam:
            try:
                d = json.loads(dados or "{}")
            except ValueError:
                d = {}
            emp = d.get("empresa_receita") or {}
            self.con.execute("UPDATE leads SET data = ?, frente = ?, porte = ?, faixa_valor = ? WHERE processo = ?",
                             ((d.get("data_publicacao") or quando or "")[:10], frentes.frente(d), emp.get("porte") or "",
                              faixa_valor(d.get("valor_causa")), proc))

    def processos_vistos(self):
        """Os processos já conhecidos; 0.7.48: os apagados pela limpeza também, para não voltarem como novos."""
        return {r[0] for r in self.con.execute("SELECT processo FROM leads UNION SELECT processo FROM processos_apagados")}

    # --- 0.7.51: fontes públicas por processo (CNJ/DataJud e histórico do Diário) ---

    def fontes_de(self, processos):
        """{processo: {fonte: {estado, tentativas, ultima_em, proxima_em, ok_em, causa}}} para os processos pedidos."""
        saida = {}
        processos = [str(p) for p in (processos or []) if p]
        for i in range(0, len(processos), 500):
            parte = processos[i:i + 500]
            marcas = ",".join("?" * len(parte))
            for row in self.con.execute("SELECT processo, fonte, estado, tentativas, ultima_em, proxima_em, ok_em, causa FROM fontes "
                                        f"WHERE processo IN ({marcas})", parte):  # nosec B608 - só marcas "?"
                saida.setdefault(row[0], {})[row[1]] = dict(zip(("estado", "tentativas", "ultima_em", "proxima_em", "ok_em", "causa"), row[2:]))
        return saida

    def marcar_fonte(self, processo, fonte, estado, agora, proxima_em="", causa="", commit=True):
        """Grava o estado de uma fonte para um processo: ok | aguardando | nao_encontrado | falhou. "ok" zera as tentativas."""
        quando = agora.isoformat(timespec="seconds") if hasattr(agora, "isoformat") else str(agora)
        ant = self.con.execute("SELECT tentativas, ok_em FROM fontes WHERE processo = ? AND fonte = ?", (processo, fonte)).fetchone()
        tent = 0 if estado == "ok" else ((ant[0] if ant else 0) or 0) + 1
        ok_em = quando if estado == "ok" else ((ant[1] if ant else "") or "")
        if callable(proxima_em):  # a espera pode depender de quantas vezes já falhou
            proxima_em = proxima_em(tent)
        self.con.execute("INSERT OR REPLACE INTO fontes (processo, fonte, estado, tentativas, ultima_em, proxima_em, ok_em, causa) VALUES (?,?,?,?,?,?,?,?)",
                         (processo, fonte, estado, tent, quando, proxima_em or "", ok_em, (causa or "")[:200]))
        if commit:
            self.con.commit()
        return tent

    def pedir_de_novo(self, processos, fontes=("cnj", "diario_hist"), agora=None):
        """"Tentar de novo" da tela: a próxima consulta vale já (proxima_em vazio)."""
        n = 0
        for p in [str(x) for x in (processos or []) if x]:
            for f in fontes:
                n += self.con.execute("UPDATE fontes SET proxima_em = '' WHERE processo = ? AND fonte = ? AND estado <> 'ok'", (p, f)).rowcount
        self.con.commit()
        return n

    def candidatos_fonte(self, fonte, agora, novos=(), limite=600, dias=365):
        """Processos que pedem consulta desta fonte: nunca consultados ou com a próxima tentativa vencida (Lista, últimos 12 meses).
        Os achados nesta leitura vêm primeiro. Devolve [(processo, primeira_vez, dados_dict)]."""
        quando = agora.isoformat(timespec="seconds")
        corte = (agora.date() - dt.timedelta(days=int(dias))).isoformat()
        sql = ("SELECT l.processo, l.primeira_vez, l.dados FROM leads l LEFT JOIN fontes f ON f.processo = l.processo AND f.fonte = ? "
               "WHERE coalesce(l.fora_criterio, 0) = 0 AND l.primeira_vez >= ? AND (f.processo IS NULL OR (f.estado <> 'ok' AND coalesce(f.proxima_em, '') <= ?)) "
               "ORDER BY l.primeira_vez DESC, l.rowid LIMIT ?")  # 0.7.56: empate na ordem de chegada, como sem o índice
        rows = self.con.execute(sql, (fonte, corte, quando, int(limite) * 3)).fetchall()
        novos = {str(n) for n in (novos or [])}
        rows.sort(key=lambda r: 0 if r[0] in novos else 1)
        saida = []
        for proc, prim, dados in rows[:int(limite)]:
            try:
                d = json.loads(dados or "{}")
            except ValueError:
                d = {}
            saida.append((proc, prim or "", d))
        return saida

    def fila_fonte(self, fonte, agora, fraco, maximo, so=None, dias=365):
        """0.7.58: a fila desta fonte, por utilidade: 1º os pedidos em "Tentar de novo" e os que o escritório já abriu; 2º os desta
        leitura com sinal fraco (`fraco(dados)`); 3º os outros desta leitura; 4º os nunca consultados; 5º as novas tentativas, a mais
        atrasada primeiro. `so`: só estes processos. Devolve [(processo, primeira_vez, nunca_consultado)]. Lê em partes: uma consulta
        longa seguraria a gravação da tela."""
        quando, hoje = agora.isoformat(timespec="seconds"), agora.date().isoformat()
        corte = (agora.date() - dt.timedelta(days=int(dias))).isoformat()
        fila = []  # (posição, próxima tentativa, ordem de chegada ao contrário, processo, primeira_vez, nunca consultado)
        base = "FROM leads l LEFT JOIN fontes f ON f.processo = l.processo AND f.fonte = ? WHERE coalesce(l.fora_criterio, 0) = 0 "

        def novo(proc, prim, status, dados, rid):
            prim = str(prim or "")
            if status and str(status).lower() != "novo":
                pos = 0
            elif prim[:10] == hoje:
                try:
                    pos = 1 if fraco(json.loads(dados or "{}")) else 2
                except ValueError:
                    pos = 2
            else:
                pos = 3
            fila.append((pos, "", -rid, proc, prim, True))
        if so is not None:
            so = [str(p) for p in so]
            for i in range(0, len(so), 500):
                parte = so[i:i + 500]
                sql = "SELECT l.processo, l.primeira_vez, l.rowid, f.processo " + base + \
                    f"AND l.processo IN ({','.join('?' * len(parte))}) AND (f.processo IS NULL OR f.estado <> 'ok')"  # nosec B608
                fila += [(0, "", -rid, p, str(prim or ""), f is None) for p, prim, rid, f in self.con.execute(sql, [fonte] + parte)]
        else:
            ultimo = 0
            while True:  # os que esperam nova tentativa
                fim = self.con.execute("SELECT max(rowid) FROM (SELECT rowid FROM fontes WHERE rowid > ? ORDER BY rowid LIMIT 10000)", (ultimo,)).fetchone()[0]
                if not fim:
                    break
                for proc, prox, prim, status, rid in self.con.execute(
                        "SELECT f.processo, coalesce(f.proxima_em, ''), l.primeira_vez, l.status, l.rowid FROM fontes f JOIN leads l ON l.processo = f.processo "
                        "WHERE f.rowid > ? AND f.rowid <= ? AND f.fonte = ? AND f.estado <> 'ok' AND coalesce(f.proxima_em, '') <= ? "
                        "AND l.primeira_vez >= ? AND coalesce(l.fora_criterio, 0) = 0", (ultimo, fim, fonte, quando, corte)).fetchall():
                    aberto = not prox or (status and str(status).lower() != "novo")
                    fila.append((0 if aberto else 4, prox, -rid, proc, str(prim or ""), False))
                ultimo = fim
                if len(fila) > 4 * maximo:
                    fila = sorted(fila)[:maximo]
            faltam, dia = maximo, "9999"
            while faltam > 0:  # os nunca consultados, do dia mais novo para trás
                dia = self.con.execute("SELECT max(primeira_vez) FROM leads WHERE primeira_vez < ? AND primeira_vez >= ?", (dia, corte)).fetchone()[0]
                if not dia:
                    break
                rid = 0
                while True:
                    ids = self.con.execute("SELECT rowid FROM leads WHERE primeira_vez = ? AND rowid > ? ORDER BY rowid LIMIT 1000", (dia, rid)).fetchall()
                    if not ids:
                        break
                    linhas = self.con.execute("SELECT l.processo, l.primeira_vez, l.status, CASE WHEN substr(l.primeira_vez, 1, 10) = ? THEN l.dados END, l.rowid "
                                              + base + "AND f.processo IS NULL AND l.primeira_vez = ? AND l.rowid > ? AND l.rowid <= ?",
                                              (hoje, fonte, dia, rid, ids[-1][0])).fetchall()
                    for x in linhas:
                        novo(*x)
                    faltam -= len(linhas)
                    rid = ids[-1][0]
        fila.sort()
        return [x[3:] for x in fila[:maximo]]

    def controle_fonte(self, fonte):
        r = self.con.execute("SELECT dia, pedidos, pausa_ate, pausas FROM fontes_controle WHERE fonte = ?", (fonte,)).fetchone()
        return dict(zip(("dia", "pedidos", "pausa_ate", "pausas"), r or ("", 0, "", 0)))

    def gravar_controle_fonte(self, fonte, c):
        self.con.execute("INSERT OR REPLACE INTO fontes_controle (fonte, dia, pedidos, pausa_ate, pausas) VALUES (?,?,?,?,?)",
                         (fonte, c["dia"], int(c["pedidos"]), c["pausa_ate"], int(c["pausas"])))
        self.con.commit()

    def somar_pedido(self, fonte, dia):
        """Conta um pedido do dia antes de fazê-lo e devolve o controle de agora: a etapa em segundo plano e o "Tentar de novo" podem
        andar juntos, e nenhum dos dois apaga a conta nem a pausa do outro."""
        self.con.commit()
        self.con.execute("BEGIN IMMEDIATE")
        c = self.controle_fonte(fonte)
        c.update({"dia": dia, "pedidos": (c["pedidos"] if c["dia"] == dia else 0) + 1})
        self.gravar_controle_fonte(fonte, c)
        return c

    def gravar_no_lead(self, processo, chave, valor, commit=True):
        """Grava um bloco (ex.: "cnj", "diario_hist") dentro do JSON do processo, sem mexer no resto."""
        row = self.con.execute("SELECT dados FROM leads WHERE processo = ?", (processo,)).fetchone()
        if not row:
            return False
        try:
            d = json.loads(row[0] or "{}")
        except ValueError:
            d = {}
        d[chave] = valor
        self.con.execute("UPDATE leads SET dados = ? WHERE processo = ?", (json.dumps(d, ensure_ascii=False), processo))
        if commit:
            self.con.commit()
        return True

    def guardar_lead(self, lead, primeira_vez=None):
        self.guardar_leads([lead], primeira_vez)

    def guardar_leads(self, leads, primeira_vez=None):
        """0.7.58: grava vários processos de uma vez, com o mesmo resultado de um a um (processo repetido não entra de novo). As linhas
        são montadas antes de a gravação abrir. Devolve quantos entraram."""
        from . import frentes
        quando, linhas = primeira_vez or dt.date.today().isoformat(), []
        for lead in leads:
            linhas.append((lead["processo"], quando, lead.get("tribunal"), lead.get("vara"),
                           json.dumps({k: v for k, v in lead.items() if not str(k).startswith("_")}, ensure_ascii=False), "novo",
                           frentes.frente(lead), (lead.get("data_publicacao") or quando)[:10], (lead.get("empresa_receita") or {}).get("porte") or "",
                           faixa_valor(lead.get("valor_causa"))))
        n = self.con.executemany(
            "INSERT OR IGNORE INTO leads (processo, primeira_vez, tribunal, vara, dados, status, frente, data, porte, faixa_valor) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)", linhas).rowcount
        self.con.commit()
        return n

    # --- Situação do processo (0.7.13) ---

    def _em_lotes(self, itens, gravar, valeu, tamanho=500):
        """0.7.60: uma gravação curta por lote, sem cortar nada; entre um lote e outro, a vez é de quem espera. `gravar(parte)` roda
        dentro da gravação e `valeu(resultado)` só depois de ela entrar no banco. Banco ocupado (ou disco cheio) no primeiro lote: o
        erro sobe, como antes; no meio: para ali, e o que entrou fica. Devolve True se parou no meio."""
        self.con.commit()
        for i in range(0, len(itens), tamanho):
            if i:
                _respirar(t0)
            t0 = time.monotonic()
            try:
                self.con.execute("BEGIN IMMEDIATE")
                r = gravar(itens[i:i + tamanho])
                self.con.commit()
            except BaseException as e:
                self.con.rollback()
                if i and isinstance(e, sqlite3.OperationalError):
                    return True
                raise
            valeu(r)
        return False

    def _acao_em_lotes(self, ident, *campos):
        """O registro de uma mudança em massa é um só: nasce no primeiro lote e cresce com os seguintes, na mesma gravação deles."""
        if ident is None:
            self.registrar_acao(*campos)
            return self.con.execute("SELECT last_insert_rowid()").fetchone()[0]
        _perfil, _acao, alvo, antes, depois, quantos = campos
        self.con.execute("UPDATE acoes SET alvo = ?, antes = ?, depois = ?, quantos = ? WHERE rowid = ?", (alvo[:2000], antes, depois, quantos, ident))
        return ident

    def mudar_situacao(self, processos, situacao, perfil="", motivo="", por=""):
        """Muda a situação de um ou muitos processos. Devolve {quantos, pedidos, parou, antes: {processo: situação}} ("antes" serve para
        desfazer). Registra quem, quando (UTC e fuso), o quê e quantos na tabela `acoes`.
        0.7.60: sem teto calado (até a 0.7.59 só os 20.000 primeiros mudavam): lotes de 500; se o banco travar no meio, o que mudou
        fica, e a resposta diz quantos de quantos."""
        situacao = situacao_valida(situacao)
        if not situacao:
            raise ValueError("Situação desconhecida.")
        processos = list(dict.fromkeys(str(p) for p in (processos or []) if p))
        recusar_acima(len(processos))
        antes, registro = {}, (None, "", {})  # registro: (qual é, os primeiros números, quantos de cada situação)
        quando, por = agora_utc_e_fuso()[0], str(por or "")[:120]
        motivo = (motivo or "")[:80] if situacao in ("descartado", "arquivado") else ""

        def gravar(parte):
            marcas = ",".join("?" * len(parte))
            eram = {p: st or "novo" for p, st in self.con.execute(f"SELECT processo, status FROM leads WHERE processo IN ({marcas})", parte)}  # nosec B608
            self.con.executemany("UPDATE leads SET status = ?, motivo = ?, status_em = ?, status_por = ? WHERE processo = ?",
                                 [(situacao, motivo, quando, por, p) for p in eram])
            if situacao == "visto" and por:  # 0.7.53 (decisão 65): "Visto por" vale para o escritório
                self.con.executemany("UPDATE leads SET visto_por = ?, visto_em = ? WHERE processo = ?", [(por, quando, p) for p in eram])
            self.con.executemany("INSERT INTO troca_sujos (processo) VALUES (?)", [(p,) for p in eram])  # 0.7.53: vai para os outros
            ident, alvo, contas = registro
            alvo, contas = alvo or ",".join(list(eram)[:50]), _contar(eram.values(), contas)
            return eram, (self._acao_em_lotes(ident, perfil, "situacao", alvo, json.dumps(contas), situacao, sum(contas.values())), alvo, contas)

        def valeu(r):
            nonlocal registro
            antes.update(r[0])
            registro = r[1]
        parou = self._em_lotes(processos, gravar, valeu)
        return {"quantos": len(antes), "pedidos": len(processos), "parou": parou, "antes": antes}

    def desfazer_situacao(self, antes, perfil=""):
        """Volta cada processo para a situação que tinha (o 'antes' devolvido por mudar_situacao). Devolve quantos voltaram."""
        return self.desfazer_em_lotes(antes, perfil)["quantos"]

    def desfazer_em_lotes(self, antes, perfil=""):
        """0.7.60: como mudar_situacao, sem teto calado. Devolve {quantos, pedidos, parou, restam: o "antes" do que ainda não voltou}."""
        quando, restam = agora_utc_e_fuso()[0], {str(p): st for p, st in (antes or {}).items()}
        recusar_acima(len(restam))
        pares = [(situacao_valida(st) or "novo", quando, p) for p, st in restam.items()]
        registro = (None, {})

        def gravar(parte):
            self.con.executemany("UPDATE leads SET status = ?, status_em = ?, motivo = CASE WHEN ? IN ('descartado','arquivado') THEN motivo ELSE '' END "
                                 "WHERE processo = ?", [(st, q, st, p) for st, q, p in parte])
            self.con.executemany("INSERT INTO troca_sujos (processo) VALUES (?)", [(p,) for _st, _q, p in parte])  # 0.7.53
            contas = _contar((st for st, _q, _p in parte), registro[1])
            return parte, (self._acao_em_lotes(registro[0], perfil, "desfazer", "", "", json.dumps(contas), sum(contas.values())), contas)

        def valeu(r):
            nonlocal registro
            registro = r[1]
            for _st, _q, p in r[0]:
                del restam[p]
        parou = self._em_lotes(pares, gravar, valeu)
        return {"quantos": len(pares) - len(restam), "pedidos": len(pares), "parou": parou, "restam": restam}

    def registrar_acao(self, perfil, acao, alvo, antes, depois, quantos):
        quando, fuso = agora_utc_e_fuso()
        self.con.execute("INSERT INTO acoes VALUES (?,?,?,?,?,?,?,?)",
                         (quando, fuso, (perfil or "")[:120], acao, (alvo or "")[:2000], antes or "", depois or "", int(quantos or 0)))

    CAMPOS_MANUAIS = ("valor_causa", "data_ajuizamento", "uf")

    def completar(self, processo, campo, valor, fonte="digitado", data="", perfil=""):
        """0.7.16: guarda no programa um dado que o Diário não traz (valor da causa digitado no cartão ou vindo da área
        logada; data de ajuizamento), com fonte e data. Valor vazio apaga. Devolve True se o processo existe."""
        if campo not in self.CAMPOS_MANUAIS:
            raise ValueError("campo inválido")
        linha = self.con.execute("SELECT dados FROM leads WHERE processo = ?", (processo,)).fetchone()
        if not linha:
            return False
        dados = json.loads(linha[0])
        manual = dados.setdefault("manual", {})
        antes = str((manual.get(campo) or {}).get("valor") or "")
        if valor in (None, ""):
            manual.pop(campo, None)
        else:
            manual[campo] = {"valor": valor, "fonte": str(fonte or "digitado")[:80], "data": str(data or dt.date.today().isoformat())[:10]}
        if campo == "valor_causa":
            self.con.execute("UPDATE leads SET dados = ?, faixa_valor = ? WHERE processo = ?",
                             (json.dumps(dados, ensure_ascii=False), faixa_valor(valor if valor not in (None, "") else dados.get("valor_causa")), processo))
        else:
            self.con.execute("UPDATE leads SET dados = ? WHERE processo = ?", (json.dumps(dados, ensure_ascii=False), processo))
        self.registrar_acao(perfil, "completar:" + campo, processo, antes, str(valor or ""), 1)
        self.con.commit()
        return True

    # --- 0.7.46 (Área logada v2): fonte mais forte, memória por processo e dado, pedido pendente ---

    FORCA_FONTE = (("pje dados do processo", 6), ("pje peticao inicial", 5), ("pje citacao", 4), ("diario", 3), ("receita", 2))

    @classmethod
    def forca(cls, fonte):
        """Quanto vale uma fonte: cadastro da parte no PJe > petição > citação > Diário > Receita > digitado/outro."""
        from . import classificar as cl
        f = cl.sem_acento(str(fonte or "")).lower()
        return next((v for k, v in cls.FORCA_FONTE if f.startswith(k)), 1)

    def completar_fonte(self, processo, campo, valor, fonte, data="", perfil=""):
        """Como completar(), mas NUNCA apaga e só troca o que existe por fonte mais forte (ou igual e mais nova); o anterior vai
        para o histórico da ficha (dados.manual_historico). Devolve (situação, antes, depois) com situação "acrescentado",
        "alterado", "igual", "mantido" (fonte mais fraca: fica o que estava) ou "" (processo não existe)."""
        if campo not in self.CAMPOS_MANUAIS or valor in (None, ""):
            return "", "", ""
        linha = self.con.execute("SELECT dados FROM leads WHERE processo = ?", (processo,)).fetchone()
        if not linha:
            return "", "", ""
        dados = json.loads(linha[0])
        atual = (dados.get("manual") or {}).get(campo) or {}
        if not atual and campo == "valor_causa" and dados.get("valor_causa"):
            atual = {"valor": dados.get("valor_causa"), "fonte": "Diário", "data": ""}
        def mesmo(a, b):
            try:
                return abs(float(a) - float(b)) < 0.005
            except (TypeError, ValueError):
                return str(a or "").strip().upper() == str(b or "").strip().upper()
        if atual and mesmo(atual.get("valor"), valor):
            return "igual", str(atual.get("valor")), str(valor)
        data = str(data or dt.date.today().isoformat())[:10]
        if atual:
            fa, fn = self.forca(atual.get("fonte")), self.forca(fonte)
            if fn < fa or (fn == fa and data < str(atual.get("data") or "")):
                return "mantido", str(atual.get("valor")), str(valor)
            hist = dados.setdefault("manual_historico", [])
            hist.append(dict(atual, campo=campo, trocado_em=dt.datetime.now().isoformat(timespec="seconds"), por=str(fonte)[:80]))
            del hist[:-50]
            self.con.execute("UPDATE leads SET dados = ? WHERE processo = ?", (json.dumps(dados, ensure_ascii=False), processo))
        self.completar(processo, campo, valor, fonte, data, perfil)
        return ("alterado" if atual else "acrescentado"), str(atual.get("valor") or "") if atual else "", str(valor)

    def area_registrar_pedido(self, ident, faltas, lotes, arquivo, ferramenta=""):
        """Grava o pedido (pendente) e marca "pedido em" em cada processo e dado. Um pedido pendente anterior vira "substituído"."""
        agora = dt.datetime.now().isoformat(timespec="seconds")
        for (velho,) in self.con.execute("SELECT id FROM area_pedidos WHERE estado = 'pendente'").fetchall():
            # revisão: os processos do pedido substituído que não tiveram resposta voltam a "ainda não pedido"
            self.con.execute("UPDATE area_logada SET pedido_em = '', pedido_id = '' WHERE pedido_id = ? AND respondido_em = ''", (velho,))
        self.con.execute("DELETE FROM area_logada WHERE pedido_em = '' AND respondido_em = ''")
        self.con.execute("UPDATE area_pedidos SET estado = 'substituido' WHERE estado = 'pendente'")
        self.con.execute("INSERT OR REPLACE INTO area_pedidos (id, criado_em, processos, lotes, ferramenta, estado, arquivo) VALUES (?,?,?,?,?,?,?)",
                         (ident, agora, len(faltas), int(lotes), str(ferramenta)[:40], "pendente", str(arquivo)[:300]))
        for proc, dados in faltas.items():
            for d in dados:
                self.con.execute("INSERT INTO area_logada (processo, dado, pedido_em, pedido_id) VALUES (?,?,?,?) "
                                 "ON CONFLICT(processo, dado) DO UPDATE SET pedido_em = excluded.pedido_em, pedido_id = excluded.pedido_id",
                                 (proc, d, agora, ident))
        self.con.commit()

    def area_pedido(self, ident=None):
        """O pedido pendente (ou o de `ident`): {id, criado_em, processos, lotes, ferramenta, estado, arquivo, recebidos, resumo}."""
        cols = ("id", "criado_em", "processos", "lotes", "ferramenta", "estado", "arquivo", "recebidos", "resumo")
        sql = "SELECT " + ",".join(cols) + " FROM area_pedidos " + ("WHERE id = ?" if ident else "WHERE estado = 'pendente' ORDER BY criado_em DESC LIMIT 1")  # nosec B608 - fixo
        r = self.con.execute(sql, (ident,) if ident else ()).fetchone()
        if not r:
            return None
        p = dict(zip(cols, r))
        for k, padrao in (("recebidos", []), ("resumo", {})):
            try:
                p[k] = json.loads(p[k] or "")
            except ValueError:
                p[k] = padrao
        return p

    def area_pedidos(self, limite=10):
        return [p for p in (self.area_pedido(r[0]) for r in self.con.execute(
            "SELECT id FROM area_pedidos WHERE estado IN ('respondido', 'pendente') ORDER BY criado_em DESC LIMIT ?", (int(limite),))) if p]

    def area_cancelar(self, ident):
        """Cancela o pedido: os processos dele que não tiveram resposta voltam a "ainda não pedido"."""
        self.con.execute("UPDATE area_pedidos SET estado = 'cancelado' WHERE id = ? AND estado = 'pendente'", (ident,))
        self.con.execute("UPDATE area_logada SET pedido_em = '', pedido_id = '' WHERE pedido_id = ? AND respondido_em = ''", (ident,))
        self.con.execute("DELETE FROM area_logada WHERE pedido_em = '' AND respondido_em = ''")
        self.con.commit()

    def area_registrar_resposta(self, linhas, ident=None, lotes=(), resumo=None):
        """Grava o resultado de cada processo e dado da resposta; com `ident`, junta os lotes recebidos ao pedido e o fecha
        quando todos chegaram."""
        agora = dt.datetime.now().isoformat(timespec="seconds")
        for l in linhas:
            self.con.execute("INSERT INTO area_logada (processo, dado, respondido_em, resultado, fonte, pedido_id) VALUES (?,?,?,?,?,?) "
                             "ON CONFLICT(processo, dado) DO UPDATE SET respondido_em = excluded.respondido_em, "
                             "resultado = CASE WHEN area_logada.resultado = 'encontrado' AND excluded.resultado <> 'encontrado' THEN area_logada.resultado "
                             "ELSE excluded.resultado END, fonte = CASE WHEN area_logada.resultado = 'encontrado' AND excluded.resultado <> 'encontrado' "
                             "THEN area_logada.fonte ELSE excluded.fonte END",  # revisão: um "nada" depois não apaga o que já foi achado
                             (l["processo"], l["dado"], agora, l["resultado"], str(l.get("fonte") or "")[:80], ident or ""))
        if ident:
            p = self.area_pedido(ident)
            if p:
                rec = sorted({int(x) for x in (p["recebidos"] or []) + [x for x in lotes if x]})
                estado = "respondido" if (not p["lotes"] or len(rec) >= int(p["lotes"]) or not [x for x in lotes if x]) else "pendente"
                self.con.execute("UPDATE area_pedidos SET recebidos = ?, estado = ?, resumo = ? WHERE id = ?",
                                 (json.dumps(rec), estado, json.dumps(resumo or {}, ensure_ascii=False)[:20000], ident))
        self.con.commit()

    def area_por_processo(self, processos=None):
        """{processo: {estado, em}}: estado = com_dados | tentar | nada | pedido; "em" = a data da última resposta (ou do pedido).
        `processos` (0.7.60): só destes."""
        saida, sql = {}, "SELECT processo, resultado, respondido_em, pedido_em FROM area_logada"
        if processos is None:
            linhas = self.con.execute(sql)
        else:
            lista, linhas = [str(p) for p in processos], []
            for i in range(0, len(lista), 500):
                parte = lista[i:i + 500]
                linhas += self.con.execute(sql + " WHERE processo IN (" + ",".join("?" * len(parte)) + ")", parte).fetchall()  # nosec B608 - só "?"
        for proc, res, resp, ped in linhas:
            s_ = saida.setdefault(proc, {"enc": 0, "td": 0, "nc": 0, "pend": 0, "em": ""})
            if res == "encontrado":
                s_["enc"] += 1
            elif res == "tentar_depois":
                s_["td"] += 1
            elif res == "nao_consta":
                s_["nc"] += 1
            elif ped:
                s_["pend"] += 1
            s_["em"] = max(s_["em"], (resp or ped or "")[:10])
        return {p: {"estado": "com_dados" if v["enc"] else "tentar" if v["td"] else "nada" if v["nc"] else "pedido", "em": v["em"]}
                for p, v in saida.items()}

    def area_tem_resposta(self):
        return self.con.execute("SELECT 1 FROM area_logada WHERE respondido_em <> '' LIMIT 1").fetchone() is not None

    def acoes(self, limite=500):
        cols = ("quando_utc", "fuso", "perfil", "acao", "alvo", "antes", "depois", "quantos")
        return [dict(zip(cols, r)) for r in self.con.execute("SELECT * FROM acoes ORDER BY quando_utc DESC LIMIT ?", (int(limite),))]

    def totais_por_situacao(self):
        return dict(self.con.execute("SELECT status, count(*) FROM leads WHERE coalesce(fora_criterio, 0) = 0 GROUP BY status").fetchall())

    def retorno(self, dias=60, limite=2000):
        """Totais por situação para a SolverONE (só quantidades): [{data, tribunal, frente, faixa_valor, situacao, qtd}]."""
        desde = (dt.date.today() - dt.timedelta(days=int(dias))).isoformat()
        linhas = self.con.execute(
            "SELECT data, coalesce(tribunal,''), coalesce(frente,''), coalesce(faixa_valor,''), status, count(*) FROM leads WHERE coalesce(fora_criterio, 0) = 0 AND "
            "data >= ? GROUP BY 1,2,3,4,5 ORDER BY 1 DESC LIMIT ?", (desde, int(limite))).fetchall()
        return [{"data": d, "tribunal": t[:40], "frente": f[:40], "faixa_valor": fx[:40], "situacao": situacao_valida(st) or "novo", "qtd": n}
                for d, t, f, fx, st, n in linhas]

    # --- Contatos (desenho dos contatos, Arquitetura 08/Nov) ---

    def guardar_contato(self, c, perfil=""):
        """Um canal de contato da empresa processada (com fonte e data). Devolve True se entrou (False se já existia)."""
        cur = self.con.execute(
            "INSERT OR IGNORE INTO contatos (processo, empresa, canal, valor, de_pessoa, fonte, data, confianca, origem, "
            "observacao, arquivo, criado_em, incluido_por, computador) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (c["processo"], c.get("empresa", "")[:200], c["canal"], c["valor"][:300], 1 if c.get("de_pessoa") else 0,
             c.get("fonte", "")[:80], c.get("data", "")[:10], c.get("confianca", "media"), c.get("origem", "digitado"),
             c.get("observacao", "")[:300], c.get("arquivo", "")[:120], c.get("criado_em") or agora_utc_e_fuso()[0],
             str(c.get("incluido_por") or "")[:120], str(c.get("computador") or "")[:60]))
        self.con.commit()
        return cur.rowcount == 1

    def copiar_contatos(self, origem, destinos, extras=(), perfil="", aceitar=None):
        """0.7.50 (dono, decisão 51): copia o contato DA EMPRESA de um processo para outros da mesma empresa (mesma raiz de CNPJ).
        Nunca copia contato de pessoa física, de advogado ou de escritório (pesquisa de 16/Nov: é de terceiro ou dado pessoal).
        `extras`: canais do cadastro da Receita da origem [(canal, valor)]. Devolve os ids criados (para Desfazer)."""
        fontes = [c for c in self.contatos(origem) if not c.get("de_pessoa") and c.get("validacao") != "descartado"
                  and not re.search(r"advog|escrit[oó]rio|oab", " ".join(str(c.get(k) or "") for k in ("fonte", "origem", "observacao")), re.I)
                  and (aceitar is None or aceitar(c))]
        canais = [(c["canal"], c["valor"], c.get("fonte") or "", c.get("empresa") or "") for c in fontes]
        canais += [(cn, v, "Receita Federal", "") for cn, v in extras if v]
        hoje, ids = dt.date.today().isoformat(), []
        for destino in destinos:
            if destino == origem:
                continue
            for canal, valor, fonte, empresa in canais:
                cur = self.con.execute(
                    "INSERT OR IGNORE INTO contatos (processo, empresa, canal, valor, de_pessoa, fonte, data, confianca, origem, observacao, criado_em) "
                    "VALUES (?,?,?,?,0,?,?,?,?,?,?)",
                    (destino, empresa[:200], canal, str(valor)[:300], ("copiado · " + fonte)[:80], hoje, "baixa", "copiado",
                     f"copiado de {origem} em {hoje}"[:300], agora_utc_e_fuso()[0]))
                if cur.rowcount == 1:
                    ids.append(cur.lastrowid)
        if ids:
            self.registrar_acao(perfil, "contato:copiar", origem, "", f"{len(ids)} contatos", len(ids))
        self.con.commit()
        return ids

    def desfazer_copia(self, ids):
        """Apaga só contatos copiados (origem "copiado") com estes ids."""
        ids = [int(i) for i in (ids or []) if str(i).isdigit()]
        for i in range(0, len(ids), 500):
            parte = ids[i:i + 500]
            self.con.execute(f"DELETE FROM contatos WHERE origem = 'copiado' AND id IN ({','.join('?' * len(parte))})", parte)  # nosec B608
        self.con.commit()
        return len(ids)

    def contatos_dos(self, processos):
        """0.7.56 (parte C): os contatos destes processos (sem limite de quantidade), uma consulta por lote de 500."""
        cols = ("id", "processo", "empresa", "canal", "valor", "de_pessoa", "fonte", "data", "confianca", "origem",
                "observacao", "arquivo", "validacao", "validado_por", "validado_em", "criado_em", "incluido_por", "computador")
        saida, lista = [], sorted({str(p) for p in processos})
        for i in range(0, len(lista), 500):
            parte = lista[i:i + 500]
            sql = "SELECT " + ",".join(cols) + " FROM contatos WHERE processo IN (" + ",".join("?" * len(parte)) + ") ORDER BY processo, canal"  # nosec B608
            saida += [dict(zip(cols, r)) for r in self.con.execute(sql, parte)]
        return saida

    def contatos_de(self, processos):
        """0.7.48: os contatos só destes processos."""
        saida, lista = [], [str(p) for p in processos]
        for i in range(0, len(lista), 500):
            for proc in lista[i:i + 500]:
                saida += self.contatos(proc)
        return saida

    def contatos(self, processo=None):
        cols = ("id", "processo", "empresa", "canal", "valor", "de_pessoa", "fonte", "data", "confianca", "origem",
                "observacao", "arquivo", "validacao", "validado_por", "validado_em", "criado_em", "incluido_por", "computador")
        sql, args = "SELECT " + ",".join(cols) + " FROM contatos", ()  # nosec B608 - colunas fixas acima
        if processo:
            sql, args = sql + " WHERE processo = ?", (processo,)
        return [dict(zip(cols, r)) for r in self.con.execute(sql + " ORDER BY processo, canal", args)]

    def registrar_colagem(self, perfil, arquivo, aceitas, recusadas, detalhe=""):
        quando, fuso = agora_utc_e_fuso()
        self.con.execute("INSERT INTO contatos_historico VALUES (?,?,?,?,?,?,?)",
                         (quando, fuso, (perfil or "")[:120], (arquivo or "")[:120], int(aceitas), int(recusadas), (detalhe or "")[:2000]))
        self.con.commit()

    # --- Estatísticas que não se apagam ---

    def _a_refazer(self, tipo):
        """(último número da anotação, {data: tribunais}, conta completa?) do que mudou desde a última conta. O que mudar durante a conta
        ganha número maior e fica para a próxima."""
        ate = self.con.execute("SELECT max(id) FROM estatisticas_refazer WHERE tipo = ?", (tipo,)).fetchone()[0] or 0
        datas, tudo = {}, False
        for data, trib in self.con.execute("SELECT DISTINCT data, tribunal FROM estatisticas_refazer WHERE tipo = ? AND id <= ?", (tipo, ate)).fetchall():
            if data == "*":
                tudo = True
            elif data:
                datas.setdefault(data, set()).add(trib or "")
        return ate, datas, tudo

    def _dias_da_conta(self, tipo, completo):
        """[(data, tribunais)] a contar: só o que mudou ou, na conta completa, tudo o que está no programa."""
        ate, datas, tudo = self._a_refazer(tipo)
        if tudo or (not self.totais_parciais if completo is None else completo):
            for (data,) in self.con.execute("SELECT DISTINCT data FROM leads WHERE data <> ''").fetchall():
                datas.setdefault(data, set()).update(
                    r[0] for r in self.con.execute("SELECT DISTINCT coalesce(tribunal, '') FROM leads WHERE data = ?", (data,)))
        return ate, sorted(datas.items())

    def _fechados(self, tipo, data):
        """Tribunais com este dia (ou mês) fechado pela limpeza: o total guardado nunca mais é refeito."""
        return {r[0] for r in self.con.execute("SELECT tribunal FROM estatisticas_fechadas WHERE tipo = ? AND data = ?", (tipo, data))}

    def _contar_e_travar(self, contar, tentativas=3):
        """Conta sem prender o banco e abre a gravação; se outra conta gravou totais no meio, conta de novo (na última vez, já com a
        gravação aberta). Assim uma conta feita antes nunca é gravada por cima da de outra etapa, feita depois. Processo que muda sem
        ninguém contar não importa aqui: a anotação dele fica e a próxima conta o pega. Quem chama confirma com o carimbo já trocado."""
        carimbo = lambda: self.con.execute("SELECT max(id) FROM estatisticas_refazer WHERE tipo = 'carimbo'").fetchone()[0]
        for k in range(tentativas):
            antes, r = carimbo(), contar()
            self.con.execute("BEGIN IMMEDIATE")
            if carimbo() == antes:
                break
            if k < tentativas - 1:
                self.con.rollback()
        else:
            r = contar()
        self.con.execute("DELETE FROM estatisticas_refazer WHERE tipo = 'carimbo'")
        self.con.execute("INSERT INTO estatisticas_refazer (tipo, data, tribunal) VALUES ('carimbo', '', '')")
        return r

    def _conta_feita(self, tipo, ate):
        self.con.execute("DELETE FROM estatisticas_refazer WHERE tipo = ? AND id <= ?", (tipo, ate))
        self.con.commit()

    def atualizar_estatisticas(self, completo=None):
        """Conta de novo os dias que mudaram e guarda em `estatisticas_diarias` (a tabela nunca é apagada). 0.7.58: só os pares dia e
        tribunal que mudaram, uma gravação curta por dia; dia de que a limpeza apagou processos está fechado e não se refaz (defeito
        C1: 10 virava 2). `completo=True` refaz todos os que estão no programa (suporte), respeitando os fechados."""
        self.con.commit()  # quem chamou pode ter deixado uma gravação aberta
        quando, feitas = dt.datetime.now().isoformat(timespec="seconds"), 0
        ate, dias = self._dias_da_conta("dia", completo)
        for data, tribs in dias:
            novas = {}
            linhas_ = self._contar_e_travar(lambda data=data: self.con.execute(
                "SELECT coalesce(tribunal,''), coalesce(vara,''), coalesce(frente,''), coalesce(porte,''), coalesce(faixa_valor,''), count(*) "
                "FROM leads WHERE data = ? AND coalesce(fora_criterio, 0) = 0 GROUP BY 1,2,3,4,5", (data,)).fetchall())
            t0 = time.monotonic()
            for l in linhas_:
                novas.setdefault(l[0], []).append(l)
            fechados = self._fechados("dia", data)
            # dia lido pela busca dos meses anteriores (só totais, sem os processos): poucos processos guardados não trocam o total dele
            so_total = {r[0] for r in self.con.execute("SELECT tribunal FROM historico WHERE data = ? AND situacao = 'lido'", (data,))}
            for trib in tribs - fechados:
                linhas = novas.get(trib, [])
                if trib in so_total and sum(l[5] for l in linhas) < (self.con.execute(
                        "SELECT coalesce(sum(novas), 0) FROM estatisticas_diarias WHERE data = ? AND tribunal = ?", (data, trib)).fetchone()[0]):
                    continue
                self.con.execute("DELETE FROM estatisticas_diarias WHERE data = ? AND tribunal = ?", (data, trib))
                self.con.executemany("INSERT INTO estatisticas_diarias VALUES (?,?,?,?,?,?,?,0,?)", [(data,) + l + (quando,) for l in linhas])
                feitas += len(linhas)
            self.con.commit()
            _respirar(t0)
        self._conta_feita("dia", ate)
        return feitas

    def atualizar_estatisticas_leves(self, setor_de, completo=None):
        """0.7.53 (decisão 67): situação e setor por mês e tribunal, de TODOS os tribunais lidos, guardados para sempre (como
        `estatisticas_diarias`). `setor_de(lead)` devolve o setor (a regra fica em classificar). 0.7.58: a conta é por dia (só os que
        mudaram) e o mês é a soma dos dias; dia fechado pela limpeza não se refaz. Devolve quantas linhas gravou."""
        self.con.commit()
        quando, meses, feitas = dt.datetime.now().isoformat(timespec="seconds"), set(), 0
        ate, dias = self._dias_da_conta("leve", completo)
        for data, tribs in dias:
            def contar(data=data, tribs=tribs):
                cont, ultimo = {t: {} for t in tribs}, 0
                while True:  # em páginas: quem quer gravar (a tela) não espera o dia inteiro ser lido
                    pagina = self.con.execute("SELECT rowid, coalesce(tribunal, ''), dados, status, frente FROM leads WHERE data = ? AND rowid > ? "
                                              "AND coalesce(fora_criterio, 0) = 0 ORDER BY rowid LIMIT 1000", (data, ultimo)).fetchall()
                    for rid, trib, dados, status, frente in pagina:
                        ultimo = rid
                        if trib not in cont:
                            continue
                        d = json.loads(dados or "{}")
                        if not d.get("data_publicacao"):
                            continue
                        for dim, val in (("situacao", situacao_valida(status) or "novo"), ("setor", setor_de(d) or "")):
                            k = (frente or "trabalhista", dim, val)
                            cont[trib][k] = cont[trib].get(k, 0) + 1
                    if len(pagina) < 1000:
                        break
                return cont
            cont = self._contar_e_travar(contar)
            t0 = time.monotonic()
            for trib in tribs - self._fechados("dia", data):
                if not trib or len(data) < 7:
                    continue
                self.con.execute("DELETE FROM estatisticas_leves_dia WHERE data = ? AND tribunal = ?", (data, trib.upper()))
                self.con.executemany("INSERT INTO estatisticas_leves_dia VALUES (?,?,?,?,?,?)", [(data, trib.upper()) + k + (n,) for k, n in cont[trib].items()])
                feitas += len(cont[trib])
                meses.add((data[:7], trib.upper()))
            self.con.commit()
            _respirar(t0)
        for mes, trib in sorted(meses):
            if trib in self._fechados("mes", mes):  # mês de que a limpeza já tinha apagado processos antes da 0.7.58
                continue
            t0 = time.monotonic()
            self.con.execute("BEGIN IMMEDIATE")
            self.con.execute("DELETE FROM estatisticas_leves WHERE mes = ? AND tribunal = ?", (mes, trib))
            self.con.execute("INSERT INTO estatisticas_leves SELECT ?, tribunal, frente, dimensao, valor, sum(n), ? FROM estatisticas_leves_dia "
                             "WHERE data >= ? AND data < ? AND tribunal = ? GROUP BY frente, dimensao, valor", (mes, quando, mes, mes + "~", trib))
            self.con.commit()
            _respirar(t0)
        self._conta_feita("leve", ate)
        return feitas

    def estatisticas_leves(self):
        cols = ("mes", "tribunal", "frente", "dimensao", "valor", "n")
        return [dict(zip(cols, r)) for r in self.con.execute(
            "SELECT mes, tribunal, frente, dimensao, valor, n FROM estatisticas_leves ORDER BY mes, tribunal, dimensao, valor")]

    def estatisticas(self, desde=None):
        cols = ("data", "tribunal", "vara", "frente", "porte", "faixa_valor", "novas", "encerradas")
        sql, args = "SELECT data, tribunal, vara, frente, porte, faixa_valor, novas, encerradas FROM estatisticas_diarias", ()
        if desde:
            sql, args = sql + " WHERE data >= ?", (desde,)
        return [dict(zip(cols, r)) for r in self.con.execute(sql + " ORDER BY data", args)]

    # --- Espaço e limpeza do dado completo ---

    def tamanho(self):
        """0.7.58: bytes do arquivo do banco, sem contar a tabela (a contagem, em `espaco`, varre todos os processos)."""
        return _tam(self.caminho) if self.caminho else 0

    def espaco(self):
        r = self.con.execute("SELECT count(*), sum(CASE WHEN bruto_limpo = 0 THEN 1 ELSE 0 END), min(data), max(data) FROM leads WHERE coalesce(fora_criterio, 0) = 0").fetchone()
        return {"bytes": self.tamanho(), "acoes": r[0] or 0, "com_detalhe": r[1] or 0, "desde": r[2] or "", "ate": r[3] or "",
                "estatisticas_dias": self.con.execute("SELECT count(DISTINCT data) FROM estatisticas_diarias").fetchone()[0] or 0}

    def limpar_detalhe(self, meses=12, perfil="", so_nunca_abertos=False):
        """Apaga só o dado completo (trecho do Diário etc.) das ações mais velhas que `meses`; fica o resumo e as
        estatísticas. `so_nunca_abertos`: só as que continuam na situação Novo (0.7.17, banco acima de 1 GB, decisão
        14 do dono). Devolve quantas ações foram resumidas."""
        meses = int(meses or 0)
        if meses <= 0:
            return 0
        self.atualizar_estatisticas()
        limite = (dt.date.today() - dt.timedelta(days=round(meses * 30.44))).isoformat()
        feitas, rotulo = 0, f"mais de {meses} meses" + (", só nunca abertos" if so_nunca_abertos else "")
        quando, rid = "", 0
        while True:  # 0.7.58: em páginas curtas pelo índice da data; nenhuma leitura ou gravação longa segura a tela
            pagina = self.con.execute("SELECT primeira_vez, rowid, processo, bruto_limpo, status FROM leads WHERE primeira_vez < ? AND "
                                      "(primeira_vez > ? OR (primeira_vez = ? AND rowid > ?)) ORDER BY primeira_vez, rowid LIMIT 5000",
                                      (limite, quando, quando, rid)).fetchall()
            fazer = [r[2] for r in pagina if not r[3] and (not so_nunca_abertos or r[4] == "novo")]
            for i in range(0, len(fazer), LOTE_GRAVACAO):
                feitas += self._resumir(fazer[i:i + LOTE_GRAVACAO])
            if len(pagina) < 5000:
                break
            quando, rid = pagina[-1][0], pagina[-1][1]
        if feitas:
            self.registrar_acao(perfil, "limpeza", rotulo, "", "", feitas)
        self.con.commit()
        return feitas

    def _resumir(self, processos):
        """Tira o texto do Diário destes processos (no máximo um lote) numa gravação curta."""
        marcas, mudar = ",".join("?" * len(processos)), []
        for proc, dados in self.con.execute(f"SELECT processo, dados FROM leads WHERE bruto_limpo = 0 AND processo IN ({marcas})", processos).fetchall():  # nosec B608
            try:
                d = json.loads(dados or "{}")
            except ValueError:
                d = {}
            r = {k: d[k] for k in _RESUMO if k in d}
            if isinstance(d.get("empresa_receita"), dict):
                r["empresa_receita"] = {k: d["empresa_receita"][k] for k in _RESUMO_RECEITA if k in d["empresa_receita"]}
            mudar.append((json.dumps(r, ensure_ascii=False), proc, dados))
        t0 = time.monotonic()
        # "dados = ?": se a pessoa mexeu na ficha entre a leitura e a gravação, este processo fica para a próxima limpeza
        n = self.con.executemany("UPDATE leads SET dados = ?, bruto_limpo = 1 WHERE processo = ? AND dados IS ?", mudar).rowcount
        self.con.commit()
        _respirar(t0)
        return n

    # ---------- 0.7.48: limpeza automática (decisões 40 a 42; desenho DESENHO-LIMPEZA-AUTOMATICA-2026-11-14.md) ----------
    def trabalhados(self, processos=None):
        """Os processos que alguém trabalhou e que a limpeza nunca apaga: situação diferente de Novo e de Visto (Visto o programa
        marca sozinho ao abrir a ficha), contato guardado, motivo/anotação, dado digitado na ficha ou pedido/resposta da área logada."""
        t = {r[0] for r in self.con.execute("SELECT DISTINCT processo FROM contatos")}
        t |= {r[0] for r in self.con.execute("SELECT DISTINCT processo FROM area_logada")}
        lista = list(processos) if processos is not None else None
        for i in range(0, 1 if lista is None else len(lista), 500):  # 0.7.58: só os pedidos, em partes (não varre o banco inteiro)
            parte = [] if lista is None else lista[i:i + 500]
            onde = " AND processo IN (" + ",".join("?" * len(parte)) + ")" if lista is not None else ""
            t |= {r[0] for r in self.con.execute("SELECT processo FROM leads WHERE (lower(coalesce(status, 'novo')) NOT IN ('novo', 'visto') "
                                                 "OR coalesce(motivo, '') <> '')" + onde, parte)}  # nosec B608 - só marcas "?"
            # revisão da Operação (bloqueio): dado digitado fica em dados["manual"] = {campo: {valor, fonte, data}}; o JSON é lido de verdade
            for proc, dados in self.con.execute("SELECT processo, dados FROM leads WHERE dados LIKE '%\"manual%'" + onde, parte).fetchall():  # nosec B608
                try:
                    d = json.loads(dados or "{}")
                except ValueError:
                    t.add(proc)  # ilegível: na dúvida, não apaga
                    continue
                if d.get("manual") or d.get("manual_historico"):
                    t.add(proc)
        return t if processos is None else t & set(processos)

    def limpeza_automatica(self, resumir_meses=6, apagar_meses=24, hoje=None, caminho=None):
        """Resume (tira o texto do Diário) os processos com mais de `resumir_meses`; apaga a linha dos não trabalhados com mais de
        `apagar_meses` (0 = nunca apaga), junto com as publicações do monitor daquele processo (área logada e contato fazem dele trabalhado); guarda o
        número na memória `processos_apagados` (12 meses) para não voltar como novo. As estatísticas diárias nunca são tocadas
        (são atualizadas antes, e o dia de que saiu processo fica fechado). 0.7.58: grava em partes de até 200, para a tela não esperar, e não
        compacta (ver `compactar`: só na leitura agendada da noite ou em "Limpar o banco agora"). Devolve {resumidos, apagados, mantidos, bytes_antes, bytes_depois}."""
        hoje = hoje or dt.date.today()
        resumir_meses, apagar_meses = max(1, int(resumir_meses or 6)), max(0, int(apagar_meses or 0))
        if apagar_meses and apagar_meses < resumir_meses:
            apagar_meses = resumir_meses
        antes = self.tamanho() if caminho is None else _tam(caminho)
        self.atualizar_estatisticas()
        resumidos = self.limpar_detalhe(resumir_meses, perfil="limpeza automática")
        apagados, mantidos = 0, 0
        if apagar_meses:
            limite = (hoje - dt.timedelta(days=round(apagar_meses * 30.44))).isoformat()
            velhos = self.con.execute("SELECT processo, coalesce(data, ''), coalesce(tribunal, '') FROM leads WHERE primeira_vez < ? "
                                      "AND coalesce(primeira_vez, '') <> ''", (limite,)).fetchall()
            trab = self.trabalhados([v[0] for v in velhos])
            mantidos = len(trab)
            velhos = [v for v in velhos if v[0] not in trab]
            for i in range(0, len(velhos), LOTE_GRAVACAO):
                apagados += self._apagar(velhos[i:i + LOTE_GRAVACAO], hoje)
            if apagados:
                self.registrar_acao("limpeza automática", "limpeza", f"mais de {apagar_meses} meses, não trabalhados", "", "", apagados)
        # a memória dos apagados vale 12 meses (Diários mais velhos que isso não são relidos)
        self.con.execute("DELETE FROM processos_apagados WHERE apagado_em < ?", ((hoje - dt.timedelta(days=366)).isoformat(),))
        self.con.execute("DELETE FROM consultas_dia WHERE data < ?", ((hoje - dt.timedelta(days=366)).isoformat(),))
        self.con.commit()
        depois = self.tamanho() if caminho is None else _tam(caminho)
        return {"resumidos": resumidos, "apagados": apagados, "mantidos": mantidos, "bytes_antes": antes, "bytes_depois": depois,
                "resumir_meses": resumir_meses, "apagar_meses": apagar_meses}

    def _apagar(self, linhas, hoje):
        """Apaga estes processos (no máximo um lote) numa gravação curta, conferindo de novo se alguém os trabalhou agora, e fecha o dia
        deles nas estatísticas: o total guardado não se refaz (0.7.58, defeito C1)."""
        t0 = time.monotonic()
        self.con.execute("BEGIN IMMEDIATE")
        agora_trab = self.trabalhados([v[0] for v in linhas])
        linhas = [v for v in linhas if v[0] not in agora_trab]
        procs = [v[0] for v in linhas]
        marcas = ",".join("?" * len(procs))
        for tabela in ("leads", "area_logada", "publicacoes", "fontes"):
            self.con.execute(f"DELETE FROM {tabela} WHERE processo IN ({marcas})", procs)  # nosec B608 - tabelas fixas e só marcas "?"
        self.con.executemany("INSERT OR REPLACE INTO processos_apagados VALUES (?,?,?)", [(p, hoje.isoformat(), d[:10]) for p, d, _ in linhas])
        self.con.executemany("INSERT OR IGNORE INTO estatisticas_fechadas VALUES ('dia',?,?,?)",
                             [(d, t, hoje.isoformat()) for d, t in sorted({(d, t) for _, d, t in linhas if d})])
        self.con.commit()
        _respirar(t0)
        return len(procs)

    def vale_compactar(self):
        """Há bastante espaço vazio dentro do arquivo (mais de um quarto dele e de 10 MB)?"""
        livres, paginas, tam = (self.con.execute("PRAGMA " + p).fetchone()[0] for p in ("freelist_count", "page_count", "page_size"))
        return livres * tam > 10 * 1024 ** 2 and livres * 4 > paginas

    def compactar(self):
        """Devolve ao disco o espaço vazio do arquivo (VACUUM). O banco fica ocupado enquanto isso: só de noite, depois da leitura
        agendada, ou em "Limpar o banco agora", em processo à parte; nunca dentro de um pedido da tela. 0.7.58: precisa do dobro do
        tamanho do banco livre no disco; sem isso, não começa e devolve False."""
        self.con.commit()
        if self.caminho and not all(_cabe(p, self.tamanho() * 2) for p in (os.path.dirname(self.caminho), tempfile.gettempdir())):
            return False
        self.con.execute("VACUUM")
        return True

    def todos_leads(self, vara=None, desde=None, desde_diario=None, processos=None, por_indice=None):
        """0.7.48: `processos` (lista de números) traz só esses, sem varrer o banco inteiro (pedido da área logada)."""
        if processos is not None:
            saida, lista = [], [str(p) for p in processos]
            for i in range(0, len(lista), 500):
                parte = lista[i:i + 500]
                saida += self._leads_sql(" AND processo IN (" + ",".join("?" * len(parte)) + ")", tuple(parte))
            return saida
        sql, args = self._SQL_LEADS, ()
        if vara:
            sql, args = sql + " AND vara = ?", args + (vara,)
        if desde:
            sql, args = sql + " AND primeira_vez >= ?", args + (desde,)
        if desde_diario and (FILTRO_POR_DATA if por_indice is None else por_indice) and self.tem_indices and not vara and not desde:  # 0.7.56 (parte C): o mesmo resultado, pelo índice
            sql_p, args_p = self.sql_periodo()
            return self._leads_sql("", (), sql_completo=sql_p, args_completos=args_p(desde_diario))
        if desde_diario:  # 0.7.30 (dono): pela data do processo no Diário (sem data, vale quando o programa o viu)
            # revisão da 0.7.30: data fora do formato AAAA-MM-DD (não deveria haver) vale como "quando foi lido", não some
            sql, args = sql + " AND " + self._DIA_DO_PERIODO + " >= ?", args + (desde_diario,)
        return self._leads_sql(sql[len(self._SQL_LEADS):], args)

    _SQL_LEADS = ("SELECT dados, status, primeira_vez, motivo, frente, bruto_limpo, status_em, status_por, visto_por, visto_em "
                  "FROM leads WHERE coalesce(fora_criterio, 0) = 0")

    def sql_periodo(self):
        """0.7.56 (parte C): o período pela data do processo no Diário, como a união de (1) data no formato e a partir do dia e
        (2) data vazia ou fora do formato, valendo quando o programa o leu: o mesmo resultado do filtro antigo, usando os índices
        leads(data) e leads(primeira_vez). Devolve (sql, função que monta os argumentos a partir do dia)."""
        um = self._SQL_LEADS.replace("FROM leads", "FROM leads INDEXED BY leads_data")  # sem isso o SQLite varre a tabela pela ordem
        dois = self._SQL_LEADS.replace("FROM leads", "FROM leads INDEXED BY leads_primeira_vez")
        um, dois = (x.replace(" FROM leads", ", rowid AS _r FROM leads", 1) for x in (um, dois))
        cols = self._SQL_LEADS[len("SELECT "):self._SQL_LEADS.index(" FROM ")]
        sql = ("SELECT " + cols + " FROM (" + um + " AND data GLOB ? AND data >= ? UNION ALL " + dois +  # nosec B608 - só textos fixos
               " AND (data IS NULL OR NOT (data GLOB ?)) AND primeira_vez >= ?) ORDER BY primeira_vez DESC, _r")  # empate: ordem de chegada
        return sql, (lambda desde_: (_DATA_OK, str(desde_)[:10], _DATA_OK, str(desde_)[:10]))

    # ---- 0.7.60 (Lista leve): as linhas prontas

    _COLUNAS_LINHA = "processo, versao, dia, quando, tribunal, situacao, some, valor, visto, nomes, linha, marca"

    def linhas_do_periodo(self, desde_diario=None, desde=None, por_indice=True, colunas=_COLUNAS_LINHA):
        """[(processo, linha pronta ou None)] do período, o mais recente primeiro (como `todos_leads`), sem abrir os dados dos processos.
        `desde_diario`: pela data no Diário (a Lista); `desde`: por quando o programa leu (o mínimo de ações). A linha vem como a
        tupla de `colunas` (as duas primeiras são sempre o processo e a versão); None = não há ou é de outra versão do programa."""
        from . import VERSAO
        nomes = colunas.split(", ")
        i_linha = 2 + nomes.index("linha") if "linha" in nomes else 3  # guardada só com os nomes (mínimo de ações) não serve para a tela
        cols = "l.rowid, l.primeira_vez, l.processo, " + ", ".join("n." + c for c in nomes[1:])
        junta = " LEFT JOIN linhas n ON n.processo = l.processo WHERE "
        if desde is not None:
            linhas = self.con.execute("SELECT " + cols + " FROM leads l" + junta + "l.primeira_vez >= ?", (desde,)).fetchall()  # nosec B608 - textos fixos
            return [(x[2], x[2:] if x[3] == VERSAO else None) for x in linhas]  # só para contar: a ordem não importa
        elif por_indice and FILTRO_POR_DATA and self.tem_indices:  # as mesmas duas partes de `sql_periodo`
            linhas = self.con.execute("SELECT " + cols + " FROM leads l INDEXED BY leads_data" + junta + "l.data GLOB ? AND l.data >= ? UNION ALL "  # nosec B608
                                      "SELECT " + cols + " FROM leads l INDEXED BY leads_primeira_vez" + junta +
                                      "(l.data IS NULL OR NOT (l.data GLOB ?)) AND l.primeira_vez >= ?",
                                      (_DATA_OK, str(desde_diario)[:10], _DATA_OK, str(desde_diario)[:10])).fetchall()
        else:
            linhas = self.con.execute("SELECT " + cols + " FROM leads l" + junta + self._DIA_DO_PERIODO + " >= ?", (desde_diario,)).fetchall()  # nosec B608
        linhas.sort(key=lambda x: x[0])
        linhas.sort(key=lambda x: (x[1] is not None, x[1] or ""), reverse=True)
        return [(x[2], x[2:] if x[3] == VERSAO and x[i_linha] is not None else None) for x in linhas]

    _SQL_ARQUIVO = ("SELECT l.rowid, l.primeira_vez, l.processo, " + ", ".join("n." + c for c in _COLUNAS_LINHA.split(", ")[1:]) +  # nosec B608 - colunas fixas
                    " FROM leads l LEFT JOIN linhas n ON n.processo = l.processo WHERE coalesce(l.fora_criterio, 0) = 0 AND ")

    @staticmethod
    def _pares(linhas):
        from . import VERSAO
        return [(x[2], x[2:] if x[3] == VERSAO and x[12] is not None else None) for x in linhas]

    def linhas_do_arquivo(self, cursor=None, limite=5000):
        """Um bloco do Arquivo, por ordem de chegada (o mais recente primeiro): (pares como em `linhas_do_periodo`, cursor do próximo ou
        None). O cursor é a posição do último, não um número de página: processo que chega no meio não faz repetir nem pular."""
        quando, ident = cursor or ("\uffff", 0)
        linhas = []
        if quando is not None:
            linhas = self.con.execute(self._SQL_ARQUIVO + "l.primeira_vez <= ? AND NOT (l.primeira_vez = ? AND l.rowid <= ?) "  # nosec B608 - textos fixos
                                      "ORDER BY l.primeira_vez DESC, l.rowid LIMIT ?", (quando, quando, ident, limite)).fetchall()
            ident = 0
        if len(linhas) < limite:  # os sem hora de chegada, no fim
            linhas += self.con.execute(self._SQL_ARQUIVO + "l.primeira_vez IS NULL AND l.rowid > ? ORDER BY l.rowid LIMIT ?",  # nosec B608
                                       (ident, limite - len(linhas))).fetchall()
        return self._pares(linhas), [linhas[-1][1], linhas[-1][0]] if len(linhas) == limite else None

    def linhas_dos(self, processos):
        """Os pares destes processos (os achados da busca), na ordem pedida."""
        achou = {}
        for i in range(0, len(processos), 500):
            parte = processos[i:i + 500]
            achou.update(self._pares(self.con.execute(self._SQL_ARQUIVO + "l.processo IN (" + ",".join("?" * len(parte)) + ")", parte)))  # nosec B608 - só "?"
        return [(p, achou[p]) for p in processos if p in achou]

    # ---------- 0.7.60: a busca do Arquivo ----------
    def busca_completa(self):
        """Todo processo tem o seu registro na busca (os que faltam refazer têm texto NULL) e a regra do texto é a desta versão."""
        if not self.tem_lista:
            return False
        r = self.con.execute("SELECT (SELECT count(*) FROM leads) = (SELECT count(*) FROM busca), (SELECT max(regra) FROM busca_regra)").fetchone()
        return bool(r[0]) and r[1] == REGRA_DA_BUSCA

    def total_do_arquivo(self):
        """Quantos processos o Arquivo mostra. None = os textos ainda não estão completos: a conta incluiria os que ele esconde."""
        if not self.busca_completa():
            return None
        ultimo = self.con.execute("SELECT max(n) FROM busca").fetchone()[0] or 0  # em partes, para não segurar quem grava
        return sum(self.con.execute("SELECT count(*) FROM busca WHERE n > ? AND n <= ? AND (texto IS NULL OR texto <> '')", (i, i + FAIXA_DA_BUSCA)).fetchone()[0]
                   for i in range(0, ultimo, FAIXA_DA_BUSCA))

    def _textos_a_refazer(self):
        return [r[0] for r in self.con.execute("SELECT processo FROM busca WHERE texto IS NULL")]

    def _guardar_textos(self, prontas):  # atualiza no lugar: com outro rowid, a varredura em andamento pularia ou repetiria o processo
        self.con.executemany("INSERT INTO busca (processo, quando, texto) VALUES (?,?,?) "
                             "ON CONFLICT(processo) DO UPDATE SET quando = excluded.quando, texto = excluded.texto", prontas)

    def preencher_busca(self, montar, lote=500, parar=None):
        """Os textos que faltam, em lotes curtos, no processo da leitura. Para quando pedem (ou quando o disco não tem folga) e continua
        de onde parou. Devolve quantos."""
        parar = parar or (lambda: False)
        ultimo, regra = 0, self.con.execute("SELECT max(regra) FROM busca_regra").fetchone()[0]
        faltam = self.con.execute("SELECT (SELECT count(*) FROM leads) - ? * ((SELECT count(*) FROM busca) - (SELECT count(*) FROM busca WHERE texto IS NULL))",
                                  (regra == REGRA_DA_BUSCA,)).fetchone()[0]
        if faltam > 0 and not self.tem_folga(faltam, BYTES_POR_TEXTO):
            return 0
        if regra != REGRA_DA_BUSCA:
            while regra:  # regra nova: todos de novo
                if parar and parar():
                    return 0
                t0 = time.monotonic()
                if self.con.execute("DELETE FROM busca WHERE n IN (SELECT n FROM busca LIMIT 2000)").rowcount <= 0:
                    break
                self.con.commit()
                _respirar(t0)
            self.con.execute("DELETE FROM busca_regra")
            self.con.execute("INSERT INTO busca_regra VALUES (?)", (REGRA_DA_BUSCA,))
            self.con.commit()
        n = len(self._em_partes(self._textos_a_refazer(), montar, self._guardar_textos, lote, True, parar, BYTES_POR_TEXTO))
        if self.busca_completa():
            return n
        while not (parar and parar()):
            faltam = self.con.execute("SELECT l.rowid, l.processo FROM leads l WHERE l.rowid > ? AND NOT EXISTS (SELECT 1 FROM busca b WHERE b.processo = l.processo) "
                                      "ORDER BY l.rowid LIMIT 5000", (ultimo,)).fetchall()
            if not faltam:
                break
            ultimo = faltam[-1][0]
            n += len(self._em_partes([x[1] for x in faltam], montar, self._guardar_textos, lote, True, parar, BYTES_POR_TEXTO))
        return n

    def buscar_texto(self, q, montar, cursor=None, limite=1000):
        """Procura `q` (já sem acento e em minúsculas) em todos os processos: (os mais recentes primeiro, total ou None nas páginas
        seguintes, cursor). None = os textos ainda não estão completos. Lê em partes, para não segurar quem grava."""
        if not self.busca_completa():
            return None
        fora = {}  # os que não deu para guardar (banco ocupado) valem pela memória
        faltam = self._textos_a_refazer()
        if faltam:
            self._em_partes(faltam, montar, self._guardar_textos, 500, cada=BYTES_POR_TEXTO)
        quando, proc = cursor or ("\uffff", "")
        achados, total = [], 0
        ultimo = self.con.execute("SELECT max(n) FROM busca").fetchone()[0] or 0
        for i in range(0, ultimo, FAIXA_DA_BUSCA):
            linhas = self.con.execute("WITH a AS (SELECT quando, processo FROM busca WHERE n > ? AND n <= ? AND instr(texto, ?) > 0) "
                                      "SELECT quando, processo, (SELECT count(*) FROM a) FROM a WHERE quando <= ? AND NOT (quando = ? AND processo <= ?) "
                                      "ORDER BY quando DESC, processo LIMIT ?", (i, i + FAIXA_DA_BUSCA, q, quando, quando, proc, limite + 1)).fetchall()
            total += linhas[0][2] if linhas else 0
            achados += [x[:2] for x in linhas]
        for x in self._em_partes(self._textos_a_refazer(), montar, None, 500).values():
            fora[x[0]] = x
        if fora:
            antes = len(achados)
            achados = [x for x in achados if x[1] not in fora]
            novos = [(x[1], x[0]) for x in fora.values() if q in x[2]]
            total += len(novos) - (antes - len(achados))
            achados += [x for x in novos if x[0] <= quando and not (x[0] == quando and x[1] <= proc)]
        achados.sort(key=lambda x: x[1])
        achados.sort(key=lambda x: x[0], reverse=True)
        pagina = achados[:limite]
        return [x[1] for x in pagina], None if cursor else total, list(pagina[-1]) if len(achados) > limite else None

    _DIA_DO_PERIODO = ("(CASE WHEN data GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*' THEN substr(data, 1, 10)"
                       " ELSE substr(primeira_vez, 1, 10) END)")

    def leads_para_linha(self, processos):
        """[(processo como no `todos_leads`, dia do período, quando foi lido, fora do critério)] destes processos."""
        saida, marcas = [], ",".join("?" * len(processos))
        for r in self.con.execute(self._SQL_LEADS[:self._SQL_LEADS.index(" FROM ")] + ", " + self._DIA_DO_PERIODO +  # nosec B608 - só "?"
                                  f", coalesce(fora_criterio, 0) FROM leads WHERE processo IN ({marcas})", processos):
            saida.append((self._lead_da_linha(r[:-2]), r[-2] or "", r[-1]))
        return saida

    def montar_linhas(self, processos, montar, guardar_desde="", respirar=False, parar=None):
        """Monta as linhas destes processos: `montar(parte)` devolve as tuplas de `_COLUNAS_LINHA`. Em lotes de 100, guardando as que
        são de `guardar_desde` para cá. Devolve {processo: tupla}."""
        def gravar(prontas):
            self.con.executemany("INSERT OR REPLACE INTO linhas (" + self._COLUNAS_LINHA + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",  # nosec B608 - colunas fixas
                                 [x for x in prontas if max(x[2], x[3][:10]) >= guardar_desde])
        return self._em_partes(processos, montar, gravar if guardar_desde else None, 100, respirar, parar)

    def _em_partes(self, processos, montar, gravar=None, lote=100, respirar=False, parar=None, cada=BYTES_POR_LINHA):
        """Monta e guarda em lotes o que se calcula de cada processo. O que é guardado não nasce velho: o lote é montado antes, e a
        gravação só o aceita se ninguém mudou o banco nesse meio-tempo (`PRAGMA data_version`); se mudou, lê e monta de novo com a
        gravação aberta. Assim ela fica aberta 2 ou 3 ms, não os 30 ms da montagem, e quem quer gravar (a pessoa, a leitura) quase
        não espera. Guardar é oportunista: com o banco ocupado ou o disco sem folga, o resto é montado só na memória (quem prepara, e só
        quem prepara, passa `parar`: sem poder guardar, nem monta). Devolve {processo: tupla}."""
        folga = not gravar or not processos or self.tem_folga(len(processos), cada)
        if parar and not folga:
            return {}
        saida, guardar = {}, bool(gravar) and folga and not self.con.in_transaction
        espera = self.con.execute("PRAGMA busy_timeout").fetchone()[0]
        try:
            if guardar:
                self.con.execute("PRAGMA busy_timeout = 250")
            for i in range(0, len(processos), lote):
                if parar and parar():
                    break
                parte, t0 = processos[i:i + lote], time.monotonic()
                versao = self.con.execute("PRAGMA data_version").fetchone()[0]
                prontas = montar(parte)
                if guardar:
                    try:
                        self.con.execute("BEGIN IMMEDIATE")
                        if self.con.execute("PRAGMA data_version").fetchone()[0] != versao:
                            prontas = montar(parte)
                        gravar(prontas)
                        self.con.commit()
                    except sqlite3.OperationalError:  # ocupado ou sem disco: a resposta não depende de guardar
                        self.con.rollback()
                        guardar = False
                        self.con.execute(f"PRAGMA busy_timeout = {int(espera)}")
                    except BaseException:
                        self.con.rollback()
                        raise
                saida.update((x[0], x) for x in prontas)
                if respirar and i + lote < len(processos):
                    _respirar(t0)
        finally:
            self.con.execute(f"PRAGMA busy_timeout = {int(espera)}")
        return saida

    def limpar_linhas(self, hoje, dias=100, dias_nomes=100):
        """A Lista mostra no máximo 90 dias: linha mais velha que isso não fica guardada; até `dias_nomes` (a janela do mínimo de ações)
        ficam só os nomes. Em lotes curtos."""
        n = 0
        for comando, d in (("DELETE FROM linhas WHERE rowid IN (SELECT rowid FROM linhas WHERE dia < ? AND quando < ? LIMIT 2000)", max(dias, dias_nomes)),
                           ("UPDATE linhas SET linha = NULL, marca = NULL WHERE rowid IN "
                            "(SELECT rowid FROM linhas WHERE dia < ? AND quando < ? AND linha IS NOT NULL LIMIT 2000)", dias)):
            limite, r = (hoje - dt.timedelta(days=d)).isoformat(), 2000
            while r >= 2000:
                t0 = time.monotonic()
                r = self.con.execute(comando, (limite, limite)).rowcount
                self.con.commit()
                n += max(0, r)
                _respirar(t0)
        return n

    @staticmethod
    def _lead_da_linha(r):
        dados, status, quando, motivo, frente, limpo, status_em, st_por, v_por, v_em = r
        lead = json.loads(dados)
        lead["status"], lead["primeira_vez"] = situacao_valida(status) or "novo", quando
        lead["motivo"], lead["frente"], lead["resumido"], lead["status_em"] = motivo or "", frente or "", bool(limpo), status_em or ""
        # 0.7.53 (decisão 65); 0.7.54: "visto_por_em" (o "visto_em" do lead é a hora em que o RADAR leu, e não pode ser trocado)
        lead["status_por"], lead["visto_por"], lead["visto_por_em"] = st_por or "", v_por or "", v_em or ""
        return lead

    def _leads_sql(self, filtro, args, sql_completo=None, args_completos=None):
        consulta = sql_completo or (self._SQL_LEADS + filtro + " ORDER BY primeira_vez DESC, rowid")  # 0.7.56: empate explícito
        return [self._lead_da_linha(r) for r in self.con.execute(consulta, args_completos if sql_completo else args)]  # nosec B608 - filtro montado só com "?"

    def cnpj_em_cache(self, cnpj, validade_dias):
        r = self.con.execute("SELECT quando, dados FROM cnpj WHERE cnpj = ?", (cnpj,)).fetchone()
        if r and (dt.date.today() - dt.date.fromisoformat(r[0])).days <= validade_dias:
            return json.loads(r[1])
        return None

    def guardar_cnpj(self, cnpj, dados):
        self.con.execute("INSERT OR REPLACE INTO cnpj VALUES (?,?,?)",
                         (cnpj, dt.date.today().isoformat(), json.dumps(dados, ensure_ascii=False)))
        self.con.commit()

    def registrar(self, tipo, resumo):
        self.con.execute("INSERT INTO execucoes VALUES (?,?,?)",
                         (dt.datetime.now().isoformat(timespec="seconds"), tipo, json.dumps(resumo, ensure_ascii=False)))
        self.con.commit()

    def limpar_antigos(self, dias=365):
        """Retenção: publicações do monitor e execuções mais velhas que `dias` são apagadas. As ações do Radar não são
        apagadas (0.7.13): o dado completo vira resumo (limpar_detalhe) e as estatísticas ficam para sempre."""
        if not dias or int(dias) <= 0:
            return 0
        limite = (dt.date.today() - dt.timedelta(days=int(dias))).isoformat()
        total = self.limpar_detalhe(max(1, round(int(dias) / 30.44)))
        for sql in ("DELETE FROM publicacoes WHERE visto_em < ?", "DELETE FROM execucoes WHERE quando < ?"):
            total += self.con.execute(sql, (limite,)).rowcount
        self.con.commit()
        return total

    def execucoes(self, tipo=None, limite=500):
        """As últimas execuções registradas (mais recentes primeiro): [{quando, tipo, ...resumo}]."""
        sql, args = "SELECT quando, tipo, resumo FROM execucoes", ()
        if tipo:
            sql, args = sql + " WHERE tipo = ?", (tipo,)
        saida = []
        for quando, t, resumo in self.con.execute(sql + " ORDER BY quando DESC LIMIT ?", args + (int(limite),)):
            try:
                dados = json.loads(resumo or "{}")
            except ValueError:
                dados = {"texto": resumo}
            saida.append({"quando": quando, "tipo": t, **(dados if isinstance(dados, dict) else {"dados": dados})})
        return saida

    # --- Monitor (acompanhamento dos processos do escritório) ---

    def publicacao_vista(self, chave):
        return self.con.execute("SELECT 1 FROM publicacoes WHERE chave = ?", (chave,)).fetchone() is not None

    def guardar_publicacao(self, chave, pub, visto_em=None):
        self.con.execute(
            "INSERT OR IGNORE INTO publicacoes (chave, visto_em, data, processo, dados) VALUES (?,?,?,?,?)",
            (chave, visto_em or dt.datetime.now().isoformat(timespec="seconds"), pub.get("data"), pub.get("processo"),
             json.dumps(pub, ensure_ascii=False)))
        self.con.commit()

    def publicacoes(self, limite=1000):
        saida = []
        for dados, status, visto in self.con.execute(
                "SELECT dados, status, visto_em FROM publicacoes ORDER BY data DESC, visto_em DESC LIMIT ?", (limite,)):
            pub = json.loads(dados)
            pub["status"], pub["visto_em"] = status, visto
            saida.append(pub)
        return saida

    def tribunais_lidos(self):
        """0.7.57: siglas com algum Diário já lido neste computador, mesmo que tenha vindo sem processo (tela vazia com o motivo certo)."""
        lidos = {t for (t,) in self.con.execute("SELECT DISTINCT tribunal FROM cadernos")}
        return lidos | {e.get("tribunal") for e in self.execucoes("tentativa", 500) if e.get("leu_ate") or e.get("a_conferir")}

    def versao_caderno(self, tribunal, data):
        r = self.con.execute("SELECT versao FROM cadernos WHERE tribunal = ? AND data = ?", (tribunal, data)).fetchone()
        return r[0] if r else None

    # 0.7.42 (dono, 13/Nov): Diários que o CNJ não entregou (erro 5xx) ficam anotados e são lidos nas próximas leituras
    def cadernos_pendentes(self, tribunal):
        return {r[0] for r in self.con.execute("SELECT data FROM cadernos_pendentes WHERE tribunal = ?", (tribunal,))}

    def marcar_caderno_pendente(self, tribunal, data):
        self.con.execute("INSERT OR IGNORE INTO cadernos_pendentes VALUES (?,?,?)",
                         (tribunal, data, dt.datetime.now().isoformat(timespec="seconds")))
        self.con.commit()

    def tirar_caderno_pendente(self, tribunal, data):
        self.con.execute("DELETE FROM cadernos_pendentes WHERE tribunal = ? AND data = ?", (tribunal, data))
        self.con.commit()

    def reconferir_dias_sem_processo(self, tribunal, desde, ate):
        """0.7.55 (diagnóstico de 20/Dez): uma vez por tribunal, os cadernos dados por lidos nos últimos dias (dia útil) sem
        NENHUM processo guardado daquele dia voltam a ser baixados (só a marca de lido sai; nenhum processo é apagado).
        Caso real: TRT9, 18/12/2026. Só vale onde já há processos do tribunal (o banco do RADAR, não o do monitor de OAB)."""
        from . import prazos
        if any(e.get("tribunal") == tribunal for e in self.execucoes("reconferir_0755", 500)):
            return []
        trib = str(tribunal).upper()
        if not self.con.execute("SELECT 1 FROM leads WHERE upper(tribunal) = ? LIMIT 1", (trib,)).fetchone():
            return []
        lidos = [(t, d) for t, d in self.con.execute("SELECT tribunal, data FROM cadernos WHERE upper(tribunal) = ? AND data >= ? AND data < ?", (trib, desde, ate))
                 if prazos.dia_util(dt.date.fromisoformat(str(d)[:10]))]
        com = {r[0] for r in self.con.execute("SELECT DISTINCT substr(data, 1, 10) FROM leads WHERE upper(tribunal) = ? AND data >= ?", (trib, desde))}
        # revisão: só onde o tribunal tem processo novo em quase todos os dias (80 %, com ao menos 4 dias lidos): um buraco
        # isolado é suspeito; tribunal pequeno, com dias sem processo novo, não é relido (no máximo 3 dias por tribunal)
        dias_com = [d for _t, d in lidos if d[:10] in com]
        vazios = [] if len(lidos) < 4 or len(dias_com) < 0.8 * len(lidos) else sorted((t, d) for t, d in lidos if d[:10] not in com)[-3:]
        quando = dt.datetime.now().isoformat(timespec="seconds")
        for t, d in vazios:
            self.con.execute("DELETE FROM cadernos WHERE tribunal = ? AND data = ?", (t, d))
            self.con.execute("INSERT OR IGNORE INTO cadernos_pendentes VALUES (?,?,?)", (tribunal, d, quando))
        vazios = [d for _t, d in vazios]
        self.registrar("reconferir_0755", {"tribunal": tribunal, "dias": vazios})  # registrar faz o commit
        return vazios

    # 0.7.48 (desenho 1.3): varas de cada tribunal, montadas dos cadernos lidos, para dividir a consulta pública por vara
    def guardar_varas(self, tribunal, mapa):
        """`mapa` = {nome da vara: id do órgão} (djen.mapa_orgaos). Vara nova entra; a que já existe só renova a data."""
        hoje = dt.date.today().isoformat()
        self.con.executemany("INSERT OR REPLACE INTO varas VALUES (?,?,?,?)",
                             [(tribunal, str(i), str(n)[:200], hoje) for n, i in (mapa or {}).items() if str(i or "").strip() not in ("", "None")])
        self.con.commit()

    def varas(self, tribunal):
        return [(r[0], r[1]) for r in self.con.execute("SELECT id_orgao, nome FROM varas WHERE tribunal = ? ORDER BY nome", (tribunal,))]

    # 0.7.48: dias lidos pela consulta pública (uma vez por dia pendente) e a conferência quando o caderno volta
    def consulta_do_dia(self, tribunal, data):
        r = self.con.execute("SELECT quando, publicacoes, pedidos, parcial, processos, conferida_em, a_mais FROM consultas_dia "
                             "WHERE tribunal = ? AND data = ?", (tribunal, data)).fetchone()
        if not r:
            return None
        return {"quando": r[0], "publicacoes": r[1], "pedidos": r[2], "parcial": bool(r[3]), "processos": json.loads(r[4] or "[]"),
                "conferida_em": r[5] or "", "a_mais": r[6] or 0}

    def registrar_consulta_dia(self, tribunal, data, publicacoes, pedidos, parcial, processos):
        self.con.execute("INSERT OR REPLACE INTO consultas_dia (tribunal, data, quando, publicacoes, pedidos, parcial, processos) VALUES (?,?,?,?,?,?,?)",
                         (tribunal, data, dt.datetime.now().isoformat(timespec="seconds"), int(publicacoes), int(pedidos), 1 if parcial else 0,
                          json.dumps(sorted(set(processos))[:50000], ensure_ascii=False)))
        self.con.commit()

    def conferir_consulta_dia(self, tribunal, data, a_mais):
        """O caderno do dia voltou: anota a conferência e passa a fonte dos processos daquele dia de "consulta" para "caderno"."""
        c = self.consulta_do_dia(tribunal, data)
        if not c or c["conferida_em"]:
            return None
        self.con.execute("UPDATE consultas_dia SET conferida_em = ?, a_mais = ? WHERE tribunal = ? AND data = ?",
                         (dt.datetime.now().isoformat(timespec="seconds"), int(a_mais), tribunal, data))
        procs = c["processos"]
        for i in range(0, len(procs), 500):
            parte = procs[i:i + 500]
            marcas = ",".join("?" * len(parte))
            mudar = []
            for proc, dados in self.con.execute(f"SELECT processo, dados FROM leads WHERE processo IN ({marcas})", parte):  # nosec B608
                try:
                    d = json.loads(dados or "{}")
                except ValueError:
                    continue
                if d.get("fonte_leitura") == "consulta":
                    d["fonte_leitura"], d["caderno_pendente"] = "caderno", False
                    mudar.append((json.dumps(d, ensure_ascii=False), proc))
            self.con.executemany("UPDATE leads SET dados = ? WHERE processo = ?", mudar)
        self.con.commit()
        return c

    def consultas_sem_conferencia(self, tribunal):
        return {r[0] for r in self.con.execute("SELECT data FROM consultas_dia WHERE tribunal = ? AND conferida_em = ''", (tribunal,))}

    def guardar_caderno(self, tribunal, data, versao):
        self.con.execute("INSERT OR REPLACE INTO cadernos VALUES (?,?,?,?)",
                         (tribunal, data, str(versao), dt.datetime.now().isoformat(timespec="seconds")))
        self.con.commit()

    # --- Rodadas (cada vez que o monitor roda) ---

    def registrar_rodada(self, rodada):
        self.con.execute(
            "INSERT OR REPLACE INTO rodadas VALUES (?,?,?,?,?,?,?)",
            (rodada["id"], rodada["quando"], rodada.get("modo", ""), int(rodada.get("conferidas") or 0),
             int(rodada.get("novas_processos") or 0), int(rodada.get("novas_acoes") or 0),
             json.dumps(rodada.get("detalhes") or {}, ensure_ascii=False)))
        self.con.commit()

    def rodadas(self, desde=None, limite=200):
        sql, args = "SELECT id, quando, modo, conferidas, novas_processos, novas_acoes, detalhes FROM rodadas", ()
        if desde:
            sql, args = sql + " WHERE quando >= ?", (desde,)
        saida = []
        for r in self.con.execute(sql + " ORDER BY quando DESC LIMIT ?", args + (limite,)):
            saida.append({"id": r[0], "quando": r[1], "modo": r[2], "conferidas": r[3], "novas_processos": r[4],
                          "novas_acoes": r[5], "detalhes": json.loads(r[6] or "{}")})
        return saida

    def publicacoes_desde(self, desde):
        return [p for p in self.publicacoes(5000) if (p.get("visto_em") or "") >= desde]


MAXIMO_POR_PEDIDO = 200_000  # 0.7.60: acima disso o programa recusa e diz o número; abaixo, faz tudo


def recusar_acima(n, maximo=MAXIMO_POR_PEDIDO):
    if n > maximo:
        raise ValueError(f"São {n:,} de uma vez; o máximo é {maximo:,}. Nada mudou: marque menos e repita.".replace(",", ".") +
                         f" / That is {n:,} at once; the maximum is {maximo:,}. Nothing changed: select fewer and repeat.")


def _contar(valores, desde=None):
    c = dict(desde or {})
    for v in valores:
        c[v] = c.get(v, 0) + 1
    return c
