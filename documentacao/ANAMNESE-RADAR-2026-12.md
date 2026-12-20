# Anamnese do RADAR JUDICIAL (Arquitetura, 20/Dez/2026)

Pedido do dono (20/Dez): anamnese completa do programa instalado no escritório, com a 0.7.54 em uso na KR Law e a 0.7.55 pronta
para publicar. Método `metodo-projeto-solverone` 0.8, ponto de partida B (projeto que já existe): retrato de hoje sem julgar,
diagnóstico, propostas numeradas e rede de proteção antes de mexer. **Nada foi mudado no programa nem em banco nenhum.**

Como foi feito: três leitores (subagentes) levantaram o retrato com arquivo e linha; a Arquitetura conferiu os pontos críticos no
código (`banco.py`, `radar.py`, `monitor.py`, `app.py`) e **mediu** num banco fictício, fora do repositório, com a classe `Banco`
de verdade (60 mil e 600 mil processos fictícios, 4 KB por processo como no banco real). As medições são de um servidor Linux:
servem para comparar "hoje × proposta", não como tempo do Windows do escritório. Fato separado de proposta; hipótese marcada.
Complementa `DIAGNOSTICO-RADAR-2026-12-20.md` (Produto); onde os dois divergem, está dito.

## 0. Os três achados mais graves (com medição)

| # | Achado | Prova | O que o diagnóstico de 20/Dez dizia |
|---|---|---|---|
| G1 | **"Ler o Diário agora" roda dentro do mesmo programa da tela** (`app.py:497-551`, thread). Enquanto a leitura processa um caderno, **cada linha** que a tela lê do banco custa cerca de 5 ms a mais. | Lista de 1 dia (2.720 processos): 0,09 s sem leitura, **14,7 s** com a leitura como thread, 0,09 s com a leitura em outro processo. Lista de 7 dias: 0,29 s, **107 s**, 0,29 s. | Atribuía a lentidão ao banco sem WAL. **O WAL não resolve isto**; resolve a leitura em processo separado (como a agendada já é). |
| G2 | **A leitura deixa uma gravação em aberto durante minutos** no trecho "Histórico do Diário" (`radar.py:1183-1208`: até 120 pedidos à internet com `commit=False` e um `commit` só no fim; também antes do 1º lote do CNJ, `radar.py:1126-1131`). Nesse intervalo, marcar situação, salvar contato ou valor **espera até 30 s e falha** ("database is locked"). | Reproduzido: com a gravação em aberto, a Lista lê normal (88 ms), mas `mudar_situacao` não grava. Igual em WAL (só um grava por vez em qualquer modo). | Não aparecia. |
| G3 | **A tela recebe o período inteiro, não o que mostra.** `/dados` devolve todos os processos do período (até 90 dias) com 1,5 KB cada; a Lista mostra 10. | Com o volume da KR Law (2.720 processos novos por dia, 3 tribunais; contagem da nuvem, só números): 1 dia = 8,6 MB; 7 dias = 25,7 MB e 1,3 s só no servidor; 15 dias = 51,4 MB e 3,0 s; 30 dias = 94,5 MB e 5,7 s. O limite da plataforma é 200 KB por resposta e tela em menos de 1 s. | Dizia "7 → 15 dias pede tudo de novo"; o tamanho não estava medido. |

Outros achados (seção 3): índice de `contatos(processo)` pedido já existe; cada `/dados` chama o Agendador do Windows e varre a
pasta `saida/`; a tabela `cnpj` (com nomes de sócios) nunca é limpa; a cópia do banco é por cópia de arquivo; não há teste de
volume nem de leitura e tela ao mesmo tempo; não existe "voltar à versão anterior" no programa.

## 1. Retrato de hoje (fica como está; fatos com fonte)

### 1.1 Fontes
- **DJEN, caderno do dia** (`djen.py:107-157`): 2 pedidos por tribunal e dia (ficha e ZIP), 1 s entre pedidos, ZIP até 2 GB, 600 s. "Só a
  partir das 3h" e "não publicado" tratados (`djen.py:113-123`); bloqueio fora do Brasil (`rede.py:120-123`).
