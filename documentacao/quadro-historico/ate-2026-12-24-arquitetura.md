# Histórico do quadro até 24/Dez/2026: Arquitetura e regras

Saiu de `docs/QUADRO.md` em 24/Dez/2026 (decisão do dono: quadro curto). Texto como estava, sem mudança. Ninguém precisa ler inteiro:
procure com busca quando a tarefa pedir.

## Cabeçalho do quadro até 24/Dez/2026 (regras rápidas antigas)

# Quadro das sessões (ler antes de agir, atualizar antes e depois de cada tarefa)

Três conversas do Claude Code trabalham neste repositório ao mesmo tempo: **Operação** (Sonnet), **Produto** (Opus) e
**Arquitetura** (Fable). Elas não se falam. Este arquivo é o único lugar onde uma vê o que a outra está fazendo. O dono
pede "resumo do quadro" à Operação quando quer saber o estado geral.

Regras rápidas (o detalhe está no `CLAUDE.md`, seção "Trabalho em três sessões"):

1. Antes de qualquer tarefa: `git pull`, ler este arquivo inteiro, anotar na própria seção o que vai fazer e que arquivos
   vai mexer. Depois de enviar para a `main`: atualizar "Feito" e limpar "Fazendo agora".
2. Cada arquivo tem uma sessão dona. Quem não é dono não edita: escreve um pedido em "Pedidos entre sessões".
3. Só a Operação publica versão, e só com o "publica a versão X" do dono naquela conversa.
4. Tarefa em andamento quando este quadro foi criado (08/Nov, tarde) termina como está. As regras valem da tarefa seguinte.

---


## Arquitetura: "Fazendo agora" (entradas concluídas)

- **Causa raiz do vai e volta (24/Dez): entregue; espera o dono nas perguntas 82 a 84.** `documentacao/CAUSA-RAIZ-2026-12-24.md`. Três causas:
  situações ruins sem bateria fixa (8 de 17 defeitos; o disco cheio duas vezes, e a culpa é também do desenho da 0.7.60, que não tinha esse
  teste); a conferência que tenta quebrar é a última e vem depois do "publica"; o que o programa promete está escrito à mão em muitos lugares
  (6 de 17). Cinco mudanças, na ordem: bateria de situações ruins com os bancos das versões publicadas; Operação confere antes do "publica";
  quadro curto; uma versão por vez; Windows na automação. Prompts prontos para depois do "pode" (`PROMPT-PRODUTO-CAUSA-RAIZ` e
  `PROMPT-OPERACAO-CAUSA-RAIZ`, mesma data). Nada mudou em código, regra ou publicação. A Produto não começa versão nova até o dono decidir.
- **Lista leve, 0.7.60 (24/Dez): desenho entregue e pergunta 81 respondida** ("Sim, pode."): as três fatias estão liberadas para a Produto.
  Prompt: `documentacao/PROMPT-PRODUTO-0.7.60-2026-12-24.md`. Próximo da Arquitetura: acompanhar a ficha e a prova lado a lado.
- **Complemento da anamnese (23/Dez): entregue; perguntas 76 a 79 respondidas pelo dono** (Decisões, 23/Dez, noite). Próximo da
  Arquitetura: acompanhar a ficha da 0.7.58 da Produto (lotes na memória, cópia por `backup()`, totais com dia fechado, contagem fora do
  `/dados`, fila do CNJ; **sem WAL**); reavaliar o WAL a cada versão (compromisso com o dono: caminho pelo Python 3.15, seção 6 do desenho
  da gravação). Base dos 24 TRTs: desenho guardado, sem data; nada na VPS.

## Arquitetura: "Arquivos em uso" (anotação de 08/Nov)

- `documentacao/DESENHO-0.8.md`, `documentacao/REVISAO-NUVEM-LICENCAS-2026-11-08.md`,
  `nuvem/supabase/2026-11-08-lex-correcoes-seguranca.sql`, `robo/PENDENCIAS.md` (seção 0.8), `robo/ARQUITETURA.md`
  (linha 1, pedido da Operação), esta seção.


## Arquitetura: "Feito" (mais recente primeiro)

- 15/Nov (7): **Folha da Definition of done por versão (decisão do dono)** registrada nas regras: `CLAUDE.md` (seção DoD nomeia
  Wizard/primeiro acesso, instalador, ajuda de cada tela do AssistONE, tour, busca, manual, Novidades, termos, e-mails, site; regra
  "antes de 'pronta para publicar', preencher `documentacao/dod/<versão>.md`; em branco ou falso = bloqueio"; "Como entregar" cita a
  folha), `.claude/agents/revisor.md` (lê a folha contra o diff, abre cada texto, ponto falso/vago/em branco = bloqueio) e diretriz
  geral do `rootify-one` (mesma regra para todos os apps, folha + teste que trava a versão onde houver testes).
- 15/Nov (6): protótipo da 0.7.48 **aprovado pelo dono** ("produto aprovado, pode codar"); prompt de codificação entregue
  (`documentacao/PROMPT-PRODUTO-0.7.48-2026-11-15.md`): consulta pública (1.3), faixa na largura toda, limpeza automática, filtro de
  cidade, textos (Tudo certo; e-mail do aviso), links da página de antivírus, instalador, DoD e testes.
- 15/Nov (5): `documentacao/ESTADO-ATUAL-RADAR.md` (uma página: no ar, decidido, planejado, o que só o dono faz, testes pendentes;
  **a Produto mantém** daqui em diante; `CLAUDE.md` manda ler antes de responder "o que falta"); plano sem data da varredura pela área
  logada (`PLANO-VARREDURA-AREA-LOGADA-SEM-DATA.md`); prompt de sincronização para a Produto (`PROMPT-PRODUTO-SINCRONIZACAO-2026-11-15.md`).
