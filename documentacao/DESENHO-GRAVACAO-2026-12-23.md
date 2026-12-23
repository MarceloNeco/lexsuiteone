# Desenho da versão da gravação (Arquitetura, 23/Dez/2026)

Substitui a seção 6 de `documentacao/DESENHO-0.7.56-2026-12-20.md`. Pela decisão 74 do dono (23/Dez), esta é a **0.7.58** (a 0.7.57 são os
ajustes de tela do diagnóstico de 23/Dez; a Lista leve passa a 0.7.59). **Só desenho: nada foi mudado.** Medições em
`documentacao/ANAMNESE-RADAR-COMPLEMENTO-2026-12-23.md` (banco fictício, Linux, Python 3.13.18, SQLite 3.53.1: valem as proporções).
Dona da implementação: Produto (`robo/`). **Pergunta 76 respondida pelo dono em 23/Dez: sem WAL por enquanto, com o compromisso da
solução definitiva (seção 6).** Prompt da Produto: `documentacao/PROMPT-PRODUTO-2026-12-23.md`.

## 0. Em uma página

Em 20/Dez o plano era: WAL, lotes, cópia por `backup()` e volta de versão. Medindo, o que resolve a espera da tela é **como o lote é
montado**, não o WAL; e o WAL, no SQLite que o programa traz, tem um defeito raro de corrupção já corrigido em versão mais nova.

**Recomendação: a 0.7.58 entra sem ligar o WAL.**

| Parte | Entra na 0.7.58 | Por quê |
|---|---|---|
| A | Lotes montados na memória e gravados de uma vez | Medido: a tela deixa de esperar a leitura (pior espera 5 ms) |
| B | Cópia do banco por `backup()`, conferida, e só quando a versão muda dado | A cópia de arquivo pode sair inconsistente; resposta ao limite 1 |
| C | Totais só dos dias lidos, com dia "fechado" pela limpeza | Resposta ao limite 3; corrige o defeito C1 (total do dia caindo de 10 para 2) |
| D | Contagem do Armazenamento fora do `/dados` | Resposta ao limite 2, sem quarto índice |
| E | Compactação só fora do horário, com disco conferido | Hoje ela para a tela e pode faltar disco |
| F | WAL **preparado e desligado**, atrás de chave e da conferência da versão do SQLite | Liga-se depois, sem versão nova, quando as quatro condições da seção 6 valerem |

## 1. Por que não ligar o WAL agora

- **Fonte** (sqlite.org/wal.html, seção 11, lida em 23/Dez): o "WAL-reset bug" pode corromper o banco quando duas conexões, em
  processos ou threads diferentes, gravam ou conferem (checkpoint) no mesmo instante. Existe da versão 3.7.0 à 3.51.2; corrigido na
  3.51.3 (13/03/2026), com correção também na 3.44.6 e na 3.50.7. A própria página diz que é improvável e que os desenvolvedores
  não conseguiram reproduzi-lo sem forçar.
- **O RADAR é exatamente esse caso**: a tela e a leitura são dois processos gravando no mesmo banco desde a 0.7.56.
- **Versão no cliente**: o instalador baixa o Python 3.13.9 (`robo/INSTALAR-PYTHON.bat:11`). O registro de mudanças do Python 3.13
  cita o SQLite 3.45.3 e o 3.50.4 nos instaladores do Windows; as duas estão na faixa do defeito. **Hipótese** até alguém ler
  `sqlite3.sqlite_version` num computador com o programa (a consulta da pergunta 78 mostra; a proposta P4 passa a registrar).
- **O ganho que sobra para o WAL é pequeno** (medido):

| O que | Modo de hoje | WAL | Observação |
|---|---|---|---|
| Tela gravando durante a leitura, com lote na memória | pior espera 5 ms | pior espera 7 ms | Empate |
| Tela lendo durante a leitura | sem espera | sem espera | Empate |
| Cópia por `backup()` com a leitura gravando | a leitura para pelo tempo da cópia (0,84 s em 636 MB) | a leitura não para (0,02 s) | Só importa se a cópia rodar durante uma leitura; a parte B a põe fora |
| Compactação | para tudo enquanto roda | não para a leitura da tela, mas escreve o banco inteiro no arquivo `-wal` (2.956 MB para um banco de 2.905 MB) | A parte E a tira do horário de uso |
| Ritmo de gravação, 1 processo por confirmação | 796 por segundo | 14.812 por segundo | Com lote de 200 o modo de hoje já faz 26.700 por segundo |