- **DJEN, consulta pública** (`djen.py:242-336`): 100 por página, teto de 10.000 por filtro e então por vara, 15 s, para depois de 3
  tempos esgotados. Só entra quando o caderno do dia dá erro 5xx, a sonda responde e a SolverONE não vê a consulta fora
  (`monitor.py:230-245, 338-390`). Quando o caderno volta, a conferência troca a fonte (`banco.py:903-925`).
- **DataJud (CNJ)** (`datajud.py:351-374`, via `radar.completar_fontes`, `radar.py:1105-1179`): lotes de 40, 30 s, até 240 s por leitura,
  para em 429 ou sem chave. A chave pública é lida da página do CNJ (`datajud.py:54-76`). Guarda só o resumo (ajuizamento, classe,
  assuntos, órgão, marcos); sem partes.
- **Receita** (`cnpj.py:14-91`): BrasilAPI e depois minhareceita; 1,2 s, 3 tentativas; cache de 30 dias na tabela `cnpj` (razão, porte,
  endereço, telefone, e-mail e até 8 sócios com nome e qualificação).
- **Área logada**: o programa não acessa; gera o pedido e lê a resposta colada ou em arquivo (`contatos.py:418-564`).
- **SolverONE** (`conta.py`): licença, registro de erro, retorno só com quantidades, chamados, estado do CNJ, amostras de formato
  mascaradas (`amostras.py`). Nenhum outro endereço externo.

### 1.2 Leitura
- **Botão**: `POST /rodar` → `Servidor.rodar` → **thread** `radar.executar` no processo da tela (`app.py:497-551`).
- **Agendada**: tarefa do Windows → `pythonw lexsuite_robo.py radar --agendado` → **processo próprio**, prioridade 7 da tarefa, limite
  de 4 h (`agendar.py:171-201`, `lexsuite_robo.py:494-539`). A tela acompanha por `saida/leitura.json` e pede parada por `parar.json`.
- **Dias**: até 10 dias úteis, do mais novo; pendentes voltam (`monitor.py:287-323`). **Lido**: versão do caderno igual à guardada; só
  marca no fim e se não foi interrompida (`monitor.py:348-355, 490-496`). **A conferir** (0.7.55): vazio ou abaixo de 20 % da mediana
  dos últimos 10, até 3 vezes (`monitor.py:451-469`); reconferência única dos dias sem processo (`banco.py:852-875`).
- **Gravação**: 1 `INSERT` + 1 `commit` por processo (`banco.py:296-306`); 1 `commit` por consulta à Receita, por caderno, por tribunal;
  fontes públicas em lotes de 40; histórico do Diário com um `commit` só no fim (G2).
- **Fim de cada leitura** (`radar.py:573-595`): refaz os totais diários (varre `leads` inteira), limpeza automática (resumir aos 6
  meses, apagar não trabalhados aos 24), `VACUUM` quando apagou algo ou resumiu 500 ou mais, planilha regravada inteira.

### 1.3 Banco (SQLite, `C:\LexSuiteONE\lexsuite.db`, disco local)
- Uma conexão nova por pedido da tela e por leitura (`bd.Banco(...)`, 40 lugares em `app.py`); espera de 30 s (`banco.py:73`). Modo de
  gravação padrão do SQLite (sem WAL), `synchronous` padrão. Versão do esquema em `PRAGMA user_version` (714, 718, 719).
- **22 tabelas** (`banco.py:74-119`, mais 3 da troca e 3 das amostras). As que crescem: `leads` (1 linha por processo, JSON em `dados`),
  `cnpj` (1 por empresa), `execucoes` (registro de tudo: tentativa, caderno_lido, saúde, planilha…; apagada com 365 dias),
  `estatisticas_diarias` (nunca apagada), `acoes` (auditoria; nunca apagada), `publicacoes` (monitor de OAB).
- **Nenhum índice criado pelo programa.** Existem só os das chaves: `leads(processo)`, `cadernos(tribunal, data)` e o da regra
  `UNIQUE (processo, canal, valor)` de `contatos`, que **já atende a busca por processo** (plano medido:
  `SEARCH contatos USING INDEX sqlite_autoindex_contatos_1 (processo=?)`).