- 15/Nov (4): **Comparação DJEN × PJe** (`documentacao/COMPARACAO-DJEN-X-PJE-2026-11-15.md`): com duas consultas reais à API pública
  (esquema dos itens) e a visita de 13/Nov. O PJe acrescenta CNPJ, valor da causa, data de distribuição, endereço e às vezes e-mail
  da ré; telefone não vem de nenhum. **Dúvida aberta**: a visita foi num processo do próprio escritório; a consulta de terceiros pode
  mostrar menos. Teste de 5 min com advogado logado em `visita-kr-law/PROMPT-TESTE-GAP-PJE-2026-11-15.md`. Nada muda na 0.7.47/48.
- 15/Nov (3): **Dossiê Astrea × RADAR com o mcp.ai** (`documentacao/DOSSIE-ASTREA-MCP-AI-2026-11-15.md`): junta a navegação de
  13/Nov, a leitura do site mcp.ai e os termos do Astrea (a Aurum veda automação de terceiros sem autorização expressa; o mcp.ai usa
  API interna com usuário e senha; não cria contato). Caminhos P1 a P5; recomendação: escrever à Aurum pedindo autorização (substitui a
  pergunta 25). Prompt de leitura para o Claude in Chrome em `PROMPT-EXPLORAR-MCP-AI-ASTREA-2026-11-15.md`.
- 15/Nov (2): **Astrea via mcp.ai (achado do dono)**: existe um servidor MCP de terceiro (mcp.ai, "Astrea (Aurum)") que usa a API
  interna do Astrea com usuário e senha do escritório ("sem API pública oficial"). Parecer da Arquitetura: NÃO usar com a conta da
  KR Law (senha do escritório e dados de processos passando por um terceiro sem contrato, API interna sem autorização da Aurum,
  LGPD e sigilo profissional; a pergunta 25 continua sendo a porta de entrada). Serve como prova de que a integração é viável; o
  caminho, quando houver, é direto e autorizado pela Aurum, ou pela extensão na sessão do próprio advogado, ou planilha. Nada muda
  no desenho (Astrea adiado).
- 15/Nov (1): perguntas 23 a 25 fechadas (Astrea adiado até o escritório pedir); protótipo da 0.7.48
  (`documentacao/prototipos/0.7.48/prototipo.html`: Armazenamento, filtro de cidade com busca, 4 cenas da leitura pela consulta,
  Histórico com "Limpeza"); lista curta do que o dono testa na 0.7.47 antes da 0.7.48 (resposta no chat; pedido à Produto para
  encurtar o `TESTES-DO-DONO.md`).
- 14/Nov (12): **APLICADO · nuvem da 0.7.47 (CNJ fora e antivírus)** ("pode aplicar" do dono): migração `lex_0747_cnj_antivirus`
  (`lex_registros.antivirus/antivirus_ligado/sinal`, `lex_instalacoes.avisar_cnj`, `lex_avisos_gerais` preparada, `lex_saude_consulta`,
  `lex_saude_quedas`, `lex_saude_alertas`, função `lex_saude_estado()`), `lex-conta` v20 (Supabase v22: `estado_cnj` explícito,
  campos do registro, `avisar_cnj`) e `lex-saude` v3 (alerta à SolverONE, e-mail às instalações que marcaram na queda > 4 h em dia
  útil, sonda da consulta por rodada, `?modo=estado`). Testes com a licença de teste: registro com antivírus gravado, `avisar_cnj`
  gravado, `estado_cnj` ok e 429 na repetição; rodada 22:45 UTC rodou a sonda (TRT20 ok, 56 ms) e os alertas sem erro (a gravação da
  sonda falhou por permissão da tabela nova; concedida em seguida). Registro: `nuvem/supabase/2026-11-14-nuvem-0747-cnj-antivirus.sql`.
  Perguntas 21 a 28 tratadas (Decisões); desenho da limpeza automática; respostas aos pedidos da Produto; prompt de sincronização
  `documentacao/PROMPT-SINCRONIZACAO-2026-11-14.md`.
- 14/Nov (11): **APLICADO · recursos por licença (área logada), nuvem** (dono: "pode aplicar"; pedido nº 4 do RootifyONE):
  migração `lex_recursos_por_licenca`: coluna `lex_contas.recursos` (jsonb {id: true|false}, só exceções), `admin_lex_listar`
  devolve `recursos`, `admin_lex_salvar` aceita `p.recursos` (ids `[a-z0-9.-]{1,40}`, valores booleanos; só codigo+recursos+motivo
  mexe só nos recursos; um evento `licenca_alterada` por recurso: "recurso <id>: ligado | desligado | segue o global", com
  motivo); padrão inicial KR Law `{"area-logada": false}`, licença de teste `true`, eventos gravados. `lex-conta` v19 (Supabase
  v21): `verificar` devolve `recursos` = global+app do RootifyONE com a licença por cima (testado: a licença de teste recebe
  `area-logada: true`). `docs/recursos-do-app.json` declara `area-logada` (nome, onde, padrao false). Testes no banco com
  sessão de dono simulada: salvar só recursos, voltar ao global, id inválido e valor inválido recusados, ficha intacta, 4 eventos.
  Registro: `nuvem/supabase/2026-11-14-lex-recursos-por-licenca.sql` (com o desfazer).
