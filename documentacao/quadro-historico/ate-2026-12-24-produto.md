# Histórico do quadro até 24/Dez/2026: Produto

Saiu de `docs/QUADRO.md` em 24/Dez/2026 (decisão do dono: quadro curto). Texto como estava, sem mudança. Ninguém precisa ler inteiro:
procure com busca quando a tarefa pedir.

## Produto: "Fazendo agora" (entradas de versões já publicadas)

- **0.7.57 publicada em 24/Dez** (tag `v0.7.57`). Registro da entrega:
- 23/Dez: **0.7.57 pronta para publicar, FORA da `main`** (**`5357202`, que substitui o `b472844`**: mais duas correções de tela, o tracejado
  da última coluna da Sazonalidade cortado na borda, print do dono, e o endereço de pasta comprido que alargava a Configuração em tela
  estreita; bateria inteira refeita, 774 testes e telas OK, revisor aprovou; na branch `claude/lexsuiteone-judicial-product-22f871`): os 7 ajustes do
  diagnóstico de 23/Dez, estatísticas em processo à parte e o tracejado vermelho da Sazonalidade. Entra na `main` só depois de a 0.7.56
  ser publicada, para não sair no lugar dela. `test_v0757.py` 36; `unittest` 774 OK; `rodar_tudo.sh` TUDO OK; revisor: 4 bloqueios
  corrigidos (o principal: dezembro lido inteiro ficava vermelho por causa do recesso), aprovado na segunda leitura. Folha
  `documentacao/dod/0.7.57.md`. Parei aqui.
- 23/Dez: **0.7.56 corrigida e pronta para publicar de novo** (`4a1db5f`): os 5 bloqueios da Operação (B1 a B5), os médios e quatro pontos da
  Arquitetura (item c do complemento), cada um com teste escrito antes. `test_v0756.py` 39, `fluxos.js` parte 15; `unittest` 738 OK;
  `rodar_tudo.sh` TUDO OK; Bandit do GitHub verde (falhava desde `3956a7e`, falso alarme); revisor: 1 bloqueio (o código 75 se perdia no `main`), corrigido e aprovado na segunda leitura. Pedido à Operação
  abaixo. A 0.7.57 vem logo depois, em envio separado.
- 23/Dez: **diagnóstico do teste do dono na 0.7.55** (`documentacao/DIAGNOSTICO-RADAR-2026-12-23.md`): troca de tribunal durante a leitura,
  filtro TRT9 preso, barra parada, aviso de 2 minutos, Interromper desalinhado, recesso tratado como Diário incompleto. Nada implementado;
  pergunta 74 respondida ("Pode, as duas coisas"): **0.7.57 feita (acima)**, escopo nas 7 propostas do diagnóstico mais a busca de
  estatísticas em processo à parte. Arquivos: `robo/`, `paginas/`, `docs/` gerado, `documentacao/dod/0.7.57.md`. Prompt da Arquitetura em `documentacao/PROMPT-ARQUITETURA-2026-12-23.md`.
- 21/Dez: **0.7.56 pronta para publicar** (`3956a7e`; desenho da Arquitetura, partes A a D): "Ler o Diário agora" em processo à parte
  (sem janela, prioridade baixa) com volta automática para a thread se não começar em 5 s ou parar sem resultado; nenhuma gravação aberta
  durante pedido à internet (tela espera 5 s e diz "A leitura está gravando"); três índices e período pela data com o mesmo resultado e a
  mesma ordem (foto da Lista); parte fixa do `/dados` guardada 5 min; `dados_medida` no registro técnico. Desvio declarado na parte D: um
  pedido com a parte fixa guardada no programa, em vez de dois pedidos da tela (mesmo ganho, contrato igual). `test_v0756.py` (19),
  teste com processo de verdade, volume 600 mil e 1,4 milhão (folha); `unittest` 718 OK; `rodar_tudo.sh` TUDO OK; revisor: 2 bloqueios
  corrigidos. Folha `documentacao/dod/0.7.56.md`. Pedidos à Operação e à Arquitetura abaixo.
