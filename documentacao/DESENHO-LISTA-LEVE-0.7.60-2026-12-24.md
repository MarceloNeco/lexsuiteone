# Desenho da Lista leve, 0.7.60 (Arquitetura, 24/Dez/2026)

Responde ao pedido da Produto de 24/Dez (`documentacao/PROPOSTA-LISTA-LEVE-2026-12-24.md`), com o protótipo aprovado pelo dono (pergunta
80). **Só desenho: nenhum código foi escrito no programa.** Medições em banco FICTÍCIO, fora do repositório e já apagado (Linux, Python
3.13, SQLite 3.53; 59.840 e 600.000 processos de cerca de 5 KB, 60 % com ficha da Receita): valem as proporções, não os tempos de um
notebook com Windows. "Medido" = rodei; "lido" = está no arquivo e na linha; "conta" = aritmética; "hipótese" = sem prova.

## 0. As quatro respostas que a Produto pediu

| Pedido | Resposta |
|---|---|
| 1. Linha leve pronta com os filtros na tela; página no banco só no Arquivo? | **Sim.** No Arquivo, a página no banco é **por ordem de chegada** (os mais recentes primeiro), em blocos de 5 mil; filtros e ordens continuam na tela, sobre o que foi carregado, como hoje. Nenhum filtro é reescrito em SQL. |
| 2. Tabela, gatilhos e o que invalida a linha | Seções 2 e 3. Uma regra: **a linha depende só do que está gravado sobre aquele processo e da versão do programa**; o que depende do dia, dos critérios ou de outros processos é calculado a cada pedido. |
| 3. Contrato do `/dados` e da ficha | Seção 4. A linha é **o item de hoje sem os campos da ficha**, com os mesmos nomes; a tela não ganha formato novo para aprender. |
| 4. Os tetos de 20 mil e 5 mil saem na mesma versão? | **Sim, como primeira fatia, em envio próprio** (é defeito do que está publicado e não depende do resto). Se a Lista leve atrasar, a fatia dos tetos é publicada sozinha. Seção 6. |

Dois achados novos, além dos da proposta:

- **Reproduzido:** o Arquivo diz "Mostrando os 5.000 processos mais recentes" (`radar_modelo.html:2580`), mas manda os 5.000 de **maior
  valor** (`radar.py:348` ordena por valor antes do corte de `app.py:1334`). Com 59.840 processos: os 5 mil da tela vinham dos 22 dias do
  banco, o menor valor era R$ 274 mil, e do dia mais recente apareciam 225 de 2.720. **Pergunta 81, respondida pelo dono em 24/Dez
  ("Sim, pode."): o Arquivo abre com os mais recentes.**
- **Lido:** com "mínimo de ações" maior que 1, cada `/dados` abre de novo todos os processos da janela (`radar.py:337-342`); medido, só
  abrir os processos de 30 dias custa 2,4 s. O desenho resolve isso junto (seção 3.2).

## 1. O que foi medido

| O que | Hoje (0.7.59) | Com a linha pronta |
|---|---|---|
| Montar a Lista de 30 dias (48.960 itens) | 13,8 e 14,3 s; resposta de 97 MB | 0,29 a 0,36 s; resposta de 46 MB (ler, escolher, ordenar, marcas do dia, juntar) |
| Onde o tempo vai hoje | 12,7 s em `item_de_lead`, 2,4 s abrindo os processos, 1,0 s escrevendo o JSON | — |
| 7 dias e 1 dia | (Produto: 2,6 a 3,2 s em 7 dias) | 0,09 s e 0,07 s |
| Conferir se falta alguma linha no período (só índices) | — | 0,14 a 0,17 s em 30 dias |
| Montar e guardar as linhas pela primeira vez | — | 13,4 s para 48.960, em lotes de 200; gravação aberta por lote: metade 52 ms, pior 98 ms |
| Espaço | — | 1,4 KB por processo em disco (linha de 0,98 KB mais 0,2 KB de marca e índices): 81 MB para 59.840 |
| Mudar a situação de 1 e refazer a linha | — | menos de 5 ms cada |
| Mudar a situação de 20 mil de uma vez, com os gatilhos | 0,67 s | 0,80 s; refazer as linhas depois, cerca de 0,3 ms cada |
| Ficha de 1 processo (`itens_de`) | — | menos de 1 ms; 2 mil fichas, 0,32 s |
| Arquivo: 5 mil mais recentes, pelo índice, com 600 mil no banco | 17,4 s com 59.840 (monta tudo) | 0,01 s para achar os 5 mil; montar na hora 5 mil sem linha guardada, 0,8 s; 1 mil, 0,16 s |
| Busca no Arquivo, com 600 mil | 12 a 16 s com 60 mil (Produto) | 0,27 a 0,41 s numa tabela só de texto de busca (154 MB; montar o texto: 41 µs por processo, 25 s para 600 mil) |
| Mudar a situação de 25 mil | **20 mil mudam, 5 mil ficam, sem aviso** | em lotes de 500: 1,08 s, os 25 mil mudam; gravação por lote: metade 21 ms, pior 28 ms |

