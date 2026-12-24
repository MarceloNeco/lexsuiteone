# Prompt para a Produto: bateria de situações ruins (Arquitetura, 24/Dez/2026)

**Só vale depois de o dono aprovar o plano de `documentacao/CAUSA-RAIZ-2026-12-24.md` (perguntas 82 a 84 do quadro).**

## O que fazer (uma fatia, sem mudar o que o escritório vê; não é versão nova do programa)

1. **`robo/testes/test_situacoes_ruins.py`**, na bateria de sempre (trava a versão). Para cada banco de `robo/testes/bancos/` (um por
   versão publicada, com processos FICTÍCIOS; comece gerando os da 0.7.56 à 0.7.60 a partir das tags), abrir com a versão atual e conferir:
   - **disco cheio** na primeira abertura e no meio de uma gravação (`PRAGMA max_page_count`): o programa abre, responde e tenta depois;
   - **banco ocupado** por outro processo: toda rota de leitura responde ou diz que está ocupado; a tela não mostra zero nem guarda;
   - **versão pulada** (cada banco antigo direto para a atual) e **volta** (a versão anterior abre o banco depois);
   - **queda no meio** (matar o processo em cada etapa): banco íntegro, nada pela metade;
   - **banco recriado ou restaurado** de uma cópia mais velha;
   - **arquivo pela metade ou fora de ordem** na pasta compartilhada;
   - **duas coisas ao mesmo tempo**: duas leituras; leitura e tela gravando;
   - **foto**: a Lista, o Arquivo e os totais são iguais antes e depois de atualizar (mesmos processos, mesma ordem, mesmos números).
2. **Números do texto contra o código:** um teste que lê os números citados no manual, na ajuda e nas Novidades (tetos, blocos, letras
   da busca, prazos) e confere com as constantes do programa.
3. **Folha:** o ponto 10 passa a ser a saída desse teste, colada; `documentacao/dod/LEIA-ME.md` diz isso. Texto à mão só para o que o
   teste não cobre, dizendo que não cobre.
4. **Regra da lista:** todo bloqueio novo da Operação vira uma linha dessa bateria no mesmo envio do conserto.
5. Quando a Operação pedir conferência (ordem nova), anote no quadro "pronta para conferir", não "pronta para publicar".

Não entra: mudar o programa, separar arquivos, versão nova. Revisor antes do envio. Diga o que não rodou em Windows.

## Para colar

```
Produto: o dono aprovou o plano da causa raiz. Faça git pull e execute documentacao/PROMPT-PRODUTO-CAUSA-RAIZ-2026-12-24.md: a
bateria de situações ruins, com os bancos das versões publicadas, e o teste dos números do texto. Não é versão nova e não muda o que o
escritório vê. Me diga em até 10 linhas o que a bateria achou nas versões que já estão no ar. Não publique nada.
```
