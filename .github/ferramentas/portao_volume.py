"""Portão de volume (P13, decisão do dono de 24/Dez/2026): roda o teste de volume da Produto (robo/testes/volume_0760.py) com
600 mil processos fictícios e reprova a versão se a tela ficar lenta. Os limites são o dobro dos do desenho da Lista leve,
porque a máquina da automação é compartilhada e varia: o portão pega piora grande (como voltar aos 9 s), não diferença fina.

Uso:  python .github/ferramentas/portao_volume.py [quantos]"""

import sys
import tempfile
import time
from pathlib import Path

ROBO = Path(__file__).resolve().parents[2] / "robo"
sys.path.insert(0, str(ROBO))
sys.path.insert(0, str(ROBO / "testes"))

import volume_0758  # noqa: E402
import volume_0760  # noqa: E402
from lexsuite import banco as bd  # noqa: E402

_preencher = bd.Banco.preencher_busca


def preencher_ate_completar(self, *a, **k):
    """Com a "tela" gravando, o preparo pode deixar textos para depois (banco ocupado), e a busca do teste quebraria (montar_arquivo devolve None). A leitura
    seguinte do programa completa; aqui o portão faz o mesmo e avisa. Achado anotado para a Produto no quadro (25/Dez/2026)."""
    n = _preencher(self, *a, **k)
    for _ in range(3):
        if self.busca_completa():
            break
        print("::warning::textos da busca incompletos depois do preparo (banco ocupado); preparando de novo", flush=True)
        n += _preencher(self, *a, **k)
    return n


bd.Banco.preencher_busca = preencher_ate_completar

FOLGA = 2
# rótulo que o teste imprime -> limite do desenho, em milissegundos
LIMITES = {
    "Lista de 30 dias, pronta": 1500,
    "Lista de 7 dia(s), pronta": 500,
    "Lista de 1 dia(s), pronta": 500,
    "uma ficha": 300,
    "Arquivo: 5 mil mais recentes": 1500,
    'busca "ficticio 777 ltda"': 1500,
    'busca "vara"': 1500,
    'busca "nada disso existe"': 1500,
}
GRAVACAO_MAIS_LONGA = 500  # desenho: 100 ms; folga maior porque o disco da automação oscila (já medimos de 66 a 404 ms)

tempos, gravacoes, achados = {}, {}, {}
original = volume_0760.medir


def medir(rotulo, f, caminho=None):
    def cronometrado():
        t = time.perf_counter()
        r = f()
        tempos[rotulo] = (time.perf_counter() - t) * 1000
        gravacoes[rotulo] = max(volume_0758.Cronometro.piores, default=0)
        p = r[0] if isinstance(r, tuple) else r
        if isinstance(p, dict) and "itens_prontos" in p:
            achados[rotulo] = len(p["itens_prontos"])
        return r
    return original(rotulo, cronometrado, caminho)


volume_0760.medir = medir
volume_0760.main(sys.argv[1] if len(sys.argv) > 1 else "600000", tempfile.mkdtemp())

falhas = []
for rotulo, limite in LIMITES.items():
    if rotulo not in tempos:  # o teste mudou de nome: sem a medida, o portão não vale
        falhas.append(f"o teste de volume não mediu {rotulo!r} (rótulo mudou?)")
    elif tempos[rotulo] > limite * FOLGA:
        falhas.append(f"{rotulo}: {tempos[rotulo]:.0f} ms (limite {limite * FOLGA} ms)")
# rápido porque veio vazio não vale
for rotulo, minimo in (("Lista de 30 dias, pronta", 50000), ("Arquivo: 5 mil mais recentes", 5000), ('busca "ficticio 777 ltda"', 1), ('busca "vara"', 1000)):
    if achados.get(rotulo, 0) < minimo:
        falhas.append(f"{rotulo}: veio com {achados.get(rotulo, 0)} processos (esperado pelo menos {minimo})")
if not any(gravacoes.values()):
    falhas.append("nenhuma gravação foi cronometrada: o portão não mediu a gravação")
falhas += [f"{r}: gravação aberta por {ms:.0f} ms (limite {GRAVACAO_MAIS_LONGA} ms)" for r, ms in gravacoes.items() if ms > GRAVACAO_MAIS_LONGA]
if falhas:
    print("\nPORTÃO DE VOLUME REPROVOU:\n  " + "\n  ".join(falhas))
    sys.exit(1)
print(f"\nPORTÃO DE VOLUME OK: {len(LIMITES)} tempos dentro do limite.")
