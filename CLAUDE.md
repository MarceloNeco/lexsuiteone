# LexSuiteONE · RADAR JUDICIAL — regras para o Claude Code neste repositório

Antes de cada tarefa, leia `docs/QUADRO.md` (curto de propósito: só o que está vivo). Os guias abaixo se leem **quando a tarefa
toca no assunto**, não a cada tarefa (decisão do dono, 24/Dez/2026): `robo/ARQUITETURA.md` (como o robô é feito; antes de mexer
em `robo/`), `robo/PENDENCIAS.md` (decisões do dono e o que falta), `docs/DNS-SOLVERONE.md` (domínio, e-mail, site),
`docs/PUBLICAR.md` (como sai uma versão; antes de publicar), `docs/email/LEIA-ME.md` e `docs/VISITA-KR-LAW.md` (visita e prompts
do Claude in Chrome). Para retomar o projeto numa sessão nova, leia `docs/NOVA-SESSAO.md` primeiro. Antes de perguntar algo ao
dono, procure em `documentacao/DECISOES-DO-DONO.md`. Antes de responder ao dono "o que falta" ou "o que eu tenho que testar",
leia `documentacao/ESTADO-ATUAL-RADAR.md` (uma página, mantida pela Produto) e responda a partir dela.

## Quem é quem

- Dono: Marcelo, da SolverONE. Não é desenvolvedor: instruções em português, passo a passo, como para iniciante. Ele
  costuma mandar áudio transcrito, e nomes saem errados ("Lex Switch One" = LexSuiteONE, "solver1" = solverone, "Torex" = TORIX).
- Produto: **RADAR JUDICIAL** (nome é configuração em `docs/marca.json`), da suíte **LexSuiteONE**. Endereço `judicial.solverone.com.br`. Frentes: trabalhista (pronta),
  tributário, cível e empresarial. Primeiro cliente: KR Law (Leandro), trabalhista e tributário; o escritório usa o Astrea.

## Regras que não se negociam

- Nenhuma senha, chave, token ou segredo entra no código, no repositório, no chat ou em arquivo. A chave privada de
  assinatura existe só dentro do serviço `assinatura.solverone.com.br` (Cloudflare); ninguém a tem, nem o dono. Se uma
  chave aparecer no chat, peça para revogar.
- Regra zero: antes de implementar um requisito novo, liste o que falta e confirme com o dono. Não publique nada que o
  cliente vê (Pages, pacote, DNS, e-mail a cliente) sem permissão explícita dele.
