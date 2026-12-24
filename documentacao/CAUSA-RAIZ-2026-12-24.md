# Causa raiz do vai e volta das versões (Arquitetura, 24/Dez/2026)

Pedido do dono (`documentacao/PROMPT-ARQUITETURA-CAUSA-RAIZ-2026-12-24.md`). **Só leitura e documento: nada mudou em código, banco, nuvem,
site ou `CLAUDE.md`.** Fonte: os registros de bloqueio e de entrega do quadro (só os trechos de "BLOQUEIO", "NÃO PUBLICADA" e "revisor"),
as folhas `documentacao/dod/0.7.53.md` a `0.7.60.md`, a definição do revisor e a automação. "Medido" = contei ou rodei; "lido" = está no
arquivo; "estimativa" = conta sem medida. Não medi tokens: não há como daqui.

## 1. A resposta em uma página

**Causa 1: as situações ruins não são uma bateria fixa; cada versão lembra (ou esquece) por conta própria.** Explica 8 dos 17 defeitos que
passaram pelos testes da Produto: disco cheio (0.7.56, e de novo na 0.7.60, e no ar com a 0.7.58 e a 0.7.59), banco ocupado, banco
recriado, arquivo pela metade, duas leituras ao mesmo tempo, resultado que muda em processo já gravado. Em todos, o ponto 10 da folha
(retrocompatibilidade) estava "conferido" por raciocínio, não por um teste rodado.
**A culpa aqui é também da Arquitetura:** o desenho da 0.7.60 criou três tabelas e gatilhos na abertura e a lista de testes dele (seção 8)
não tinha "criar com o disco cheio", um dia depois de o mesmo defeito bloquear a 0.7.56. O desenho da 0.7.58 tinha esse teste, só para
versão que copia o banco. A lista existia na cabeça de cada um e em prosa; não era um teste que trava.

**Causa 2: a única conferência que tenta quebrar o programa é a última, e vem depois de o dono mandar publicar.** O `CLAUDE.md` manda a
Operação agir "só depois do dono escrever publica a versão X". Então todo defeito achado ali já custou a ida do dono, a recusa, o conserto,
outra revisão e outra ida do dono. As conferências de antes olham outra coisa: os testes olham o que a Produto pensou em testar; o revisor
da Produto recebe o diff e a folha, e a instrução dele é conferir regras e textos (`.claude/agents/revisor.md`); a folha é preenchida por
quem fez a versão. Prova de que a última conferência vale: as duas versões que saíram sem ela (0.7.58 e 0.7.59) foram ao ar com defeito.

**Causa 3: o que o programa promete está escrito à mão em muitos lugares.** Explica 6 dos 17: folha, manual, ajuda, Novidades, site e
e-mail dizendo algo que o programa não faz ("só quantidades", "mil mais recentes", "2 letras"). Aparece em pelo menos 6 das 8
versões (0.7.53, 0.7.54, 0.7.56, 0.7.57, 0.7.58 e 0.7.60).

**O que os fatos não sustentam:** arquivo grande e regra repetida não aparecem como origem de nenhum dos 17 defeitos (são custo de
leitura, não causa do vai e volta): **não proponho reescrever nem separar arquivos agora**. "Três conversas que não se falam" não cria
defeito; o que pesa é a ordem da conferência (causa 2). Versão grande pesa (os 10 bloqueios vieram da 0.7.53, 0.7.54, 0.7.56 e 0.7.60,
as que mexeram mais fundo; as duas menores que a Operação conferiu, 0.7.55 e 0.7.57, passaram), mas é agravante, não raiz.

**O que me faria mudar de ideia:** se, com a bateria rodando, a Operação continuar achando bloqueio de situação ruim que estava na lista
(a causa 1 estaria errada); se a conferência antecipada não achar nada em três versões seguidas (a 2 teria sido resolvida pela bateria);
se os defeitos de texto continuarem depois de os números saírem do código (a 3 seria de processo, não de lugar).

## 2. Das anamneses de 20 e 23/Dez: o que foi feito e o que parou

Feito (lido nas entregas): leitura em processo à parte, índices e `/dados` enxuto (0.7.56); gravação em lotes, totais com dia fechado,
contagem fora do `/dados`, fila do CNJ (0.7.58); Lista leve e tetos (0.7.60). **Parado:** Windows na automação e volume como portão (P12 e
P13, pedidos à Operação em 23/Dez), conferência e restauração do banco, volta de versão. **O que parou explica algum defeito da tabela?**
Não diretamente: nenhum dos 17 era de Windows. Mas nada rodou em Windows da 0.7.57 à 0.7.60 e não há relato de teste no escritório dessas
quatro: o risco ali é desconhecido, não zero.

## 3. Tokens: onde vai e o que cortar

