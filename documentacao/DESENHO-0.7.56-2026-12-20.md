# Desenho curto da 0.7.56: navegar durante a leitura e banco que não fica lento (Arquitetura, 20/Dez/2026)

Para o "pode" do dono. Responde ao pedido "Produto → Arquitetura (20/Dez)" e às propostas 3, 6 e 7 do diagnóstico de 20/Dez.
Base: `ANAMNESE-RADAR-2026-12.md` (medições na seção 4). Quem implementa é a Produto; este documento não tem código.
App instalado e em beta: **uma fatia por versão, sem perda de dado, sem parar o escritório**.

## 1. O que muda em relação ao pedido

O pedido listava sete itens para a 0.7.56. A medição mudou a ordem e o tamanho da fatia:

| Item pedido | O que a medição mostrou | Onde fica |
|---|---|---|
| "Ler o Diário agora" em processo separado, "se ainda pesar" | É a causa principal da navegação lenta: 14,7 s em vez de 0,09 s numa Lista de 1 dia | **0.7.56, primeiro** |
| Índices `leads(data)`, `leads(primeira_vez)`, `execucoes(tipo, quando)` | 7 dias: de 146–438 ms para 47 ms; criar leva 0,15 s (60 mil) a 1,1 s (600 mil) | **0.7.56** |
| Índice `contatos(processo)` | Já existe (o da regra `UNIQUE (processo, canal, valor)`) | **não criar** |
| Filtro direto por `data` | Só funciona junto com o índice; tem de dar o mesmo resultado de hoje | **0.7.56** |
| Tirar do `/dados` o que não depende do período | Contagem em `leads` 63–446 ms, Agendador do Windows e varredura de pasta em todo pedido | **0.7.56** |
| WAL com `synchronous=NORMAL` e cópia por `con.backup()` | Ganho real, mas o menor; é a única mudança que troca o jeito de o banco gravar | **0.7.57, versão própria** |
| Gravação em lotes | Vale com o WAL; antes disso, o que precisa sair é a gravação em aberto durante pedidos à internet (defeito) | defeito na **0.7.56**; lotes na 0.7.57 |
| Lista que traz só os dias que faltam | 33 ms no banco, mas a resposta continua com dezenas de MB | **0.7.58**, com a Lista leve |

Recomendação: **0.7.56 = A, B, C e D abaixo** (nada muda no jeito de gravar o banco); **0.7.57 = WAL, lotes, cópia e volta de
versão**; **0.7.58 = Lista leve**. Se o dono preferir tudo na 0.7.56, a seção 6 já traz o desenho do WAL; o risco sobe de baixo
para médio e a volta fica mais difícil de atribuir se algo der errado.

## 2. As quatro partes da 0.7.56

### A. "Ler o Diário agora" em processo separado
- **Hoje**: `POST /rodar` → thread `radar` dentro do processo da tela (`app.py:497-551`).
- **Proposta**: o botão inicia o mesmo comando da leitura agendada (`lexsuite_robo.py radar`, `cmd_radar`), como processo filho sem
  janela e com prioridade abaixo do normal. A tela já sabe acompanhar leitura em outro processo: andamento por `saida/leitura.json`,
  parada por `saida/parar.json`, e `leitura_em_outro_processo` (`app.py:330-345`). O botão "Interromper" continua igual.
- **O que precisa ficar igual** (hoje só o caminho da thread faz, `app.py:507-544`): origem "botão" e os dias escolhidos no pedido;
  planilha depois (`planilha_depois`); aviso no canto da tela; diagnóstico "é do CNJ ou é daqui" com o antivírus e o link; consulta
  "a SolverONE também vê"; registro de erro; leitura do horário perdido com a tela aberta (`app.py:2245`). O resultado final passa a
  vir de `leitura.json`, com os mesmos campos que `estado.terminar` grava hoje.
- **Volta automática**: se o processo filho não começar a escrever `leitura.json` em 5 s, ou terminar sem resultado (antivírus), a
  tela faz a leitura como hoje, na thread, e registra o sinal `processo_morto` (já existe desde a 0.7.47). Chave
  `radar.leitura_em_processo` (ligada por padrão) para o suporte desligar sem versão nova.
- **Fora desta versão**: fechar a tela com a leitura andando (continua recusando, `app.py:819-825`); estatísticas dos meses anteriores
  pela tela (continuam em thread; ficam para a fila da 0.7.57 ou 0.7.58).

### B. Nenhuma gravação em aberto durante pedido à internet
- **Hoje**: no histórico do Diário, `marcar_fonte` e `gravar_no_lead` com `commit=False` atravessam até 120 pedidos e confirmam uma vez
  no fim (`radar.py:1183-1208`); antes do 1º lote do CNJ também fica gravação pendente (`radar.py:1126-1131`). Enquanto isso, qualquer
  gravação da tela espera até 30 s e falha.
- **Proposta**: confirmar antes de cada pedido à internet (por processo no histórico; por lote no CNJ, como já é depois do 1º lote).
  Regra para o código novo e para a revisão: **entre abrir uma gravação e confirmar não pode haver pedido de rede nem espera**.