O que **não** foi medido: a tela de verdade (o ensaio da Produto deu 1,2 s com 54 MB), Windows, disco de notebook, antivírus.

## 2. A linha pronta

**Regra de ouro: a linha é uma projeção do item completo, feita por uma função só** (`linha_de(item)`). Não existe segunda montagem: o
programa monta o item como hoje (`radar.item_de_lead`) e a função escolhe os campos. A ficha é o mesmo item, inteiro.

**Tabela nova `linhas`** (só acréscimo; a 0.7.59 ignora):

| Coluna | Para quê |
|---|---|
| `processo` (chave) | A que processo a linha pertence |
| `versao` | Versão do programa que montou; diferente da atual = linha a refazer |
| `dia` | O dia do período, pela regra de hoje (`banco.sql_periodo`: data do Diário ou, sem ela, quando o programa leu); com índice |
| `tribunal`, `situacao`, `some` | Para escolher sem abrir a linha: tribunais marcados, arquivado, e `some` = 1 para o que a Lista nunca mostra (2º grau não trabalhado, o que não é do Diário) |
| `valor`, `visto` | A ordem em que o programa entrega hoje (valor, depois chegada), que decide os empates na tela |
| `quando` | `primeira_vez`, para a janela do "mínimo de ações" |
| `linha` | O texto JSON pronto, sem os campos do dia |
| `marca` | Os ingredientes das regras do dia, já normalizados (seção 3.2) |

**Campos da linha** (mapa campo a campo conferido no `radar_modelo.html`: é o que filtros, ordens, totais, Painel, cartão fechado, agrupar
por empresa, busca geral e seleção leem): `processo`, `id`, `tribunal`, `vara`, `frente`, `situacao`, `motivo`, `primeira_vez`, `visto_em`,
`hora`, `rodada`, `fonte_leitura`, `caderno_pendente`, `resumido`, `sinal`, `distribuida_em`, `diario_em`, `ajuizado`, `ajuizado_fonte`,
`empresas`, `setor`, `valor_causa`, `valor_fonte`, `contato`, `cnpj_a_conferir`, `cnpj_inferido`, `area`, `cnj.andamento` e, de `empresa`,
`cnpj`, `razao_social`, `nome_fantasia`, `porte_legivel`, `uf`, `municipio`. Fica **só na ficha**: endereço, telefone, e-mail, sócios, CNAE,
capital, Simples, `contatos`, o resto de `cnj`, `diario_hist`, `fontes`, `classe`, `rito`, `ajuizada_em`, "visto por", links.

**Quem monta e quando:**

1. **O `/dados`, sempre:** confere pelo índice se falta linha no período (0,15 s) e monta as que faltam antes de responder. A primeira
   abertura depois de atualizar leva o tempo de hoje, uma vez; as seguintes, o tempo novo.
2. **O processo da leitura, ao terminar** (depois do CNJ): monta as linhas que faltam do período que a tela usa. Assim a abertura da
   manhã já encontra pronto o que a leitura da noite trouxe, e também o que uma atualização invalidou.
3. Mais ninguém. Não há thread nova na tela.

**Como grava sem linha velha:** em lotes de **100** processos, cada lote numa gravação curta que **lê os processos, monta e grava dentro da
mesma gravação** (`BEGIN IMMEDIATE`). Enquanto o lote está aberto ninguém muda aqueles processos, então a linha não nasce velha. Medido
com lotes de 200: pior caso 98 ms; com 100 fica dentro do limite de 100 ms da 0.7.58 (conta). **Guardar é oportunista:** se o banco
estiver ocupado, o `/dados` monta na memória, responde certo e deixa para guardar depois. A resposta nunca depende de conseguir gravar.

