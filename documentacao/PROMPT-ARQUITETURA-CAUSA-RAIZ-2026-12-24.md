# Prompt para a conversa Arquitetura: causa raiz do vai e volta (24/Dez/2026)

Pedido do dono: "Toda hora tá errando. (...) revisar tudo, considerando todos esses problemas e tentar achar o caso raiz, porque senão fica
esse vai e volta me queimando o token só."

Você é a Arquitetura do RADAR JUDICIAL. Rode `git pull`. Descubra por que as versões voltam e proponha o mínimo que faz parar. **Só leitura e
documento:** não mude código, banco, nuvem, site nem `CLAUDE.md`, e não publique. A Produto não começa versão nova até o dono decidir.

## Isto não é outra anamnese de desempenho

As de 20/Dez e 23/Dez já existem. Use-as e diga o que delas foi feito, o que ficou parado e se o que ficou parado explica algum erro abaixo.
A pergunta agora é: **por que o defeito só aparece na última conferência, e por que alguns tipos se repetem?**

## Fatos (registrados pela Produto; confira, não tome como conclusão)

1. **Metade voltou.** Da 0.7.53 à 0.7.60 são 8 versões; a Operação recusou 4 na primeira vez: 0.7.53 (3 bloqueios), 0.7.54 (1), 0.7.56 (5) e
   0.7.60 (1). Antes disso também houve recusas, por exemplo 0.7.32 (três vezes), 0.7.33, 0.7.35, 0.7.36 e 0.7.48.
2. **O mesmo defeito duas vezes.** Disco cheio na primeira abertura foi o bloqueio B4 da 0.7.56 e voltou na 0.7.60. Entre as duas, a 0.7.58 e a
   0.7.59 foram ao ar com ele, para quem vem da 0.7.57 ou de antes. As duas foram publicadas pela Produto, por exceção pedida pelo dono, sem a
   conferência da Operação.
3. **Teste verde não bastou.** A 0.7.60 tinha 939 testes OK, telas OK, revisor aprovado e folha preenchida quando a Operação achou o bloqueio.
   O ponto 10 da folha (retrocompatibilidade) estava "conferido" e era falso.
4. **Conserto que cria problema.** A primeira correção do disco cheio deixava a Lista mais lenta que a 0.7.59 com menos de 1 GB livre; o
   revisor pegou. Na 0.7.60, o revisor reprovou duas das três fatias, e depois os textos.
5. **Texto que não bate com o programa** aparece em quase toda revisão: folha, manual, Novidades.
6. **Nada roda em Windows antes de publicar**, e o cliente só usa Windows. A automação do GitHub roda só em Linux e só o `unittest` (os testes de
   tela rodam à mão). O trabalho em Windows (P12) e o teste de volume como portão (P13) estão pedidos desde 23/Dez. Não há relato de teste no
   escritório da 0.7.57 à 0.7.60.
7. **Ritmo:** quatro versões publicadas em 24/Dez (0.7.57 a 0.7.60).
8. **Custo de leitura:** `docs/QUADRO.md` tem 659 mil caracteres, e a regra manda cada conversa lê-lo inteiro antes de cada tarefa.
   `PENDENCIAS.md` tem 88 mil e `ARQUITETURA.md`, 64 mil.
9. **Tamanho do código:** `radar_modelo.html` 7.789 linhas, `app.py` 3.364, `radar.py` 1.924, `banco.py` 1.902.

## O que fazer

1. **Tabela dos defeitos** da 0.7.53 à 0.7.60: bloqueios da Operação, reprovações do revisor e defeitos que chegaram ao dono. Uma linha para cada:
   o que era, onde nasceu (pedido, desenho, código, teste ou texto), quem achou, em que etapa dava para ter achado antes, e se é repetido.
2. **Agrupe por causa** e conte. Diga quantos defeitos cada causa explica. Teste pelo menos estas suspeitas, e descarte as que os fatos não
   sustentarem: falta de lista fixa de situações ruins (disco cheio, banco ocupado, versão pulada, queda no meio, volume, Windows); versão grande
   demais; código concentrado e regra repetida; revisor que lê o que a Produto apontou, não o que falta; folha preenchida por quem fez; texto
   escrito à mão em muitos lugares; pressa de publicar; três conversas que não se falam.
3. **Causa raiz:** no máximo três, cada uma com as provas e com o que faria você mudar de ideia. Se a culpa for do desenho da própria Arquitetura
   ou das regras do `CLAUDE.md`, diga.
4. **Tokens:** onde o gasto está indo (leitura repetida, vai e volta, revisões, baterias) e o que cortar sem perder proteção. Só dê número que der
   para medir; o resto, marque como estimativa.
5. **Plano mínimo:** no máximo cinco mudanças, em ordem, cada uma com o defeito da tabela que ela teria evitado, o custo e o que sai em troca (não só
   somar regra). Avalie, entre outras: um teste único de situações ruins, com bancos de verdade das versões publicadas, que trava a versão; Windows
   na automação; quadro curto com o histórico em arquivo à parte; uma conferência forte em vez de várias fracas; intervalo mínimo entre versões.
6. **Prova real:** aplique o plano, no papel, às 8 versões. Quantos dos defeitos ele teria pego antes de chegar à Operação? Quais escapariam?

## Regras desta tarefa

- **Gaste pouco:** não leia o quadro inteiro. Procure por "BLOQUEIO", "NÃO PUBLICADA", "bloqueios" e "reprov", e leia só esses trechos e as folhas
  `documentacao/dod/0.7.53.md` a `0.7.60.md`. Subagente só para leitura longa.
- Separe **medido**, **lido** e **hipótese**. Não invente número.
- Não proponha reescrever o programa sem mostrar, na tabela, que o ganho paga o risco.

## Entrega

- `documentacao/CAUSA-RAIZ-2026-12-24.md`, até 3 páginas, com a tabela no fim.
- Se o plano for aprovado, um prompt para a Produto e outro para a Operação, em arquivo, prontos para colar.
- Quadro: só a sua seção, curto. Perguntas ao dono na lista única: no máximo três, de "sim ou não", com recomendação.
- Resposta ao dono em até 10 linhas, em português simples: a causa, o que muda e o que ele precisa decidir.
