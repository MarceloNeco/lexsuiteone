"""Portão do Windows (P12, decisão do dono de 24/Dez/2026): monta o pacote completo a partir do código desta revisão, instala
pelo INSTALAR.bat num Windows de verdade, abre o programa instalado, faz uma leitura simulada em processo à parte, pede /dados
e /ficha e instala de novo por cima com o programa aberto. Tudo fictício: nenhum endereço de verdade é chamado.

No instalador só mudam, numa cópia: os endereços (servidor falso local), a pasta de destino (temporária), o código de cliente
(fictício, sem digitar) e o que abre no fim (o mesmo programa instalado, com a conferência de licença simulada). Cada troca
precisa achar o trecho exatamente uma vez: se o instalador mudar, este portão falha e avisa.

Uso:  python .github/ferramentas/instalacao_windows.py            (Windows: instala pelo .bat)
      python .github/ferramentas/instalacao_windows.py --sem-bat  (qualquer sistema: só descompacta; serve para testar o roteiro)
"""

import hashlib
import http.client
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PORTA_FALSA, PORTA_PROGRAMA = 8798, 8769
COM_BAT = os.name == "nt" and "--sem-bat" not in sys.argv
for _saida in (sys.stdout, sys.stderr):  # o Windows entrega cp1252 quando a saída vai para arquivo
    _saida.reconfigure(encoding="utf-8", errors="replace")

# Os processos da leitura simulada: um por tribunal lido (número fictício, ano do dia lido).
LEITURA = r'''
import os, sys
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from lexsuite import conta, djen
exec(open(os.path.join(AQUI, "_ci_conta.py"), encoding="utf-8").read())


def meta(sigla, data, *a, **k):
    return {"versao": "1", "url": "x"}


def baixar(sigla, data, *a, **k):
    n = int("".join(c for c in sigla if c.isdigit()) or 0)
    return [djen.normalizar({"id": n, "siglaTribunal": sigla, "numeroprocessocommascara": f"{9000000 + n:07d}-11.{data[:4]}.5.{n:02d}.0001",
                             "nomeOrgao": "1a Vara do Trabalho (ficticia)", "idOrgao": "1", "tipoComunicacao": "Lista de distribuição",
                             "data_disponibilizacao": data, "nomeClasse": "AÇÃO TRABALHISTA - RITO ORDINÁRIO",
                             "destinatarios": [{"nome": f"EMPRESA FICTICIA {n} LTDA", "polo": "P"}], "texto": "Distribuído", "link": ""})]


djen.meta_caderno, djen.baixar_caderno = meta, baixar
import lexsuite_robo
sys.exit(lexsuite_robo.main(["radar", "--sem-cnpj"]))
'''

CONTA = r'''
def verificar(cfg, versao, hoje=None, pedir=None, retorno=None):
    c = cfg.setdefault("conta", {})
    c.update({"resposta": "ok", "ok": True, "ultima_ok": "2099-01-01", "validade": "", "mensagem": "", "escritorio_licenca": "Escritorio Ficticio"})
    return c


conta.verificar, conta.cadastrar = verificar, (lambda *a, **k: (True, ""))
'''

SERVIDOR = r'''
import os, sys, traceback
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.stdout = None  # como no pythonw do atalho: sem janela e sem saída
try:
    from lexsuite import app, conta
    exec(open(os.path.join(AQUI, "_ci_conta.py"), encoding="utf-8").read())
    app.servir(AQUI, PORTA, abrir=False)
except BaseException:
    with open(os.path.join(AQUI, "_ci_servidor.log"), "w", encoding="utf-8") as f:
        f.write(traceback.format_exc())
    raise
'''.replace("PORTA", str(PORTA_PROGRAMA))

CONFIG = {"escritorio": "Escritorio Ficticio Advocacia",
          "conta": {"url": "http://127.0.0.1:9", "codigo": "LEX-TEST-TEST", "instalacao": "0123456789abcdef", "resposta": "ok", "ok": True, "ultima_ok": "2099-01-01"},
          "usuario": {"nome": "Pessoa Ficticia", "email": "pessoa@example.com", "papel": "Advogado ou advogada"},
          "documento_escritorio": {"tipo": "cnpj", "numero": "12345678000195"},
          "atualizacao": {"url": "", "verificar_ao_abrir": False},
          # a tarefa agendada criada pelo instalador não pode disparar durante o teste: horário a 12 horas daqui
          "radar": {"dias_na_pagina": 90, "horarios": [time.strftime("%H:%M", time.localtime(time.time() + 12 * 3600))]}}

avisos_de_erro = []


def falhar(mensagem):
    print("\nFALHOU: " + mensagem, flush=True)
    sys.exit(1)