- **Medido:** as regras mandam ler antes de cada tarefa o quadro (659 mil caracteres; eram 591 mil em 24/Nov), `ARQUITETURA.md` (64 mil),
  `PENDENCIAS.md` (88 mil), quatro guias (96 mil) e o `CLAUDE.md` (18 mil): **925 mil caracteres por tarefa, por conversa**. Do quadro,
  o que está vivo (em andamento, pedidos abertos, perguntas abertas) é uma fração pequena; o resto é histórico.
- **Estimativa:** são mais de 200 mil tokens por leitura. Não cabe inteiro na memória de trabalho de uma conversa: ou ela lê por partes
  e paga de novo, ou resume e perde detalhe. É a origem provável de decisões "esquecidas" (hipótese).
- **Vai e volta (lido):** cada recusa custa, no mínimo, uma revisão da Operação, um conserto com bateria e revisor na Produto, outra
  revisão da Operação e duas idas do dono. Foram 4 em 8 versões.
- **Cortar sem perder proteção:** quadro curto (mudança 3); uma conferência forte em vez de duas que leem a mesma folha (mudança 2);
  ponto 10 da folha preenchido pela saída do teste, não por texto (mudança 1).

## 4. Plano mínimo: cinco mudanças, na ordem

| # | Mudança | Defeitos da tabela que teria evitado | Custo | O que sai em troca |
|---|---|---|---|---|
| 1 | **Bateria de situações ruins que trava a versão.** Um teste só, que roda em bancos gerados por cada versão publicada (fictícios, guardados em `robo/testes/bancos/`) e passa por uma lista fixa: disco cheio, banco ocupado, versão pulada, queda no meio, banco recriado, arquivo pela metade, duas coisas ao mesmo tempo, e a "foto" da Lista igual antes e depois de atualizar. Mais: os números citados no manual e na ajuda conferidos contra o código. **Todo bloqueio novo vira uma linha da lista.** | 2, 4, 7, 8, 10, 11 com certeza; 1 e 6 se a lista já os tivesse; 17 | Uma fatia da Produto; a cada publicação, a Operação guarda o banco da versão | O ponto 10 da folha escrito à mão; os testes de disco cheio feitos versão a versão |
| 2 | **A Operação confere antes do "publica", não depois.** A Produto anota "pronta para conferir"; a Operação confere, tentando quebrar, com a lista da mudança 1 na mão; só quando ela aprova o dono é avisado. **Nenhuma versão sai sem essa conferência, nem por exceção.** | Tira do dono as 4 recusas; evita o 11 | Nenhum trabalho novo: muda a ordem | O revisor da Produto deixa de reler a folha ponto a ponto (a Operação já lê); fica com testes e regras |
| 3 | **Quadro curto.** `docs/QUADRO.md` fica só com o que está vivo (meta: até 30 mil caracteres); o histórico vai para `documentacao/quadro-historico/`, por mês e por sessão. A regra "ler inteiro" passa a "ler o quadro"; os guias grandes só quando a tarefa toca neles. | Custo, não defeito | Uma tarefa da Arquitetura (mover texto, sem apagar nada) e uma linha do `CLAUDE.md` | A leitura de 925 mil caracteres por tarefa |
| 4 | **Uma versão por vez.** A seguinte só começa quando a anterior foi publicada **e** o dono contou o resultado do roteiro de teste no Windows (10 minutos, seção de testes do estado atual). Versão que mexe no banco ou em processos leva uma fatia de risco só. | 11; e a refação da 0.7.58 por cima da 0.7.57 | Tempo do dono: um teste por versão | Versões empilhadas, branch de espera, quatro publicações num dia |
| 5 | **Windows e volume na automação** (P12 e P13, já pedidos): a bateria da mudança 1 e a de sempre rodando também em Windows; volume como portão. | Nenhum dos 17 com certeza; cobre o que hoje ninguém vê | Meio dia da Operação; conferir a cota de minutos de Windows do GitHub | O roteiro manual do dono fica menor |

## 5. Prova real, no papel, nas 8 versões

Dos **10 bloqueios** da Operação: a bateria pegaria **5 com certeza** (banco recriado, resultado mudado em processo gravado, banco ocupado,
disco cheio duas vezes) e **2 se a lista já tivesse o item** (arquivo pela metade, duas leituras): é a fraqueza de toda lista, e por isso
cada bloqueio novo entra nela. Os **3 restantes** (dois de texto e folha, um de rótulo na tela) não seriam pegos por teste; seriam pegos
pela conferência antecipada, **antes** de o dono mandar publicar. Resultado para o dono: das 4 recusas depois do "publica", nenhuma
chegaria a ele como recusa. O defeito que foi ao ar na 0.7.58 e na 0.7.59 não teria ido (mudanças 1, 2 e 4).
**O que escaparia:** o que só aparece no Windows ou com o CNJ de verdade, até a mudança 5 e o teste do dono; situação ruim que ninguém
viu ainda; texto que promete comportamento sem número (a conferência da Operação pega, o teste não).

## 6. O que o dono decide (perguntas 82 a 84 do quadro)

