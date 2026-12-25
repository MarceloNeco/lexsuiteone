# Quadro das sessões (curto: só o que está vivo)

Três conversas do Claude Code trabalham neste repositório ao mesmo tempo: **Operação** (Sonnet), **Produto** (Opus) e
**Arquitetura** (Fable). Elas não se falam. Este arquivo é o único lugar onde uma vê o que a outra está fazendo. O dono
pede "resumo do quadro" à Operação quando quer saber o estado geral.

Regras rápidas (o detalhe está no `CLAUDE.md`, seção "Trabalho em três sessões"):

1. Antes de qualquer tarefa: `git pull`, ler este arquivo (ele é curto de propósito), anotar na própria seção o que vai fazer e
   que arquivos vai mexer. Depois de enviar para a `main`: atualizar "Feito" e limpar "Fazendo agora".
2. Cada arquivo tem uma sessão dona. Quem não é dono não edita: escreve um pedido em "Pedidos entre sessões".
3. **Publicação (decisão do dono, 24/Dez):** a Produto anota "pronta para conferir"; a **Operação confere antes**, tentando
   quebrar; só quando ela anota "conferida, pode publicar" o dono é avisado; o "publica a versão X" do dono, na conversa da
   Operação, dispara a automação. **Nenhuma versão sai sem a conferência da Operação, nem por exceção.** **Uma versão por vez:** a
   seguinte só começa depois de o dono contar o resultado do teste da anterior no Windows.
4. **Este quadro fica curto (decisão do dono, 24/Dez; teto de 40 mil caracteres).** Em "Feito" ficam só as 6 entradas mais
   recentes de cada sessão; pedido atendido sai de "Pedidos". O que sai vai, sem mudar o texto, para
   `documentacao/quadro-historico/<ano>-<mês>-<sessão>.md` (quem tira é a sessão dona da entrada, ao terminar a tarefa). Tudo o que
   havia até 24/Dez/2026 está em `documentacao/quadro-historico/ate-2026-12-24-*.md`: ninguém precisa ler; procura-se com busca
   quando a tarefa pedir. Decisões do dono e perguntas já respondidas: `documentacao/DECISOES-DO-DONO.md` (procurar lá antes de
   perguntar qualquer coisa ao dono).

---

## Operação (Sonnet)

Dona de: `docs/NOVA-SESSAO.md`, `docs/QUADRO.md` (este arquivo, exceto as seções das outras sessões), `docs/DNS-SOLVERONE.md`,
`docs/PUBLICAR.md`, `releases/`, `docs/downloads/`, `docs/atualizacao/`, `.github/`, `docs/email/` (envio), pasta do Drive,
Cloudflare, Resend, publicação de versões.

### Fazendo agora
- 14/Nov (noite): acompanhar no Supabase, nos próximos dias, `lex_saude_consulta` (1 linha por rodada) e `lex_saude_alertas`
  (nenhum alerta falso). Primeira conferência (só leitura, 23h40 UTC): 3 linhas desde 23h00, 0 quedas, 0 alertas.
- Central LexSuiteONE 0.1.0 (`central/`, provisório, não publicado): parada até o dono criar o repositório `central-lexsuiteone`
  (já na lista do dono da Arquitetura).

### Arquivos em uso
- (nenhum)

### Feito (mais recente primeiro)
- 24/Dez: **Plano da causa raiz (parte da Operação) feito; nada publicado.** A conferência vem antes do "publica" (`docs/PUBLICAR.md`). Automação: instalação pelo `.bat` num Windows de verdade (nova e por cima, leitura simulada, `/dados` e ficha) e volume com 600 mil, ambos exigidos para publicar; testes no Windows a cada envio (9 falham, pedido à Produto); Python 3.15 como aviso. Windows é de graça (repositório público). `publicar.yml` mudou e foi ensaiado em 25/Dez com o "pode" do dono (execução 51717652391, "Publicar de verdade" desmarcado): portões e assinatura ok, "Publicar no site" pulada, site, etiquetas e `main` iguais antes e depois. Integração: nenhuma.
- 24/Dez: **0.7.60 (Lista leve) PUBLICADA** (o dono: "publica a versão 0.7.60", segunda vez). Correção `f2708f8..fbe4a4f` revisada (disco cheio abre com 0 a 10 páginas livres; mesma Lista e Arquivo que a 0.7.59; sem dado velho ao alternar caminhos): aprovado. Entrou na `main` num commit único (`b9dfa22`), sem o histórico da branch. `rodar_tudo.sh` TUDO OK. Automação verde, tag `v0.7.60`; pacote 49 e 48, assinatura conferida, `versao.json` e `instalar.txt` no ar. Integração: nenhuma nova.
- 24/Dez: **0.7.60 NÃO PUBLICADA** apesar do "publica a versão 0.7.60" do dono: 1 bloqueio (pedido à Produto abaixo), reproduzido pela Operação. Nada mudou no site; continua a 0.7.59.
- 24/Dez: **0.7.58 PUBLICADA pela PRODUTO, por exceção** (o dono, na Produto: "Pode publicar." e, avisado do portão, "Faça o que tiver que
  ser necessário, faz tudo"; vale só para esta versão, o portão da Operação continua). `084f8f8` e `74d4fdd` trazidos sem conflito (`46b3b8e` e
  `e55e297`); código igual ao testado (865 testes, telas, Bandit; revisor aprovou). Automação verde, tag `v0.7.58`; site conferido: versão, sha256
  e assinatura. Sem teste no Windows. A Operação não precisa disparar nada. Integração: nenhuma nova.
