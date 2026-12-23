# Complemento da anamnese do RADAR JUDICIAL (Arquitetura, 23/Dez/2026)

Complementa `documentacao/ANAMNESE-RADAR-2026-12.md` (20/Dez), sem refazê-la. Pedido da Produto em
`documentacao/PROMPT-ARQUITETURA-2026-12-23.md`. **Nada foi mudado**: nem código, nem banco, nem nuvem, nem site. Código lido na `main`
(`014e12e`, programa na 0.7.56, ainda não publicada). Documentos irmãos: `documentacao/DESENHO-GRAVACAO-2026-12-23.md` (a versão da
gravação), `documentacao/DESENHO-BASE-HISTORICA-24-TRTS-2026-12-23.md` (decisão 75) e `documentacao/CONSULTA-FILA-CNJ-SO-CONTAGENS.md`.

**Como ler.** "Medido" = rodei e vi o número (banco fictício, fora do repositório, apagado depois). "Reproduzido" = vi o defeito
acontecer com dados fictícios. "Lido" = está no arquivo e na linha citados, não rodei. "Hipótese" = conta ou suposição ainda sem
prova. "Fonte" = página oficial aberta em 23/Dez/2026. As medições são de um computador Linux (Python 3.13.18, SQLite 3.53.1): valem
as **proporções**, não os tempos de um notebook com Windows e antivírus.

## 0. Os cinco achados que mudam alguma decisão

| # | Achado | Prova | O que muda |
|---|---|---|---|
| C1 | **Os totais por dia "guardados para sempre" diminuem depois que a limpeza apaga processos.** A limpeza apaga os não trabalhados de um dia antigo e mantém os trabalhados; a leitura seguinte recalcula o dia só com o que sobrou e grava por cima. | **Reproduzido**: dia com 10 processos, 2 trabalhados; total guardado 10, depois da limpeza 10, depois do recálculo da leitura seguinte **2** (`banco.py:622-635`, chamado em `radar.py:575`; limpeza em `banco.py:728-764`) | Corrigir junto com "totais só dos dias lidos". Só aparece 24 meses depois do primeiro uso (prazo padrão de apagar, `radar.py:200`): nenhum escritório chegou lá. |
| C2 | **O modo WAL tem um defeito raro de corrupção no SQLite que o programa traz.** O defeito existe da versão 3.7.0 à 3.51.2 e foi corrigido na 3.51.3; o Python 3.13 para Windows traz o SQLite 3.45.3 ou 3.50.4. Ele só ocorre com duas conexões gravando ou conferindo no mesmo instante, que é o caso do RADAR (tela e leitura). | **Fonte**: sqlite.org/wal.html, seção 11; registro de mudanças do Python 3.13. Versão no computador do cliente: **hipótese** (o programa não registra; `robo/INSTALAR-PYTHON.bat:11` baixa o 3.13.9) | Não ligar o WAL agora (pergunta 76). |
| C3 | **Lote com a gravação aberta faz a tela ser recusada; lote montado na memória não.** O ganho que se esperava do WAL vem do jeito de montar o lote, nos dois modos. | **Medido**: gravação aberta por 1 s a cada lote: a tela esperou 5,0 s e foi recusada, com WAL e sem. Lote na memória: gravação aberta por 7 a 14 ms; a tela gravou 154 vezes, pior espera 5 ms, nenhuma recusada | A versão da gravação entrega o principal sem WAL. |
| C4 | **A fila do CNJ não esvazia com São Paulo, e o que a segura é o limite de 600, não o tempo.** 600 processos são 15 pedidos de 40, cerca de 15 a 30 s; os 240 s quase nunca são alcançados. Quem não é achado volta à fila **todo dia, por 60 dias**. | **Lido**: `banco.py:281-299` (600), `datajud.py:275, 361` (40 por pedido, 1 por segundo), `radar.py:1187-1188` (amanhã, até 60 dias). **Conta**: 16.081 em 7 dias são cerca de 2.300 por dia; 600 por leitura não acompanha | Proposta da fila na seção 3 (pergunta 77). |
| C5 | **Se o programa cair durante a etapa do CNJ, a leitura seguinte baixa todos os Diários de novo.** A etapa roda antes de os Diários serem marcados como lidos. | **Lido**: `radar.py:539` (CNJ e histórico, até 6 minutos) vem antes de `radar.py:542-544` (registro e marca de lido) | Entra na mesma proposta: a leitura termina antes do CNJ. |

