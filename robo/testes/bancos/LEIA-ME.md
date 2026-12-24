# Bancos fictícios das versões publicadas

Um arquivo por versão publicada (`radar-<versão>-ficticio.gz`), com 400 processos **fictícios** gravados pela própria versão. Servem à
bateria de situações ruins (`robo/testes/test_situacoes_ruins.py`). A pasta é da Produto.

**Ao começar uma versão nova** (o teste `BancosGuardados` cobra assim que o número da versão sobe), gere e guarde o banco da última publicada (usa o pacote de `releases/`, o mesmo que o escritório instalou):

    python robo/testes/bancos/gerar.py 0.7.60

- `gerar.py`: abre o pacote de uma versão, roda os passos num processo à parte e gera o banco.
- `peca.py`: os passos (ler, pedir uma rota, limpar, encher o disco, morrer no meio), com o dia fixo em 24/12/2026 e sem internet.

Bancos guardados não se refazem: são o retrato do que aquela versão gravava.