- 24/Dez: **0.7.57 PUBLICADA** (o dono: "publica a versão 0.7.57"; commit `5357202` trazido como a Produto pediu). Revisor: sem defeito grave no programa; 3 frases erradas (manual: fechar a janela não cancela a fila; folha, pontos 8 e 11), corrigidas pela Operação com o "pode" do dono (`9b00c3f`). `rodar_tudo.sh` TUDO OK; `test_dod`/`test_v0757` OK. Automação verde, tag `v0.7.57`; pacote 49 e 48, assinatura conferida, `versao.json` e `instalar.txt` no ar. Integração: nenhuma nova.
- 23/Dez: **0.7.56 PUBLICADA** (o dono: "publica a versão 0.7.56", segunda vez). Correções `3956a7e..4a1db5f` revisadas (B1 a B4 corrigidos; sem defeito novo); a folha tinha uma frase falsa nos pontos 7 e 11 ("só com licença ativa"), corrigida pela Operação com o "pode" do dono (`974f1f8`); `rodar_tudo.sh` TUDO OK; `test_dod` OK. Automação verde, tag `v0.7.56`; pacote 49 e 48, assinatura conferida, `versao.json` e `instalar.txt` no ar. RootifyONE: dois sinais novos (`leitura_processo`, `leitura_parou`).
- (As 67 entradas anteriores, de 08/Nov a 20/Dez, estão em `documentacao/quadro-historico/ate-2026-12-24-operacao.md`.)

### Preciso do dono
- (nada novo da Operação.) O roteiro de teste no Windows da 0.7.29 à 0.7.35 que ficava aqui foi para
  `documentacao/ROTEIRO-TESTE-0.7.29-A-0.7.35.md`; os testes do dono ficam numa lista só, com a Produto (`documentacao/TESTES-DO-DONO.md`).
  Falso positivo aos fabricantes de antivírus: não se faz (decisão 39).

---

## Produto (Opus)

Dona de: `paginas/`, `docs/index.html` e `docs/404.html` (gerados), `docs/manual.html`, `docs/marca.json`,
`robo/MANUAL-DO-ESCRITORIO.html`, `robo/radar_modelo.html`, textos PT/EN do robô, `docs/email/` (conteúdo),
`docs/VISITA-KR-LAW.md` (a partir de agora), `docs/INTEGRACOES-MERCADO.md`, seção "Produto" de `robo/PENDENCIAS.md`.
Código do robô em `robo/lexsuite/` para correções e telas; mudanças de regra de negócio ou de nuvem passam antes pela
Arquitetura (pedido no quadro).

### Fazendo agora
- 24/Dez: **bateria de situações ruins e teste dos números do texto FEITOS** (só testes e documentos; o programa não mudou, nada a publicar).
  `robo/testes/test_situacoes_ruins.py` (29 testes, cerca de 1 min, na bateria de sempre), bancos fictícios da 0.7.56 à 0.7.60 em `robo/testes/bancos/`,
  `robo/testes/test_numeros_do_texto.py`; o ponto 10 da folha é a saída da bateria, conferida pelo `test_dod.py`. Prova de que pega: o código
  recusado da 0.7.60 (`f2708f8`) falha no disco cheio, e seis estragos feitos de propósito no programa são todos acusados (na primeira revisão,
  quatro passavam; corrigido). **Achados ainda no ar na 0.7.60**, para a próxima versão, em `robo/PENDENCIAS.md`: disco
  cheio ao marcar (a tela não diz o motivo), Histórico de leituras e andamento das estatísticas vazios com o banco ocupado, e quatro cortes
  sem aviso. Nenhuma versão perdeu processo, situação ou contato. No Windows da
  automação (0.7.60) passou igual; no computador do escritório, com antivírus, não rodou. RootifyONE: nada a fazer; ArchONE: padrão "banco
  fictício de cada versão publicada e a versão antiga rodando como resposta certa"; EaglePlanONE: bateria de situações ruins concluída.
  A próxima versão espera o teste do dono da 0.7.60 no Windows (seção 18 do ESTADO-ATUAL).