class Falso(http.server.BaseHTTPRequestHandler):
    def _ok(self, corpo):
        self.send_response(200)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        self._ok(b"ok")

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if b"registro" in corpo:  # o instalador só manda "registro" quando algo deu errado
            avisos_de_erro.append(corpo.decode("latin-1"))
        self._ok(b'{"ok":true}')  # o instalador procura exatamente ok":true, sem espaço

    def log_message(self, *a):
        pass


def pedir(caminho):
    c = http.client.HTTPConnection("127.0.0.1", PORTA_PROGRAMA, timeout=60)
    c.request("GET", caminho, headers={"X-LexSuite": "1", "X-LexSuite-Sonda": "1", "Host": f"127.0.0.1:{PORTA_PROGRAMA}"})
    r = c.getresponse()
    corpo = r.read().decode("utf-8", "replace")
    c.close()
    return r.status, corpo


def esperar_programa(dest, segundos=90):
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            if pedir("/estado")[0] == 200:
                return
        except OSError:
            time.sleep(1)
    log = dest / "_ci_servidor.log"
    falhar("o programa instalado não respondeu. " + (log.read_text(encoding="utf-8") if log.exists() else "Sem registro de erro."))


def pid_do_programa():
    pid = json.loads(pedir("/estado")[1]).get("pid")
    if not pid:
        falhar("o /estado não disse qual processo está atendendo")
    return pid


def montar_pacote(pasta):
    """A pasta do pacote completo, com o programa desta revisão (não o que já está publicado no site)."""
    versao = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'robo'); from lexsuite import VERSAO; print(VERSAO)"],
                            cwd=RAIZ, capture_output=True, text=True, check=True).stdout.strip()
    saida = pasta / "preparo"
    subprocess.run([sys.executable, str(RAIZ / "robo" / "ferramentas" / "empacotar_ci.py"), "preparar", "--versao", versao,
                    "--saida", str(saida)], cwd=RAIZ, check=True)
    arquivo = f"LexSuiteONE-RADAR-atualizacao-{versao}.zip"
    dados = pasta / "pacote" / "dados"
    dados.mkdir(parents=True)
    shutil.copy(saida / arquivo, dados / "pacote.zip")
    shutil.copy(RAIZ / "instalador" / "python-3.13.9-embed-amd64.zip", dados / "python.zip")
    shutil.copy(RAIZ / "docs" / "radar.ico", dados / "radar.ico")
    sha = hashlib.sha256((dados / "pacote.zip").read_bytes()).hexdigest()
    (dados / "instalar.txt").write_bytes(f"versao={versao}\r\narquivo={arquivo}\r\nsha256={sha}\r\nnome=RADAR JUDICIAL\r\n".encode("utf-8"))
    return versao, dados


def montar_bat(destino_bat, dest):
    texto = (RAIZ / "instalador" / "INSTALAR-COMPLETO.bat").read_bytes().decode("latin-1")
    falso = f"http://127.0.0.1:{PORTA_FALSA}"
    for antes, depois in (
            ('set "SITE=https://judicial.solverone.com.br"', f'set "SITE={falso}"'),
            ('set "REGISTRO=https://qvdvkqydhnadhewcidia.supabase.co/functions/v1/lex-conta"', f'set "REGISTRO={falso}/conta"'),
            ("https://comunicaapi.pje.jus.br/api/v1/comunicacao?itensPorPagina=5", f"{falso}/cnj"),
            ('set "DEST=C:\\LexSuiteONE"', f'set "DEST={dest}"'),
            ('set /p "CODIGO=  Codigo de cliente: "', 'set "CODIGO=LEX-TEST-TEST"'),
            ('call "%DEST%\\ABRIR.bat" >nul', 'start "" "%DEST%\\python\\pythonw.exe" "%DEST%\\_ci_servidor.py"')):
        if texto.count(antes) != 1:
            falhar(f"o instalador mudou: esperava uma vez o trecho {antes!r}, achei {texto.count(antes)}")
        texto = texto.replace(antes, depois)
    destino_bat.write_bytes(texto.encode("latin-1"))


def instalar(bat, rotulo):
    print(f"\n===== {rotulo} =====", flush=True)
    registro = bat.with_suffix(".log")
    with open(registro, "wb") as saida:
        try:
            r = subprocess.run(["cmd.exe", "/c", str(bat)], cwd=bat.parent, input=b"\r\n" * 10, stdout=saida, stderr=subprocess.STDOUT, timeout=600)
        except subprocess.TimeoutExpired:
            r = None
    texto = registro.read_bytes().decode("cp850", "replace")
    print(texto, flush=True)
    if r is None:
        falhar("o instalador não terminou em 10 minutos")
    if r.returncode != 0:
        falhar(f"o instalador saiu com código {r.returncode}")
    if avisos_de_erro:
        falhar("o instalador mandou aviso de erro: " + " | ".join(avisos_de_erro))
    if subprocess.run(["schtasks.exe", "/query", "/tn", "LexSuiteONE Radar"], capture_output=True).returncode != 0:
        falhar("o instalador não criou a leitura automática no Agendador")
    subprocess.run(["schtasks.exe", "/change", "/tn", "LexSuiteONE Radar", "/disable"], capture_output=True, check=True)
    if not (Path.home() / "Desktop" / "RADAR JUDICIAL.lnk").exists():
        falhar("o instalador não criou o atalho na área de trabalho")


