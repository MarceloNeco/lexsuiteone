# Proposta da Produto para a Lista leve (0.7.60), para a Arquitetura desenhar

24/Dez/2026. O dono aprovou o protótipo (pergunta 80, "Sim"; `documentacao/prototipos/lista-leve/`). **Nada foi mudado no programa.**
Isto é proposta com medição; o desenho e a decisão técnica são da Arquitetura.

## 1. O que o dono aprovou

A Lista abre depressa com os 10 primeiros e os totais; a ficha chega ao clicar; o Arquivo mostra todos aos poucos; o desenho da tela, os
filtros, a ordem e os números continuam iguais; mudar a situação vale para todos os marcados. Meta de tempo: abrir em cerca de 1 s.

## 2. Caminhos comparados (30 dias, 59.878 processos fictícios, computador de teste)

É o mesmo banco da medição do protótipo: 59.840 gerados mais 38 da base de teste das telas. Os 17,6 s de hoje são uma medida só.

| | A. Linha leve pronta, filtros na tela | B. Página e filtros no banco |
|---|---|---|
| Como | Cada processo tem a linha da Lista já montada e guardada; `/dados` só lê e junta | `/dados` devolve 10 linhas e as contagens, por SQL |
| Abrir | **Ensaio: 1,2 s** (3 medidas: 1,21, 1,23 e 1,25), com a tela real, contra 17,6 s hoje | Estimado em menos de 1 s; consultas soltas somam 0,15 s |
| Tamanho | 54 MB em vez de 105 MB (dentro do computador, não passa pela internet) | Menos de 0,1 MB |
| Filtros | **Não mudam**: ficam no JavaScript de hoje | Reescrever em SQL: 12 filtros com contagem cruzada, uns 10 simples, 9 ordens, ordem alfabética com acento, busca sem acento |
| Risco | Linha velha, se algo mudar e ela não for refeita | Número ou ordem diferente do que a pessoa vê hoje |

**Recomendação: A para a Lista e o Painel; página no banco só no Arquivo** (onde hoje a busca leva de 12 a 16 s e a tela já recebe só
5 mil). O Arquivo usa os mesmos filtros e ordens da Lista: paginar no banco traz para ele o risco do caminho B. Se a Arquitetura achar
que não compensa, a saída menor é só a busca ir ao banco, com os 5 mil de hoje.

No ensaio A os totais do cabeçalho foram iguais aos de hoje (59.878; 34.280 acima de R$ 100 mil; 14.971 sem valor) e a tela não
deu erro. **O 1,2 s é o melhor caso**: as linhas já estavam prontas e `novo`, excluída, mínimo de ações
e jurídico próprio vinham congelados, sem o custo de recalcular. O ensaio não testou cada filtro, a ordem, a ficha, nem outro computador; foi feito fora do repositório, trocando só a montagem dos itens.

Isto corrige o que o LEIA-ME do protótipo supunha (página e totais no programa) e o "recebido: 100 KB" que ele mostra: pelo caminho A a
meta de tempo fica, a de tamanho não. Limite de 200 KB por resposta da plataforma: a Arquitetura diz se vale para pedido dentro do computador.

## 3. O que o desenho precisa resolver

1. **Linha velha.** O programa já usa gatilhos em `leads` (`banco.py`, `estat_*`). O mesmo jeito serve: qualquer mudança em `leads`,
   contatos, área logada e fontes apaga a linha pronta, venha da tela, da leitura ou da troca entre computadores; quem lê refaz só as que faltam.
   Os gatilhos de hoje cobrem só a entrada e algumas colunas; os novos precisam cobrir também `dados` (valor digitado, CNJ, ficha da
   Receita), `motivo`, "visto por" e a saída (limpeza).
   **Versão nova do programa invalida todas as linhas** (nomes, porte, sinal, setor, data de referência e links são regras do código).
2. **O que muda sem mexer no processo:** `novo` (depende do dia de hoje), excluída, mínimo de ações, jurídico próprio e teto de capital
   (dependem dos critérios) e os tribunais escolhidos. Ou ficam fora da linha e são calculados na hora, ou entram na marca que
   a invalida. O mínimo de ações conta por empresa numa janela: um processo novo muda o resultado de outros.
   `montar_radar` também deixa de fora, na leitura, o 2º grau não trabalhado (depende da situação, do digitado e dos contatos), o arquivado e o
   que não é do DJEN; e entrega em ordem de valor e de chegada, que decide os empates na tela. Os dois precisam continuar iguais.
3. **Primeira vez.** Montar 60 mil linhas leva de 10 a 15 s: fazer em segundo plano, com a tela funcionando como hoje até terminar.
4. **Espaço.** Cerca de 0,9 KB por linha: 60 mil = 54 MB; 1,36 milhão (teto de 24 meses) = 1,2 GB. Guardar só o período que a tela pede
   (até 90 dias) e deixar o Arquivo paginar pelo banco.
5. **Ficha.** Rota por processo com o que sai da linha: endereço, telefone, e-mail, sócios (com a regra de "mostrar sócios"), CNAE,
   capital, datas do CNJ, contatos e links. Quem usa o item inteiro hoje precisa ser conferido: agrupar por empresa, baixar a lista (.csv),
   pedido à área logada, contatos, busca geral (☰ e lupa).
6. **Teto de 20 mil** em `mudar_situacao` e `desfazer_situacao`, e de 5 mil na área logada: corta sem dizer que cortou (reproduzido: 25 mil
   marcados, 20 mil mudam). Lotes curtos na situação e no desfazer; aviso na tela onde o teto ficar.
7. **Voltar atrás.** Chave na configuração para montar como hoje, como na 0.7.56.

## 4. Como provar

- Lado a lado com a 0.7.59, no mesmo banco: mesma lista de processos, mesma ordem e mesmas contagens, em cada filtro, ordem e período.
- Um teste para cada jeito de mudar um processo (situação, valor, contato, CNPJ, área logada, CNJ, troca entre computadores, limpeza,
  critérios, virada do dia): a linha seguinte já vem certa.
- Volume com 60 mil no período e 1,4 milhão no banco: abrir em até 1,5 s; ficha em até 0,3 s; busca no Arquivo em até 1 s.

## 5. Fatias

(1) linha pronta e ficha ao clicar, na Lista e no Painel; (2) Arquivo por página e busca no banco; (3) tetos da situação e do desfazer.
Se for preciso dividir a versão, a 3 sai primeiro: é defeito e não depende das outras.