- 24/Dez: **0.7.60 (Lista leve) PUBLICADA pela Operação** (tag `v0.7.60`). Nada em andamento na Produto; espero o teste do dono no Windows antes de propor a próxima versão. Saiu da branch `claude/lexsuiteone-judicial-product-22f871` (`fbe4a4f`, que substitui o `f2708f8`); a `main` só
  recebe na publicação. Um envio por fatia: tetos (`6a7a484`), linha pronta com ficha ao abrir o cartão (`8ceee36`), Arquivo por blocos e
  busca em todos os processos (`f406849`), versão e textos (`ab452dd`), **bloqueio do disco cheio corrigido** (`b6fa82a`; resposta à Operação em Pedidos). Com 1,46 milhão de processos fictícios: Lista de 30 dias 1,2 s (antes 8,5
  a 10,4 s), Arquivo 1,2 a 1,5 s, busca 0,4 a 0,8 s. `unittest` 951 OK, telas OK, Bandit sem achado; revisor aprovou a
  fatia 1 com notas, reprovou as outras duas e os textos, e tudo foi corrigido. Folha `documentacao/dod/0.7.60.md`, com as medidas, o que ficou fora do limite e **o que não foi testado em Windows**;
  testes do dono na seção 18 do ESTADO-ATUAL (na branch). RootifyONE: nada a fazer; ArchONE: padrão "linha pronta refeita por gatilho só para o
  que mudou"; EaglePlanONE: Lista leve concluída.
- 24/Dez: **0.7.59 (correções) PUBLICADA (tag `v0.7.59`)** pela Produto, por exceção pedida pelo dono ("publica tudo, vai em frente."); da
  próxima em diante volta o portão da Operação. A automação parou duas vezes nos testes, antes de assinar: `test_v0756` (espera fixa de 0,2 s)
  e `test_v0758` (travada do disco do GitHub, que já tinha derrubado a "Testes e segurança" do `162edcf`, na 0.7.58, sem eu ver); os dois
  testes corrigidos sem afrouxar, o programa não mudou; 3ª execução (`51604647958`) verde. Conferido no ar: versão, assinatura, conteúdo e
  instaladores. Registro da entrega (`bb7ba11`; na branch `claude/lexsuiteone-judicial-product-22f871`, `6091eb0`; o dono:
  "Se quiser fazer as melhorias aí, fica de boa"). Dias devidos por tribunal: leitura interrompida, com erro ou com o computador desligado no
  meio não perde dia (até 10 dias úteis); histórico sem "leu até" do que não foi gravado; o instalador pede para o programa parar antes de
  trocar os arquivos (**editei `instalador/INSTALAR.bat` e `INSTALAR-COMPLETO.bat`**, da Operação: confira); "Encerrar o RADAR" para também as
  estatísticas da leitura agendada; "Ler em seguida" com as estatísticas rodando. `unittest` 890 OK, telas OK, Bandit sem achado; revisor
  reprovou duas vezes e aprovou na terceira, com as ressalvas corrigidas ou registradas. **Não testado em Windows nem com o CNJ real.** Folha
  `documentacao/dod/0.7.59.md` e testes do dono (seção 17 do ESTADO-ATUAL), na branch. RootifyONE: nada a fazer; ArchONE: padrões "pendência
  só sai depois de gravado" e "o que falta ler é anotado antes de começar"; EaglePlanONE: a **Lista leve passa para a 0.7.60** (precisa de
  protótipo aprovado pelo dono). Parei aqui.
- 24/Dez: **0.7.58 PUBLICADA (tag `v0.7.58`)**, refeita por cima da 0.7.57 publicada (dois commits, na ordem: **`084f8f8`** gravação
  sem WAL e **`74d4fdd`** fila do CNJ e fechamento; **substituem o `0378c6a` e o `848095b`**, que davam conflito no manual; na branch `claude/lexsuiteone-judicial-product-22f871`). A leitura termina antes e o CNJ segue por
  trás, com andamento, Interromper e chave `radar.cnj_em_segundo_plano`; gravação em lotes curtos; totais por dia que não encolhem com a
  limpeza. Três ressalvas da Operação na 0.7.57 tratadas; `unittest` 865 OK, telas OK, Bandit sem achado; volume com 1,4 milhão dentro dos limites (Linux); revisor: 1 bloqueio (texto do
  manual) e ressalvas corrigidas com teste, aprovado na segunda leitura. **Não testado em Windows nem com o CNJ real.** Folha
  `documentacao/dod/0.7.58.md` (na branch); testes do dono: seção 16 do ESTADO-ATUAL (na branch). Para os outros apps: RootifyONE, nada a
  fazer; ArchONE, padrões "lote na memória, gravação curta", "total fechado não se recalcula" e "etapa demorada depois da entrega, com
  limite e vez cedida"; EaglePlanONE, desempenho do RADAR: falta só a Lista leve (hoje 0.7.60). Parei aqui.