- Filtro do período: expressão `CASE … substr(data,1,10) … ELSE substr(primeira_vez,1,10)` (`banco.py:751-756`), que impede índice;
  ordena por `primeira_vez` (plano medido: `SCAN leads` + ordenação temporária).
- Limpeza: resumir (`banco.py:651-675`), apagar não trabalhados e guardar o número por 12 meses (`banco.py:697-733`); `VACUUM`
  (`banco.py:735-737`). Cópia do banco: só antes de migração, por cópia de arquivo (`banco.py:155-170`).

### 1.4 Planilha e troca entre computadores
- Uma planilha por frente, 10 abas, limite de 60.000 linhas, aviso em 80 %; **regravada inteira** a cada leitura, de forma atômica
  (`planilha.py:170-295`). Só os tribunais escolhidos; aba Radar 30 dias; Arquivo 90 dias.
- Troca: cada computador grava arquivos próprios (gzip/JSON) na pasta `_RADAR (não mexer)`; nunca reescreve; situação trabalhada
  vence "Visto"; entre trabalhadas vale a mais recente; contatos somam; trava de 120 s para gravar a planilha (`troca.py`).

### 1.5 Tela e servidor local
- Servidor em `127.0.0.1`, portas 8765 a 8775, uma thread por pedido; confere `Host`, e nos `POST` o cabeçalho `X-LexSuite` e a
  origem (`app.py:580-592, 812`). 13 rotas `GET` e dezenas de `POST`.
- **`/dados`** (`app.py:603-695`) monta, a cada pedido: os processos do período (depende do período) e, **sem depender do período**:
  todos os contatos (`radar.py:288`), área logada, fontes, totais de 90 dias, armazenamento (contagem em `leads`, `os.walk` da pasta
  `saida/`, cópias, disco, planilhas), sazonalidade (3 varreduras de `estatisticas_diarias`), tentativas (300), catálogo de
  tribunais, licença, **consulta ao Agendador do Windows** (`schtasks`, síncrona, até 30 s; `agendar.py:211-219`) e o antivírus.
- Cache no navegador: 5 minutos por período; período menor é recortado do maior; qualquer gravação zera (`radar_modelo.html:2932-3051`).
- Filtros, busca, totais e gráficos do Painel são calculados no navegador sobre a lista inteira (`radar_modelo.html:4285, 6090, 6352`).
- Consultas regulares da tela: `/estado` a cada 10 s (2 s durante a leitura), `/troca/estado` a cada 120 s (grava na pasta do
  escritório), licença e versão a cada 5 min.

### 1.6 Estatísticas e sazonalidade
- Vêm dos cadernos antigos do DJEN (`historico.py:121-189`), não do DataJud. Fila por dia e tribunal no banco; recusa durante a leitura
  (`app.py:1094`); à noite, depois da leitura agendada, entre 18h e 7h, por até 3 h (`lexsuite_robo.py:521-537`).
- Totais diários refeitos a cada leitura a partir de `leads` (`banco.py:591-603`).

### 1.7 Atualização assinada
- Assinatura Ed25519 sobre "versão + SHA-256", lista fechada de arquivos, máximo de 500 arquivos e 50 MB; não toca `config.json`,
  `lexsuite.db`, `python/`, `saida/` (`atualizar.py:24-167`). O arquivo anterior fica em `_anterior/v<versão>/`.
- **Não existe função que volte à versão anterior**: é cópia manual. Falha no meio da cópia não é revertida.

### 1.8 Segurança e LGPD
- Sai do computador: licença (código, instalação, versão), cadastro da pessoa (nome, e-mail, documento), chamados, registro de erro
  (caminhos e e-mails trocados), quantidades por situação, amostras mascaradas. Nada de processo, empresa ou contato.
- Fica no computador: `leads`, `contatos` (inclusive de sócio), `area_logada`, `cnpj` com sócios, planilha (aba Contatos; "Sobre" com
  o nome do computador e a pasta do programa). Nenhum segredo no `config.json`; senhas de e-mail e Telegram só por variável de ambiente.