**Espaço e limpeza:** só se guarda linha de processo com `dia` nos últimos 100 dias (o período máximo da tela é 90); a limpeza apaga as
mais velhas. Teto: 100 dias no ritmo da KR Law, cerca de 190 mil linhas, 270 MB (conta). O Arquivo antigo monta na hora e não guarda.

## 3. O que invalida a linha

### 3.1 Mudou algo gravado sobre o processo: o banco apaga a linha sozinho

Gatilhos no próprio banco, do mesmo jeito dos `estat_*` (`banco.py:224-236`), criados junto com a tabela:

| Tabela de origem | Gatilho | Cobre |
|---|---|---|
| `leads` | depois de **qualquer** `UPDATE`, de `DELETE` e de `INSERT` | situação, motivo, "visto por", valor digitado, CNJ, ficha da Receita, CNPJ inferido, resumir e apagar da limpeza, troca entre computadores, reclassificação |
| `contatos` | depois de `INSERT`, `UPDATE`, `DELETE` | contato novo, validado, descartado, copiado, desfeito |
| `area_logada` | depois de `INSERT`, `UPDATE`, `DELETE` | pedido feito, resposta lida, pedido desfeito |

Cada gatilho faz uma coisa só: `DELETE FROM linhas WHERE processo = …`. Três cuidados:

- **Qualquer coluna, sem lista.** O gatilho de `leads` não enumera colunas: coluna nova no futuro já nasce coberta. Custa refazer a
  linha em toda mudança (menos de 5 ms por processo), e esse é o preço certo.
- **`INSERT` também**, porque um `INSERT OR REPLACE` apaga sem disparar o gatilho de apagar. Hoje não há `REPLACE` nessas três tabelas
  (lido); um teste passa a proibir.
- **Nunca apagar a tabela `linhas` sem apagar antes os gatilhos:** gatilho apontando para tabela que não existe faz toda gravação em
  `leads` falhar. A volta de versão não apaga nada (a 0.7.59 convive com a tabela e os gatilhos).

`fontes` (CNJ e histórico do Diário) **não** precisa de gatilho: só a ficha usa, e a ficha é montada na hora.

### 3.2 O que muda sem mexer no processo: calculado a cada pedido, nunca guardado

| O quê | Depende de | Como |
|---|---|---|
| `novo`, `dias_novo` | o dia de hoje e "dias de processo novo" | `processo_novo` sobre a data de referência guardada na marca |
| `excluida`, `esconder_exc` | exclusões e mínimo de ações (por área) | `preferencias.aplicar`, a mesma função, lendo as chaves já normalizadas da marca |
| `gigante`, `esconder_gig` | teto de capital (por área) | capital e "é de grande grupo" guardados na marca; o teto entra na hora |
| quais processos entram | tribunais marcados; arquivado fora da Lista | colunas `tribunal` e `situacao` |
| sócios na ficha | "mostrar sócios" | na rota da ficha |
| mínimo de ações (conta por empresa na janela) | outros processos | soma as chaves de nome das marcas da janela, em vez de abrir todos os processos de novo |

A `marca` guarda: área, data de referência, capital, "grande grupo", CNPJ limpo, as chaves exatas dos nomes e da razão social, os CPFs
achados no nome e as chaves de nome para o mínimo de ações. **Atenção (lido):** a conta do mínimo usa os nomes como vieram do Diário
(`radar.py:341`) e a consulta usa os nomes limpos (`preferencias.py:544`); a marca guarda as duas, para o resultado ser o de hoje.

O servidor **cola** esses campos no fim de cada linha guardada (texto com texto, sem abrir o JSON): medido, 49 mil linhas em 0,3 s com tudo.
Virada do dia e mudança de critério não refazem linha nenhuma.

### 3.3 Mudou o programa

`versao` diferente da atual = linha a refazer (nomes, porte, sinal, setor, data de referência e links são regras do código). É o caminho
seguro: nenhuma lista para esquecer. Custo: depois de cada atualização, as linhas são refeitas uma vez, pela leitura da noite ou pela
primeira abertura. Trocar por um número próprio da regra da linha fica para depois, se a medida no Windows pedir.