- 14/Nov (10): prompt único da 0.7.47 para a Produto (`documentacao/PROMPT-PRODUTO-0.7.47-2026-11-14.md`), entregue ao dono para colar.
- 14/Nov (9): **página `antivirus.html` no site** (decisão 36 do dono): `paginas/antivirus.html` → `docs/antivirus.html`
  (judicial.solverone.com.br/antivirus.html), PT e EN, sem pedido externo; por que acontece, o que liberar (pasta
  `C:\LexSuiteONE` e `python\pythonw.exe`/`python.exe`), texto pronto para a TI (botão copiar) e passo a passo de 13
  antivírus (Defender, Bitdefender, Kaspersky, ESET, Avast, AVG, Norton, McAfee, Trend Micro, Sophos Home, Panda, Malwarebytes,
  Avira), cada um com a página oficial e a data; marca "fonte lida" ou "confirmar" (só resumo ou comunidade), sem caminho
  inventado. A partir daqui o arquivo é da Produto (dona de `paginas/`); pedido abaixo para os links.
- 14/Nov (8): perguntas 34 a 39 respondidas pelo dono em chat e registradas em Decisões; desenho "CNJ fora e antivírus" ajustado
  (ordem de execução sem certificado nem falso positivo; opção de e-mail em Configuração; página de antivírus com todos os
  principais; aviso geral só preparado).
- 14/Nov (7): liga e desliga por licença explicado (desenho da área logada, seção 2d: ficha no RootifyONE, conferência a cada
  30 min/foco/F5 na 0.7.47, último estado vale sem internet) e prompt para o RootifyONE
  (`documentacao/PROMPT-ROOTIFYONE-RECURSOS-POR-LICENCA-2026-11-14.md`). Divisão sem sobreposição: Produto = `data-recurso` e a
  conferência; Arquitetura = coluna, lex-conta v19, `recursos-do-app.json`; RootifyONE = ficha.
- 14/Nov (6): **desenho "CNJ fora e antivírus"** (`documentacao/DESENHO-LEITURA-E-ANTIVIRUS-2026-11-14.md`): evidência e diagnóstico
  da falha do CNJ (cabeçalhos, sondas, origem), observador já existente (lex-saude) + alerta e `estado_cnj`, leitura pela consulta vara
  por vara; antivírus detectado e orientado (instalador, programa, site, TI), telemetria sem dado pessoal (termos: editorial), tarefa às
  claras sem XML em %TEMP%, falso positivo aos fabricantes, assinatura de código (Azure não aceita Brasil; OV ~US$ 300/ano; adiar).
  Perguntas 34 a 39. Pedido prioritário à Produto (0.7.47).
- 14/Nov (5): fluxo que não trava a tela (faixa de pedido pendente, retomar no passo 3, menu com as duas funções) no protótipo e no
  desenho (2b.7); prompt único da Produto para a 0.7.46 reescrito com todos os artefatos (`documentacao/PROMPT-PRODUTO-0.7.46-2026-11-14.md`).
- 14/Nov (4): teste do dono na 0.7.45 (área logada) registrado: protótipo corrigido (limite por sessão, caixa do pedido com
  copiar, relatório "o que mudou", filtro na lista), seções 2b e 2c no desenho (regras novas e interruptor por licença), pedido à
  Produto, SQL do interruptor proposto. Texto simulado de resposta para o dono testar na 0.7.45 em `documentacao/prototipos/area-logada/`.
- 14/Nov (3): **protótipo navegável da experiência** "Trazer dados da área logada" (`documentacao/prototipos/area-logada/prototipo.html`):
  botão na barra de lote da lista, passo 1 (escopo: marcados, primeiros N ou lista filtrada até o limite do dia; quais dados;
  contagem e lotes), passo 2 (ferramenta, copiar/salvar pedido, 3 instruções), passo 3 (colar texto ou subir .md/.txt/.zip),
  passo 4 (barra de andamento por lote e resumo: pedidos, com dado novo, nada no processo, tentar depois, recusadas, por tipo de
  dado; selo "área logada · hoje" na lista). Referência para a Produto na 0.7.46.
- 14/Nov (2): protótipos do pedido gerado e da resposta esperada em `documentacao/prototipos/area-logada/` (dados fictícios) e
  prompt para a Produto começar a 0.7.46 (`documentacao/PROMPT-PRODUTO-0.7.46-2026-11-14.md`). Agnóstico à ferramenta (Claude in
  Chrome, Codex, Gemini): texto comum na ida, tabela Markdown na volta; o RADAR recusa linha a linha.
- 14/Nov (1): **desenho "Área logada v2"** (`documentacao/DESENHO-AREA-LOGADA-V2-2026-11-14.md`): o que já existe desde a 0.7.16
  (filtro → Preparar busca → clipboard → colar resposta → lista), o que falta (prompt v2 embutido, lotes, arquivo, fonte nova,
  textos) e como o Leandro usa hoje com a 0.7.45. Pedido prioritário à Produto (0.7.46). Nenhum insumo a mais do dono.
- 13/Nov (5): ideia do dono registrada no desenho de staging (seção 7b): executor brasileiro do GitHub Actions numa máquina
  Linux grátis da Oracle Cloud no Brasil, para os testes que precisam de IP do país; depois da KR Law, com o "pode".