- 20/Dez: **0.7.55 pronta para publicar** (`de23740`; diagnóstico, propostas 1, 2 e 5, "Começar a 0.7.55" do dono): Painel com período
  vazio mantém os botões e diz o período; Diário vazio ou muito menor que o normal fica a conferir e é relido (até 3 vezes; na primeira
  leitura, os buracos isolados dos últimos 14 dias voltam, no máximo 3 por tribunal: o 18/12 do TRT9); "Atualizado em" nos quadros.
  `test_v0755.py` (15, os 11 primeiros antes do código, commit próprio), `fluxos.js` bloco 14 (falha com a 0.7.54); `unittest` 699 OK;
  `rodar_tudo.sh` TUDO OK (as datas fictícias dos testes de tela passaram a andar com o dia: fixas em 02 a 06/Nov, saíam do "Último
  mês"); revisor: 4 bloqueios corrigidos. Sem tabela nem coluna nova. Folha `documentacao/dod/0.7.55.md`. Pedido à Operação abaixo.
- 20/Dez: **Diagnóstico do RADAR** (pedido do dono com a 0.7.54 em uso): `documentacao/DIAGNOSTICO-RADAR-2026-12-20.md`, 8 propostas
  (defeito do "último dia útil", caderno vazio dado por lido, leitura que trava a tela, fila das estatísticas, "atualizado em" nos
  quadros, Lista incremental, índices, AssistONE novo). Nada mudado no programa. Perguntas 68 a 70 esperam o dono.
- 30/Nov: **Site novo pronto para publicar** (página inicial de `judicial.solverone.com.br`, protótipo 4 aprovado pelo dono; NÃO é o
  programa). Na branch `claude/lexsuiteone-judicial-product-22f871` (commit `ada2fa8`; o trabalho em si são `4423a24` e `80babd0` sobre
  `6cdfb9f`), não na `main`. Arquivos: `paginas/index.html`, `docs/index.html` (gerado), `robo/testes/test_site_2026_11_30.py` e a folha
  `documentacao/dod/site-2026-11-30.md`. Pedido à Operação abaixo. Parei aqui.
- 26/Nov: **0.7.54 pronta para publicar de novo** (`7d722d2`, sobre `fc118fa`), com o BLOQUEIO da Operação corrigido: data de ajuizamento,
  novo/antigo, ordem e fontes voltam a sair do sinal pelo TEXTO, como na 0.7.53 (`radar.sinal_texto`); o `sinal` gravado vale só para
  o sinal mostrado, como antes. Teste `ComoNa0753` (720 combinações com e sem `sinal`, NFD, dois espaços; os dois casos do revisor;
  normalização igual à da 0.7.53 caractere a caractere) falha com a regra da `fc118fa` e passa agora. Junto: "Federal Revenue" fora
  das Novidades da 0.7.43, Novidade EN por substantivo, "Depois por" com as duas datas de ajuizamento, desarquivar limpa a memória dos
  períodos, resposta atrasada dos anteriores da empresa descartada. Tempo mantido (50 mil fictícios: limpeza ~9 s, Lista 15 dias
  ~0,8 s nesta máquina). Folha `documentacao/dod/0.7.54.md` (pontos 1, 6, 10 e 12); unittest 678 OK; `rodar_tudo.sh` TUDO OK; revisor
  aprovado, sem bloqueio. Banco: nenhuma tabela nem índice novo.
- 24/Nov: **0.7.53 pronta para publicar** (leva junto a 0.7.52; pedido à Operação abaixo). Pedidos à Arquitetura: nuvem v21 das
  amostras e contagem do pacote (dois módulos novos). Próximo: teste do dono com dois computadores (ESTADO-ATUAL, seção 11).
- 24/Nov: **0.7.52** (teste do dono na 0.7.51 em inglês): inglês sem sobras, "Court Journal", "Manual de uso / User guide", termos em
  inglês com seletor (`paginas/aceite.html`, português igual à 1.0, sem aceite novo), limpeza da planilha visível (andamento, resultado,
  ✕), ressalvas 1 a 5 da Operação sobre a 0.7.51, Novidades sucintas. Folha `documentacao/dod/0.7.52.md`. **Pronta para publicar**
  (pedido à Operação abaixo). Perguntas 59 a 67 (desenho `documentacao/DESENHO-AMOSTRA-E-PLANILHA-EM-REDE.md`) esperam o dono.
- 20/Nov: **0.7.51 publicada** (tag v0.7.51, pela Operação). Filtro de quantidade de processos da empresa e "Ler um período" maior
  continuam para depois (pedem desenho).
- 16/Nov: **0.7.50 publicada** (tag `v0.7.50`, pela Operação). Ressalvas da revisão anotadas para a 0.7.51 (abaixo, em Pedidos). Feito (feedback da 0.7.49, itens 1 a 31 e 33; 13 fica como está, decisão 50; 32 é do celular,
  sem data). Feito: agrupamento (alcance no bloco, setinha, caixinha, sem CNPJ com triângulo e "CNPJ provável", copiar contato 90 dias
  com desfazer, "Excluir esta empresa"), filtros numa linha no notebook com rótulos curtos e barra compacta, "Aplicar" na barra de
  seleção, Configurações (rodapé, frase do Salvar, consulta com (?), Rotina de limpeza com "Não confirmar" e prazos gravados, volta do
  Histórico no mesmo ponto), registro com "Enviar ao suporte", 10053 sem rastro, tour sem rolar; manual, AssistONE, Wizard,
  Novidades; folha `documentacao/dod/0.7.50.md`; `test_v0750.py` (20) e `fluxos.js` bloco 12 (21); revisor com o bloqueio
  (este quadro) e as ressalvas corrigidos. Linha do instalador na folha da 0.7.48 (item 14).
- 15/Nov: teste do dono na janela "Trazer dados da área logada" (0.7.47): 11 achados em `documentacao/FEEDBACK-TESTE-0.7.47.md`
  (causas conferidas: pedido lento porque remonta o Arquivo de 90 dias a cada mudança; (?) dentro de janela desenhado atrás dela;
  "Quantos" aceita acima do limite). Entram na 0.7.48. Resposta simulada para o passo 3:
  `documentacao/prototipos/area-logada/resposta-simulada-TESTE-0.7.47.md`.
- 15/Nov: sincronização da Arquitetura lida; a Produto assume `documentacao/ESTADO-ATUAL-RADAR.md` (atualizada a cada entrega e
  decisão); `TESTES-DO-DONO.md` aponta para ela; perguntas 23 a 25 fora das listas; varredura pela área logada anotada como "planejado,
  sem data". **A 0.7.48 só começa com o "pode codar a 0.7.48" do dono**, seguindo o protótipo da Arquitetura.
- 14/Nov (noite): **0.7.48 em preparação, nada começado no código.** Lista (decisões e desenhos já no quadro): leitura pela consulta
  pública quando o caderno cai (desenho "CNJ fora e antivírus" 1.3, decisão 37); limpeza automática (decisões 40 a 42, desenho
  `documentacao/DESENHO-LIMPEZA-AUTOMATICA-2026-11-14.md`); filtro de cidade na Lista e no Painel (não vale na planilha);
  ressalvas 3 a 5 da Operação nos instaladores (vão com a publicação, porque o site serve o instalador na hora).


## Produto: "Feito" (mais recente primeiro)

- 24/Nov: **0.7.53 pronta para publicar** (decisões 59 a 67; desenho `documentacao/DESENHO-AMOSTRA-E-PLANILHA-EM-REDE.md`, rev. 2):
  vários computadores na mesma pasta sem mestre (`troca.py`: arquivos por computador, junção, trava curta, vetor na aba Sobre;
  "Trazer do escritório (N)"; "Visto por" e autoria), planilha só com os tribunais escolhidos (Radar até 30 dias, Arquivo pela data no
  Diário) e aba Estatística de todos, asterisco de mês parcial; amostras de formato anonimizadas com fila silenciosa (`amostras.py`).
  `test_v0753.py` (24, com dois processos gravando ao mesmo tempo; rodada à parte com três computadores × 25 rodadas: tudo igual nos
  três). Bateria: unittest 660 OK, `fluxos` TUDO OK, `ver_na_lista` OK (16), `larguras` OK (88), `aviso_e_lupa` TUDO OK (399).
  Revisor: 2 bloqueios (arquivo de troca corrompido e pasta fora do ar) e ressalvas, corrigidos com testes; termos: decisão do dono
  de não mudar agora, com a leitura da 6.2 (c) e o texto alternativo para o advogado (pergunta 66). Folha `documentacao/dod/0.7.53.md`.
- 24/Nov: **0.7.52 pronta para publicar** (teste do dono na 0.7.51 em inglês): inglês sem sobras (faixas, mensagens da leitura,
  setor, porte, tipos de publicação), "Court Journal", "Manual de uso / User guide", termos em inglês com seletor (português igual
  à 1.0, sem aceite novo), limpeza da planilha visível (andamento, resultado, ✕ lembrado), ressalvas 1 a 5 da Operação, Novidades
  sucintas e janela nova, rodapé do Painel enxuto, e-mail de boas-vindas ("Manual de uso"). `test_v0752.py` (19). Bateria:
  unittest 636 OK, `fluxos` TUDO OK, `ver_na_lista` OK (16), `larguras` OK (88), `aviso_e_lupa` TUDO OK (399; a 1ª rodada achou a
  busca por "Manual" em inglês, que virou "User guide", e o teste foi ajustado). Revisor: sem bloqueio; ressalvas ("gazette" nos
  modelos do monitor e do painel, folha mais precisa) corrigidas.
- 20/Nov: **0.7.51 pronta para publicar** (decisões 52 a 58): datas e fontes (processo novo pelo ajuizamento, 30 dias ajustáveis; CNJ
  e histórico do Diário em cada leitura, fila `fontes`, "Tentar de novo"; jornada na ficha; filtros Idade e Andamento; ordem pelos
  ajuizados; planilha "Ajuizado em"; cumprimento de sentença fora), período de cada leitura, Novidades até "Não mostrar novamente" e
  página de histórico no site, itens do feedback do teste da 0.7.50 e ressalvas da Operação. Folha `documentacao/dod/0.7.51.md`;
  `test_v0751.py` (33) e 617 testes OK; `rodar_tudo.sh`: unittest, fluxos (121), ver_na_lista, aviso_e_lupa OK e larguras OK depois de
  corrigir o contraste do verde no modo escuro; revisor: 1 bloqueio (colunas CNPJ e Porte da planilha) e ressalvas, corrigidos.
  RootifyONE: nada; ArchONE: integração nova de leitura com o DataJud, tabela `fontes`, rota `/completar`; EaglePlanONE: "Encerradas
  pelo DataJud" parcialmente adiantado.
- 15/Nov: **0.7.49 pronta para publicar** (decisões 43 a 48), código na `main` em `e987a68`. Folha `documentacao/dod/0.7.49.md`
  completa (13 pontos); `rodar_tudo.sh` TUDO OK (unittest, fluxos com o bloco 11, ver_na_lista, larguras, aviso_e_lupa); revisor:
  1 bloqueio (folha citava registro ainda não feito) e 5 ressalvas, todos corrigidos; dono: "a chave é o CNPJ" (homônimo de outro
  CNPJ fora; sem CNPJ com o mesmo nome marcado "confira"). RootifyONE, ArchONE, EaglePlanONE: nenhuma integração nova; roadmap:
  filtros prontos e agrupamento por empresa concluídos; modo tributário segue sem data.
- 15/Nov: **0.7.48 corrigida, pronta para publicar de novo** (bloqueio da Operação: a limpeza apagava processo com dado digitado
  na ficha; corrigido com as 5 ressalvas em `254d205`; instaladores em `08abc76` na branch). Testes: `rodar_tudo.sh` TUDO OK (545 do programa, fluxos, ver_na_lista, larguras, aviso_e_lupa).
- 15/Nov: 0.7.48 marcada pronta (a Operação não publicou: bloqueio acima). Código na `main` em `4b6a4f1`; instaladores novos à parte, na branch
  `claude/lexsuiteone-judicial-product-22f871`, commit `aed3f45` (só `instalador/*.bat` e `docs/downloads/*.zip`, em cima da `4b6a4f1`).
  Conferido: `rodar_tudo.sh` (unittest 540, fluxos.js com os blocos novos 9 e 10, ver_na_lista, larguras, aviso_e_lupa); revisor
  (bloqueio do `goto` não procede: os 6 `goto` vão a `programa_aberto`, que existe; ressalvas 2 a 4 corrigidas em `d8be15d`: o dia
  só é marcado como lido pela consulta quando as publicações voltam, 5 erros 5xx seguidos param, JSON inválido perde só a página,
  o resumo conta só os processos da consulta); filtro de cidade com 60 mil processos e 5.570 cidades (abrir 0,18 s, procurar
  0,04 s, escolher 0,15 s). **Definition of done**: manual (limpeza 6/24, o que nunca sai, Armazenamento, privacidade, consulta,
  cidade, área logada, janelas) PT no site e no pacote; AssistONE (ajuda de Lista, Configurações e Histórico, tour, busca
  "limpeza", "apagar", "cidade", "consulta pública", "caderno pendente"); Novidades 0.7.48 em PT e EN; termos **não mudam** (a
  limpeza só encurta o que fica no computador do escritório); e-mails sem mudança (nada neles ficou velho). RootifyONE, ArchONE,
  EaglePlanONE: nenhuma integração nova; o programa só lê `estado_cnj.consulta.estado` da `lex-conta` v20; item do roadmap
  concluído: leitura alternativa quando o caderno cai, limpeza automática e filtro de cidade. Testes do dono: seção 6 de
  `documentacao/ESTADO-ATUAL-RADAR.md`.
- 14/Nov (noite): **0.7.47 publicada pela Operação** (tag `v0.7.47`, com a 0.7.46 e tudo o que estava "pronta" antes dentro;
  instaladores novos no ar). Nuvem da 0.7.47 aplicada pela Arquitetura (`lex-conta` v20): o formato de `estado_cnj` conferido
  contra o leitor do programa (`estado.ok` + `fora` = `total`). Ressalvas da revisão da Operação: (1) `robo/SEGURANCA.md` com o
  que passou a sair (antivírus e sinal, `avisar_cnj`, `estado_cnj`, sondas, pedidos do instalador) e (2) decisão registrada,
  feitas; (3) a (5) na 0.7.48; (6) pedido à Arquitetura (CLAUDE.md). Lista do dono: `documentacao/TESTES-DO-DONO.md`.
- 12/Nov: **0.7.35 pronta de novo** (pedido da Operação "Revisão da 0.7.35 … 4 bloqueios", atendido): (1) "Conferir
  agora" e "Já aceitei" sem internet dizem "Sem conexão com a SolverONE: não foi possível conferir agora" (`conferirConta`
  devolve true, false ou "sem"); (2) manual: "O RADAR foi encerrado" com a causa nova, nas 3 cópias; (3) a entrada 0.7.35
  das Novidades traz as linhas da 0.7.34 (PT e EN) e a 0.7.34 deixou de citar acessibilidade; (4) `sinal_guardado`
  reconhece a lista de distribuição pelo texto ("processo distribuído", "lista de distribuição"): 44 de 44 nos exemplos,
  teste pelo caminho real. Médias: (5) avisos entram no alto do `#estado` sem apagá-lo; (6) "Trocar licença" com o mesmo
  código não vai ao /config e confere pela rota depois de salvar; (7) "Abrir a pasta no Windows" responde ali mesmo
  ("A pasta ainda não existe…"); (8) lupa e AssistONE com "Conferir agora" e "Abrir a pasta no Windows"; (9) testes de
  conduta da rota (durante a leitura não vai à internet; grava só a licença sobre o config atual) e `unittest.main` no fim.
  Baixas: LEIA-ME no plural, e-mail/LEIA-ME 0.7.35, roteiro com o aceite depois de instalar, manual descreve o gráfico do
  sinal, Novidades citam "Trocar licença" e a mensagem ao encerrar. Ficam: (10) jornada do aceite por pessoa (Arquitetura),
  marca fixa na tela de abertura, `/dados` lento com 60 mil. Testes 295 OK, `aviso_e_lupa` 387, `larguras` 84 (a medida
  "faixa de leitura" dá 128 px só na 1ª página logo depois de subir o servidor; nas seguintes, 106), revisor sem bloqueio.