## 1. Programa instalado no computador do cliente: o RADAR diante da boa prática e do método

O método `metodo-projeto-solverone` 0.8 foi escrito para aplicativo de navegador com nuvem. A tabela diz, por assunto, como o RADAR
está, o que a fonte oficial recomenda, o que o método diz e o que proponho. As propostas estão numeradas na seção 6.

| Assunto | Como é hoje (lido) | Fonte oficial | Método 0.8 | Proposta |
|---|---|---|---|---|
| **Instalação** | `instalador/INSTALAR-COMPLETO.bat`: pasta `C:\LexSuiteONE` ou a do usuário (`:152-158`); confere o SHA-256 do pacote (`:169-189`); sem assinatura digital (`:103`). Python 3.13.9 "embeddable" baixado do python.org (`robo/INSTALAR-PYTHON.bat:11`). | Python: o pacote embutido é feito "para ser parte de outro aplicativo" e fica isolado do resto do computador. Microsoft: sem assinatura, a reputação recomeça a cada versão; pastas protegidas (Documentos etc.) podem barrar gravação. | Só cita "instalador" no Wizard (07:109). Nada sobre assinatura. | Está no caminho certo: pasta fora das protegidas, pacote conferido. Falta a assinatura (P10) e registrar as versões do que vem embutido (P4). |
| **Atualização** | `atualizar.py:120-166`: confere a assinatura, guarda os arquivos antigos em `_anterior/v<versão>/` (`:150-157`) e troca **um arquivo por vez** (`:162`), com o programa aberto. | Python: `os.replace` só tem garantia de troca inteira no POSIX; no Windows a documentação não garante. Microsoft: arquivo aberto por outro programa não pode ser reaberto para troca até ser fechado. | Não tem processo de atualização. "A versão anterior continua no ar" (06:45) só vale para site. | Queda ou arquivo preso no meio deixa duas versões misturadas, sem marca de "atualização em andamento" (**lido**, não reproduzido). Proposta P5. |
| **Volta à versão anterior** | A pasta `_anterior/` existe, mas **nenhum código a repõe** (busca por "restaurar", "voltar": nada). Do banco fica `lexsuite.db.antes-<versão>-<data>` (`banco.py:175-193`), copiado como arquivo, sem conferir, **nunca apagado** (cada um do tamanho do banco). | SQLite: cópia segura de banco é pela API de backup ou `VACUUM INTO`; copiar o arquivo no meio de uma gravação dá cópia "com parte velha e parte nova". | "Migração com par de desfazer, testada antes do real" (14:18); "dado antigo continua lido" (07:60-61). | Hoje a volta é manual e sem roteiro. Proposta P6 e a parte B do desenho da gravação. |
| **Cópia e restauração do banco** | A "Cópia de segurança" da tela copia as planilhas e um CSV do Arquivo (`armazenamento.py:268-290`); **o banco não é copiado e não há restauração**. Nenhuma conferência de integridade no código (busca por `integrity_check`, `quick_check`: nada). | ANPD (guia de segurança para pequeno porte, item 49): cópias regulares, completas, em local diferente do principal e não sincronizadas em tempo real. SQLite: `quick_check` é a conferência rápida. | "Cópia de segurança e restauração testada" (14:50), sem dizer como no computador do cliente. | Situação, anotação e contato vivem só neste arquivo. Proposta P7. Medido: conferência rápida de um banco de 4,1 GB em 2,4 s. |
| **Queda no meio da leitura** | Cada processo é confirmado ao gravar (`banco.py:316`); os Diários só são marcados no fim (`radar.py:544`), então a leitura seguinte refaz. Leitura morta não trava a próxima (`app.py:388`). Exceção: achado C5. | SQLite: a gravação é inteira ou nada, também em queda de energia, no modo padrão; "a maioria dos discos de consumo mente sobre ter gravado". | Não trata. | Bom desenho. **Medido** (matar o processo no meio de um lote): ficou lote inteiro ou nada, banco íntegro. Falta teste de "matar em cada etapa" (P8) e corrigir o C5. |
| **Antivírus** | Detecta, explica e orienta (decisões 34 a 39; `paginas/antivirus.html`; sinal `leitura_processo`). A 0.7.56 abre um `pythonw` a cada clique e espera 5 s (`app.py:345`). | Microsoft: enviar o arquivo como desenvolvedor para análise em caso de falso alarme; reputação vem da assinatura e do uso. | Não cita antivírus. | 5 s pode ser pouco com o antivírus conferindo o arquivo: a tela acusaria antivírus em computador apenas lento (já nos "médios" da Operação). Nada de contornar; assinatura quando houver segundo cliente (P10). |
| **Vários computadores** | `troca.py:1-17`: cada computador grava arquivos próprios, nunca reescritos; a junção pode repetir sem mudar nada; **o banco nunca é compartilhado**. | SQLite: acesso direto de vários computadores ao mesmo arquivo pela rede deve ser evitado; WAL não funciona em pasta de rede. | "Versão por registro para não sobrescrever o que outro fez" (14:16). | Está conforme. Falta só avisar se a pasta do programa estiver em pasta sincronizada ou de rede (P9). |
| **Registro técnico para suporte** | Tabela `execucoes`, sinais sem conteúdo para a nuvem, `DIAGNOSTICO.bat` (relatório sem pessoa física). A saída do processo da leitura vai para lugar nenhum (`app.py:624`: saída descartada). | Microsoft: nenhuma recomendação direta de tamanho ou rodízio de registro (não encontrada). | Só "nada pessoal em log" (14:42) e o registro de alterações (09:17-19). | Quando o processo da leitura morre antes de começar, o motivo se perde: é o caso em que o suporte mais precisa. Proposta P4. |
| **LGPD no computador do cliente** | Banco sem cifra em `C:\LexSuiteONE`; registro de quem fez o quê (`acoes`); pessoa física fora por regra do produto; relatório de diagnóstico sem pessoa. **Não há desinstalador nem "apagar tudo"**; cópias `antes-` e `_anterior` nunca saem. | LGPD art. 16 (eliminar ao fim do tratamento), 37 (registro das operações), 46 (medidas de segurança). ANPD: controle de acesso, antivírus, atualização, descarte, cifra em mídia móvel. | Escrito para "conta e nuvem" (09:28-29); cifra só pelo navegador (09:10-12). | O escritório é o controlador e o dado fica com ele; falta dar a ele o meio de eliminar e orientar a proteção do computador. Proposta P11. **Hipótese a conferir**: pasta na raiz do `C:` legível por outros usuários do mesmo computador (`icacls C:\LexSuiteONE`). |
| **Testes no Windows** | A automação roda só em Linux (`.github/workflows/testes.yml:12, 29`; `publicar.yml:24`). O primeiro teste em Windows é o do dono. | GitHub: há executor Windows (Server 2025), sem informação sobre antivírus nele. Microsoft: o Windows Sandbox é manual, uma janela por vez, só Pro ou Enterprise. | "CI mede e recusa" (05:21); "navegador de verdade" (13:93). Nada sobre o sistema do cliente. | O que só existe no Windows (troca de arquivo aberto, processo sem janela, Agendador, `.bat`, caminho com acento) chega ao dono sem teste. Proposta P12. |