- **Definition of done: regra zero de qualidade (diretriz do dono, 11 e 12/Nov). Vale para todos os apps da SolverONE (RADAR
  JUDICIAL, RootifyONE, o site e os que vierem), para qualquer commit, sem exceção por tamanho.** Toda mudança de funcionalidade,
  inclusive correção de bug que mude o que a pessoa vê, só está pronta quando estes 5 pontos foram conferidos contra o que o
  programa faz de verdade, em PT e EN:
  1. **Manual e orientações espalhadas pelo app**: manual (quando o aplicativo tem), botões (?), dicas, mensagens de erro e
     de aviso, LEIA-ME, roteiros, páginas do site.
  2. **AssistONE**: ajuda da tela, tour e busca (alvos que sumiram ou mudaram de lugar).
  3. **Novidades da versão** (a janela que aparece depois de atualizar, com a linha "Para rever: menu ☰ → Ajuda → Novidades da
     versão"; até a 0.7.32 era "☰ → Configurações → Novidades da versão"), em linguagem formal e curta: de preferência uma linha por mudança, começando por substantivo
     ("Inclusão de…", "Simplificação de…", "Alteração do termo X para Y", "Opção de…", "Atualização do manual"); sem frase de
     efeito nem coloquial ("já lê", "com um botão só", "agora"); sem detalhe de tela (cores, setas, animação), que fica em
     "Melhorias no design e na navegação" ou "Melhorias de acessibilidade e correções"; perfumaria não entra; mudança grande
     pode ter mais de uma linha.
  4. **Termos e condições**, quando existirem: descrevem a jornada real (quando e onde se aceita, o que é guardado e onde).
     Mudam só por necessidade jurídica real: finalidade, dados coletados, compartilhamento, retenção, controlador ou
     obrigações do cliente. Versão nova do programa, fluxo ou funcionalidade que não toca nisso NÃO muda os termos nem
     pede novo aceite. Cada versão do texto e cada aceite ficam guardados; mostra-se a versão aceita e as anteriores.
  5. **Comunicações e e-mails** (boas-vindas, avisos, pós-venda): revisados sempre que a funcionalidade mudar, para não
     prometer o que não existe mais (ex.: "janela preta", "campos já preenchidos"). Curtos, sem repetir o que está nos termos.
  Conferir é ler cada um contra o que o código faz e corrigir o que ficou velho; não basta existir nem estar nos dois idiomas.
  Texto que descreve o comportamento antigo, caminho de menu que mudou ou passo do tour apontando para o vazio é defeito, não
  detalhe. Aplicativo novo desenha manual, AssistONE e Novidades desde o começo. Os testes `Novo…` da Produto conferem o que
  dá para automatizar; o resto é revisão: Produto, Arquitetura e Operação conferem em todo envio, o revisor trata a falta como
  **bloqueio** e a Operação não publica versão em que falte. A mesma regra está na diretriz geral do `rootify-one`.
- **Folha da Definition of done por versão (decisão do dono, 15/Nov): a conferência é feita numa FOLHA, nunca de memória.**
  Antes de marcar "pronta para conferir", quem prepara a versão preenche `documentacao/dod/<versão>.md` (modelo em
  `documentacao/dod/LEIA-ME.md`, 13 pontos), com "conferido: onde e o quê" ou "não se aplica: motivo" em cada ponto; o teste
  `robo/testes/test_dod.py` trava a versão sem a folha. **Ponto em branco, vago ou falso é bloqueio** (revisor e Operação). O que a
  folha cobre, nomeado para não escapar: **Wizard / primeiro acesso** (os 4 passos e os textos do instalador que levam a ele),
  **mensagens do instalador**, **ajuda de CADA tela do AssistONE** (Painel, Lista, Arquivo, Histórico, Configurações, Perfil,
  Carregando, Primeiro acesso), **tour**, **busca**, **manual** e orientações (?), **Novidades da versão**, **termos**, **e-mails e
  comunicações** (boas-vindas, avisos por e-mail), **site** (páginas de `paginas/`), mais RootifyONE/ArchONE/EaglePlanONE,
  retrocompatibilidade, segurança e LGPD, qualidade verificável e registro. Na 0.7.48 escaparam a ajuda do Painel e uma linha do
  e-mail de boas-vindas por falta da folha; não se repete.
- **Aviso do dono (13/Nov): a Definition of done da plataforma passa a ter 12 pontos** (manual e orientações, AssistONE, Novidades
  da versão, termos, comunicações e e-mails, RootifyONE, ArchONE, EaglePlanONE (roadmap), retrocompatibilidade, segurança e LGPD,
  qualidade verificável e registro) e vai nascer uma teia de integrações entre os apps, o RootifyONE, o ArchONE e o EaglePlanONE
  (eventos e comandos com aprovação). A conversa de diretrizes da SolverONE está desenhando; quando a diretriz nova sair, ela vale.
  Cada ponto vale quando for aplicável ao estágio atual do app; o que não se aplica hoje recebe "não aplicável hoje" e o motivo em
  uma linha. NÃO criar login, NÃO migrar para banco e NÃO criar integração por causa do aviso; quando o app ganhar login, banco ou
  integração nova, já nasce cumprindo os pontos que passaram a valer. Até a diretriz nova: (1) este aviso vale em todas as
  conversas deste repositório; (2) em cada entrega, o resumo diz o que o RootifyONE, o ArchONE ou o EaglePlanONE precisariam saber
  (integração nova ou removida, recurso novo, item do roadmap concluído); (3) nenhuma integração nova sem a regra zero.
- Nunca reescreva histórico nem force push sem o dono pedir na hora. Nunca commite `config.json`, `*.db`, `saida/`,
  `diagnostico/`, `chave_privada.txt`.
- O robô é só biblioteca padrão do Python, sem IA no caminho principal, sem contornar captcha, sem dado fictício no
  produto (só em `exemplos/` e testes, marcados como fictícios). Pessoa física que não responde pela empresa (autor da ação,
  testemunhas, quem não tem CNPJ público) nunca sai do robô; quem atua com CNPJ (MEI, empresário individual) e sócios e
  administradores de cadastro público aparecem, com fonte (decisão do dono, 08/Nov; termos 1.1, seção 4).
- Contatos pessoais do dono não aparecem em nada que o cliente vê: site, e-mail, repositório, planilha. Antes do
  primeiro commit de qualquer sessão, rode uma vez na pasta do repositório:
  `git config user.name "Marcelo Freitas" && git config user.email "169572628+MarceloNeco@users.noreply.github.com"`
  (o endereço anônimo do GitHub). Nunca commite com e-mail pessoal.
- Branches: trabalhe e publique só na `main`. A branch `limpo` é uma cópia da `main` com a autoria antiga corrigida,
  congelada em 08/Nov/2026; não a toque. Na mudança para a organização `solverone`, ela será refeita a partir da `main`.
- Publicar versão do robô: nunca crie tag à mão. Suba a versão no código, envie para a `main` e dispare a automação
  "Publicar versão assinada" (workflow_dispatch, `publicar.yml`); ela assina, publica e cria a tag. Ver `docs/PUBLICAR.md`.
- Textos para o usuário em PT, EN e ES (diretriz do dono, 14/Nov/2026: três idiomas oficiais, PT do Brasil, EN dos EUA e ES
  da Espanha; um seletor só, bandeira em SVG + sigla, componente do módulo comum, nunca emoji nem botão próprio; ES entra num
  produto só quando ele estiver 100 % traduzido e revisado, e texto jurídico em ES passa por advogado antes de publicar; até lá,
  PT e EN. Detalhe na diretriz geral do `rootify-one`, seção "Idioma e datas"). Nenhum identificador de modelo de IA em
  commits, PRs ou código.
- Commits sem rastro de ferramenta de IA (decisão do dono, 08/Nov): nenhuma linha `Co-Authored-By`, `Claude-Session`,
  `Generated with` ou parecida, nenhum nome de modelo ou de fornecedor. O histórico antigo fica como está (nunca
  reescrever); ele será refeito na migração para a organização `solverone`.
- Respostas ao dono em até 10 linhas, salvo quando ele pedir detalhe. Relatório longo vai para um arquivo ou para o
  quadro, com o caminho na resposta. O dono não é desenvolvedor e não processa relatórios extensos.
- SQL do Supabase nunca roda sem revisão. **Decisão do dono (08/Nov, noite): quem revisa e aplica é a sessão de
  Arquitetura, pelo conector**, com o arquivo datado em `nuvem/supabase/` como registro (com o "desfazer" ao lado) e a
  anotação no quadro. O dono não lê SQL; ele só entra onde precisa de login ou de segredo (chaves, painéis) ou num
  teste que a sessão não consegue fazer. A Arquitetura avisa antes de aplicar o que mexe em dado de cliente.
- As páginas do produto não fazem nenhum pedido externo: sem fontes de fora, sem rastreador, sem script de terceiros.
- O e-mail de boas-vindas aos clientes é enviado pelo dono, pelo botão do RootifyONE; nenhuma conversa lembra, pergunta ou
  comenta esse envio (decisão do dono, 09/Nov).

## Trabalho em três sessões (coordenação)

Três conversas do Claude Code trabalham neste repositório: **Operação** (Sonnet), **Produto** (Opus) e **Arquitetura**
(Fable). Elas não se falam. O que as coordena é `docs/QUADRO.md`.

- Antes de qualquer tarefa: `git pull`, ler `docs/QUADRO.md`, anotar na própria seção o que vai fazer e que
  arquivos vai mexer. Depois de enviar para a `main`: atualizar "Feito" e limpar "Fazendo agora". Commits pequenos,
  enviados logo; nada fica dias sem subir.
- **Quadro curto (decisão do dono, 24/Dez/2026; teto de 40 mil caracteres):** o quadro guarda só o que está vivo. Em "Feito"
  ficam as 6 entradas mais recentes de cada sessão; pedido atendido sai de "Pedidos". O que sai vai, sem mudar o texto, para
  `documentacao/quadro-historico/<ano>-<mês>-<sessão>.md`, e quem tira é a sessão dona da entrada, ao terminar a tarefa. O
  histórico não se lê inteiro: procura-se com busca quando a tarefa pedir.
- **Dono por arquivo** (lista no quadro). Quem não é dono não edita: escreve um pedido em "Pedidos entre sessões" e
  segue com o resto. Arquivos compartilhados (`robo/PENDENCIAS.md`, `docs/NOVA-SESSAO.md`) têm dono e seções: cada
  sessão escreve só na sua.
- **Portão de publicação (ordem nova, decisão do dono de 24/Dez/2026)**: Produto e Arquitetura preparam a versão (código,
  testes, documentos, folha), anotam **"pronta para conferir"** no quadro e param. A **Operação confere antes de o dono
  mandar publicar**: diff, folha e a bateria de situações ruins, tentando quebrar; aprovou, anota "conferida, pode publicar",
  e só então o dono é avisado. Só a Operação dispara a automação "Publicar versão assinada", e só depois do dono escrever
  "publica a versão X" naquela conversa. **Nenhuma versão sai sem a conferência da Operação, sem exceção:** se o dono pedir a
  publicação em outra conversa, ela lembra esta regra e leva o pedido à Operação (a 0.7.58 e a 0.7.59 saíram sem a conferência
  e foram ao ar com defeito). Mudança no que o cliente vê (site, pacote, e-mail) só com o "pode" do dono.
- **Uma versão por vez (decisão do dono, 24/Dez/2026)**: a versão seguinte só começa depois de a anterior estar publicada e
  de o dono contar o resultado do roteiro de teste dela no Windows (`documentacao/ESTADO-ATUAL-RADAR.md`). Sem o resultado, a
  conversa lembra o roteiro em vez de começar. Versão que mexe no banco ou em processos leva uma mudança de risco só.
- **Bateria de situações ruins (decisão do dono, 24/Dez/2026)**: `robo/testes/test_situacoes_ruins.py` (da Produto) roda em
  bancos fictícios gerados por cada versão publicada e trava a versão: disco cheio, banco ocupado, versão pulada, queda no
  meio, banco recriado, arquivo pela metade, duas coisas ao mesmo tempo, e a mesma Lista antes e depois de atualizar. **Todo
  bloqueio novo da Operação vira uma linha dessa bateria no mesmo envio do conserto.** O ponto 10 da folha
  (retrocompatibilidade) é a saída desse teste, não texto; enquanto a bateria não existir, o ponto diz o que foi rodado de
  verdade e o que não foi. Desenho da Arquitetura que cria tabela, índice, arquivo ou processo novo lista essas situações nos
  testes antes do código. Causa e provas: `documentacao/CAUSA-RAIZ-2026-12-24.md`.
- **Mudança de regra de negócio, nuvem ou banco** passa primeiro pela Arquitetura (desenho curto, "pode" do dono),
  depois é implementada por quem for dono dos arquivos.
- **Perguntas ao dono: uma lista só** (decisão do dono, 09/Nov). Toda pergunta ao dono vai para a seção "Perguntas ao
  dono" de `docs/QUADRO.md`, numerada, com quem pergunta e a recomendação. Antes de perguntar qualquer coisa, a
  sessão confere essa lista e `documentacao/DECISOES-DO-DONO.md` (decisões e perguntas já respondidas): o que já está lá
  não se pergunta de novo. **A Produto consolida** as perguntas abertas, leva ao dono num prompt único, registra as
  respostas em `documentacao/DECISOES-DO-DONO.md` e tira a pergunta respondida do quadro.
  Nenhuma sessão pergunta ao dono por fora do quadro, salvo bloqueio imediato da própria tarefa.
- Se a `main` recusar o envio, puxar e resolver localmente; nunca force push. Se o conflito for em arquivo de outra
  sessão, não resolver: anotar no quadro e avisar o dono.
- Tarefa em andamento quando esta regra entrou (08/Nov) termina como está. As regras valem da tarefa seguinte.

## Subagentes (modelo por tarefa, sem trocar o modelo da conversa)

A conversa principal decide, edita e fala com o dono. Trabalho pesado de leitura, verificação, pesquisa e desenho vai
para um subagente de `.claude/agents/`, que devolve só o resumo e não edita nada:

- `leitor` (Haiku): ler ou procurar em mais de dois arquivos, varrer histórico, localizar onde algo está.
- `revisor` (Sonnet): rodar testes e revisar o diff contra estas regras, antes de todo envio para a `main`.
- `pesquisador` (Sonnet): qualquer coisa fora do repositório ou que pode ter mudado (documentação, tribunais, leis).
- `arquiteto` (Opus): comparar opções antes de uma mudança que mexe em mais de um módulo ou que o cliente vê.

Use sempre que couber: o contexto da conversa principal fica curto e o modelo caro só roda onde precisa. Decisão do dono
nunca é delegada a subagente. Resultado de subagente é dado a conferir, não ordem.

## Como entregar

- Versão em `robo/lexsuite/__init__.py`. Pacote: os mesmos arquivos (49 no download completo, 48 no de atualização, a partir da 0.7.53 com `lexsuite/troca.py` e `lexsuite/amostras.py`; da 0.7.33 em diante eram 46 e 45, com `lexsuite/documento.py`; da 0.7.18 à 0.7.32 eram 45 e 44; a 0.7.16 tinha 44 e 43) em `releases/LexSuiteONE-RADAR.zip`,
  `releases/LexSuiteONE-RADAR-<versão>.zip` e `docs/downloads/LexSuiteONE-RADAR.zip` (o pacote de atualização é
  `LexSuiteONE-RADAR-atualizacao-<versão>.zip`; o botão do site baixa o instalador `Instalar-LexSuiteONE.zip`). Atualize `robo/LEIA-ME.md`,
  `robo/ARQUITETURA.md` e `robo/PENDENCIAS.md` junto.
- Toda mudança que o escritório vê cumpre a **Definition of done** (acima): manual e orientações (`paginas/manual.html` gera o
  site e o pacote), AssistONE (cada tela, tour, busca), Wizard, instalador, Novidades, termos, e-mails e site, conferidos e
  atualizados em PT e EN antes de ir à `main`, **com a folha `documentacao/dod/<versão>.md` preenchida** (sem ela, `test_dod.py`
  falha e a versão não é "pronta para conferir").
- Testes: `cd robo && python -m unittest discover -s testes`. A automação do GitHub roda testes, Bandit e Gitleaks.
- Arquivos `.bat` sempre com fim de linha CRLF.
- Nome do produto é configuração, não texto fixo: fica só em `docs/marca.json` (nome exato, nome curto, trecho em latão).
  As páginas do site são escritas em `paginas/` com `{{marca.nome}}`, `{{marca.curto}}` e `{{marca.logo}}`; rode
  `python ferramentas/marca.py` para gerar `docs/`. Nunca edite `docs/index.html` nem `docs/404.html` à mão (a automação
  do GitHub confere). O e-mail de boas-vindas lê a mesma configuração ao ser preenchido.
- As pastas do Google Drive do dono são dele: nenhuma conversa pede para restringir, compartilhar ou avisar "feito"; a cópia do
  Drive (LEXSUITE-ONE-ROBO) é de consulta e só se atualiza quando ele pedir (decisão do dono, 09/Nov).

## AssistONE: quem cuida (decisão do dono, 26/Nov/2026)

- O **AssistONE** (personagem, balão, tour, busca, passo a passo e "Perguntar ao assistente") é desenvolvido, melhorado e
  controlado pela **conta nova do Claude, conversa ASSISTONE**. Registrado na `01-PONTE-GERAL`
  (Drive "0-Orchestration": índice, "Quem escreve onde" e "Pedidos e conflitos").
- O **master** mora no repositório privado **`MarceloNeco/assist-one`**: `balao/assistone.js` (o balão), `balao/visual/` (o
  visual novo: personagem, menu, conversa, cores, fontes), `servidor/` (cópia sem segredos do leitor da fila e do Hermes da
  VPS) e os testes. O **visual novo**, aprovado no Claude Design em 26/Nov/2026, é o padrão para todos os apps; a
  especificação está em `assist-one/docs/desenho-pacote/ESPECIFICACAO.md`.
- São da conversa ASSISTONE, além do master: as cópias nos apps (`assistone.js` e a pasta `assistone/`, sempre idênticas ao
  master; **nunca editar a cópia**); no MoneyTRIO, o objeto `AssistOne` do `index.html` e `modulos/assist-hermes.js`; no
  `solverone-app`, a fila e as funções `assist_*` e `admin_assist_*` (SQL 2026-11-26b a 26g) e o medidor de uso de IA
  (`ia_consumo` / `admin_ia_uso`); no RootifyONE, a tela Atendimento → AssistONE (`rootify-assistone-adm.js`); na VPS, o
  leitor da fila e o Hermes (com a conversa HOSTINGER).
- **Qualquer sessão desta conta que precise mexer num desses itens pede antes na Ponte**, em "Pedidos e conflitos", para a
  ASSISTONE, e **não mexe sozinha**.
- Continua igual: os interruptores e as regras por app, plano, conta e família ficam no **RootifyONE**, e o AssistONE obedece a
  eles; a **diretriz master** continua com a conversa de diretrizes (conta antiga).
- **Toda IA da plataforma mede tokens e custo no porteiro `solverone-ia`** (decisão D-A17, 26/Nov/2026); nenhum app fala
  direto com provedor de IA.
- **Conhecimento do app no `assistone.json` da raiz (contrato 1, `assist-one/docs/specs/pacote-assistone-v1.md`); Base de
  conhecimento no EaglePlanONE** (dono, 01/Dez/2026). O AssistONE não guarda conhecimento de app; nenhum app faz AssistONE
  próprio; Definição de pronto, ponto 2: a entrega só está pronta se o `assistone.json` passa no validador do AssistONE.
  "Dar uma opinião" e "Abrir um chamado" ficam fora do balão até existirem de verdade. Detalhe na diretriz geral do
  `rootify-one`, seção "AssistONE", bloco "O pacote do AssistONE".