### Feito (mais recente primeiro) (segunda lista, mais antiga)
- 13/Nov (4): **nuvem da Central LexSuiteONE aplicada** ("pode aplicar" do dono): passo 0 ok (função `lex-saude` v1 em
  `sa-east-1`, IP de São Paulo, sem bloqueio do CNJ; sem chave devolve 401); 5 migrações (chave conferida no Vault por
  `lex_saude_chave_confere`, tabelas `lex_saude_diarios` e `_dia` com RLS e GRANT só service_role, `admin_lex_central()` com
  equipe + aal2, `lex_saude_resumir()`, pg_net, Vault e cron `lex-saude-diarios` */15 com `x-region: sa-east-1`); primeira rodada
  real: 24 tribunais ok, 24 cadernos publicados. Retenção de 30 dias aplicada por último, com autorização escrita do dono (a
  confirmação do conector para comandos de apagar não aparece na tela dele).
  Para a Produto: `admin_lex_central` já responde (exige o código do celular de verdade); ajustes da seção 7 do desenho.
- 13/Nov (3): **desenho da nuvem da Central LexSuiteONE, fase 1** (`documentacao/DESENHO-NUVEM-CENTRAL-2026-11-13.md`; SQL proposto
  em `nuvem/supabase/2026-11-13-central-saude-diarios.sql`, não aplicado): MFA (passo a passo do dono), `admin_lex_central()` com
  equipe + aal2, saúde dos Diários (tabelas, Edge Function `lex-saude`, cron de 15 min em sa-east-1 com passo 0 de teste de IP),
  custo zero, advisor anotado, DNS/Pages para a Operação. Correção aplicada: `admin_lex_criar` (6 args) sem EXECUTE para PUBLIC.
- 13/Nov (2): **prompt v2 do PJe** pronto para o Leandro usar com o arquivo que o RADAR já gera (`documentacao/visita-kr-law/
  PROMPT-PJE-AREA-LOGADA-V2.md`): roteiro por processo sobre o mapa real (painel → número → `/pjekz/processo/<id>/detalhe` →
  cabeçalho → Dados do processo → petição inicial → notificação), proibições (login, downloads, expedientes, dado de pessoa),
  resposta no formato v1. Pedido à Produto com 5 ajustes no RADAR.
- 13/Nov (1): **resultados da visita à KR Law** guardados e desenhados: relatórios do PJe TRT2 (prompt 1A) e do Astrea (prompt 3)
  em `documentacao/visita-kr-law/resultados/` (só texto, varridos: sem senha, token, código LEX nem pessoa física; nada apagado; os
  prints ficam FORA do repositório público porque mostram CPF, endereço e clientes); resumo de uma página por sistema e três
  caminhos de integração em `2026-11-13-RESUMO-E-INTEGRACAO.md` (A: PJe → RADAR pelo caminho "área logada" já existente, com
  prompt v2; B: planilha no formato do contato PJ do Astrea, sem API nem importação lá; C: clientes do Astrea como excluídas, só CNPJ);
  recomendação A e C na 0.7.34, B depois da Aurum. Perguntas 21 a 28 no quadro. Nada implementado (regra zero).
- 12/Nov (11): respondido o pedido da Operação "Perguntas da revisão da 0.7.36": gatilho das contas de teste reforçado (SECURITY
  DEFINER, migração aplicada e provada); termos não mudam pela consulta do nome da empresa excluída (condições à Produto: mesmo
  interruptor da Receita e um (?)); horário do Diário de hoje: 3h da manhã (resposta do próprio DJEN), não 19h; texto único sugerido.
- 12/Nov (10): **contas de teste na produção aplicadas** (`nuvem/supabase/2026-11-12-contas-de-teste.sql`, "pode aplicar" do dono):
  coluna `teste` em `lex_contas`, `assinaturas` e `sol_feedback` (gatilho marca sozinho pela licença ou pessoa); `admin_lex_listar`
  devolve, `admin_lex_salvar` grava, `admin_lex_criar` ganhou a versão com `p_teste`; `admin_sol_retorno` e `admin_feedback_painel`
  excluem contas de teste (`sem_contas_de_teste: true`); a licença "Teste Marcelo (SolverONE)" marcada, a KR Law não. Conferências
  todas verdadeiras; gatilho provado com um chamado de teste desfeito. Tela: pedido ao RootifyONE (prompt, item 3g).
- 12/Nov (9): **desenho de staging e CI/CD do RADAR** (`documentacao/DESENHO-STAGING-RADAR-2026-11-12.md`): canais staging e
  produção com o mesmo pacote assinado (`publicar.yml` com destino + `promover.yml` com aprovação do dono por GitHub Environment,
  sem recompilar; desfazer com manifesto `substituir`); licença com `canal` e resposta `ambiente` (etiqueta STAGING vinda da nuvem);
  projeto Supabase `solverone-staging` gratuito com esquema pelos SQL do repositório e dados fictícios; e-mails de staging só para a
  lista do dono com `[STAGING]`; site e aceite em `staging.judicial` por Cloudflare Pages + Access; limpeza da produção depois, com
  cópia; Windows de teste gratuito no GitHub Actions e VM sob demanda (< US$ 10/mês). Registrado como "depois da KR Law"; esperando o
  "pode" do dono e o padrão da diretriz geral.
- 12/Nov (8): **página de aceite, 4 pedidos do dono** (teste da 0.7.33; visita sexta 13/Nov), publicada no site: (1) modo leitura:
  o parágrafo abaixo da busca ocupa a largura do conteúdo (1284 px a 1366 px, igual à grade); (2) texto novo do dono no modo
  leitura ("Termos do RADAR JUDICIAL, versão 1.0, de 11/Nov/2026. O aceite em nome do escritório é registrado nesta página…"),
  também na cópia fixa `termos/v1.0.html`; (3) o aviso "Role o texto…" vai para o alto do cartão (sempre à vista em 1366×768 e
  1280×720) e o clique na caixa ainda travada rola o texto até o fim e libera a caixa (conferido no Chromium); cartão mais curto
  (rótulos e dicas menores) para a caixa aparecer a 768 px de altura; (4) termos dentro do programa: cabe, desenho e pedido à
  Produto abaixo (0.7.34). Nenhum pedido externo novo na página; termos sem mudança de texto.