- 12/Nov: **0.7.35 pronta para publicar** (teste do dono na 0.7.33; dono: "vamos corrigir tudo que a gente puder"):
  tela de abertura; "Conferir agora" em Licença e termos; "Trocar licença" com o mesmo código confere; "Abrir a pasta no
  Windows" e título único na Pasta das planilhas; "Continuar à noite" com a busca parada; faixa da leitura compacta;
  Novidades largas e botões das janelas à vista; mensagem ao encerrar; sinal das ações antigas pelo texto guardado
  ("Sem sinal registrado" no lugar de "Guardada antes da 0.7.16"); e-mail de boas-vindas mais curto. Contém a 0.7.34. Testes
  291 OK, `aviso_e_lupa` 387, `larguras` 84, revisor sem bloqueio (ressalva da abertura corrigida). Lista completa do teste
  do dono: `documentacao/LISTA-TESTE-DO-DONO-2026-11-12.md`. **Decisão do dono (12/Nov): termos ficam na versão 1.0 até a
  KR Law usar.** Operação: publicar com o "publica a versão 0.7.35" do dono (vale também pela 0.7.34).
- 12/Nov: **0.7.34 pronta para publicar** (correção urgente do teste do dono; visita à KR Law passou para sexta 13/Nov):
  depois do aceite dos termos o programa não reconhecia (guardava "falta aceitar" e "Ler o Diário agora" só mostrava o
  aviso). Agora a rota local `POST /conta/conferir` confere na hora; a tela confere ao voltar para a janela, ao abrir com
  aceite pendente, a cada 15 s por 10 min depois de abrir a página de aceite (no máximo 1 pedido a cada 10 s) e antes de
  ler; o aviso tem "Já aceitei"; sem internet nada muda; grava só a licença sobre o config atual. SQLite com `timeout=30`
  (o "database is locked" da busca de estatísticas com a tela). Testes: 283 OK (`test_v0734.py`, 7 novos), `aviso_e_lupa`
  387, `larguras` 84, `marca.py` em dia, revisor sem bloqueio (ressalvas 2 e 4 corrigidas). Não testado no navegador real:
  a volta da página de aceite (foco) e a vigia de 15 s. **Operação: publicar só com o "publica a versão 0.7.34" do dono.**