- Tela: quando uma gravação da pessoa não entrar em 5 s, a mensagem diz "A leitura está gravando; tente de novo em instantes", em
  vez do erro técnico. Sem perda: nada é gravado pela metade.

### C. Índices e filtro direto por data
- **Índices** (criados na abertura, uma vez, com `CREATE INDEX IF NOT EXISTS`): `leads(data)`, `leads(primeira_vez)`,
  `execucoes(tipo, quando)`. Só acréscimo; nenhuma linha muda; versão do esquema passa a 756. Desfazer: `DROP INDEX` dos três.
- **Filtro**: hoje `CASE … substr(data,1,10) … ELSE substr(primeira_vez,1,10) END >= ?` (`banco.py:751-756`). Proposta com o mesmo
  resultado e usando índice: a união de (1) `data >= ?` nas linhas com `data` no formato e (2) `primeira_vez >= ?` nas linhas com
  `data` vazia ou fora do formato. A ordenação por `primeira_vez` fica, agora só sobre as linhas do período.
- **Contatos só do período**: `radar.py:288` deixa de ler todos os contatos; usa `contatos_de` com uma consulta por lote de 500
  processos (hoje `contatos_de` faz uma consulta por processo, `banco.py:567-573`).
- **`execucoes`**: as leituras por tipo passam a usar o índice (`monitor.py:458-463` lê 6.000 linhas por caderno; `app.py:649`).
- **Arquivo paginado no banco** (proposta 7 do diagnóstico): fica para a 0.7.58, junto com a Lista leve; nesta versão o Arquivo só
  ganha o índice.

### D. `/dados` só com o que depende do período
- **Hoje** (`app.py:603-695`): a cada troca de período refaz armazenamento (contagem em `leads`, `os.walk` de `saida/`, cópias,
  disco), sazonalidade (3 varreduras de `estatisticas_diarias`), tentativas, catálogo de tribunais, licença, consulta ao Agendador
  do Windows (`schtasks`, até 30 s), antivírus.
- **Proposta**: `/dados` devolve só processos, contatos, área logada e fontes do período. O resto vai para um pedido à parte
  (nome a escolher pela Produto, por exemplo `/painel-fixo`), pedido **em paralelo** ao abrir, guardado 5 minutos no servidor e no
  navegador, refeito ao fim de cada leitura, de cada limpeza e ao salvar a Configuração. A consulta ao Agendador sai do caminho
  da tela: uma vez ao abrir e depois só quando a Configuração é salva.
- O contrato de hoje fica: os mesmos campos chegam à tela, só por dois pedidos em vez de um. A tela junta os dois antes de desenhar.
- **Medir no escritório**: cada `/dados` grava no registro técnico o tempo de montagem e o tamanho da resposta (só números), para a
  0.7.58 ser desenhada com dado real.

## 3. Desempenho desde o desenho

**Volume** (fonte: contagem da nuvem, só números; tela de Armazenamento de 15/Nov):

| Tabela | Hoje | Em 3 anos (KR Law, mesmo ritmo) | O que faz crescer |
|---|---|---|---|
| `leads` | cerca de 60 mil, 4 KB cada | 1,36 milhão (teto de 24 meses), cerca de 2 GB | 2.720 processos novos por dia útil |
| `execucoes` | milhares | até 50 mil (teto de 365 dias) | leituras × tribunais |
| `estatisticas_diarias` | 4 mil | 140 mil (sem teto, de propósito) | dias × varas × faixas |
| `contatos` | centenas | milhares | trabalho do escritório |
| `cnpj` | dezenas de milhares | sem teto hoje (proposta P10 da anamnese) | empresas novas |

**Como cada tela busca** (depois da 0.7.56): ao abrir, 2 pedidos em paralelo (`/dados` do período e o pedido fixo); trocar de
período dentro de 5 minutos, nenhum pedido; fora disso, 1 pedido. Nenhum pedido em série. Durante a leitura, `/estado` a cada 2 s
(arquivo pequeno). Exceção declarada: a resposta do `/dados` ainda passa de 200 KB (1,5 KB por processo) até a 0.7.58.

**Índice que atende cada filtro**: período da Lista e do Painel → `leads(data)` e `leads(primeira_vez)`; contatos do período →
índice da regra `UNIQUE` de `contatos`; última limpeza, última leitura, tentativas, "a conferir" → `execucoes(tipo, quando)`; caderno
lido → chave `cadernos(tribunal, data)`.

**Orçamento de tempo (vira critério de aceite; medido no computador de teste do dono, Windows, com 600 mil e com 1,4 milhão)**:

| O quê | Limite | Hoje (medido em Linux, só para comparar) |
|---|---|---|
| Consulta do período no banco, 7 dias (19 mil processos) | até 300 ms | 146 ms (60 mil) e 438 ms (600 mil) |
| `/dados` de 1 dia, montagem no servidor | até 1 s | 0,4 s (60 mil); não medido com 600 mil |
| Lista de 1 dia **com a leitura rodando** | até 2 vezes o tempo sem leitura | 160 vezes (14,7 s × 0,09 s) |
| Marcar situação durante a leitura | até 500 ms, sem falha | falha depois de 30 s no trecho do histórico |
| Pedido fixo (o que não depende do período) | até 1 s na 1ª vez; 0 nas seguintes por 5 min | refeito em todo `/dados` |
| Criar os índices na 1ª abertura | até 5 s com 1,4 milhão, com aviso "Preparando o banco…" | 1,1 s com 600 mil |
| Totais diários ao fim da leitura | até 2 s com 1,4 milhão | 1,6 s com 600 mil (varre a tabela; a 0.7.57 recalcula só os dias lidos) |

**Teste de volume**: gerador de processos fictícios (marcados como fictícios, fora do pacote) para 600 mil e 1,4 milhão, com
`execucoes`, contatos e estatísticas na proporção da tabela acima; os tempos entram na folha `documentacao/dod/0.7.56.md`. Sem os
números, a versão não é "pronta para publicar".

## 4. Sem perda de dado e com volta

- A 0.7.56 **não muda nenhuma linha** do banco: cria três índices e muda quem lê e quando confirma.
- Volta para a 0.7.55: o banco com índices a mais abre normalmente na versão anterior (índice é ignorado por quem não usa).
- Cada parte tem chave em `config.radar` (ligada por padrão): `leitura_em_processo`, `filtro_por_data`, `dados_em_dois_pedidos`.
- Antes da 1ª abertura na 0.7.56, cópia do banco como nas migrações anteriores (`_copia_antes`, `banco.py:155-170`).

## 5. Rede de proteção (antes de qualquer mudança, em commit próprio)

Os testes 1 a 4, 6 e 7 da seção 6 da anamnese: foto da Lista, foto da leitura, leitura e tela juntas, queda no meio, volume, chave
de desligar. Mais um para a parte A: o resultado final da leitura pelo botão (campos de `leitura.json` e da faixa) é o mesmo pelo
processo e pela thread.

## 6. Para a 0.7.57 (desenho adiantado; só entra com outro "pode")

- **WAL**: `PRAGMA journal_mode=WAL` uma vez (fica gravado no arquivo); `synchronous=NORMAL` na conexão da leitura e `FULL` nas
  gravações da pessoa (situação, contato, anotação, Configuração), definidos a cada conexão em `Banco.__init__`. Passam a existir
  `lexsuite.db-wal` e `lexsuite.db-shm` ao lado do banco.
- **Só em disco local**: se a pasta do programa estiver em rede ou em pasta sincronizada (Drive, OneDrive), o programa **não liga o
  WAL** e avisa no registro técnico.
- **Cópia**: toda cópia do banco passa a ser `con.backup()` (medido: a cópia de arquivo em WAL perde a última gravação;
  `backup()` traz e passa na verificação de integridade). Vale para `_copia_antes` e para a cópia antes de atualizar (P12).
- **Lotes**: até 200 processos ou 2 s por confirmação, nunca com pedido de rede no meio. Queda no meio perde no máximo um lote; o
  caderno só é marcado como lido no fim, então a releitura refaz.
- **Fim de leitura mais leve**: totais diários só dos dias lidos; compactação (`VACUUM`) fora do horário de uso e nunca na thread de
  um pedido da tela (`/limpar`, `app.py:1067-1075`, faz isso hoje); `PRAGMA wal_checkpoint(TRUNCATE)` ao fim de cada leitura.
- **Volta**: a 0.7.56 abre banco em WAL sem mudança; para sair do WAL basta `PRAGMA journal_mode=DELETE` (testado).
- **Medido**: com 1 confirmação por processo, 76 processos por segundo hoje e 191 em WAL; compactação durante o uso faz a tela
  esperar 0,9 s hoje e 0,1 s em WAL; a conexão só de leitura da tela (`app.py:437`) funciona em WAL.

## 7. Definição de pronto (o que a folha da 0.7.56 vai conferir)

Manual: "Ler o Diário agora" e "o programa continua livre durante a leitura"; mensagem nova de gravação ocupada. AssistONE: ajuda do
Painel e da Lista, se citarem a leitura. Novidades: 3 a 4 linhas formais. Termos: sem mudança (nada novo sai do computador; o
registro de tempo e tamanho do `/dados` é registro técnico sem conteúdo, coberto pela seção 6.2 (c)). E-mails: sem mudança.
RootifyONE, ArchONE, EaglePlanONE: nada muda (sem integração nova; o item do roadmap "desempenho do RADAR" avança). Qualidade:
testes da seção 5 e os números da seção 3.

## 8. O que precisava do "pode" do dono (dado em 20/Dez: "Pode, três versões"; os três itens aprovados)

1. A ordem em três versões (0.7.56 sem mexer no modo de gravar; 0.7.57 WAL; 0.7.58 Lista leve), ou tudo na 0.7.56.
2. O botão "Ler o Diário agora" passar a abrir um processo à parte (com a volta automática para o jeito de hoje).
3. Os três índices no banco do escritório (só acréscimo).