- Servidor local sem token de sessão: a proteção é `Host` local, cabeçalho próprio e origem.

### 1.9 Testes
- 33 arquivos, cerca de 695 testes; testes de tela em `robo/testes/tela/` (`rodar_tudo.sh`). Bem cobertos: troca, planilha,
  armazenamento, conta, assinatura, amostras.
- **Sem teste**: volume (nenhum com banco grande), leitura gravando com tela lendo e gravando, `banco.compactar`, `atualizar.procurar`,
  `pauta.py`, e-mails de aviso (`avisar.py`), queda no meio da leitura, volta de versão.

## 2. Volume: hoje e em 3 anos (fato e conta)

| O quê | Hoje (KR Law, contagem da nuvem e da tela de Armazenamento) | Em 3 anos, mesmo ritmo | O que faz crescer |
|---|---|---|---|
| Processos novos por dia | cerca de 2.720 (3 tribunais; 62.555 em 23 dias de Diário) | o mesmo; com 24 tribunais, perto de 10 mil | tribunais escolhidos |
| `leads` | cerca de 60 mil; 4 KB por processo (146 MB para 36 mil em 15/Nov) | **1,36 milhão** de linhas (teto dos 24 meses: 500 dias úteis × 2.720); 340 mil com detalhe e 1 milhão resumidos; cerca de 2 GB | leitura diária; a limpeza segura o teto |
| `cnpj` | 1 linha por empresa consultada | sem teto (nunca é limpa) | empresas novas |
| `estatisticas_diarias` | cerca de 190 linhas por dia (4.328 em 23 dias, medido) | cerca de 140 mil (nunca apagada, de propósito) | dias × varas × faixas |
| `execucoes` | dezenas por leitura | teto de 365 dias: de 7 mil a 50 mil | leituras e tribunais |

Consequência: o teste de volume combinado ("600 mil, 10 vezes o real") cobre menos que os 3 anos da própria KR Law. Proposta P9.

## 3. Diagnóstico

### 3.1 O que está em mais de um lugar
- Limite de 60.000 linhas: `preferencias.py:28, 52` e `armazenamento.py:105, 118, 332, 367`. Prazos 6 e 24 meses: `radar.py:205`, `banco.py:697`,
  texto fixo em `armazenamento.py:380` e `app.py:881`. Janelas de 90, 30 e 30 dias: `preferencias.py:28`, `armazenamento.py:24, 62`, `troca.py:33`.
- TRT2 e TRT15 como padrão: `radar.py:273, 425, 908`, `troca.py:117`, `config.py:19`; `monitor.py:515` usa só TRT2. Nomes dos TRTs em
  `tribunais.py:30-55` e `monitor.py:619-626`, com textos diferentes.
- Regra "lista de distribuição": `djen.py:201, 355`, `radar.py:50`, `monitor.py:119`. "Cumprimento não é ação nova": `djen.py:177` e
  `datajud.py:282-285`, com alcances diferentes. Ano mínimo: `radar.py:477`, `historico.py:93-95`, `pauta.py:62`.
- "3 falhas seguidas": `monitor.py:322`, `radar.py:1136`, `historico.py:176`, `djen.py:262`. Classificação de falha de rede: `causas.py:47, 133`,
  `rede.py:124`, `historico.py:116`.
- Filtro de CPF: `troca.py:37`, `diagnostico.py:28`, `amostras.py:82-96`. E-mail de suporte: `preferencias.py:60` e `conta.py:47`.
- Endereço da consulta pública: `djen.py:26-27` e `rede.py:177`. Porta: `config.py:11` e `app.py:21`.
- Leitura da última execução: `radar.py:379-396` e `app.py:433`. O final da leitura pelo botão (`app.py:507-544`) e o da agendada
  (`lexsuite_robo.py:494-539`) repetem a mesma sequência com diferenças.

### 3.2 O que está escondido no código (o escritório não vê nem muda)
- Limites de leitura: 10 dias úteis (`monitor.py:287`), 240 s de CNJ por leitura (`radar.py:1105`), 120 pedidos de histórico (`radar.py:1084`),
  esperas de 30 min a 24 h, 20 % da mediana e 3 vezes para "a conferir" (`monitor.py:451-452`).