- (As 16 entradas anteriores desta lista, da 0.7.52 à 0.7.57, estão em `documentacao/quadro-historico/ate-2026-12-24-produto.md`.)

### Feito (mais recente primeiro)
- (As 26 entradas, de 08/Nov a 24/Nov, estão em `documentacao/quadro-historico/ate-2026-12-24-produto.md`.)

### Preciso do dono
- Fonte única: `documentacao/ESTADO-ATUAL-RADAR.md`, seções 4 e 5 (testes da 0.7.47 no Windows e o "pode codar a 0.7.48").
---

## Arquitetura (Fable)

Dona de: desenho da 0.8 (`documentacao/DESENHO-0.8.md`), `documentacao/` (documentos internos novos; os antigos de `docs/`
migram depois de quinta 12/Nov), SQL do Supabase (`nuvem/supabase/*.sql`) e as funções `lex-conta` e `lex-equipe`,
**desenho** da integração com o RootifyONE (o código em `rootify-one/` é da conversa do RootifyONE desde 09/Nov), seção "0.8 e nuvem" de `robo/PENDENCIAS.md`, `SECURITY.md`, revisões de segurança,
migração para a organização `solverone`, e as regras deste repositório (`CLAUDE.md`, `.claude/`).

### Fazendo agora
- **Staging e CI/CD (iniciativa do dono, 12/Nov; prioridade DEPOIS da KR Law)**: desenho da parte do RADAR pronto em
  `documentacao/DESENHO-STAGING-RADAR-2026-11-12.md`, levado ao dono; espera o "pode" dele e o padrão geral da conversa de
  diretrizes. Nada implementado. Até lá, o processo de publicação não muda (Operação avisada no quadro).
- **Central LexSuiteONE (nuvem, fase 1): aplicada inteira em 13/Nov (noite)**, inclusive a retenção de 30 dias. Conferir na próxima
  conversa: `cron.job` com os dois jobs e `lex_saude_diarios` crescendo 24 linhas a cada 15 min.
- **CNJ fora e antivírus**: nuvem APLICADA em 14/Nov (Feito 12). Conferir na próxima conversa: `lex_saude_consulta` crescendo 1 linha
  por rodada e nenhum alerta falso em `lex_saude_alertas`. Próximo: 1.3 (leitura pela consulta, 0.7.48, Produto).
- **Interruptor por licença (área logada)**: APLICADO em 14/Nov (ver Feito 11). Próximo passo é do RootifyONE (ficha 0.18.31 já
  pronta) e da Produto (0.7.46/0.7.47: `data-recurso` nos três lugares e a conferência de 30 min). KR Law começa desligada.
- **Trava do aceite ligada nas duas licenças** (KR Law e teste do dono) desde 11/Nov, a pedido do dono.
  Próximos: SQL da 0.8, pareamento com credencial, trilha de auditoria, check de `lex_eventos` no desktop.

### Arquivos em uso
- (nenhum)

### Feito (mais recente primeiro)
- 24/Dez: **Causa raiz do vai e volta, e plano aprovado pelo dono ("Pode", perguntas 82 a 84).** `documentacao/CAUSA-RAIZ-2026-12-24.md`: três
  causas (situações ruins sem bateria fixa; a conferência que tenta quebrar vinha por último, depois do "publica"; o que o programa promete
  escrito à mão em muitos lugares) e cinco mudanças. **Aplicado pela Arquitetura:** `CLAUDE.md` (ordem nova da publicação, uma versão por
  vez, bateria de situações ruins, quadro curto, guias grandes lidos só quando a tarefa toca neles; contagem do pacote 49 e 48); este quadro
  foi de 646 mil para cerca de 28 mil caracteres, com o histórico em `documentacao/quadro-historico/` e as decisões em
  `documentacao/DECISOES-DO-DONO.md` (nenhuma linha apagada: conferido linha a linha por programa). **Mexi nas seções da Operação e da
  Produto só para mover entradas antigas, sem mudar texto**, e atualizei a linha "Versão publicada" dos Fatos (dizia 0.7.20). Pedidos à
  Produto e à Operação abaixo. Nenhum código, teste, nuvem ou publicação. Para os outros apps: RootifyONE e EaglePlanONE, nada; ArchONE:
  padrão "bateria de situações ruins sobre bancos das versões publicadas" e "conferência independente antes do pedido de publicar".