- 12/Nov: **prompts da visita à KR Law revisados** (pedido do dono; só texto interno): `docs/VISITA-KR-LAW.md` com a
  versão 0.7.33, a conta Claude do dono num perfil novo do Chrome do Leandro, modo "Skip all approvals" da extensão, 1
  download por prompt, relatórios no claude.ai do dono, critérios ajustados pelo Leandro por área e "Configurações" no
  plural; os 4 prompts com login (1A TRT2, 1B TRT15, 3 Astrea, 4B TJSP) separados em `documentacao/visita-kr-law/`, com a
  lista de links `00-LINKS-DA-VISITA.md`; avaliação em `documentacao/AVALIACAO-PROMPTS-VISITA-2026-11-12.md`. Google Docs
  novos na pasta da visita do Drive do dono; os de 10/Nov foram para `_antigos`.
- 09/Nov (noite): **0.7.16 completa** (itens 89 a 101, `documentacao/DESENHO-PLANILHA-GRANDE.md`): planilha por frente
  (`LexSuiteONE - Trabalhista.xlsx`, migração do nome), leitura só das abas editáveis, Arquivo da planilha com 90 dias +
  trabalhados sem repetir a aba Radar, limite de 60 mil linhas (aviso a 80%, limpeza com cópia a 100%), `Cópias de
  segurança` (6), Configuração → Armazenamento com o disco, "ação nova" mais estreita com contagem por sinal, Configuração
  em janela (✕, Salvar só com mudança), "Buscar na área logada" com `RESPOSTA PARA O RADAR v1`, valor e data no programa,
  ✓, "Sair do RADAR", janela preta que fecha 3 min depois da tela, carregamento ao atualizar, termos das duas camadas
  (trava da pessoa ainda desligada), site e manual sem "compartilhar com a SolverONE"; ressalvas da terceira revisão.
  144 testes, 28 verificações de tela; 20.700 processos gravam a planilha em 3 s (3,8 MB). Pacote: 44 e 43 arquivos.