- Regras de negócio: grandes grupos por nome (`radar.py:31-37`), porte por faturamento (`radar.py:98-102`), data de corte do critério
  (`radar.py:478`), códigos de movimento e classe do CNJ (`datajud.py:30-47, 265-312`), palavras de ato e urgência (`monitor.py:118-141`).
- Tela: 10 por página, teto de 5.000 no Arquivo, período de 1 a 90 dias, cache de 5 min.
- Segurança de disco: 5 GB, 10 % e 1 GB (`armazenamento.py:26`); 6 cópias guardadas; compactar acima de 1 GB (`radar.py:586`).
Nada disso é defeito hoje; fica registrado porque o método pede catálogo para o que o usuário precise mudar. Proposta P11.

### 3.3 Telas que buscam demais
- `/dados` (lista): período inteiro, 1,5 KB por processo (G3). `/dados` (arquivo): monta o banco inteiro, filtra em Python e corta em
  5.000 (`app.py:617-621`). `/contatos/preparar` monta 90 dias para tirar alguns itens (`app.py:1381`). Todos os contatos em todo `/dados`.
- Em todo `/dados`, coisas que não dependem do período: Agendador do Windows, `os.walk` de `saida/`, contagem em `leads` duas vezes
  (`app.py:624, 630`), sazonalidade, catálogo de tribunais. Medido: contagem em `leads` 63 ms com 60 mil e 446 ms com 600 mil.
- `monitor.caderno_suspeito` (0.7.55) lê 3.000 + 3.000 registros de `execucoes` por caderno (`monitor.py:458-463`): 4 ms hoje, sem índice.
- A troca varre todos os processos e contatos a cada exportação (`troca.py:120-147`), a cada 120 s pela tela.

### 3.4 Dado de pessoa sem prazo claro
- Tabela `cnpj`: sócios (nome e qualificação) ficam para sempre, mesmo depois de o processo ser apagado aos 24 meses. O cache "vale
  30 dias" para reconsultar, mas a linha nunca sai. `acoes` (auditoria com o e-mail de quem fez) também não tem prazo.
- Planilha, aba "Sobre": nome do computador e pasta do programa, numa pasta compartilhada do escritório.

### 3.5 Riscos de segurança (passagem rápida; a varredura completa é do GuardiONE)
- Servidor local sem token: qualquer programa do próprio computador que mande o cabeçalho certo consegue usar as rotas. Risco baixo
  (exige já estar no computador), registrado.
- Atualização: falha no meio da cópia não é revertida e não há volta automática.

### 3.6 O que não tem teste
Ver 1.9. Os dois que mais pesam para a 0.7.56: volume e concorrência.

## 4. Medições (banco fictício; "hoje" = código da 0.7.55 sem mudar nada)

| Medida | 60 mil processos (251 MB) | 600 mil (1,6 GB) |
|---|---|---|
| Lista de 7 dias, consulta de hoje (`todos_leads`) | 302 ms (146 ms só o banco) | 584 ms (438 ms só o banco) |
| Mesma consulta com índice em `data` e filtro direto | 47 ms no banco | 47 ms no banco |
| Só os dias que faltam (de 7 para 15) | 33 ms | 32 ms |
| Lista de 1 dia, hoje × com índice | 70 ms × 6 ms | 413 ms × 6 ms |
| Totais diários ao fim de cada leitura (`atualizar_estatisticas`) | 233 ms | 1.598 ms |
| Contagem para o Armazenamento (`espaco`, em todo `/dados`) | 63 ms | 446 ms |
| Criar os 3 índices (uma vez, na atualização) | 0,15 s; +4 MB | 1,1 s; +38 MB |
| Página inteira (`montar_radar`), 7 dias | 1,3 s; 25,7 MB | não medido |
| Leitura gravando 1 `commit` por processo × em WAL | 76 × 191 processos por segundo | não medido |
| Compactação durante o uso: quanto a tela espera | 0,9 s hoje × 0,1 s em WAL | não medido |
| Cópia com o banco em WAL: copiar o arquivo × `con.backup()` | a cópia de arquivo **perde** a última gravação; `backup()` traz e passa na verificação | — |
| Banco em WAL aberto só para leitura (`mode=ro`, `app.py:437`) | funciona | — |
| Voltar do WAL para o modo antigo | funciona (`PRAGMA journal_mode=DELETE`) | — |