- 12/Nov (7, URGENTE do dono): **aceite pela página confirmado de ponta a ponta**. A Produto e a Arquitetura receberam o mesmo
  urgente e publicaram a mesma correção (CORS e OPTIONS 204, só para judicial.solverone.com.br) com 50 s de diferença: Produto
  v18 (11h37, com o "pode aplicar" do dono, commit `1225b27`), Arquitetura v19 (equivalente, sem `Access-Control-Max-Age`). A
  Produto pediu que o repositório ficasse igual ao que está publicado; a Arquitetura fez o inverso, com o mesmo resultado:
  republicou o texto exato da `main` (commit `1225b27`) como **v20**, conferido byte a byte pela leitura da função publicada
  (cabeçalho do arquivo segue "v18"; a nuvem e a `main` são idênticas; OPTIONS devolve 204 com `Max-Age`). Daqui em diante só a
  Arquitetura mexe na `lex-conta`. Teste real na página publicada com a licença de teste do dono (Chromium): protocolo
  `ACE-000001-416B13`, linha em `sol_aceites` (versão 1.0, origem e-mail), evento em `lex_eventos`; a trava da licença de teste
  está liberada por esse aceite. `aceite.html` não precisa mudar. A KR Law continua sem aceite e com a trava ligada: o Leandro
  aceita pelo link do e-mail de boas-vindas ou pelo link que o programa mostra.
- 12/Nov (6): respondido o pedido da Operação sobre a migração dos critérios com vários computadores (opção ii: cópia "antes da
  0.7.33" na pasta de cópias e migração lendo dela), cópia dos critérios da 0.7.32 a todas as áreas (sim) e termos para o chamado
  (versão 1.1 material antes de ligar na 0.7.34). Desenho atualizado (1.4 e 2.5).
- 12/Nov (5): `CLAUDE.md` a pedido da Produto: pacote 46 e 45 a partir da 0.7.33 (`lexsuite/documento.py`) e linha das Novidades
  "menu ☰ → Ajuda → Novidades da versão".
- 12/Nov (4): `lex-conta` **v17 publicada**: ações `chamado` (grava em `sol_feedback` via `sol_enviar_feedback`, app `radar-judicial`,
  limites 5/dia por instalação e 20/dia por licença, evento `aviso_enviado`) e `chamado_anexo` (URL assinada de envio, 2 h, PNG/JPEG/WebP,
  5 MB, 2 por chamado). Testada com código desconhecido. Perguntas 17 e 18 retiradas (decididas pela Arquitetura, "pode" do dono em
  chat). Prompt para a Produto em `documentacao/PROMPT-PRODUTO-0.7.33-2026-11-12.md`.
- 12/Nov (3): **desenho dos três pedidos do dono** (teste da 0.7.31) em `documentacao/DESENHO-CRITERIOS-CHAMADOS-CNPJ-2026-11-12.md`:
  critérios e excluídas por pessoa, no computador, por área (`criterios.json`, migração única, planilha sem as abas editáveis);
  chamados pelo AssistONE até a central de feedback do RootifyONE via `lex-conta` v17 (sem chave no programa, prévia do que vai,
  anexo por URL assinada na 0.7.34, sem Drive); CNPJ alfanumérico (`documento.py`, extração com DV e máscara ou contexto, consulta
  com falha suave). Pedido da Produto respondido; perguntas 17 e 18 ao dono; item 3f no prompt do RootifyONE.
- 12/Nov (2b): `lex-conta` **v16 publicada** (`conferir` devolve `termos`; `verificar` devolve `termos.versoes`); teste com código
  desconhecido ok; `termos/v1.0.html` e `aceite.html` novos no ar.
- 11/Nov (4): a mesma regra registrada, a pedido do dono, na planilha do Drive "0-SolverONE DIRETRIZES E BACKLOG v12
  2026-11-11": aba "DIRETRIZ GERAL", linha **nº 211** ("Definição de pronto: conteúdo das orientações", 0 Ground Rule,
  0-Crítico, Todos) e aba "LexSuiteONE", item nº 3 (✅ Feito no RADAR).
- 11/Nov (3): **definição de pronto como regra geral da SolverONE** (dono, 11/Nov): seção nova na diretriz geral do
  `rootify-one` (`.claude/skills/diretrizes-gerais-apps/SKILL.md`, "Definição de pronto: conteúdo das orientações") e
  resumo no `CLAUDE.md` de lá, via PR #113 do rootify-one (só documentos); no `CLAUDE.md` daqui, item (4) "qualquer outra
  orientação" ((?) de campo, dicas, avisos, e-mail, LEIA-ME, roteiros, site, documentos) e "vale para correção de bug".
- 11/Nov (2): **ativação por e-mail e código** (desenho `documentacao/DESENHO-ATIVACAO-EMAIL-CODIGO-2026-11-11.md`) e
  **`lex-conta` v15**: ação `conferir {codigo, email}` (não grava; diz se o código vale para o e-mail, com `dominios` e
  `escritorio`) e `cadastrar` recusa e-mail fora dos domínios liberados (`dominio_nao_liberado`; antes ficava "aguardando").
  Página de aceite: código mascarado em todo lugar (inteiro só no e-mail de boas-vindas).