### 1.1 O que do método vale igual, o que não se aplica e o que falta

- **Vale igual** (nada a adaptar): teste antes do código, em commit próprio (03:18-19); ficha e critério Dado/Quando/Então (02:21-23);
  todo defeito vira guarda (03:41-48); nada se exclui, só arquiva (14:15); migração com par de desfazer (14:18); dado pessoal mínimo e
  registro de quem fez o quê (09:17-22); segredo fora do código; escopo declarado e fatia vertical (10:11-21; 17); revisão
  independente em uma rodada (06:57-80); textos por dicionário; teto de gasto.
- **Vale adaptado**: "tela inteira em menos de 1 s, consulta até 300 ms, resposta até 200 KB" (05:16-17): o RADAR tem tela e resposta
  locais, então o orçamento vale, **medido no computador-alvo** e não no do desenvolvimento; "10× o volume" (05:15): vale e já foi
  usado na 0.7.56; "CI mede e recusa" (05:21): o teste de volume existe (`robo/testes/volume_0756.py`) mas não roda na automação;
  "RLS" (09:46-61): vira permissão da pasta e do usuário do Windows; "cifrar o dado guardado no aparelho" (09:10-12): vira cifra do
  disco pelo Windows, não cifra inventada no programa.
- **Não se aplica**: GitHub Pages, CSP, `sw.js`, `localStorage`, tema do navegador, Supabase e advisor, staging, "publicar é merge",
  celular. Na folha: "não aplicável hoje" com o motivo, como já se faz.
