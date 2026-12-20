# Diagnóstico do RADAR JUDICIAL (20/Dez/2026, Produto; nada foi mudado no programa)

Pedido do dono (20/Dez, com a 0.7.54 em uso na KR Law): varredura da lógica do app; "Buscar estatísticas" parado enquanto há
leitura; navegação lenta durante a leitura; medo do banco cheio; "última atualização" em cada quadro do Painel; botão
"último dia útil" que some com tudo; Lista de 15 dias demorando; tudo incremental; AssistONE com visual antigo.
Método: `metodo-projeto-solverone` 0.8, ponto de partida B (projeto que já existe): retrato, diagnóstico, propostas,
rede de proteção antes de mexer, troca de uma parte por vez. Revisão independente do código (subagente) conferida por mim
nos pontos críticos. Fato separado de proposta; hipótese marcada.

## Estratégia para um app instalado no escritório, em uso (beta na KR Law)

- Uma fatia por versão (0.7.55, 0.7.56…), cada uma assinada e com volta para a anterior; nada que apague dado.
- Antes de mexer, testes que fotografam o comportamento de hoje (a mesma lista, as mesmas datas) e teste de volume com 10
  vezes o volume real (cerca de 600 mil processos fictícios), com o tempo medido.
- Mudança de banco (WAL, índices, coluna nova) passa antes pela Arquitetura (desenho curto e o "pode" do dono), como manda o
  `CLAUDE.md`. O resto é da Produto.

## Fatos (o que o código faz hoje)

1. **Incremental já existe onde há internet.** "Buscar estatísticas" só põe na fila os dias que faltam (6 meses e depois
   12: baixa só os 6 que faltam; `historico.py:31-49`). A leitura do Diário não baixa de novo um caderno já lido (pela versão).
   **Não é incremental na Lista e no Painel:** eles leem do banco do computador; ir de 7 para 15 dias pede os 15 inteiros.
2. **Botão "último dia útil" some com tudo (defeito):** com o período vazio, o Painel escreve "Nenhum processo guardado
   ainda" e para antes de desenhar os botões do período (`radar_modelo.html:6093`); a frase também está errada (há processos,
   só não naquele dia).
3. **Dia 18/12 sem nenhum processo (defeito provável):** um caderno que vem vazio ("sem comunicação") ou incompleto vira
   "lido" para sempre, com a versão gravada (`djen.py:133`, `monitor.py:353-365`), e não é relido; a faixa então diz "os
   cadernos até 18/DEZ já tinham sido lidos". Hipótese: o caderno de 18/12 do TRT9 foi baixado antes de estar completo.
   Confirmar no banco do escritório só com contagens (tabelas `cadernos`, `leads` por dia, `execucoes` do tipo "tentativa").
4. **Leitura × navegação:** "Ler o Diário agora" roda dentro do mesmo programa que serve a tela (a automática roda à parte,
   com prioridade baixa). O banco usa o modo antigo de gravação (sem WAL): enquanto a leitura grava, a tela espera; a
   leitura grava um processo por vez (centenas de gravações); a limpeza e a compactação travam o arquivo inteiro.
5. **Banco crescendo:** não há nenhum índice; cada troca de período varre a tabela inteira e abre o JSON de cada processo;
   além disso, cada troca de período recalcula coisas que não dependem do período (pastas e cópias no Drive, tamanho do
   banco, sazonalidade). A limpeza automática (resumir aos 6 meses, apagar aos 24) limita o tamanho, mas não resolve isso.
6. **"Buscar estatísticas"** recusa durante a leitura (`app.py:1094`); a fila de dias já fica guardada no banco.
7. **AssistONE:** o RADAR leva uma cópia embutida antiga (`assistone.js` 1.1.1, de novembro). O visual novo (aprovado em
   26/Nov) mora em `MarceloNeco/assist-one` e é da conversa ASSISTONE; a cópia não se edita aqui.

## Propostas (o dono escolhe; cada uma: hoje × proposta, ganho, risco)

| # | Hoje | Proposta | Ganho | Risco |
|---|---|---|---|---|
| 1 | Período vazio some com os botões e diz "nenhum guardado" | Botões sempre à vista; "Nenhum processo publicado no último dia útil (18/12)" | defeito resolvido | nenhum |
| 2 | Caderno vazio ou incompleto vira "lido" para sempre | Dia útil com 0 publicações, muito abaixo do normal do tribunal ou baixado no próprio dia fica "a conferir" e é relido até 3 vezes; a faixa diz "18/12 a conferir" | não perde processo | baixo (algum pedido a mais ao CNJ) |
| 3 | Tela espera a leitura gravar | Banco em WAL (leitura e gravação não se bloqueiam), gravação em lotes, fim de leitura mais leve, compactação fora do horário; se ainda pesar, "Ler o Diário agora" em processo separado com prioridade baixa | navegar sem travar durante a leitura | baixo; passa pela Arquitetura |
| 4 | "Buscar estatísticas" recusa | Botão "Buscar quando a leitura terminar": começa sozinho no fim da leitura (vale 12 h, mesmo fechando o programa); leitura interrompida cancela | sem esperar à toa | baixo |
| 5 | Quadros sem data | "Atualizado em 20/12, 18:04" ao lado do título de Processos por dia, Sazonalidade e Estatísticas | saber se o número é de hoje | nenhum |
| 6 | 7 → 15 dias pede tudo de novo; cada troca recalcula o que não muda | Trazer só os dias que faltam e juntar ao que está na tela; o que não depende do período (Drive, tamanho, sazonalidade) num pedido à parte, guardado | troca de período rápida | baixo |
| 7 | Sem índice; JSON aberto por linha | Índices por data e por processo, filtro direto pela data, contatos só do período, Arquivo paginado no banco; teste com 600 mil fictícios | não fica lento com o tempo | baixo; passa pela Arquitetura |
| 8 | AssistONE 1.1.1 embutido | Cada versão do RADAR embute o AssistONE mais novo do master (o programa roda no escritório e não busca nada de fora: o AssistONE novo chega junto com a atualização assinada do RADAR); o conteúdo de ajuda vai para o `assistone.json` (contrato 1). Pedido à conversa ASSISTONE de um pacote que funcione sem internet | visual novo, atualizado a cada versão | baixo, se o pacote passar no validador; "Perguntar ao assistente" (IA) fica desligado no RADAR até decisão do dono |

## Ordem sugerida (uma versão por fatia)

1. **0.7.55**: propostas 1, 2 e 5 (defeitos e datas; sem mudar o jeito de gravar).
2. **0.7.56**: propostas 3, 6 e 7 (desempenho; desenho da Arquitetura antes; teste de volume).
3. **0.7.57**: proposta 4 (fila das estatísticas).
4. **Quando a ASSISTONE entregar o pacote sem internet**: proposta 8, numa versão própria.

## O que só o dono decide

- Quais propostas e em que ordem (recomendação: a ordem acima).
- Se a Operação pode pedir ao escritório as contagens do item 3 (só números, sem conteúdo), para confirmar o 18/12.
- AssistONE: pedir à ASSISTONE o pacote para app instalado (recomendação: sim); "Perguntar ao assistente" com IA no RADAR
  fica desligado (recomendação: desligado por enquanto, porque o programa não faz pedido externo).