- 11/Nov: **termo único e trava ligada** (pedido da Produto "Termos e aceite" + decisão do dono): `2026-11-11-sol-termo-unico.sql`
  aplicado (`sol_termos.ativo`; `lexsuiteone-uso` inativo; `lexsuiteone-termos` fica na versão **1.0** (decisão do dono, 11/Nov: ninguém usou ainda; o número só sobe depois do primeiro cliente), hash do texto;
  aceite vindo do programa exige só o nome; `exigir_aceite = true` na KR Law e na licença de teste, com evento e log);
  **`lex-conta` v14** (escritório e pessoa no mesmo termo; `termos.pessoa.link = aceite.html?ler=1`; link da trava usa o
  e-mail da pessoa do computador quando a ficha não tem responsável). Página 1.2 publicada: código e e-mail viram texto
  cinza sem foco, código mascarado como no Perfil (`LEX-••••-XXXX`), seção 2 com o texto do termo único, `?ler=uso` mostra o
  texto inteiro. Por que a conta de teste lia sem aceite: trava desligada + 0.7.28 sem `suporta_aceite_uso`; não havia aceite.
  Desenho: `documentacao/DESENHO-TERMOS-UNICO-2026-11-11.md`. Prompt para a Produto revisar e-mail e manual:
  `documentacao/PROMPT-REVISAO-EMAIL-E-MANUAL-2026-11-11.md`.
- 10/Nov: **modo leitura da página de aceite** (`?ler=1` e `?ler=uso`, pedido da Produto): sem a coluna do formulário, a
  página inteira rola, índice fixo ao lado do texto (até 80 caracteres), busca no alto com destaque, contador "3 de 7" e
  setas (Enter/Shift+Enter), texto de abertura próprio do modo leitura; no `?ler=uso` só as seções 3 a 5, no cartão da
  largura do texto. Conferido em capturas a 1400 px. Publicado.
- 10/Nov: quatro pedidos da Produto: regra das pastas do Google Drive no `CLAUDE.md`; `docs/recursos-do-app.json` sem versão
  do programa (campos `declaracao` e `atualizado_em`); cabeçalho da `lex-conta` com o número da publicação (v13) e **data
  "hoje" em America/Sao_Paulo para a validade da licença** (antes era UTC: entre 21h e meia-noite de Brasília a licença
  vencia um dia antes); o corte do evento diário de acesso segue em UTC, como os carimbos. `lex-conta` v13 publicada.
- 09/Nov (noite, 6): **página de aceite na largura toda e parâmetros por fragmento** (pedido da Produto): `paginas/aceite.html`
  em duas colunas (termos com índice ao lado e coluna de texto de até 80 caracteres; formulário fixo à direita; uma coluna
  no celular), lê `#codigo=…&email=…&nome=…` além da query (fragmento vence e é apagado da barra), conferido em captura de
  tela a 1400 px e 390 px. E-mail de boas-vindas e a mensagem da `lex-conta` passam a usar o link com `#`. **Interruptores do
  RootifyONE no RADAR**: `lex-conta` v12 devolve `recursos: {assistone: true/false, …}` na ação `verificar`, lido de
  `solverone.com.br/solverone-dados/recursos/global.json` e `recursos/radar-judicial.json` (o do app vence; cache de 5 min;
  sem o arquivo, o campo não vem e o programa mantém o último). `docs/recursos-do-app.json` publicado no site do produto
  declarando `assistone` para o Controle dos apps. Pedido ao RootifyONE (prompt, item 3d) para ler esse arquivo de
  `judicial.solverone.com.br` e publicar `recursos/radar-judicial.json`.
- 09/Nov (noite, 5): **Termos 1.1 publicados** com o "pode publicar" do dono (texto aprovado por ele e pelo Leandro,
  `documentacao/TERMOS-V1.1-PROPOSTA.html`): `paginas/aceite.html` → `docs/aceite.html` no ar em
  `judicial.solverone.com.br/aceite.html` (11 seções, índice, código e e-mail fixos pelo link, nome editável, modo `?ler=uso`
  mostra as seções 3 a 5 para a pessoa); passo "Antes de instalar, aceite os termos" nos modelos `docs/email/email-boas-vindas.*`
  (link com `codigo`, `email`, `nome`), campo `{{email}}` no `LEIA-ME.md` e `--email` no `preencher.py`. **Versão 1.1 vigente**
  nos dois termos de `sol_termos` (update registrado em `2026-11-09h-sol-termos-versao-1-1.sql` e no log; sem reaceite).
  `CLAUDE.md`: pacote 44/43 e regra de pessoa física alinhada à decisão de 08/Nov. Revisão da planilha grande respondida
  (tabela de pedidos). A branch `claude/friendly-einstein-li603e` deixa de ter rascunho pendente.
- 09/Nov (noite, 4): **versão nova dos termos** (pedido nº 2 do RootifyONE): SQL `2026-11-09g-sol-termos-versao-nova.sql`
  aplicado (`sol_termos.reaceite_obrigatorio`; `admin_sol_termo_publicar` com `p_reaceite`; `sol_aceite_situacao` com
  `reaceite_obrigatorio` e `vigente_desde`) e **`lex-conta` v11** (escritório volta a travar só com reaceite ligado; pessoa
  sempre). Desenho 5d e prompt do RootifyONE (3c). **Termos v1.0 corrigidos na branch** (6 pontos do dono: sócios/MEI com
  fonte e sem autor/testemunhas; pasta compartilhada só para suporte; área logada pela credencial do advogado; sem IA e
  extensões por conta do escritório; pasta escolhida pelo escritório; quem aceita o quê; modo `?ler=uso` mostra só a seção 1).
