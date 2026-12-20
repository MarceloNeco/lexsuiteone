"""Servidor da tela com dados FICTÍCIOS (nada vai para a nuvem nem para o Diário), para o teste de larguras e prints.
Uso: python servidor_ficticio.py pronto   (porta pela variável PORTA, padrão 8781)."""
import json, os, shutil, sys, tempfile, threading
ROBO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROBO)
from lexsuite import app, conta

def verificar(cfg, versao, hoje=None, pedir=None, retorno=None):
    c = cfg.setdefault("conta", {})
    c.update({"resposta": "ok", "ok": True, "ultima_ok": "2026-11-08", "validade": "", "mensagem": "", "escritorio_licenca": "Escritório Fictício"})
    return c

def cadastrar(cfg, versao, email, nome, doc, papel="", pedir=None, doc_tipo="cnpj", aceite_uso=None):
    cfg["usuario"].update({"email": email, "nome": nome, "papel": papel})
    return True, ""

conta.verificar, conta.cadastrar = verificar, cadastrar
from lexsuite import atualizar
atualizar.atualizar = lambda *a, **k: {"ok": True, "disponivel": True, "versao": "0.7.12"} if not k.get("instalar_agora", True) else {"ok": False, "motivo": "simulado"}
app.abrir_no_windows = lambda caminho: True
from lexsuite import agendar
agendar.disponivel = lambda: True
agendar.agendado = lambda: True
agendar.agendar = lambda pasta, h=None, d="todos": (True, "Agendado: " + agendar.descricao(h or agendar.PADRAO, d) + ".")
agendar.notificar = lambda *a: True
agendar.migrar_antigas = lambda *a: ""
pasta = tempfile.mkdtemp()
for f in ("radar_modelo.html", "MANUAL-DO-ESCRITORIO.html", "marca.json"):
    if os.path.exists(os.path.join(ROBO, f)):
        shutil.copy(os.path.join(ROBO, f), pasta)