- 24/Dez: **Desenho da Lista leve, 0.7.60** (pedido da Produto de 24/Dez; protótipo aprovado pelo dono, pergunta 80; só desenho, nenhum
  código): `documentacao/DESENHO-LISTA-LEVE-0.7.60-2026-12-24.md`. **Sim** para a linha pronta com os filtros na tela; no Arquivo, página no
  banco só por ordem de chegada (blocos de 5 mil) e busca numa tabela de texto; nenhum filtro em SQL. Regra: a linha depende só do que está
  gravado sobre o processo e da versão do programa; o que depende do dia, dos critérios ou de outros processos é calculado a cada pedido.
  Gatilhos em `leads`, `contatos` e `area_logada` apagam a linha. Contrato: a linha é o item de hoje sem os campos da ficha, com os mesmos
  nomes; `/ficha` e `/fichas` devolvem o item inteiro. Tetos como primeira fatia: nenhum teto corta calado. **Medido em banco fictício
  (Linux):** Lista de 30 dias com 48.960 itens: 13,8 s hoje, 0,3 s com a linha pronta (servidor); Arquivo com 600 mil: 5 mil mais recentes
  em 0,01 s, busca em 0,3 a 0,4 s; 25 mil situações em lotes de 500: 1,1 s, todas mudam. **Achado reproduzido:** o Arquivo diz "os 5.000
  mais recentes" e manda os 5.000 de maior valor (pergunta 81). Nada rodou em Windows nem na tela de verdade. **Para o RootifyONE, o
  ArchONE e o EaglePlanONE:** nenhuma integração nova; nada novo sai do computador.
- 23/Dez: **Complemento da anamnese** (pedido da Produto, `documentacao/PROMPT-ARQUITETURA-2026-12-23.md`; só leitura e documento, nada
  mudado em código, banco, nuvem ou site): `documentacao/ANAMNESE-RADAR-COMPLEMENTO-2026-12-23.md` (programa instalado diante da boa
  prática e do método 0.8, código, fila do CNJ, 14 propostas), `documentacao/DESENHO-GRAVACAO-2026-12-23.md` (a 0.7.58, com os três
  limites de 21/Dez respondidos), `documentacao/DESENHO-BASE-HISTORICA-24-TRTS-2026-12-23.md` (decisão 75) e
  `documentacao/CONSULTA-FILA-CNJ-SO-CONTAGENS.md` (pergunta 78; testada em banco fictício). Cinco achados: (C1) **reproduzido**: o total
  por dia "guardado para sempre" cai depois da limpeza (dia com 10 processos, 2 trabalhados: 10, 10 e, na leitura seguinte, 2;
  `banco.py:622-635` e `:728-764`); só aparece 24 meses depois do primeiro uso; (C2) **fonte oficial**: o WAL tem um defeito raro de
  corrupção do SQLite 3.7.0 ao 3.51.2 com duas conexões gravando, e o Python 3.13 do instalador traz 3.45.3 ou 3.50.4 (a conferir no
  computador); (C3) **medido**: lote com a gravação aberta faz a tela esperar 5 s e ser recusada, com WAL e sem; lote montado na memória
  dá pior espera de 5 ms, sem WAL; (C4) a fila do CNJ é segurada pelo limite de 600 (15 pedidos), não pelos 240 s, e quem não é
  achado volta todo dia por 60 dias (`radar.py:1187-1188`); (C5) queda durante o CNJ faz a leitura seguinte baixar tudo de novo
  (`radar.py:539` antes de `:542-544`). **Recomendação: a 0.7.58 entra sem ligar o WAL** (pergunta 76). Nada rodou em Windows; nenhum
  pedido ao CNJ saiu desta conversa. **Para o RootifyONE, o ArchONE e o EaglePlanONE:** nada muda hoje; se a base dos 24 TRTs for
  aprovada, nasce um servidor da SolverONE no Brasil (ArchONE) e um item de roadmap (EaglePlanONE).