- 09/Nov: **0.7.15 na `main`, pronta para publicar** (itens 85 a 88): botão **Interromper** que para num ponto seguro
  (entre Diários ou entre consultas à Receita; o que já foi gravado entra na rodada, nas estatísticas e na planilha; o
  Diário interrompido não fica marcado como lido; vale para a leitura agendada), aviso "fazendo agora a leitura das
  08h00, que não rodou na hora porque o computador estava desligado ou em repouso", e a "próxima leitura" que se
  atualiza sozinha. 124 testes, 28 verificações de tela; revisor: o único bloqueio (parada no meio da Receita) foi
  corrigido e testado. Pacote: 43 e 42 arquivos (nenhum arquivo novo). Falta o "publica a versão 0.7.15" do dono.
- 09/Nov: **0.7.14 pronta de novo na `main`** com o "pode corrigir e incluir" do dono: textos sobre dados corrigidos
  (manual, `SEGURANCA.md`, e-mail de boas-vindas, página inicial), aceite dos termos no programa e no instalador, leitura
  agendada visível na tela (barra e "Ler o Diário agora" desligado; duas leituras nunca juntas, pelo
  `saida/leitura.json`), opção de abrir a tela numa aba do navegador, ajustes da revisão da Operação. 120 testes, 28
  verificações de tela, revisor sem bloqueio. Pacote: 43 e 42 arquivos. A Operação publica.