Leitura dos números: no banco, o que mais pesa hoje é varrer `leads` inteira a cada período (resolve com índice); na tela, o que mais
pesa é a leitura na mesma thread (G1) e o tamanho da resposta (G3). O ganho do WAL existe, mas é o menor dos três.

## 5. Propostas (o dono escolhe)

| # | Como é hoje | O que proponho | Ganho | Risco | Recomendação |
|---|---|---|---|---|---|
| P1 | "Ler o Diário agora" é thread da tela (G1) | O botão dispara o mesmo processo da leitura agendada, com prioridade baixa; se o processo não subir em 5 s (antivírus), volta a ler como hoje e avisa | Navegar durante a leitura sem esperar (de minutos para o tempo normal) | Médio-baixo: o antivírus pode estranhar; por isso a volta automática | **Sim, na 0.7.56, em primeiro lugar** |
| P2 | Gravação em aberto durante pedidos à internet (G2) | Nunca atravessar um pedido à internet com gravação pendente: gravar e confirmar por processo ou por lote curto | Fim do "database is locked" ao marcar situação durante a leitura | Baixo | **Sim, na 0.7.56** |
| P3 | Sem índice; filtro por expressão | Índices `leads(data)`, `leads(primeira_vez)`, `execucoes(tipo, quando)`; filtro direto por `data` com o mesmo resultado de hoje | 7 dias: de 146–438 ms para 47 ms; não piora com o tempo | Baixo; índice é só acréscimo e sai com `DROP INDEX` | **Sim, na 0.7.56.** O índice `contatos(processo)` **não é preciso**: já existe |
| P4 | Tudo num `/dados` só | O que não depende do período sai para um pedido à parte, guardado por 5 minutos (armazenamento, Drive, tamanho, sazonalidade, agendador, antivírus, catálogo) | Troca de período sem refazer o que não mudou | Baixo; mexe em servidor e tela | **Sim, na 0.7.56** |
| P5 | Modo antigo de gravação; cópia por arquivo | WAL com `synchronous=NORMAL` na leitura e `FULL` nas gravações da pessoa; cópia por `con.backup()`; compactação fora do horário | Leitura e tela não se bloqueiam nem na confirmação nem na compactação; gravação 2,5 vezes mais rápida | Médio: passam a existir 3 arquivos; pasta em rede não pode; antivírus | **Sim, numa versão própria (0.7.57)**, depois de P1 a P4 medidos no escritório |
| P6 | Um `commit` por processo | Lotes curtos (até 200 processos ou 2 s), sempre sem pedido à internet no meio | Menos escrita em disco | Baixo; queda no meio perde no máximo um lote, que a releitura refaz | **Sim, junto com P5** |
| P7 | 7 → 15 dias pede os 15 inteiros | Pedir só os dias que faltam e juntar ao que está na tela | 33 ms no banco em vez de 300–600 | Baixo-médio (regra de junção na tela) | Sim, **depois** de P8, ou sozinho se P8 atrasar |
| P8 | A tela recebe o período inteiro (G3) | Linha leve para Lista e Painel (o que os filtros e os totais usam) e a ficha completa sob demanda; ou totais calculados no servidor | Resposta de dezenas de MB para centenas de KB | Médio: mexe em muita tela; precisa de protótipo e ficha | **Sim, versão própria (0.7.58), com medição antes** |
| P9 | Teste de volume previsto: 600 mil | Dois volumes: 600 mil (10 vezes hoje) e 1,4 milhão (3 anos da KR Law), com os tempos na folha da versão | Prova do orçamento de tempo | Nenhum | **Sim, já na 0.7.56** |
| P10 | `cnpj` (com sócios) e `acoes` sem prazo | `cnpj`: apagar a linha de empresa sem nenhum processo guardado há 12 meses; `acoes`: decidir prazo | LGPD e tamanho | Baixo; a empresa é reconsultada se voltar | Sim, com a limpeza, em versão posterior; **decisão do dono** |
| P11 | Regras e limites espalhados e repetidos (3.1 e 3.2) | Um lugar só para limites e listas (catálogo), uma fatia por tema | Menos defeito por mudança pela metade | Baixo, mas trabalhoso | Aos poucos, sem versão dedicada |
| P12 | Sem volta de versão; cópia do banco só em migração | Cópia do banco por `backup()` antes de toda atualização; botão "Voltar à versão anterior" lendo `_anterior/` | Rede de segurança de verdade para o beta | Baixo | **Sim, com P5** |
| P13 | Fim da leitura do botão e da agendada repetidos | Com P1 passa a existir um caminho só | Menos diferença entre as duas leituras | Baixo | Vem com P1 |