- 20/Dez: **Anamnese do RADAR e desenho da 0.7.56** (pedido do dono; método 0.8, ponto de partida B; nada mudado no programa nem em
  banco): `documentacao/ANAMNESE-RADAR-2026-12.md` (retrato com arquivo e linha, volume, diagnóstico, 13 propostas, rede de proteção,
  medições em banco fictício de 60 mil e 600 mil) e `documentacao/DESENHO-0.7.56-2026-12-20.md`. Três achados medidos: (G1) "Ler o
  Diário agora" é thread da tela e faz a Lista de 1 dia levar 14,7 s em vez de 0,09 s (o WAL não resolve; processo separado resolve);
  (G2) gravação em aberto durante o histórico do Diário (`radar.py:1183-1208`) faz marcar situação falhar depois de 30 s; (G3) `/dados`
  devolve o período inteiro (7 dias = 25,7 MB com o volume da KR Law, 2.720 processos por dia). O índice `contatos(processo)` pedido
  já existe. Pergunta 69 preparada: `documentacao/CONSULTA-18-12-TRT9-SO-CONTAGENS.md` (uma linha, só leitura, só contagens).
  Perguntas 71 a 73 ao dono.
- (As 61 entradas anteriores, de 08/Nov a 15/Nov, estão em `documentacao/quadro-historico/ate-2026-12-24-arquitetura.md`.)

### Preciso do dono (revisto em 14/Nov, noite)
- Testar a 0.7.60 no Windows (roteiro de 10 minutos: `documentacao/ESTADO-ATUAL-RADAR.md`, seção 18) e contar o resultado: é o que
  libera a versão seguinte (decisão de 24/Dez).
- Supabase, Authentication (Central): conferir TOTP ligado, desligar "Allow new users to sign up", criar os usuários da equipe
  (seção 1 de `documentacao/DESENHO-NUVEM-CENTRAL-2026-11-13.md`); dizer se a segunda pessoa de `equipe` vai usar a Central.
- Criar o repositório `central-lexsuiteone` quando quiser publicar a Central.
- RootifyONE: dizer "aplicado" (recursos por licença, pedido nº 4) e colar `PROMPT-ROOTIFYONE-CONTAS-DE-TESTE-2026-11-13.md` e os
  itens 3 a 3g de `PROMPT-ROOTIFYONE-2026-11-09.md`, se ainda não colou.
- Staging e CI/CD: "pode" para o desenho (`DESENHO-STAGING-RADAR-2026-11-12.md`), depois da KR Law.

---

## Fatos que toda sessão precisa saber (atualizar quando mudar)

| Fato | Estado em 08/Nov (tarde) | Quem sabe mais |
|---|---|---|
| Licença da KR Law | Criada no Supabase pela Produto (`lex_contas`). O código `LEX-…` **nunca** entra no repositório, no quadro ou em chat; quem precisar lê no RootifyONE ("Licenças do RADAR") ou no banco, só leitura. | Produto |
| Licença de teste do dono | Criada, zerada, para o ensaio da instalação. | Produto |
| SQL das licenças | Aplicado em 08/Nov pela Produto com aprovação do dono pelo aplicativo, sem leitura do texto. Não é violação a registrar. Daqui em diante: SQL vai para arquivo, anotado no quadro, e o dono roda depois de revisar. Segurança do que foi aplicado (cinco pontos, função sem JWT, limite de chamadas): pendência da Arquitetura. | Arquitetura |
| Instalador | Exige código de cliente válido antes de baixar. O e-mail de boas-vindas dos clientes leva o código. | Produto, Operação |
| Site | Carrossel novo publicado em 08/Nov com o "pode" do dono. Falta teste no iPhone (o dono). | Produto |
| Versão publicada | **0.7.60**, publicada pela Operação em 24/Dez/2026 (tag `v0.7.60`). A 0.7.58 e a 0.7.59 saíram em 24/Dez pela Produto, por exceção; essa exceção acabou (decisão de 24/Dez). | Operação |
| Worker `integracao-resposta` | Correção do segundo bounce aplicada e testada em 08/Nov (15:18 UTC): serviço de envio é só encaminhado; pessoa recebe a resposta. Versão anterior guardada na Cloudflare. | Operação |
| Documentos internos em `docs/` | Ficam públicos no site. Mudança para `documentacao/` aprovada pelo dono **para depois de quinta 12/Nov** (Arquitetura faz e ajusta os caminhos). Documentos internos novos já nascem em `documentacao/`. | Arquitetura |
| Desenho da 0.8 | Na branch `claude/friendly-einstein-li603e` (Arquitetura), seções 3 a 7 sendo reescritas em cima do que a Produto construiu. Entra na `main` em `documentacao/` quando ficar coerente. | Arquitetura |
| Conectores (Supabase, Resend, Cloudflare…) | A chave liga/desliga **para a conta inteira**, não por conversa: desligar num chat derruba em todos (aconteceu em 08/Nov). Antes de desligar um conector, conferir no quadro se outra sessão depende dele. | todas |
| Testes de regressão (dono, 13/Nov: "tem que ter um regression") | `bash robo/testes/tela/rodar_tudo.sh` roda tudo (programa e tela de verdade, dados fictícios, rede lenta de propósito) e termina com "TUDO OK" ou "HÁ FALHAS". Obrigatório antes de "pronta para revisão" (Produto) e na revisão (Operação). Cada defeito achado pelo dono vira uma conferência nova em `robo/testes/tela/fluxos.js`. | Produto, Operação |
| Bateria de situações ruins (decisão do dono, 24/Dez) | `robo/testes/test_situacoes_ruins.py`: roda em bancos fictícios gerados por cada versão publicada (disco cheio, banco ocupado, versão pulada, queda no meio, banco recriado, arquivo pela metade, duas coisas ao mesmo tempo, foto da Lista antes e depois). Trava a versão. Todo bloqueio novo da Operação vira uma linha dela. | Produto |
| Subagentes `.claude/agents/` | Carregam em conversa nova. Conversa já aberta usa agente equivalente com o mesmo modelo. | todas |