- 09/Nov: **0.7.14 na `main`, pronta para publicar**, com o "pode" do dono (pacote dos itens 40 a 84, menos 79 e 82):
  menu ☰, abas Painel · Lista · Arquivo · Histórico, situação no banco com lote e Desfazer, busca e filtros novos,
  contatos (preparar busca e colar resposta), endereço, planilha com aviso, proteção, abrir só para leitura, "Editar
  Preferências e Exclusões", cópia e regravação sozinha, retorno de totais à SolverONE, letra e gráficos que crescem com
  a tela, teste permanente de larguras (`robo/testes/tela/`). 114 testes de unidade e 28 verificações de tela; revisor
  sem bloqueio depois dos ajustes. **Pacote: 43 arquivos no download completo e 42 no de atualização** (novos
  `lexsuite/contatos.py` e `lexsuite/frentes.py`). O manual do site já descreve a 0.7.14. Falta o "publica a versão
  0.7.14" do dono na Operação e o teste no Windows do "Abrir a planilha" só para leitura.
- 09/Nov: **incidente**: o banco do pacote 0.7.14 (commit 0835aac: situações, ações, contatos, estatísticas, frente)
  foi à `main` sem querer, junto de um envio do quadro feito a partir do ramo. Revertido na `main` com commit de reversão
  (sem reescrever histórico) antes de qualquer publicação; a 0.7.13 sai só com a correção do erro das 3h, revisada. A
  regra de enviar à `main` só por cópia limpa vale também para o quadro.