## 4. Contratos

### 4.1 `GET /dados?dias=N` (Lista e Painel)

Tudo o que hoje vem fora de `itens` continua igual (parte fixa, `inicios`, `prefs`, `excluidas`, `dia`, `valor_minimo_area`…). Muda:

- `"formato": 2`.
- `itens`: uma linha por processo, **na mesma ordem de hoje** (valor, depois chegada), com os campos da seção 2 mais os da seção 3.2 e
  `"ficha": false`. Os nomes dos campos são os de hoje: filtros, ordens, totais, Painel, agrupar por empresa, busca geral, "Selecionar
  todos" e o recorte de período menor (`recortarPeriodo`) **não mudam**.
- `acoes_na_janela` sai da linha (a tela não lê; fica na ficha).
- Chave `radar.lista_leve` (ligada); desligada, o `/dados` responde como na 0.7.59 e a tela, vendo item sem `"ficha": false`, não pede ficha.

**Limite de 200 KB por resposta** (método, `05-desempenho.md:17`): é para resposta que passa pela internet. Aqui o pedido não sai do
computador. **Exceção declarada na folha**, com orçamento próprio: até 1 KB por processo na linha; abrir 30 dias com 60 mil em até 1,5 s
no computador de teste. Rever o caminho (página no banco para a Lista) se 30 dias passarem de 150 mil processos ou a abertura passar de 2 s.

### 4.2 `GET /ficha?processo=…` e `POST /fichas`

- `/ficha` devolve **o item completo de hoje** para um processo (mesma função, com sócios, área logada, fontes, `novo`, `excluida` como
  hoje) e `"ficha": true`. A tela junta no item que está na memória; abrir de novo não pede outra vez. Processo que não existe mais
  (limpeza): `{"ok": false, "motivo": "apagado"}`, e a tela tira o cartão. Limite: 0,3 s (medido: menos de 1 ms no servidor).