82. A Operação pode conferir antes, e você só escrever "publica" quando ela já aprovou, sem exceção? Recomendo: sim.
83. Pode encurtar o quadro (o histórico vai para arquivo à parte, nada é apagado) e trocar a regra "ler inteiro"? Recomendo: sim.
84. A próxima versão só começa depois do seu teste da anterior no Windows? Recomendo: sim.

**Respondidas pelo dono em 24/Dez: "Pode" (sim nas três).** Regras no `CLAUDE.md` e quadro encurtado no mesmo dia (de 646 mil para 28 mil
caracteres; a leitura obrigatória por tarefa caiu de 925 mil para cerca de 46 mil, quadro e `CLAUDE.md`).

As mudanças 1 e 5 são técnicas e seguem a recomendação da Arquitetura. Os prompts:
`documentacao/PROMPT-PRODUTO-CAUSA-RAIZ-2026-12-24.md` e `documentacao/PROMPT-OPERACAO-CAUSA-RAIZ-2026-12-24.md`.

## 7. Tabela dos defeitos (0.7.53 a 0.7.60)

Só o que passou pelos testes e pelo revisor da Produto (1 a 17). "Antes" = a etapa em que dava para ter achado.

| # | Versão | O que era | Nasceu em | Quem achou | Antes, onde | Repetido? |
|---|---|---|---|---|---|---|
| 1 | 0.7.53 | Arquivo de outro computador que chegava fora de ordem ou pela metade nunca mais era lido | código | Operação, lendo | teste de situação ruim | — |
| 2 | 0.7.53 | Banco recriado voltava a numerar do 1 e sobrescrevia arquivo já lido pelos outros | código | Operação | teste de situação ruim | — |
| 3 | 0.7.53 | Ajuda, manual, site e folha diziam "só quantidades" com as amostras saindo | texto | Operação | conferência de texto | texto |
| 4 | 0.7.54 | Mudou a data de ajuizamento de processos já gravados; folha 10 dizia que nada mudava | código (sugestão da própria Operação) | revisor da Operação, comparando versões | foto antes e depois | folha 10 |
| 5 | 0.7.56 | Leitura do botão aparecia como "Leitura automática" | código | Operação | teste de tela | — |
| 6 | 0.7.56 | Duas leituras ao mesmo tempo | desenho (da Arquitetura, não previa) e código | Operação, reproduziu | teste de situação ruim | — |
| 7 | 0.7.56 | Banco ocupado: a tela mostrava "0 processos" e guardava | código | revisor da Operação | teste de situação ruim | — |
| 8 | 0.7.56 | Disco cheio na primeira abertura: o programa não abria mais | código | Operação, reproduziu | teste de situação ruim | 1ª vez |
| 9 | 0.7.56 | Folha com pontos falsos (commit que não existe, "nada sai do computador") | texto | revisor da Operação | folha vinda de teste | folha |
| 10 | 0.7.60 | Disco cheio na primeira abertura, de novo | desenho (da Arquitetura, sem esse teste) e código | Operação, reproduziu | teste de situação ruim | **sim, do 8** |
| 11 | 0.7.58 e 0.7.59 | Foram ao ar com o mesmo defeito, para quem vinha da 0.7.57 ou de antes; publicadas sem a Operação | código | Produto, ao consertar a 0.7.60 | teste de situação ruim; conferência | **sim, do 8** |
| 12 | antigo (0.7.14) | Mudar a situação de mais de 20 mil parava nos 20 mil, sem aviso | código | Produto, no protótipo | teste de volume | — |
| 13 | antigo (0.7.16) | O Arquivo dizia "mais recentes" e mandava os de maior valor | código e texto | Arquitetura, no desenho | texto contra comportamento | texto |
| 14 | 0.7.53 | Folha, ponto 9, e uma frase do e-mail de boas-vindas | texto | Operação, ao publicar | conferência de texto | texto |
| 15 | 0.7.56 | Frase falsa na folha ("só com licença ativa") | texto | Operação, ao publicar | conferência de texto | texto |
| 16 | 0.7.57 | Três frases erradas (manual e folha, pontos 8 e 11) | texto | Operação, ao publicar | conferência de texto | texto |
| 17 | 0.7.60 | "mil" onde eram 5 mil; "2 letras" onde eram 3; total do Arquivo contando escondidos | texto com número | Operação | números do texto contra o código | texto |

**Por causa:** situação ruim sem teste, 8 (1, 2, 4, 6, 7, 8, 10, 11). Texto que não bate, 6 (3, 9, 14, 15, 16, 17). Tela, 1 (5). Antigos
achados agora, 2 (12, 13). **Pegos antes, pelo revisor da Produto** (funcionou, mas custou rodadas): 0.7.55, 4 bloqueios; 0.7.56, 2 e mais 1
no conserto; 0.7.57, 4; 0.7.58, 1; 0.7.59, reprovada duas vezes; 0.7.60, duas das três fatias, os textos e a primeira correção do disco
cheio (deixava a Lista mais lenta: conserto que cria problema). A automação parou duas vezes na 0.7.59 por teste com espera fixa.