- 09/Nov (noite, 3): **termos em duas camadas** (decisão do dono): SQL `2026-11-09f-sol-termos-duas-camadas.sql` aplicado
  (`sol_termos` com as versões vigentes; `sol_aceites.fuso`; `sol_termo_vigente` pública; `admin_sol_termos`,
  `admin_sol_termo_publicar`; `sol_aceite_situacao`; registrar confere versão e alcance) e **`lex-conta` v10** publicada
  (`cadastrar` aceita `aceite_uso`; `verificar`/`cadastrar` devolvem `termos.escritorio` e `termos.pessoa`; trava
  `aceite_uso_pendente` só com `suporta_aceite_uso: true`). Página (branch) com modo leitura `?ler=uso`. Desenho do item 82
  em `documentacao/DESENHO-ESTATISTICAS-HISTORICAS.md` (perguntas P10 a P12). Decisão 5c e prompt do RootifyONE (3b) atualizados.
- 09/Nov (noite, 2): **liberação manual e segurança do aceite** (pedido do dono): SQL `2026-11-09e-lex-aceite-seguranca.sql`
  aplicado (`admin_lex_dispensar_aceite` com motivo e registro; `sol_aceite_registrar` só para service_role; e-mail
  mascarado na consulta pública) e **`lex-conta` v9** publicada (ação `aceite`: grava, registra evento, manda e-mail de
  confirmação ao responsável e à SolverONE; testada). Página (na branch) passa a gravar pela `lex-conta`. Prompt de
  sincronia para a conversa do RootifyONE em `documentacao/PROMPT-ROOTIFYONE-2026-11-09.md`. Desenho: DECISAO…, seção 5b.
- 09/Nov (noite): **licença ativa, uso travado até o aceite** (pedido do dono): SQL `2026-11-09d-lex-exigir-aceite.sql`
  aplicado (`lex_contas.exigir_aceite`, padrão true; as licenças existentes ficaram false até a página ser publicada;
  `admin_lex_salvar`/`admin_lex_listar` com o campo; `sol_aceite_registrar` exige e-mail da licença; `sol_aceite_contexto`
  devolve o e-mail do responsável) e **`lex-conta` v8 publicada** (`motivo: aceite_pendente` na ação `verificar`, com o
  link; campo `aceite` em toda resposta; testada: código desconhecido continua 200 `codigo_desconhecido`). Página e
  e-mail (na branch): código e e-mail fixos, nome editável, link com `&nome=`. Desenho: DECISAO…, seção 5a.
- 09/Nov: **SQL aplicados com o "pode aplicar" do dono** (conferência toda "true"): `2026-11-09b-sol-aceites.sql`
  (tabela genérica `sol_aceites`, imutável; `sol_aceite_registrar` e `sol_aceite_contexto` públicas de propósito, com
  limite de chamadas; `sol_tem_aceite`; `admin_sol_aceites`) e `2026-11-09c-lex-listar-responsavel-aceite.sql`
  (`admin_lex_listar` único: atende o pedido nº 1 da conversa do RootifyONE e acrescenta `aceite`). Advisor de
  segurança: só os avisos esperados de função pública (`sol_aceite_*`, por desenho) e de função para `authenticated`
  (padrão de todas as `admin_*`).
- 09/Nov: decisão **quem faz o quê entre LexSuiteONE e RootifyONE** (`documentacao/DECISAO-B2B-QUEM-FAZ-O-QUE-2026-11-09.md`).
- 09/Nov (madrugada): **nuvem aplicada e publicada** (o conector voltou depois que o dono religou os conectores da conta):
  SQL `2026-11-09-sol-retorno-e-lex-auditoria.sql` (conferência toda "true"; `sol_apps` tem `radar-judicial`, suíte
  `lexsuiteone`, acesso `instalado`), `lex-conta` v7 (código v6, com `retorno` e `RESEND_API_KEY_LEX`) e `lex-equipe` v1
  publicadas e testadas (sem login → 401; código desconhecido → resposta normal). **O botão "Preparar e-mail de
  boas-vindas" do RootifyONE 0.18.16 está pronto para uso.** Lição: os conectores são ligados e desligados por conta,
  não por conversa; desligar num chat desliga em todos.