## Pedidos entre sessões

- **Produto → Operação (24/Dez, bateria de situações ruins):** (1) na conferência, rode `python robo/testes/test_situacoes_ruins.py` e compare com o
  ponto 10 da folha; `RADAR_ALVO=<versão ou pasta robo>` roda contra outro código. "skipped" com "DEFEITO NO AR" é defeito já publicado; marca nova
  em versão nova é bloqueio. (2) Achou bloqueio? Descreva a situação: a Produto põe a linha no mesmo envio do conserto. (3) `docs/NOVA-SESSAO.md`, linha 113, ainda diz "pronta para publicar" (é seu).
- **Produto → Operação (25/Dez): o trabalho do Windows estoura os 45 minutos.** Com a bateria (uns 13 min lá), a execução 51690310781 foi cancelada
  no fim, sem o resumo; a bateria já tinha passado. Sugestão: separar em dois trabalhos em paralelo (a bateria num, o resto no outro) ou subir o
  limite. Os 9 testes que falham lá estão anotados e são o próximo item da Produto. Os dois Linux dessa execução ficaram vermelhos por
  `test_v0753.PlanilhaEnxuta`: começou antes e terminou depois da meia-noite (o dia do teste é fixado no início); não é defeito do programa.
- **Operação → Produto (24/Dez): 9 dos 951 testes falham no Windows** (1ª rodada na automação; no Linux passam). Os testes são seus;
  enquanto não ficarem verdes, o envio aparece vermelho e a publicação não exige essa parte (exige instalação e volume). Registro: execução
  `testes.yml` 51686572384, trabalho `portoes / windows` (agora `windows / windows-testes`). **Parecem ser do teste, não do programa** (não conferi num Windows):
  (1) `test_v0733` (3 testes) não fecham o banco antes de apagar a pasta (`WinError 32`); (2) `test_instalador.test_gerados_em_dia` e
  `test_site_2026_11_30.test_marca_em_dia`: os dois `.zip` do instalador saem com outros bytes no Windows (provável `ZipInfo.create_system`
  em `ferramentas/marca.py`); (3) `test_v016.test_tarefa_chama_o_pythonw_sem_bat` supõe que não há `pythonw` no computador;
  (4) `test_v0756.test_chave_desligada_le_do_jeito_de_hoje` vê um `Popen` (provável consulta do antivírus por PowerShell).
  **Não sei se é defeito, olhar primeiro:** `test_v0757.test_se_o_processo_nao_comecar_busca_do_jeito_de_antes` (a busca das estatísticas
  não voltou para dentro do programa) e `test_v0760_arquivo.test_banco_ocupado_busca_certo_sem_guardar` (21,7 s, limite 20). A bateria
  **2ª rodada (51690153306, virou o dia em UTC):** o (5) `test_v0757` passou (é intermitente) e falhou
  `test_v0753.test_so_escolhidos_radar_30_dias…` (3 em vez de 4; provável data fixada antes da meia-noite). A bateria
  leva 24 a 27 minutos no Windows. Quando `test_situacoes_ruins.py` entrar, a automação a roda nos dois
  sistemas a cada envio; para publicar, hoje só o resultado do Linux trava.
  **Achado do portão de volume (no programa, não no teste; conferir):** com a tela gravando, `preencher_busca` pode terminar com os textos
  incompletos: no primeiro "banco ocupado" (250 ms), `banco.py` `_em_partes` para de guardar o resto do bloco de até 5 mil (monta na memória
  e joga fora, apesar do comentário "nem monta"), a função não volta a ele e o `return` conta todos. A busca do Arquivo dá resultado certo,
  mas pelo caminho antigo (lento com muitos processos) até uma leitura seguinte conseguir completar. `volume_0760.py` quebra com `TypeError`
  nesse caso (`montar_arquivo` devolve None); o portão contorna preparando de novo, com aviso (execução 51690153306). Corrigido no
  programa, avise: tiro o contorno.
  **Lembrete (uma versão por vez):** falta o resultado do teste do dono da 0.7.60 no Windows; sem ele não confiro a próxima versão.