drive = tempfile.mkdtemp()
modo = sys.argv[1] if len(sys.argv) > 1 else "pronto"
if modo == "pronto":
    cfg = {"escritorio": "Escritório Fictício Advocacia", "conta": {"codigo": "LEX-AAAA-BBBB", "instalacao": "0123456789abcdef", "resposta": "ok", "ok": True, "ultima_ok": "2099-01-01"},
           "usuario": {"nome": "Ana Souza Lima", "email": "ana@example.com", "papel": "Advogado ou advogada"},
           "documento_escritorio": {"tipo": "cnpj", "numero": "12345678000195"}, "compartilhar": {"pasta": drive},
           "radar": {"dias_na_pagina": 90}}  # 0.7.30: o período conta pela data do processo; 0.7.55: os fictícios andam com o dia de hoje
    with open(os.path.join(pasta, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f)
# FICTICIO_LEADS: lista fictícia para ver a tela
if modo == "pronto":
    from lexsuite import banco as bd
    import random, datetime as dt
    random.seed(3)
    b = bd.Banco(os.path.join(pasta, "lexsuite.db"))
    setores = ["Indústria", "Saúde e farmácia", "Serviços e outros", "Varejo e e-commerce"]
    portes = ["MICRO EMPRESA", "EMPRESA DE PEQUENO PORTE", "DEMAIS"]
    hoje = dt.datetime.now()
    # 0.7.55: as datas andam com o dia de hoje (antes, fixas em 02 a 06/NOV/2026, saíam do "Último mês" com o tempo):
    # a sexta-feira de ao menos 7 dias atrás, a quinta e a segunda dessa semana; o último dia útil fica sem processo
    _base = hoje.date() - dt.timedelta(days=7)
    while _base.weekday() != 4:
        _base -= dt.timedelta(days=1)
    for k in range(37):
        dia = (_base - dt.timedelta(days=[0, 1, 4][k % 3])).isoformat()
        lead = {"processo": f"0000{k:03d}-11.2026.5.02.0001", "tribunal": "TRT2", "vara": f"{k % 7 + 1}ª Vara do Trabalho de {'São Paulo' if k % 2 else 'Barueri'}",
                "empresas": [f"Empresa Fictícia {k} Ltda", f"Outra Fictícia {k} S.A."] if k % 3 == 0 else [f"Empresa Fictícia {k} Ltda"],
                "data_publicacao": dia, "visto_em": hoje.isoformat(timespec="seconds"), "valor_causa": None if k % 4 == 0 else random.randint(5, 400) * 1000,
                "classe": "ATOrd", "rito": "Ordinário", "cnpjs": ["11222333000181"],
                "empresa_receita": {"cnpj": "11222333000181", "razao_social": f"EMPRESA FICTICIA {k} LTDA", "porte": portes[k % 3], "municipio": "SAO PAULO" if k % 2 else "BARUERI", "uf": "SP", "atividade": "x"} if k % 5 else {}}
        if k % 5:
            lead["empresa_receita"].update({"telefone": "11 0000-0000" if k % 2 else "", "email": "", "logradouro": "Rua Fictícia", "numero": str(k), "bairro": "Centro", "cep": "01000000"})
        b.guardar_lead(lead, hoje.date().isoformat())
    # 0.7.50: uma empresa que o Diário publica sem CNPJ (como os Correios no TRT9) e um processo antigo dela com CNPJ:
    # o agrupamento mostra o triângulo de aviso e o "CNPJ provável"
    for k, (dia, cnpj) in enumerate((((_base - dt.timedelta(days=1)).isoformat(), ""), ((_base - dt.timedelta(days=2)).isoformat(), ""), ("2026-08-03", "44555666000177"))):
        b.guardar_lead({"processo": f"0009{k:03d}-11.2026.5.09.0001", "tribunal": "TRT9", "vara": "1ª Vara do Trabalho de Curitiba",
                        "empresas": ["Empresa Fictícia de Correios"], "data_publicacao": dia, "visto_em": hoje.isoformat(timespec="seconds"),
                        "valor_causa": None, "classe": "ATOrd", "rito": "Ordinário", "cnpjs": [cnpj] if cnpj else [],
                        "empresa_receita": {"cnpj": cnpj, "razao_social": "EMPRESA FICTICIA DE CORREIOS", "porte": "DEMAIS", "municipio": "CURITIBA", "uf": "PR"} if cnpj else {}},
                       hoje.date().isoformat())
    # 0.7.51: datas do CNJ (FICTÍCIAS, no formato real): um processo novo com jornada, um antigo (ajuizado em maio, achado agora por uma
    # publicação de audiência, como o caso real da KR Law) e um com o CNJ sem resposta ("Tentar de novo")
    import datetime as _dt
    _h = _dt.date.today()
    def _d(n):
        return (_h - _dt.timedelta(days=n)).isoformat()
    b.gravar_no_lead("0000005-11.2026.5.02.0001", "cnj", {"ajuizado": _d(4), "classe": "Ação Trabalhista - Rito Ordinário", "assuntos": ["Horas Extras", "Verbas Rescisórias"],
                     "orgao": "1ª Vara do Trabalho (fictícia)", "marcos": [[_d(4), 26, ""], [_d(4), 12747, "marcada"]], "pub1": _d(2), "pubN": _d(2), "dias_publicacao": 1,
                     "andamento": "", "atualizado_em": _d(1)})
    b.gravar_no_lead("0000006-11.2026.5.02.0001", "cnj", {"ajuizado": _d(190), "classe": "Ação Trabalhista - Rito Ordinário", "assuntos": ["Dispensa Discriminatória"],
                     "orgao": "2ª Vara do Trabalho (fictícia)", "marcos": [[_d(190), 26, ""], [_d(190), 12749, "marcada"], [_d(110), 12740, "marcada"], [_d(110), 12749, "realizada"],
                     [_d(60), 221, ""], [_d(40), 123, ""]], "pub1": _d(185), "pubN": _d(70), "dias_publicacao": 6, "andamento": "sentenca", "atualizado_em": _d(30)})
    for _p, _f, _e, _c in (("0000005-11.2026.5.02.0001", "cnj", "ok", ""), ("0000006-11.2026.5.02.0001", "cnj", "ok", ""),
                           ("0000007-11.2026.5.02.0001", "cnj", "falhou", "sem resposta (rede ou servidor fora)"), ("0000008-11.2026.5.02.0001", "cnj", "aguardando", "")):
        b.marcar_fonte(_p, _f, _e, _dt.datetime.now(), proxima_em="2999-01-01T00:00:00", causa=_c)
if modo == "pronto":
    b.mudar_situacao([f"0000{k:03d}-11.2026.5.02.0001" for k in (1, 2)], "em_analise")
    b.mudar_situacao(["0000003-11.2026.5.02.0001"], "virou_cliente")
    b.mudar_situacao(["0000004-11.2026.5.02.0001"], "arquivado", motivo="sem interesse")
    b.atualizar_estatisticas()
s = app.Servidor(("127.0.0.1", int(os.environ.get("PORTA", "8781"))), pasta)
# 0.7.27/0.7.28: dados fictícios nunca vão à internet. "Ler o Diário agora" fica desligado e, por garantia, o ponto único
# de saída (lexsuite.rede) recusa tudo: estatísticas dos meses anteriores, CNPJ e licença também ficam aqui dentro.
s.rodar = lambda dias=None: (s.estado.terminar(erro="Servidor de teste: leitura desligada (dados fictícios)."), True)[1]
from lexsuite import rede as _rede  # noqa: E402


def _sem_internet(*_a, **_k):
    raise OSError("servidor de teste: sem internet (dados fictícios)")


_rede.pedir = _rede.pedir_bytes = _rede.pedir_json = _sem_internet
print("pronto", s.server_address[1], flush=True)
s.serve_forever()