def main():
    if COM_BAT and os.environ.get("GITHUB_ACTIONS") != "true":
        falhar("a instalação pelo .bat só roda na automação do GitHub (mexe no atalho e no Agendador). Use --sem-bat.")
    base = Path(os.environ.get("RUNNER_TEMP") or tempfile.mkdtemp()) / f"lex-ci-{os.getpid()}"
    dest = base / "instalado"
    dest.mkdir(parents=True)
    # Nada sai da máquina por engano: qualquer pedido https vai para um proxy que não existe.
    os.environ.update({"HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1,localhost"})
    falso = http.server.ThreadingHTTPServer(("127.0.0.1", PORTA_FALSA), Falso)
    threading.Thread(target=falso.serve_forever, daemon=True).start()

    versao, dados = montar_pacote(base)
    for nome, conteudo in (("_ci_conta.py", CONTA), ("_ci_servidor.py", SERVIDOR), ("_ci_leitura.py", LEITURA), ("config.json", json.dumps(CONFIG))):
        (dest / nome).write_text(conteudo, encoding="utf-8")

    programa = None
    if COM_BAT:
        bat = dados.parent / "INSTALAR.bat"
        montar_bat(bat, dest)
        instalar(bat, f"instalação nova da {versao}")
        python = dest / "python" / "python.exe"
        for falta in (python, dest / "lexsuite_robo.py", dest / "lexsuite" / "app.py", dest / "chave_publica.txt"):
            if not falta.exists():
                falhar(f"a instalação não criou {falta}")
    else:
        with zipfile.ZipFile(dados / "pacote.zip") as z:
            z.extractall(dest)
        python = Path(sys.executable)
        programa = subprocess.Popen([str(python), str(dest / "_ci_servidor.py")], cwd=dest)

    try:
        esperar_programa(dest)
        print("\n===== leitura simulada em processo à parte, com a tela aberta =====", flush=True)
        r = subprocess.run([str(python), "-X", "utf8", str(dest / "_ci_leitura.py")], cwd=dest, timeout=900, capture_output=True)
        print(r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"), flush=True)
        if r.returncode != 0:
            falhar(f"a leitura simulada saiu com código {r.returncode}")
        processo = conferir_dados()
        if COM_BAT:
            antigo = pid_do_programa()
            instalar(bat, "instalação por cima, com o programa aberto")
            esperar_programa(dest)
            if pid_do_programa() == antigo:
                falhar("o programa antigo não fechou: continua o mesmo processo depois de instalar por cima")
            if conferir_dados() != processo:
                falhar("depois de instalar por cima, o processo lido antes sumiu")
    finally:
        try:
            subprocess.run([str(python), "-X", "utf8", str(dest / "lexsuite_robo.py"), "parar"], cwd=dest, timeout=300, capture_output=True)
        finally:
            if programa:
                programa.kill()
            if COM_BAT:
                subprocess.run(["schtasks.exe", "/delete", "/f", "/tn", "LexSuiteONE Radar"], capture_output=True)
    print(f"\nOK: {versao} instalada, aberta, leitura simulada feita e processos na Lista.", flush=True)


def conferir_dados():
    status, pagina = pedir("/")
    if status != 200 or "<html" not in pagina.lower():
        falhar(f"a tela não abriu (HTTP {status})")
    status, corpo = pedir("/dados?dias=30")
    if status != 200:
        falhar(f"/dados respondeu HTTP {status}: {corpo[:500]}")
    import re
    achados = sorted(set(re.findall(r"90000\d\d-11\.\d{4}\.5\.\d\d\.0001", corpo)))
    if not achados:
        falhar("o /dados não trouxe os processos da leitura simulada: " + corpo[:800])
    status, ficha = pedir("/ficha?processo=" + urllib.parse.quote(achados[0]))
    if status != 200 or not json.loads(ficha).get("ok"):
        falhar(f"a ficha de {achados[0]} não abriu (HTTP {status}): {ficha[:300]}")
    print(f"   /dados: {len(achados)} processo(s) da leitura; ficha de {achados[0]} aberta", flush=True)
    return achados[0]


if __name__ == "__main__":
    main()