- 09/Nov: **0.7.13 na `main`, pronta para publicar** (correção do erro das 00h às 3h, pedido da Operação): o Diário do
  dia ainda não liberado vira aviso e a leitura segue com os dias anteriores; um tribunal com problema não derruba os
  outros; mensagens claras em PT e EN; "Histórico de leituras" na tela e aba Log visível na planilha. O pacote grande
  (situações, lote, Arquivo, Estatísticas, contatos) continua no ramo e sai como 0.7.14. Falta a Operação publicar com
  o "publica a versão 0.7.13" do dono.
- 08/Nov: 0.7.11 na `main` (itens 19 a 37 do feedback e ressalvas b e c da revisão da 0.7.10). Não será publicada
  sozinha: sai dentro da 0.7.12.
- 08/Nov: site publicado com o "pode" do dono: passo 3 "Dê acesso à SolverONE" cita a pasta "{{marca.nome}} - planilha"
  (PT e EN), como o e-mail de boas-vindas. Ressalva (a) da revisão da 0.7.10 concluída.
- 08/Nov: **incidente**: a correção do passo 3 do site foi para a `main` sem o "pode" do dono (junto com um commit de
  documento) e ficou no ar alguns minutos; revertida com commit de reversão (sem reescrever histórico). A correção segue
  só no ramo da Produto, aguardando o "pode". Daqui em diante a Produto envia à `main` a partir de uma cópia limpa da
  `main` (`git worktree`), nunca o ramo inteiro, quando houver commit esperando "pode".