- `/fichas` recebe até **2.000** números e devolve os itens completos (medido: 0,32 s). Serve a **"Baixar a lista"**, que hoje lê telefone,
  e-mail, sócios e CNAE de todos os visíveis (`radar_modelo.html:6600-6612`): a tela pede em blocos, mostra o andamento ("Preparando a
  lista… 40 %") e monta o `.csv` com o código de hoje. 49 mil processos: cerca de 25 pedidos, 8 a 13 s (conta). Acima de 2.000 num pedido:
  recusa com mensagem, não corta.
- Depois de uma ação (situação, valor, contato), a tela continua corrigindo o item na memória, como hoje (`aplicarLocal`,
  `radar_modelo.html:4950`); o código que corrige precisa aceitar item sem os campos da ficha.

### 4.3 Arquivo: `GET /dados?visao=arquivo`

- **Sem busca:** os **5.000 mais recentes** pela ordem de chegada (`primeira_vez`, depois ordem de gravação), mais `arquivo_total` e
  `cursor`. **"Mostrar mais 5 mil"** manda o `cursor` e recebe o bloco seguinte, mais antigo. Processo que chega no meio não repete nem
  pula: o cursor é a posição do último recebido, não um número de página (medido: sem repetição; 0,01 s por bloco).
  Escrever a condição como `primeira_vez <= ? AND NOT (primeira_vez = ? AND rowid <= ?)`: com `OR` o mesmo bloco levou 0,7 s.
- **Com busca** (3 letras ou mais): procura em **todos**, numa tabela só de texto (`busca`: processo, quando, texto sem acento e em
  minúsculas com os mesmos seis campos de hoje, `app.py:1330-1332`), e devolve os **1.000** mais recentes dos achados, o total e o cursor.
- Linhas: as guardadas quando houver; as mais antigas são montadas na hora e não guardadas (medido: 5 mil em 0,8 s; 1 mil em 0,16 s).
- Filtros e ordens do Arquivo continuam na tela, sobre o que foi carregado; o aviso passa a dizer a verdade: "Mostrando os N mais
  recentes de M. Os filtros valem para os que estão na tela." O total do Arquivo sai da contagem que já existe (`contagem`, `app.py:817`).
- **Tabela `busca`:** vale para todos os processos, então é preenchida aos poucos pelo processo da leitura (lotes de 500; 41 µs por
  processo, cerca de 1 minuto para 1,4 milhão) e mantida do mesmo jeito das linhas (os gatilhos de `leads` apagam o texto; quem lê refaz
  o que falta). **Enquanto não estiver completa, a busca usa o caminho de hoje** (a tela não mostra resultado pela metade). Espaço: 270
  bytes por processo, cerca de 380 MB em 1,4 milhão (conta).
- A busca do Arquivo não olha nome fantasia nem tribunal, e a da Lista olha (`radar_modelo.html:4464`). **Fica como está nesta versão**,
  para a prova lado a lado valer; igualar é item separado.

## 5. Orçamento (o que a folha confere)

| O que | Limite | Base |
|---|---|---|
| Abrir a Lista, 30 dias, 60 mil no período e 1,4 milhão no banco | 1,5 s na tela | servidor 0,3 a 0,5 s medido; tela 1,2 s no ensaio da Produto |
| Trocar para 7 dias ou 1 dia | 0,5 s | 0,09 s medido no servidor |
| Ficha | 0,3 s | menos de 1 ms medido |
| Arquivo: abrir e "Mostrar mais" | 1,5 s | 0,01 s mais até 0,8 s de linhas montadas na hora |
| Busca no Arquivo, 1,4 milhão | 1,5 s | 0,3 a 0,4 s medido com 600 mil; cerca de 0,9 s em 1,4 milhão (conta) |
| Gravação aberta mais longa (montar linhas, situação em lote) | 100 ms | 52 ms (lote de 200), 28 ms (situação, lote de 500) |
| Linha | até 1 KB em média | 0,98 KB no banco fictício |
| Primeira abertura depois de atualizar | o tempo de hoje, uma vez | 13,4 s medido para 49 mil |

A meta da Produto de 1 s para a busca no Arquivo fica em 1,5 s com o banco no teto de 24 meses; com 600 mil cabe em 1 s.

## 6. Tetos: nenhum teto corta calado

Regra: **ou o programa faz tudo (em lotes curtos), ou recusa dizendo o número. Nunca faz uma parte em silêncio.**

| Onde | Hoje (lido) | Desenho |
|---|---|---|
| `banco.mudar_situacao` (`banco.py:707`) | corta em 20.000 | Sem corte: lotes de 500, uma gravação curta por lote; um registro só em `acoes`, com o total real. Resposta: `quantos`, `pedidos`, `antes`. Se parar no meio, o que mudou fica, a resposta diz "N de M" e o Desfazer cobre os N. Acima de 200.000 num pedido: recusa com mensagem. |
| `banco.desfazer_situacao` (`banco.py:728`) | corta em 20.000 | O mesmo: lotes de 500, sem corte, resposta com o total |
| Pedido à área logada (`app.py:1911`) | corta em 5.000; cada pedido leva de 25 a 50 (`app.py:3111`) | O teto fica (um pedido é uma sessão do PJe), mas a resposta traz `cortados` e a tela avisa: "Você marcou M; entram na conta os 5.000 primeiros." |
| `todos_leads(processos=…)`, `contatos_de`, `desfazer_copia` (`banco.py:1281`, `:971`, `:951`) | cortam em 5.000 | São funções de apoio: perdem o corte (já trabalham em blocos de 500). Quem limita é a rota, com mensagem. |
| `/migrar-situacoes` (`app.py:1777`) | corta em 20.000 | Não mexer: é a migração única de quem vinha de antes da 0.7.14. Declarar na folha. |

Depois de uma mudança em massa, as linhas daqueles processos são refeitas na abertura seguinte (cerca de 0,3 ms cada: 25 mil, uns 7 s,
uma vez). Se a medida no Windows incomodar, o próprio pedido da situação pode refazer as linhas ao terminar; não entra agora.

## 7. Fatias, na ordem

| Fatia | O que | Depende de |
|---|---|---|
| 1 | Tetos (seção 6), com o teste que hoje falha (25 mil marcados, 20 mil mudam) | Nada. Pode ser publicada sozinha. |
| 2 | Linha pronta, gatilhos, `/dados` formato 2, `/ficha`, `/fichas` e "Baixar a lista" em blocos, na Lista e no Painel | — |
| 3 | Arquivo por blocos de chegada e tabela `busca` | Fatia 2 (pergunta 81 respondida: mais recentes) |

## 8. Como provar (testes antes do código)

1. **Lado a lado, campo a campo:** no mesmo banco, para todo processo, `linha_de(item de hoje)` mais os campos do dia é igual ao que o
   `/dados` novo manda, na mesma ordem; em 1, 7, 30 e 90 dias e em cada cenário de critério (exclusão por nome, por CNPJ e por CPF, mínimo
   de ações com janela, teto de capital, esconder excluídas, esconder jurídico próprio, dias de processo novo, tribunal desmarcado, 2º grau,
   arquivado, processo sem data). Como os filtros são o mesmo JavaScript sobre os mesmos campos, campo igual dá filtro igual.
2. **A tela não lê campo que a linha não tem:** no teste de tela (`robo/testes/tela/fluxos.js`), os itens leves vão embrulhados num
   vigia que acusa a leitura de campo ausente antes de a ficha chegar; o teste passa por todos os filtros, "Mais filtros", as 9 ordens com
   "Depois por", Painel, agrupar por empresa, busca geral, "Selecionar todos". Hoje não há teste de ordem (levantamento): entra.
3. **Um teste por jeito de mudar um processo:** situação (um e em massa), desfazer, valor digitado, data, UF, contato (incluir, validar,
   descartar, copiar, desfazer cópia), CNPJ confirmado, área logada (pedir, responder, desfazer), CNJ, histórico do Diário, troca entre
   computadores, resumir e apagar da limpeza, reclassificar. Depois de cada um, o `/dados` seguinte é igual ao do caminho antigo.
4. **Sem mexer no processo:** virada do dia, cada critério, tribunal marcado e desmarcado: nenhuma linha refeita e resposta certa.
5. **Atualização:** linha com `versao` antiga é refeita; nunca é mostrada.
6. **Gatilhos:** existe o de `INSERT`, `UPDATE` e `DELETE` nas três tabelas; nenhum `REPLACE` nelas no código; apagar um processo apaga
   a linha e o texto de busca.
7. **Dois processos de verdade:** leitura gravando e `/dados` montando linhas ao mesmo tempo: nenhuma recusa, nenhuma linha velha, pior
   espera abaixo de 300 ms (os limites da 0.7.58).
8. **Banco ocupado:** o `/dados` responde certo sem conseguir guardar.
9. **Arquivo:** blocos sem repetir nem pular com processo chegando no meio; busca igual à de hoje (mesmos achados) num banco de exemplo;
   busca com a tabela incompleta usa o caminho antigo.
10. **Tetos:** 25 mil mudam e desfazem; parada no meio responde "N de M"; mais de 5 mil na área logada avisa.
11. **Volume** (`robo/testes/volume_0760.py`, 60 mil no período e 1,4 milhão no banco): os limites da seção 5.
12. **Chave desligada:** tudo como na 0.7.59.

## 9. O que não entra e como voltar

- Não entra: filtros ou ordens em SQL; página no banco para a Lista; mudar o que a busca do Arquivo procura; WAL; separação de arquivos.
- Volta sem versão nova: `radar.lista_leve` desligada. Volta de versão: a 0.7.59 abre o mesmo banco; as tabelas `linhas` e `busca` e os
  gatilhos ficam, sem efeito no que ela mostra.
- **Para o RootifyONE, o ArchONE e o EaglePlanONE:** nenhuma integração nova e nada novo sai do computador. ArchONE: padrões "a linha é
  projeção do item, por uma função só", "o que depende do dia ou do critério não se guarda", "nenhum teto corta calado". EaglePlanONE: o
  item "desempenho do RADAR" fecha com a 0.7.60. Para a conversa do método: o limite de 200 KB por resposta precisa de uma regra para
  programa instalado (tempo e memória, não bytes na rede).

## 10. O que não sei

- O tempo na tela de verdade e no Windows (o ensaio da Produto, 1,2 s, é em Linux e no melhor caso).
- Quanta memória o navegador usa com 90 dias no ritmo de São Paulo (cerca de 160 MB de resposta, conta).
- Se montar as linhas no fim da leitura da noite alonga a leitura de modo que incomode (conta: 3 mil processos novos, 1 s; depois de uma
  atualização, 60 mil, 15 a 20 s).