- **Falta ao método** (para a conversa de diretrizes; esta conversa não edita o método): um estágio "programa instalado" na tabela
  de aplicabilidade (07:89-96 não tem) e um capítulo com onze regras: (1) orçamento medido no computador-alvo e tamanho do banco
  projetado em anos; (2) atualização em duas fases, com marca e volta; (3) migração de acréscimo sem cópia, de mudança com cópia
  conferida, e a versão anterior abrindo o banco novo; (4) cópia e restauração do dado, testadas; (5) queda em qualquer ponto
  (teste de matar o processo); (6) antivírus, assinatura e reputação; (7) registro técnico sem dado pessoal, com rodízio e com a
  versão de tudo que vem embutido; (8) LGPD local: pasta, cifra do disco, eliminação e retenção das cópias; (9) teste no sistema do
  cliente dentro da automação; (10) dependência embutida conferida contra defeito conhecido (o caso C2); (11) vários computadores
  sem servidor: nunca compartilhar o arquivo do banco. Observação lateral: o capítulo 07 cita "Configurações → Novidades" (07:19) e o
  caminho é "Ajuda → Novidades" desde a 0.7.32.

## 2. Código

### 2.1 O que revisar no que mudou na 0.7.56

A Operação registrou cinco bloqueios (B1 a B5) e sete médios no quadro em 23/Dez; não repito. A revisão independente desta conversa
(718 testes passando em Linux; nada rodado em Windows) **confirma B2** e os médios do Interromper e dos 5 s, e acrescenta:

| # | Ponto | Prova | Gravidade | O que fazer |
|---|---|---|---|---|
| R1 | Computador dorme mais de 45 minutos com a leitura andando: ao acordar, a tela pode encerrar um processo saudável e mostrar "parou de responder". | **Lido**: `app.py:369` compara a última batida com o relógio; `app.py:648-654` encerra na primeira conferência | média | Só encerrar se a batida continuar velha numa segunda conferência, 60 s depois. |
| R2 | O gráfico "Processos por dia" e a "última tentativa" deixam de avançar **durante** a leitura (a parte fixa fica guardada até a leitura terminar ou 5 minutos). | **Lido**: `app.py:451` (chave da parte guardada) | baixa, mas é o que a pessoa vê | Declarar na folha e nas Novidades, ou tirar esses dois da parte guardada. |
| R3 | Cada `/dados` grava uma linha de medida, com confirmação (`app.py:1832`). Disputa a gravação com a leitura e cresce por 365 dias. | **Lido** | baixa | Gravar só acima de 300 ms ou uma por minuto. |
| R4 | A cópia `antes-0.7.56` é cópia de arquivo de um banco que outro processo pode estar gravando (`banco.py:187`). | **Lido**; a fonte do SQLite diz que cópia assim pode sair inconsistente | média | Parte B do desenho da gravação. |
| R5 | O aviso de antivírus sai antes de a leitura começar e, se o processo nem abrir, a chamada à internet acontece com a trava de regras tomada (`app.py:677-683`). | **Lido** | baixa | Registrar o sinal depois de a leitura começar. |
| R6 | `/gravar-planilha` não confere se há leitura em outro processo (`app.py:1650-1659`). | **Lido**; a trava da pasta (`radar.py:861`) provavelmente cobre | baixa, a conferir | Um teste com leitura em processo e gravação pela tela ao mesmo tempo. |

O que a bateria da 0.7.56 **não** cobre e deveria: processo da leitura que sai porque já há outra leitura; processo morto no meio;
batida velha depois de dormir; `/dados` com o banco ocupado; criação de índice com outro processo gravando; disco cheio na primeira
abertura. Quatro testes novos conferem o **texto** do código em vez do comportamento.

### 2.2 Regra repetida (o mesmo cálculo em dois lugares)

| Regra | Onde | Risco |
|---|---|---|
| Prazos da limpeza (6 e 24 meses) | `radar.py:200`, `banco.py:728`, `app.py:1063-1073` e `:1182-1187` | Mudar o padrão num lugar e esquecer o outro |
| "Três falhas seguidas param" | `monitor.py:322`, `radar.py:1147`, `historico.py:176`, `djen.py:262` | Uma fonte parar em 3 e outra em 5 |
| Tamanho do banco pedido pela função que conta a tabela inteira | `banco.py:737`, `:762` e `radar.py:588` chamam `espaco()` só para ler os bytes | **Medido**: 0,79 s com 694 mil processos para um número que custa 0,04 ms |
| CPF e CNPJ válidos, na tela | `radar_modelo.html:2898-2903` e `:6433-6434` | Duas regras para o mesmo campo |
| Faixas de valor, na tela | `radar_modelo.html:5787`, `:6131`, `:6378` | Gráfico e filtro com faixas diferentes |
| Texto "N publicações" e "N processos", PT e EN | `app.py:76-90` | Baixo |