Propostas 1, 2 e 5 do diagnóstico de 20/Dez já estão na 0.7.55; a 4 (fila das estatísticas) e a 8 (AssistONE) continuam valendo e
ficam depois destas.

## 6. Rede de proteção antes de mexer (testes que fotografam o comportamento de hoje)

1. **Foto da Lista**: para 1, 7, 15, 30 e 90 dias, o conjunto e a ordem de processos de hoje, incluindo processo com `data` vazia ou
   fora do formato (hoje vale a data em que foi lido). Tem de ficar idêntico com o filtro novo.
2. **Foto da leitura**: um caderno fictício lido pelo caminho de hoje e pelo novo gera as mesmas linhas em `leads`, `cadernos`,
   `cadernos_pendentes` e `execucoes`.
3. **Leitura e tela juntas**: leitura em processo próprio gravando, tela lendo a Lista e marcando situação; nenhuma falha de
   gravação; tempos dentro do orçamento do desenho.
4. **Queda no meio**: processo da leitura encerrado à força; banco íntegro (`PRAGMA integrity_check`), caderno não marcado como lido,
   releitura completa sem duplicar.
5. **Volta**: a 0.7.55 abre o banco deixado pela versão nova (índices a mais; e, quando houver WAL, banco em WAL) e funciona.
6. **Volume**: 600 mil e 1,4 milhão fictícios; tempos medidos e colados na folha `documentacao/dod/<versão>.md`.
7. **Uma parte por vez**: cada proposta entra atrás de uma chave em `config.radar` (ligada por padrão), para desligar pelo suporte sem
   versão nova; a parte velha fica ao lado até a nova provar que faz o mesmo.

## 7. Ordem recomendada

1. **0.7.55**: publicar como está (defeitos e datas).
2. **0.7.56**: P1 (leitura do botão em processo separado), P2 (gravação em aberto), P3 (índices e filtro), P4 (`/dados` enxuto), P9
   (teste de volume). Não muda o modo de gravar. Desenho: `DESENHO-0.7.56-2026-12-20.md`.
3. **0.7.57**: P5 (WAL), P6 (lotes), P12 (cópia por `backup()` e volta de versão).
4. **0.7.58**: P8 (Lista leve), com protótipo e ficha; P7 junto.
5. Depois: fila das estatísticas (proposta 4 de 20/Dez), P10, P11, AssistONE (proposta 8 de 20/Dez).

## 8. O que não foi feito e por quê

- Nenhuma leitura do banco do escritório: a pergunta 69 está preparada em `CONSULTA-18-12-TRT9-SO-CONTAGENS.md`, para o dono rodar.
- Tempos no Windows com antivírus não medidos: só no computador de teste do dono (roteiro na folha da 0.7.56).
- Tamanho real do `/dados` no escritório não medido: o desenho pede que a 0.7.56 registre tempo e tamanho no registro técnico.
- Varredura de segurança completa: é do GuardiONE.
- Gasto desta varredura: 3 leitores (cerca de 580 mil tokens de modelo econômico) mais a conversa principal; estimativa dentro do teto
  de US$ 15; o valor medido não está disponível para esta conversa.