- 08/Nov: ressalva (a) da revisão da 0.7.10: o passo 3 do e-mail de boas-vindas (`.txt` e `.html`) manda compartilhar a
  pasta "{{marca.nome}} - planilha" (nome vindo de `docs/marca.json`), já na `main`. O mesmo no site (`paginas/index.html`,
  PT e EN) está pronto **no ramo de trabalho da Produto, aguardando o "pode" do dono** para ir à `main` (a `main`
  publica o site na hora). Ressalvas (b) e (c) ficam para a 0.7.11, quando o dono pedir.
- 08/Nov: **0.7.10 pronta para publicar** (código na `main`; a Operação publica com o "publica a versão 0.7.10" do
  dono). Corrige o defeito de domingo e segunda (não liam a sexta) e traz o feedback do teste: assistente novo
  (código só para ler, função obrigatória, três opções para a planilha com "Escolher pasta…" e criação da pasta,
  tribunais no assistente, onde a planilha fica e como compartilhar), tela em janela própria, nomes inteiros em
  Tribunais, registro ao vivo na janela preta. 95 testes, Bandit e revisor ok; Windows real (janela de pastas,
  janela própria, título da janela preta) só no teste do dono. O manual do site já descreve a 0.7.10.
- 08/Nov: pedidos da Operação atendidos (texto do código no LEIA-ME do e-mail; nome do produto em PENDENCIAS e
  ARQUITETURA). Só documentos; nada no pacote.
- 08/Nov: site no ar com o carrossel novo: passa com o dedo (iPhone e Android), anda devagar mostrando o próximo,
  o slide segue o dedo, botão ⏸/▶, o giro não trava depois de um toque. Testado com toque real no Chromium (Android e
  iPhone emulados); falta a confirmação do dono num iPhone de verdade (Safari não roda neste ambiente).
- 08/Nov: atenção às três sessões: 40 commits da `main` levam "Co-Authored-By: Claude Opus ..." (nome do modelo), contra
  a regra do `CLAUDE.md`. A Produto passou a assinar só "Claude". Mexer no histórico é decisão do dono.
- 08/Nov: nome do produto RADAR JUDICIAL como configuração (`docs/marca.json`, aprovado pelo dono); versões 0.7.6 a
  0.7.9 publicadas; site (carrossel, mira, Mac sob consulta, tamanhos); instalador com código de cliente; avisos de erro
  para a SolverONE (tabela `lex_registros`); licenças na nuvem (pessoa ativa/inativa, histórico); horários de leitura
  escolhidos pelo escritório. **Atenção:** código de cliente, licenças e `lex_registros` são assunto da 0.8; a
  Arquitetura desenha a 0.8 em cima disso, e mudanças novas nessa área passam por ela.