### 2.3 Arquivos grandes e a ordem mais segura de separar

Tamanhos: `radar_modelo.html` 7.417 linhas (413 funções; 997 linhas são a cópia do AssistONE); `app.py` 2.740 (o tratamento dos
pedidos de gravação tem 703 linhas e 45 rotas num `if` só, `:998-1700`); `radar.py` 1.256 (`executar` tem 245 linhas, `:420-664`).

Uma fatia por vez, cada uma em commit próprio, sem mudar comportamento, com a bateria inteira passando antes e depois:

1. **Primeiro a rede, sem tocar no programa.** 25 arquivos de teste leem `radar_modelo.html` como texto e 10 leem `app.py` ou
   `radar.py`; mover código quebra esses testes mesmo com o programa certo. Criar nos testes uma função única "fonte do programa" que
   junta os arquivos, e trocar as leituras diretas por ela. Ganho: as fatias seguintes deixam de quebrar teste por endereço.
2. **`radar.py` → `fontes.py`**: a etapa do CNJ e do histórico (`radar.py:1086-1227`, cerca de 140 linhas). É um bloco fechado, é
   onde a fila vai mudar (seção 3) e `radar.py` continua oferecendo os mesmos nomes. Arquivo novo em `lexsuite/` entra sozinho no
   pacote (`atualizar.py:109-116`); a contagem de arquivos do `CLAUDE.md` sobe um.
3. **`app.py` → `leitura.py`**: o estado da leitura (`app.py:93-251`), o processo à parte e a volta (`:252-408`, `:611-736`). É o
   trecho que a 0.7.56 mais mudou e onde estão B2, R1 e os médios; separado, dá para testar o ciclo de vida sem subir o servidor.
   `lexsuite_robo.py:499-512` usa dois nomes de `app`: manter os nomes.
4. **Rotas de `app.py` em tabela, no mesmo arquivo**: trocar o `if` de 45 rotas por um dicionário "caminho → função". Só depois,
   e só quando um assunto for mexido, levar o grupo (Configurações, Armazenamento, área logada) para arquivo próprio.
5. **`executar` de `radar.py` em etapas nomeadas** (baixar, filtrar, Receita, gravar, completar, fechar), junto com a mudança dos
   lotes na versão da gravação, que já vai mexer ali.

**O que não vale a pena mexer:**

- **Partir o `radar_modelo.html` em vários arquivos entregues.** Ele é um só de propósito: o servidor o serve (`app.py:427, 797`),
  `saidas.py:80-106` embute os dados nele por busca de texto, `ferramentas/versoes.py` lê as Novidades dele, a atualização só aceita
  esse nome na raiz (`atualizar.py:24`) e a página não faz pedido externo. Partir obrigaria a mudar atualização, dois empacotadores,
  `saidas.py` e 25 testes, sem ganho para quem usa. Se um dia duas pessoas editarem a tela ao mesmo tempo: escrever em pedaços e
  **gerar** o arquivo único, como `paginas/` gera `docs/`.
- **A cópia do AssistONE dentro da tela** (`radar_modelo.html:1301-2297`): é da conversa ASSISTONE; as funções repetidas ali
  (`t()`, `el()`) não são nossas para juntar.
- **As migrações antigas do banco** (`banco.py:131-170`): histórico de como cada escritório chegou até aqui; nunca reescrever.
- **Tirar os campos do JSON `dados` para colunas**, de uma vez: é migração que muda dado. Só os campos que a Lista leve provar
  que precisa, um por versão.
- **Os testes antigos que conferem texto**: não reescrever em massa; só passar pela função única da fatia 1.

## 3. Volume de São Paulo e a fila do CNJ

### 3.1 Como é hoje (lido)

- Depois de gravar os processos novos, a leitura consulta o CNJ: até **600 processos** (`banco.py:281-299`), em pedidos de **40**
  (`datajud.py:275`), **um pedido por segundo** (`datajud.py:361`), com teto de **240 s** (`radar.py:1116`). Depois, até 120
  pedidos ao histórico do Diário (`radar.py:1088`). Para no primeiro "muitos pedidos" (429) ou em três falhas (`radar.py:1147, 1161`).