- **O que o WAL custa**: dois arquivos a mais (`-wal`, `-shm`) que não podem ser separados do banco (fonte: perde-se o que foi
  confirmado); não funciona em pasta de rede; quem copiar só o `lexsuite.db` à mão leva um banco incompleto; a compactação pede três
  vezes o tamanho do banco em disco.

Num programa sem cópia do banco fora do computador do cliente, um risco raro de corrupção pesa mais que um ganho pequeno.

## 2. Parte A: lotes montados na memória

**Como é hoje (lido):** cada processo novo é gravado e confirmado sozinho (`radar.py:535`, `banco.py:316`). Entre um e outro
acontecem a consulta à Receita e o resto do trabalho.

**Medido:**

| Jeito | Gravação aberta | Tela tentando gravar durante 8 s |
|---|---|---|
| Lote de 200 com a gravação aberta enquanto o lote é montado (1 s por lote) | 1,1 s, sem intervalo | 2 tentativas; esperou 5,0 s e **foi recusada**; igual com WAL |
| Lote de 200 montado na memória e gravado de uma vez | 7 ms (hoje), 14 ms (WAL) | 154 gravações; mediana 2 ms, pior 5 ms; nenhuma recusada |

**Regra (vale para toda a leitura):** entre abrir uma gravação e confirmar só existe gravação. Nada de pedido à internet, espera,
leitura de arquivo ou cálculo demorado com a gravação aberta. É a regra da parte B da 0.7.56 levada ao lote.

**Desenho:**

1. A leitura junta os processos prontos numa lista na memória. Grava a lista quando ela chega a **200 processos** ou quando o
   primeiro da lista espera há **2 s**, o que vier antes; e sempre antes de terminar, de ser interrompida ou de mudar de etapa.
2. Uma função só no banco grava a lista inteira numa gravação curta (`guardar_leads(lista)`), com o mesmo efeito de chamar
   `guardar_lead` para cada um: mesma regra de "já existe", mesmas colunas.
3. Os 2 s mantêm a proposta 5 da Produto ("N processos novos. Mostrar") funcionando: a tela vê os processos chegarem.
4. Queda no meio: perde-se no máximo um lote que estava só na memória. O Diário não foi marcado como lido, então a leitura
   seguinte o refaz e a gravação não duplica (já é assim: `INSERT OR IGNORE`). **Medido** (matar o processo no meio de um lote):
   ficaram 1.400 processos, múltiplo exato de 200, banco íntegro.
5. A etapa do CNJ já confirma por pedido (`radar.py:1167, 1191`); não muda aqui.

**Risco:** baixo. O que muda é a ordem de confirmar, não o que é gravado. Chave em `config.radar` (`lote_na_memoria`, ligada) para o
suporte voltar ao jeito de hoje sem versão nova.

## 3. Parte B: cópia do banco por `backup()` e a regra das migrações (limite 1)

**Limite 1 da Produto:** com 1,4 milhão de processos, a primeira abertura da 0.7.56 levou 6,3 s (2,7 s da cópia de antes e 3,5 s dos
três índices; limite 5 s), em Linux.

**Como é hoje (lido):** `banco._copia_antes` (`banco.py:175-193`) copia o arquivo do banco com `shutil.copyfile`, sem conferir, uma
vez por versão que migra; as cópias nunca são apagadas. É o único ponto do programa que copia o banco (os outros copiam planilhas).

**Regra nova das migrações:**

| Tipo de mudança | Exemplo | Cópia antes? | Volta |
|---|---|---|---|
| Só acréscimo | índice, tabela nova, coluna nova vazia | **Não** | A versão anterior ignora o que foi acrescentado |
| Muda ou apaga dado | reclassificar, preencher coluna, apagar linha | **Sim**, por `backup()`, conferida | Repor a cópia (P6 do complemento) |

**Resposta ao limite 1:**