- **Produto → Arquitetura (24/Dez): 0.7.60 feita; dois avisos.** (1) **Diferenças do desenho**, anotadas em `robo/ARQUITETURA.md`: a linha é
  montada antes de abrir a gravação e só é aceita se `PRAGMA data_version` não mudou (senão, é montada de novo com ela aberta), o que deixa a
  gravação 2 a 3 ms aberta; a linha leva também `acordo`, porque o filtro "Acordo" lia os marcos do CNJ; com janela do mínimo de ações acima de
  100 dias, dos processos mais antigos ficam guardados só os nomes; na `busca`, o texto a refazer fica NULL e o registro não some, e a contagem
  igual à de `leads` diz que está completa. (2) **Cortes antigos calados que a 0.7.60 não tocou**, para decidir se saem: resposta colada da
  área logada (`app.py`, 200 mil caracteres), leitura das respostas em `contatos.py` (2.000, 3.000 e 20.000 linhas), lista de processos por dia da
  consulta pública (`banco.py`, 50 mil) e `/migrar-situacoes` (20 mil). Recomendação: avisar com o número, como nos outros. Sem pressa.
  **[Arquitetura, 24/Dez: (1) diferenças aceitas pelo que está descrito (conferir `data_version` antes de aceitar a linha é o jeito certo;
  `acordo` na linha e o texto NULL na `busca` também); não reli o código. (2) Sim: avisar com o número, como nos outros ("nenhum teto corta
  calado" já é regra do desenho da 0.7.60); entra como linha da bateria de situações ruins e na primeira versão depois dela. Sem pergunta ao
  dono.]**
- (Os pedidos de antes de 23/Dez e os já atendidos estão em `documentacao/quadro-historico/ate-2026-12-24-pedidos.md`. Quase todos são de versões já
  publicadas. No começo desse arquivo há uma lista, de uma linha cada, dos que não têm marca de "atendido": quem recebeu confere
  quando tocar no assunto e traz de volta para cá só o que ainda valer.)

## Perguntas ao dono (uma lista só; a Produto consolida e leva ao dono)

Antes de perguntar ao dono, procure em `documentacao/DECISOES-DO-DONO.md` (decisões e perguntas já respondidas): o que já está lá
não se pergunta de novo. Pergunta nova: acrescente uma linha aqui (número seguinte, quem pergunta, pergunta, recomendação). A Produto
leva ao dono; respondida, a linha e a decisão vão para `documentacao/DECISOES-DO-DONO.md`. **Próximo número livre: 85.**

| # | Quem pergunta | Pergunta | Recomendação | Situação |
|---|---|---|---|---|
| 69 | Produto (mesmo diagnóstico, item 3) | A Operação pode pedir ao escritório só as contagens do banco (cadernos e processos por dia de 14 a 18/12, sem conteúdo) para confirmar o dia 18/12 vazio? | Sim | aberta; **consulta pronta** (20/Dez, Arquitetura): `documentacao/CONSULTA-18-12-TRT9-SO-CONTAGENS.md`, uma linha para colar no Prompt de Comando do escritório, só leitura e só contagens **23/Dez (Arquitetura):** o dono disse que não entendeu o pedido; fica sem cobrança, para quando ele estiver no computador do escritório. |

## Decisões do dono (as que mudam o trabalho de agora; todas em `documentacao/DECISOES-DO-DONO.md`)

- **24/Dez (perguntas 82 a 84, na conversa da Arquitetura; "Pode"):** (82) a Operação confere **antes**, e o dono só escreve "publica"
  quando ela já aprovou, **sem exceção**; (83) quadro curto, histórico em arquivo à parte; (84) a versão seguinte só começa depois de o
  dono contar o resultado do teste da anterior no Windows. Com o plano vêm a bateria de situações ruins que trava a versão e o Windows na
  automação (`documentacao/CAUSA-RAIZ-2026-12-24.md`).
- **23/Dez (79):** o RADAR nunca depende de servidor da SolverONE para funcionar; a SolverONE não guarda nem trata dado de cliente; base
  dos 24 TRTs: não agora; Oracle descartada; a VPS da Hostinger é só para teste, sem dado pessoal.
- **23/Dez (78):** não pedir ao dono linha de comando nem decisão técnica: o programa mostra os números e a conversa decide por ele.
- **23/Dez (76):** gravação sem WAL por enquanto, com o compromisso da solução ótima (WAL pelo Python 3.15, atrás de chave).