- A ordem da fila é "os mais novos primeiro" (`banco.py:288`), com os desta leitura na frente (`:291`).
- Processo que o CNJ ainda não tem fica "aguardando" e **volta à fila no dia seguinte**; isso se repete por 60 dias, depois a cada
  30 (`radar.py:1187-1188`).
- Para que serve a resposta: dizer se o processo é **novo ou antigo** (data do ajuizamento), tirar da Lista o que é cumprimento de
  sentença (`radar.py:1176-1181`) e trazer classe, assuntos e andamento. Quem entrou pela lista de distribuição já tem a data.
- Tudo isso acontece **antes** de a leitura terminar para a pessoa e antes de os Diários serem marcados como lidos (achado C5).

### 3.2 A conta com São Paulo

- **Fato** (diagnóstico de 23/Dez): TRT2 e TRT15 em 7 dias: 207.848 publicações, 16.081 processos novos. São cerca de 2.300 por
  dia, numa semana que pegou o começo do recesso.
- **Conta**: 600 por leitura são 15 pedidos. Com uma leitura por dia, entram 2.300 e saem 600: a fila cresce 1.700 por dia. E cada
  processo não achado volta no dia seguinte, então a fila real é maior que a dos novos.
- **Hipótese (não medida)**: quanto tempo o CNJ leva para ter um processo novo. Os documentos do projeto dizem "alguns dias"
  (`documentacao/FEEDBACK-KRLAW-2026-11-16-PRIMEIRO-USO.md:41`) e "cerca de 7 semanas" (`docs/PLANO-DE-TRABALHO.md:37`); o código
  espera 15 dias (`radar.py:1087`). Se for semanas, perguntar todo dia gasta até 60 consultas por processo para uma resposta.
- **Fonte** (datajud-wiki.cnj.jus.br, 23/Dez): a página não publica limite de pedidos; permite de 10 a 10.000 registros por
  página; o termo de uso proíbe "uso indevido, abusivo" e diz que o CNJ "não garante a precisão, integridade ou atualidade". O uso
  não comercial já está registrado no projeto (`docs/PLANO-DE-TRABALHO.md:37`). Tudo isso pede **menos** pedidos, não mais.
- **Medido**: montar a fila custa 264 ms num banco de 694 mil processos; não é o gargalo.

### 3.3 Proposta (pergunta 77)

1. **A leitura termina para a pessoa antes do CNJ.** Ordem nova: grava os processos, registra a leitura, marca os Diários como
   lidos e mostra "N processos novos" (proposta 5 da Produto). O CNJ e o histórico seguem como uma **etapa à parte**, no mesmo
   processo da leitura, com linha própria na faixa ("Completando com o CNJ: 400 de 2.300"). Resolve o C5.
2. **A etapa cede a vez.** Ela confere o pedido de parada entre um pedido e outro (até 2 s). "Ler o Diário agora", "Atualizar",
   "Trazer do escritório" e a limpeza pedem a parada, esperam e seguem; a fila continua na leitura seguinte. Nada fica preso atrás dela.
3. **Fila por utilidade, não por data.** Primeiro o que a pessoa pediu ("Tentar de novo", ficha aberta, como já é em
   `app.py:1519`); depois os desta leitura que entraram por sinal fraco (audiência, notificação), em que o CNJ decide se é novo ou
   antigo; depois os desta leitura com data já conhecida; por último as novas tentativas, pela data marcada.
4. **Perguntar menos vezes.** Quem não foi achado volta em 3, 7, 14 e 28 dias, e depois a cada 30, em vez de todo dia por 60
   dias. **Conta**: de até 60 consultas por processo para 5. Os prazos ficam em `config.radar`, para o suporte ajustar sem versão
   nova, e são confirmados pela medida do item 6.
5. **Orçamento por tempo e por dia, no lugar dos 600.** Até 10 minutos por leitura, um pedido por segundo como hoje, e um teto de
   pedidos por dia guardado no banco (sugestão inicial: 600 pedidos, 24.000 processos). **Conta**: 16.081 processos são 403
   pedidos, de 7 a 14 minutos se cada pedido levar de 1 a 2 s (**hipótese**; o tempo real de resposta não foi medido). Um "muitos
   pedidos" do CNJ para a fila por 1 hora, depois 6, depois 24, e não só "nesta leitura".