- **Na 0.7.56** (ainda não publicada e voltando à Produto pelos bloqueios): os três índices são só acréscimo, então a cópia de
  antes **sai**. A primeira abertura cai para os 3,5 s dos índices (dentro do limite) e o caminho do bloqueio B4 (disco cheio na
  cópia) deixa de existir. É a proposta da Produto de 21/Dez; a Arquitetura concorda.
- **Na 0.7.58**: não há migração de dado; a primeira abertura não copia nada nem cria índice.

**Quando houver cópia (versões futuras que mudem dado), o desenho é:**

1. Só com nenhuma leitura andando (`leitura_em_outro_processo`) e com disco livre de pelo menos o tamanho do banco mais 10 %;
   sem isso, a versão **não migra**, avisa e segue no esquema antigo (nunca "segue sem cópia").
2. `con.backup()` de uma vez (todas as páginas num passo). **Fonte** (sqlite.org/backup.html): em passos pequenos, outra conexão
   gravando faz a cópia recomeçar e ela pode nunca terminar; num passo só, a cópia é um retrato inteiro.
3. Conferência rápida da cópia (`PRAGMA quick_check`) antes de dar o nome final (o `.tmp` e a troca de nome continuam).
   **Medido:** cópia de 636 MB em 0,75 s e conferência em 0,36 s.
4. Aviso "Preparando o banco…" na tela enquanto durar (estava no desenho da 0.7.56 e não foi feito; está nos médios da Operação).
   Esse tempo não conta no orçamento de "abrir a tela": acontece uma vez, com aviso.
5. Retenção: no máximo as 2 cópias mais novas; as de mais de 90 dias saem depois de o banco atual passar na conferência rápida.

**Hipótese a medir no Windows:** o tempo da cópia de um banco de vários GB num notebook com antivírus (aqui, 636 MB em 0,75 s, com
o arquivo já na memória do sistema; no disco de um notebook a ordem de grandeza é outra).

## 4. Parte C: totais só dos dias lidos, com dia fechado (limite 3 e defeito C1)

**Limite 3 da Produto:** os totais do fim da leitura levaram 2,6 s com 1,4 milhão (limite 2 s). **Medido aqui:** 1,33 s com 694 mil.

**Como é hoje (lido):** ao fim de cada leitura, `atualizar_estatisticas` (`banco.py:622-635`, chamada em `radar.py:575`) lê **todos**
os processos guardados, agrupa e regrava todos os dias que ainda têm algum processo.

**Defeito (reproduzido):** depois que a limpeza apaga os processos não trabalhados de um dia antigo (`banco.py:728-764`), o
recálculo seguinte regrava o dia só com os que sobraram. Dia com 10 processos, 2 deles trabalhados: total guardado 10; depois da
limpeza, 10; depois da leitura seguinte, **2**. O texto da função diz que os dias "ficam como estavam"; isso só vale para o dia em
que não sobrou nenhum processo. A mesma lógica está nos totais por mês (`banco.py:637-657`, **lido**, não reproduzido).

**Desenho:**

1. A leitura passa a recalcular só os pares **dia e tribunal dos Diários que ela leu** (a lista `lidos` que já existe em
   `radar.executar`), usando o índice da data criado na 0.7.56.
2. Mudança fora da leitura que altera a conta de um dia (o CNJ tira um processo da Lista, `radar.py:1176-1181`; alguém muda o
   critério) marca o dia como "a recalcular" e a leitura seguinte o inclui. Sem isso, o total ficaria desatualizado.
3. **Dia fechado:** quando a limpeza apaga processos de um par dia e tribunal, ela registra o par numa tabela pequena
   (`estatisticas_fechadas`, só acréscimo). Par fechado **nunca mais é recalculado**, por nenhum caminho. O mesmo para o mês nos
   totais por mês.
4. Recalcular tudo continua existindo, como comando do suporte, e respeita os pares fechados.

**Ganho (conta, não medido):** 7 dias lidos são cerca de 19 mil processos de 1,4 milhão: o trabalho cai para perto de 1/70.
**Risco:** esquecer um caminho que muda a conta do dia (item 2); por isso o teste compara, num banco de exemplo, o resultado do
recálculo parcial com o do recálculo completo depois de cada tipo de mudança.