- 09/Nov (tarde): **RootifyONE 0.18.16 publicado** (PR #99 do rootify-one, mesclado): menu B2B → LexSuiteONE → RADAR JUDICIAL; ficha com e-mail do
  responsável, lote de e-mails (inválidos antes de salvar), Ativar/Pausar com motivo e histórico com quem/motivo, bloco
  Retorno, botão "Preparar e-mail de boas-vindas" com prévia e confirmação (envio pela `lex-equipe`), botões (?) de ajuda;
  Apps da plataforma com Suíte e Acesso; regras (?) e B2B na diretriz geral. `lex-conta` v6 (`retorno`) e `lex-equipe` v1
  escritas e conferidas pelo compilador. Teste `teste/licencas.js`: 36 verificações verdes.
- 09/Nov: decisões do dono recebidas. Entregues: `documentacao/DESENHO-RETORNO-E-ROOTIFY.md` (totais por situação para a
  SolverONE, agnóstico em `sol_retorno_diario`; ficha da licença: responsável, lote, Ativar/Pausar com motivo, boas-vindas
  com prévia, apps e menu B2B; quem faz cada parte), SQL `2026-11-09-sol-retorno-e-lex-auditoria.sql` (testado em
  Postgres local, ainda não aplicado: conector fora), `documentacao/TERMO-TRATAMENTO-DADOS-RASCUNHO.md` (para o dono e
  o Leandro revisarem), regra "Perguntas ao dono: uma lista só" no `CLAUDE.md`.
- 09/Nov: desenho curto de Arquivo, status no banco com lote, limpeza do bruto, Estatísticas diárias e frente
  (`documentacao/DESENHO-ARQUIVO-ESTATISTICAS.md`), lido com a pesquisa do acesso ao PJe; 6 perguntas ao dono. Contatos
  (itens 40 e 41): decisões do dono registradas e pedido à Produto.
- 08/Nov (noite): regra de tipos de `lex_eventos` aplicada (dono confirmou no computador): nuvem completa. Prompts do
  Claude in Chrome para a chave do Resend em `documentacao/PROMPTS-CHROME-RESEND-SUPABASE.md`. Desenho curto dos contatos
  (itens 40 e 41) em `documentacao/DESENHO-CONTATOS.md`, aguardando as 5 respostas do dono.
- 08/Nov (noite): **RootifyONE 0.18.15 publicado** (PR #98 do rootify-one): Licenças do RADAR com aprovar/recusar pessoa,
  Esquecer computador, domínios, e-mail de boas-vindas, modalidade Instalado/Nuvem, avisos da nuvem e busca por domínio.
  Teste `teste/licencas.js` com 26 verificações verdes. Item F (modalidade) aplicado no banco (SQL `2026-11-08c`) e na
  `lex-conta` (publicada de novo, devolve `modalidade`).
- 08/Nov (noite): **nuvem aplicada pela Arquitetura, pelo conector** (decisão do dono): SQL de correção de segurança
  (tudo "true") e SQL da licença em uso, e, em seguida, a regra de tipos de `lex_eventos` (confirmada pelo dono no computador). `lex-conta` **v4 publicada** e
  testada: código inválido, desconhecido, registro de erro com limpeza de caminho e e-mail, limite 429 na 7ª chamada,
  GET recusado. Enquanto a regra de eventos não rodar, os tipos novos de evento não gravam (a função ignora o erro;
  nada mais é afetado). Migrações registradas como 20261108230001 e 20261108230002.
- 08/Nov (noite): licença em uso aprovada pelo dono (C1, D1, E). SQL em `nuvem/supabase/2026-11-08b-lex-licenca-em-uso.sql`
  (testado em Postgres local) e `lex-conta` v4 em `nuvem/supabase/functions/lex-conta/index.ts` (limites por chamada com
  HTTP 429, em uso, aprovação por domínio, avisos via Resend com caixa de saída, e-mail sugerido, respostas genéricas).
  **Não publicada ainda**: depende do SQL. Pedido à Produto para a tela e o instalador (abaixo).
- 08/Nov (noite): desenho "licença em uso" em `documentacao/DESENHO-LICENCA-EM-USO.md`: id estável em
  `%LOCALAPPDATA%` (A1), aviso de código em uso só com contagens, domínio do e-mail com `aguardando` sem bloquear (C1),
  avisos por e-mail pela `lex-conta` com caixa de saída (D1), e-mail de boas-vindas devolvido só até a primeira pessoa (E).
  Pedidos 16, 18 e 19 do quadro atendidos; `CLAUDE.md` com a contagem da 0.7.10.
- 08/Nov (noite): desenho da 0.8 reescrito em cima do que a Produto construiu (`lex_contas`, `lex_usuarios`,
  `lex_instalacoes`, `lex-conta`): acesso ao site separado do cadastro, pareamento com credencial por computador,
  `lex_batimentos`/`lex_listas`/`lex_itens`, retenção 45 dias, funções do site e da equipe, etapa 0 de segurança.
- 08/Nov (noite): revisão de segurança da nuvem das licenças (R1 a R9) e SQL de correção em arquivo, testado em Postgres
  local; o dono revisa e roda. Resumo: nenhum vazamento possível hoje; robustez e preparo para a 0.8.
- 08/Nov: pasta `documentacao/` criada (decisão do dono); `robo/ARQUITETURA.md` linha 1 com RADAR JUDICIAL (pedido da
  Operação); `CLAUDE.md` já estava certo.
- 08/Nov: plano da 0.8 apresentado ao dono com as decisões D1 a D8; confirmadas, mais D9 (SQL das licenças).


## Arquitetura: "Preciso do dono" (linha antiga)

- Testar a 0.7.47 no Windows (6 passos curtos, ver resposta de 15/Nov) e depois dizer "pode codar a 0.7.48".

## Fatos: linha antiga da "Versão publicada"

| Versão publicada | 0.7.20, publicada pela Operação em 09/Nov (22:08 UTC) com o "publica a versão 0.7.20" do dono (AssistONE embutido sem IA e sem pedido externo, menu em gaveta, lupa, pastas explicadas, última leitura, CSP nas páginas locais, interruptor do AssistONE pela conferência da licença; a 0.7.18 e a 0.7.19, que não saiu, estão dentro dela); hash e assinatura conferidos, 45 e 44 arquivos nos pacotes, site e downloads servem a 0.7.20, tag `v0.7.20`. Quem já tem a 0.7.18 recebe pela atualização assinada. | Operação |

## Texto de abertura antigo da seção "Perguntas ao dono"

## Perguntas ao dono (uma lista só; a Produto consolida e leva ao dono)

Antes de perguntar ao dono, confira esta lista: se a pergunta já está aqui ou já foi respondida em "Decisões", não
pergunte de novo. Pergunta nova: acrescente uma linha (número seguinte, quem pergunta, pergunta, recomendação). A Produto
leva ao dono, registra a resposta em "Decisões" e marca aqui "respondida".

|---|---|---|---|---|