6. **Medir antes de regular.** Guardar no registro técnico, por leitura: pedidos feitos, tempo médio por pedido, achados na
   primeira tentativa e quantos dias o CNJ levou para ter cada processo. E, já: a consulta só de contagens
   `documentacao/CONSULTA-FILA-CNJ-SO-CONTAGENS.md`, para o dono rodar no computador de teste (pergunta 78).
7. **O histórico do Diário** (120 por leitura) recebe o mesmo tratamento: etapa à parte, orçamento por tempo, mesma ordem.

| | Hoje | Proposta |
|---|---|---|
| Quando a pessoa vê os processos | Depois do CNJ e do histórico (até 6 minutos a mais) | Assim que são gravados |
| Leituras para dar conta de 16.081 | Cerca de 27 | 1 ou 2 (**hipótese**, depende do tempo por pedido) |
| Consultas por processo que o CNJ ainda não tem | Até 60 em 60 dias | 5 em 60 dias |
| Queda durante o CNJ | Baixa todos os Diários de novo | Nada a refazer; a fila continua |
| Risco | — | Mais pedidos **por leitura** (403 em vez de 15): por isso o teto por dia, a parada no primeiro 429 e a chave para o suporte baixar |

**Ganho:** a tela não espera o CNJ; a fila anda mais do que cresce; o total de pedidos ao CNJ em 60 dias **cai**. **Risco:** regra
de negócio muda (quando um processo aparece como "data a conferir" e por quanto tempo); precisa do "pode" e de teste com o volume
de São Paulo. **Recomendação:** fazer, na versão da gravação ou logo depois dela, com os itens 1, 2 e 6 primeiro.

## 4. Desenho da gravação

Em arquivo próprio: `documentacao/DESENHO-GRAVACAO-2026-12-23.md`. Resumo: a versão da gravação (0.7.58, pela decisão 74) entra
**sem ligar o WAL**; entram os lotes montados na memória, a cópia por `backup()`, os totais só dos dias lidos com a correção do C1,
a contagem fora do `/dados` e a compactação fora da tela. Os três limites que a Produto registrou em 21/Dez estão respondidos lá.

## 5. Base histórica dos 24 TRTs (decisão 75)

Em arquivo próprio: `documentacao/DESENHO-BASE-HISTORICA-24-TRTS-2026-12-23.md`. Resumo: contar uma vez, com o mesmo código do
programa, num computador no Brasil, e entregar só os totais por dia e tribunal dentro do pacote assinado. Só desenho; o primeiro
passo real seria um teste de um único pedido a partir do servidor escolhido, com o "pode" do dono (pergunta 79).

## 6. Propostas numeradas