## 5. Parte D: contagem do Armazenamento fora do `/dados` (limite 2); parte E: compactação

**Limite 2 da Produto:** a parte fixa do `/dados`, na primeira vez, levou 1,6 s com 1,4 milhão (limite 1 s); 1,2 s são da contagem de
`espaco()` (`banco.py:673-680`), que percorre a tabela inteira. **Medido aqui:** 0,79 s com 694 mil; o tamanho do arquivo sozinho
custa 0,04 ms.

**Resposta: sem quarto índice.** Um índice a mais custaria disco e tempo em **toda** gravação para acelerar um número que só
aparece na seção Armazenamento das Configurações (a tela usa `espaco.acoes` em um lugar).

1. `tamanho()` separado de `espaco()`: quem só quer os bytes (`banco.py:737, 762`; `radar.py:588`; a parte fixa, `app.py:1795`)
   para de contar a tabela.
2. A contagem (ações, com detalhe, desde, até) sai da parte fixa e vira um pedido próprio, feito quando a pessoa abre a seção
   Armazenamento; fica guardada e é refeita quando uma leitura ou uma limpeza termina.
3. Não precisa de "pode" do dono: nenhuma mudança no banco.

**Parte E, compactação (`VACUUM`).** Hoje roda dentro da limpeza, ao fim da leitura (`banco.py:760, 766-768`), e na limpeza
pedida pela tela. **Fonte** (sqlite.org/lang_vacuum.html): pede em disco livre até duas vezes o tamanho do banco. **Medido:**
banco de 4,4 GB compactado para 2,9 GB em 14,5 s (Linux). Desenho: só na leitura agendada (fora do horário de uso) ou a pedido
explícito; antes, conferir disco livre de duas vezes o banco e, sem isso, pular com aviso; nunca dentro de um pedido da tela (a
tela pede, o processo à parte faz, e a tela acompanha como acompanha a leitura).

## 6. Parte F: o WAL fica preparado e desligado

Chave `config.radar.wal` (desligada). O programa só liga o WAL quando **todas** valem, conferidas ao abrir:

1. `sqlite3.sqlite_version_info` é 3.51.3 ou mais nova (ou 3.44.6, ou 3.50.7 em diante na série 3.50);
2. a pasta do banco é disco local (não é rede nem pasta sincronizada; proposta P9 do complemento);
3. a versão publicada **anterior** já copia o banco por `backup()` (para a volta de versão nunca copiar arquivo com `-wal` pendente);
4. foi medido no computador de teste do dono, com antivírus.

Com o WAL ligado, valem (todas medidas ou de fonte): `synchronous=NORMAL` na leitura e `FULL` nas gravações da pessoa (fonte: em
`NORMAL` uma queda de energia pode desfazer a última confirmação, sem corromper); `wal_checkpoint(TRUNCATE)` ao fim de cada leitura e
ao fechar o programa (medido: o `-wal` fica do tamanho do pico até isso); nenhuma leitura da tela com cursor aberto (medido: `-wal`
de 4,6 a 6,4 MB numa leitura de 16.000 processos, e 73,6 MB com um cursor esquecido aberto); compactação só com três vezes o
banco em disco livre. Ligar e desligar custam 1 ms num banco de 4,1 GB (medido; não reescreve o arquivo); desligar é
`PRAGMA journal_mode=DELETE`, com todas as outras conexões fechadas.

**Compromisso com o dono (23/Dez: "sem WAL por enquanto, com o compromisso da solução ótima").** O defeito não é do RADAR e não
se conserta no RADAR: conserta-se trazendo um SQLite mais novo, que vem dentro do Python. **Fonte** (conferida em 23/Dez): o
Python 3.15 para Windows já traz o SQLite 3.53 (registro de mudanças do 3.15), e os pacotes embutidos 3.15.0 a 3.15.2 existem no
python.org; o 3.13 e o 3.14 pararam no 3.50.4. Caminho:

1. A bateria inteira roda também no Python 3.15 (sem trocar nada no cliente).
2. Passando, o instalador novo traz o 3.15; quem já tem o programa continua no 3.13 até reinstalar (a atualização troca o programa,
   não o Python).