| # | Como é hoje | Proposta | Ganho | Risco | Recomendação |
|---|---|---|---|---|---|
| P1 | Total do dia cai depois da limpeza (C1) | A limpeza "fecha" o dia e o tribunal de que apagou; dia fechado nunca mais é recalculado. O mesmo para os totais por mês (`banco.py:637-657`, **lido**, mesma lógica) | As estatísticas guardadas ficam de fato para sempre | Baixo: uma tabela pequena a mais, só acréscimo | **Fazer** na 0.7.57 ou 0.7.58, com o teste que hoje falha (10 → 2) |
| P2 | WAL aprovado em 20/Dez para a versão da gravação | Não ligar agora; deixar pronto atrás de uma chave e da conferência da versão do SQLite | Tira o único risco de corrupção do pacote | Nenhum para o cliente; a decisão de 20/Dez muda | **Fazer** (pergunta 76) |
| P3 | CNJ dentro da leitura, 600 por vez, todo dia por 60 dias | Seção 3.3 | Tela livre, fila que esvazia, menos pedidos no total | Regra de negócio muda; mais pedidos por leitura | **Fazer** (pergunta 77) |
| P4 | Saída do processo da leitura descartada; versões do Python e do SQLite não registradas | Arquivo `saida/leitura.log` com rodízio (2 de 1 MB), só técnico, com o erro do processo; versões do Windows, Python e SQLite, modo e tamanho do banco no relatório de diagnóstico e no "Sobre este computador" | O suporte enxerga o caso "a leitura não começou"; resolve a hipótese do C2 | Conferir que nenhum texto do Diário entra no arquivo | **Fazer** na 0.7.57 (pequeno) |
| P5 | Atualização troca um arquivo por vez | Extrair tudo para `_novo/`, conferir, gravar a marca "trocando", trocar, apagar a marca; ao abrir com a marca, terminar ou repor `_anterior` | Não existe mais versão misturada | Médio: mexe no atualizador, que é a peça mais sensível | **Fazer**, em versão própria, depois da gravação; testar no Windows (P12) |
| P6 | Sem comando de volta | "Voltar para a versão anterior" no `DIAGNOSTICO.bat` e para o suporte: repõe `_anterior`; o banco só volta quando a versão mudou dado. Guardar no máximo 2 cópias `antes-`, apagar as de mais de 90 dias depois de conferir a atual | Volta em um passo; disco não enche | Baixo | **Fazer** junto com P5 |
| P7 | Banco sem cópia e sem restauração | Cópia semanal do banco por `backup()`, conferida, na pasta de cópias; "Restaurar" que confere a cópia e guarda o banco atual antes de trocar; conferência rápida semanal, fora do horário | O escritório não perde situações e anotações se o disco falhar | Tamanho da cópia (igual ao banco); a pasta é escolha do escritório | **Fazer**, depois da gravação (usa a mesma peça de cópia) |
| P8 | Sem teste de queda | Teste que mata o processo da leitura em cada etapa (baixando, gravando, CNJ, planilha) e confere: banco íntegro, nada pela metade, a leitura seguinte termina o serviço | Queda vira caso testado | Nenhum | **Fazer** na versão da gravação |
| P9 | Programa não confere onde o banco está | Ao abrir, se a pasta for de rede ou sincronizada (Drive, OneDrive, Dropbox): aviso na tela e no registro técnico | Evita o pior caso de corrupção descrito pelo SQLite | Falso aviso; por isso só avisa, não bloqueia | **Fazer** (pequeno) |
| P10 | Sem assinatura de código | Assinatura (serviço da Microsoft, a partir de US$ 9,99 por mês) e envio de cada versão para análise da Microsoft | Menos aviso do Windows e do antivírus | Custo mensal e cadastro com identidade | **Esperar** o segundo cliente |
| P11 | Sem "apagar tudo" nem desinstalar | "Apagar os dados deste computador" (com cópia antes, se a pessoa quiser) e desinstalar (tarefa agendada, atalho, pasta); no manual, orientar a cifra do disco pelo Windows e a conta com senha | O escritório cumpre a eliminação (LGPD art. 16) sozinho | Apagar por engano: pedir confirmação escrita | **Fazer**, em versão própria; texto dos termos só muda se a retenção mudar |
| P12 | Automação só em Linux | Um trabalho a mais em Windows: bateria inteira, instalação pelo `.bat` numa pasta temporária, abrir o servidor, pedir `/dados`, leitura simulada em processo à parte | Defeito de Windows aparece antes do dono | Minutos de automação em Windows custam mais; o executor é Windows Server, sem o antivírus do escritório | **Fazer**; `.github/` é da Operação (pedido no quadro) |
| P13 | Teste de volume fora da automação | Rodar `volume_0756.py` com 600 mil antes de cada versão, com os limites da folha como reprovação | O orçamento de desempenho vira portão, não medida avulsa | Tempo de automação (minutos) | **Fazer** junto com P12 |
| P14 | Três chamadas contam a tabela para ler o tamanho | Função `tamanho()` separada de `espaco()` | 0,79 s a menos em cada limpeza e fim de leitura (medido com 694 mil) | Nenhum | **Fazer** na versão da gravação |

## 7. O que não foi feito e por quê

- **Nada rodou em Windows.** Tempos de cópia, de índice e de início do processo num notebook com antivírus continuam sem medida;
  o lugar para medir é o computador de teste do dono (seção 14 do `ESTADO-ATUAL-RADAR.md`).
- **Queda de energia** não é reproduzível aqui; só a morte do processo.
- **O tempo de resposta do CNJ e o atraso real** não foram medidos: nenhum pedido ao CNJ saiu desta conversa.
- **Banco do escritório**: não consultado. A consulta proposta é só de contagens e fica com o dono (perguntas 69 e 78).
- **Páginas oficiais não abertas** (bloqueadas daqui): resoluções do CNJ sobre o recesso e sobre o prazo de envio ao DataJud; a
  documentação da API do Diário. O que depende delas está marcado como hipótese.
- **Gasto**: não há como medir em dólares daqui. Quatro leituras foram delegadas a ajudantes mais baratos (fontes oficiais,
  revisão da 0.7.56, mapa dos arquivos grandes, método).