3. O WAL liga sozinho só onde as quatro condições valem; onde não valem, o programa segue no modo de hoje, com os lotes.
4. A Arquitetura reavalia a cada versão e traz ao dono a medida do computador de teste antes de ligar.

**A espera que o dono viu** (buscar novembro e dezembro levou mais de 10 minutos) não vem do WAL: o tempo é o de baixar os Diários,
e a lentidão da tela vinha de a busca rodar dentro do programa da tela. A 0.7.56 (publicada em 23/Dez) tirou a leitura do Diário de
dentro da tela; a 0.7.57 (pronta, esperando o "publica") faz o mesmo com "Buscar estatísticas"; a 0.7.58 traz os lotes.

## 7. Orçamento de desempenho (o que a folha da versão confere)

Com 1,4 milhão de processos guardados (o volume de 3 anos da KR Law; mais de 10 vezes o de hoje):

| O que | Limite | Esperado |
|---|---|---|
| Gravação aberta mais longa durante a leitura | 100 ms | 7 a 14 ms (medido com 150 mil) |
| Espera da tela para gravar (situação, anotação) durante a leitura | pior caso 300 ms, nenhuma recusa | 5 ms (medido) |
| Primeira abertura da versão | 1 s | sem migração |
| Parte fixa do `/dados`, primeira vez | 1 s | sem a contagem: cerca de 0,4 s (conta sobre o 1,6 s da Produto) |
| Totais do fim da leitura (7 dias lidos) | 2 s | frações de segundo (conta) |
| Gravar 16.000 processos novos, só o tempo de banco | 5 s | menos de 1 s (medido: 26.700 por segundo em lote) |
| Queda no meio | perde no máximo 200 processos ou 2 s; zero depois da leitura seguinte | medido |

Medido pelo `robo/testes/volume_0756.py` estendido (600 mil e 1,4 milhão) e, no Windows, no computador de teste do dono.

## 8. Testes antes do código

Em commit próprio, falhando antes e passando depois:

1. Tela grava enquanto a leitura grava em lote, em dois processos de verdade: nenhuma recusa, pior espera abaixo de 300 ms.
2. Lote: mesmo conteúdo do banco que gravando um a um (foto antes e depois, com processo repetido no mesmo lote).
3. Matar o processo no meio do lote e em cada etapa: banco íntegro, nada pela metade, a leitura seguinte completa.
4. Total do dia depois da limpeza: 10 continua 10 (hoje dá 2). O mesmo por mês.
5. Recálculo parcial igual ao completo depois de: leitura, CNJ tirando da Lista, mudança de critério, limpeza.
6. `/dados` não chama a contagem da tabela (conferido pelo plano da consulta, não pelo texto do código).
7. Cópia por `backup()` com outro processo gravando: cópia íntegra e com as linhas confirmadas até o início dela.
8. Migração sem disco: a versão não migra, avisa e o programa abre (o caso do bloqueio B4).
9. Compactação recusada com disco curto; e nunca chamada dentro de um pedido da tela.
10. Com a chave do WAL ligada num SQLite antigo: o programa **não** liga e registra o motivo.

## 9. O que não entra e como voltar

- Não entra: WAL ligado; mudança no que é gravado ou no formato do banco, além da tabela pequena dos dias fechados; a fila do CNJ
  (pergunta 77, aprovada em 23/Dez: é a segunda fatia da 0.7.58, em envio próprio e com chave para desligar; se não ficar firme, sai na
  versão seguinte); a Lista leve (0.7.59).
- Volta de versão: a 0.7.57 abre o banco da 0.7.58 sem mudança (a tabela nova é ignorada). As chaves `lote_na_memoria` e a dos
  totais parciais voltam ao comportamento antigo sem versão nova.

## 10. Para o RootifyONE, o ArchONE e o EaglePlanONE

Nenhuma integração nova e nada novo sai do computador. ArchONE: padrões "lote montado na memória, gravação curta", "migração de
acréscimo sem cópia; de mudança com cópia conferida", "total histórico fechado não se recalcula", "dependência embutida conferida
contra defeito conhecido antes de ligar um recurso". EaglePlanONE: o item "desempenho do RADAR" passa a 0.7.56 (processo à parte),
0.7.58 (gravação) e 0.7.59 (Lista leve).
