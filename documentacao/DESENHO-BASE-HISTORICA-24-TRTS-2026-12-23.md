# Desenho: base histórica dos 24 TRTs contada uma vez pela SolverONE (Arquitetura, 23/Dez/2026)

Decisão 75 do dono (23/Dez): "só o desenho por enquanto". **Estado em 23/Dez (noite): desenho guardado, sem data.** O dono não quer servidor com
dado de cliente nem a Oracle; a base não usa nenhum dos dois, mas fica parada até ele pedir. **Nada foi criado**: nenhum servidor, nenhuma integração, nenhum código.
Números de partida: complemento "Buscar estatísticas" de `documentacao/DIAGNOSTICO-RADAR-2026-12-23.md` (Produto). "Lido" = está no
arquivo e na linha; "conta" = aritmética sobre números da Produto; "hipótese" = ainda sem prova.

## 0. Regra que o dono fixou (23/Dez): o RADAR nunca depende de servidor

O funcionamento do RADAR **não é condicionado** à VPS nem a nenhum servidor da SolverONE. A VPS da Hostinger, se um dia for usada,
serve só para **teste** e para **contar o Diário público**; nela não entra dado de cliente nem dado pessoal. O programa nunca fala com
ela: os totais viajam dentro da atualização assinada, como qualquer outro arquivo do pacote. Se a VPS sair do ar ou deixar de existir,
o RADAR funciona igual; só os totais dos tribunais que o escritório não lê param de ganhar meses novos. **Hoje o plano para a VPS é:
nada.** O desenho fica guardado até o dono pedir.

## 1. As duas opções

| | A. Cada escritório baixa (hoje) | B. A SolverONE conta uma vez e entrega os totais |
|---|---|---|
| O que roda | "Buscar estatísticas" lê os Diários antigos dos tribunais **marcados**, 30 por vez (`historico.py:16, 31-50`) | Um contador único lê os 24 TRTs; o escritório recebe só os totais por dia e tribunal |
| Download | Cerca de 6.000 Diários por ano para os 24 TRTs, de 5 a 150 MB: ao menos 30 GB **por escritório** | Os mesmos 30 GB, **uma vez** |
| Pedidos ao CNJ | 24 por dia, por escritório | 24 por dia, no total |
| Espaço no computador do escritório | Cerca de 260 MB por ano (números já contados e totais por vara) | Cerca de 110 KB por ano (**conta**: 6.000 linhas de dia, tribunal e total) |
| Detalhe | Por vara, frente e faixa de valor | Só o total do dia por tribunal |
| O que o escritório espera | Horas de leitura à noite | Nada: chega com a atualização |
| Depende de | Cada computador, internet e antivírus de cada escritório | Um computador no Brasil mantido pela SolverONE e uma rotina mensal |
| Se a regra de contar mudar | Cada escritório fica com números da regra antiga | Reconta-se uma vez e todos recebem |

**Recomendação:** B para os tribunais que o escritório **não** lê; A continua para os marcados, em que o escritório tem o detalhe por
vara. As duas convivem pela regra da seção 4.

## 2. Como a contagem é feita (para ser a mesma nos dois lados)

**Lido:** uma "ação nova" é um processo com sinal de ação nova no Diário do dia, contado uma vez (`historico.py:157-161`): o
número entra em `historico_processos` para não ser contado de novo, e processo com ano antigo no número não conta
(`historico.py:93-95`). O total vai para `estatisticas_diarias` **somando** ao que já existe (`historico.py:98-110`), e o dia fica
em `historico` como lido (`:162-163`). O texto do Diário, as partes e os valores não são guardados.

**Desenho:**

1. **Um contador só.** A base é gerada pelo **mesmo código do pacote publicado**, num comando novo ("contar base"), nunca por uma
   segunda implementação. O arquivo gerado leva a versão do programa que o contou.
2. **Ordem do tempo.** O contador lê cada tribunal do dia mais antigo para o mais novo, para o processo ser contado no dia em que
   apareceu primeiro. **Lido:** a busca do escritório vai do mais novo para o mais antigo (`historico.py:22-28`), então o mesmo
   processo pode cair em dias diferentes nos dois lados; por isso a conferência entre os dois é **por mês**, não por dia.
3. **O que o contador guarda:** os números de processo já contados (dado público, sem partes; 2,5 milhões por ano, 169 MB, medido
   pela Produto) e os totais. Os números **não saem** do servidor. O que é entregue: dia, tribunal, total e quantas publicações o
   Diário tinha.
4. **Dia sem Diário, vazio ou no recesso** vai marcado como tal, nunca como zero.

## 3. Onde rodaria (precisa ser no Brasil)

**Lido:** o Diário recusa pedidos de fora do país (`rede.py:30, 121`). A automação do GitHub roda fora: não serve.

| Onde | Custo | A favor | Contra |
|---|---|---|---|
| **Computador de teste do dono** (o próprio RADAR, com o comando novo) | Zero | Funciona com certeza (é o mesmo caminho do escritório); nenhuma estrutura nova | Depende de o computador ficar ligado; não serve como rotina |
| **VPS da Hostinger que a SolverONE já tem** | Zero a mais | **Conferido em 23/Dez** (só leitura, pelo conector): fica em **Campinas, Brasil**; 2 processadores, 8 GB de memória, 100 GB de disco, com Docker. O dono ofereceu um compartimento separado nela para testes do jurídico. | Divide a máquina com o AssistONE (a conversa ASSISTONE e a HOSTINGER cuidam dela: pedir na Ponte antes); **hipótese a testar:** o Diário pode recusar endereço de datacenter mesmo no Brasil |
| Linux grátis da Oracle | Zero | — | **Descartado pelo dono em 23/Dez** (sai do ar, login difícil, sem suporte) |
| Função do Supabase em São Paulo | Zero | Já existe | **Não serve** (hipótese forte): um Diário chega a 150 MB e a contagem pede cerca de 300 MB de memória e horas de execução |

**Recomendação:** quando chegar a hora, a prova no computador de teste do dono e a rotina num compartimento separado da VPS da
Hostinger, **depois de um teste de um único pedido** a partir dela. Se o Diário recusar o datacenter, a rotina fica no computador de
teste. **Nada foi criado na VPS.**

**Custo e tempo (conta sobre os números da Produto):** primeira carga de 12 meses: 6.000 Diários; a 30 s cada, cerca de 50 horas,
repartidas em noites. Depois, 24 Diários por noite: de 10 a 20 minutos. Download: 30 GB na primeira carga e cerca de 2,5 GB por
mês. Em dinheiro: zero nas três primeiras opções.

## 4. Como não contar duas vezes

| Onde poderia dobrar | Regra |
|---|---|
| **Dentro da base** (o mesmo processo publicado em dois dias) | O conjunto de números já contados, no servidor, como o programa já faz |
| **Entre a base e o escritório** (dia que os dois contaram) | **O que o escritório contou vale.** A base só entra para o par dia e tribunal que o escritório não tem: nem processo guardado, nem dia lido pela busca. |
| **Aplicar a base duas vezes** (cada atualização traz a base inteira) | A base **substitui** a linha que ela mesma gravou; nunca soma. Não usa o caminho que soma (`historico.py:98-110`). |
| **A busca do escritório pedir um dia que a base já trouxe** | O dia da base entra em `historico` com a situação "base". **Lido:** a fila já pula todo dia que está em `historico` (`historico.py:38`). |
| **Escritório passa a marcar um tribunal que antes vinha da base** | Os dias da base ficam; a busca só conta os que faltam. Para ter o detalhe por vara de um dia da base, "recontar com detalhe" apaga a linha da base **antes** de contar. |
| **Fronteira**: processo contado na base e publicado de novo depois, já contado pelo escritório | Limitado a processos do mesmo ano (`historico.py:93-95`). **A medir no contador:** recontar um mês com o conjunto vazio e comparar; o resultado vai escrito junto da base. |
| **Limpeza do escritório** | Dia vindo da base não tem processo guardado, então a limpeza e o recálculo não tocam nele (ver "dia fechado" em `DESENHO-GRAVACAO-2026-12-23.md`, seção 4). |

## 5. Conferência dos números

1. **Mesmo código, versão escrita no arquivo.** Mudou a regra de sinal de ação nova: reconta-se e a versão muda.
2. **Repetição:** dois tribunais e um mês contados duas vezes, em computadores diferentes; os totais têm de ser idênticos.
3. **Contra o escritório, por mês, dentro do programa:** onde houver os dois números (TRT9 na KR Law; TRT2 e TRT15 no teste), o
   programa compara e escreve a diferença no relatório de diagnóstico. Só contagens; nada sai do computador.
4. **Ordem de grandeza** contra os números públicos de casos novos por tribunal do CNJ, uma vez, à mão. Não precisa bater: a
   contagem do RADAR é "ações novas vistas no Diário", e a tela deve dizer isso e até quando a base vai ("contagem da SolverONE
   pelo Diário, até novembro de 2026").
5. **Cada dia leva quantas publicações o Diário tinha.** Queda brusca num dia útil fora do recesso marca o dia "a conferir".

## 6. Como chega ao escritório

- **Dentro do pacote assinado**, como um módulo de dados (`lexsuite/base_trts.py`: tribunal, dia, total, publicações, "vale até",
  versão do contador). **Lido:** a atualização aceita qualquer `.py` dentro de `lexsuite/` (`atualizar.py:109-116`), então o
  atualizador não muda, a assinatura cobre o arquivo e não há pedido novo à internet. O pacote ganha um arquivo (a contagem do
  `CLAUDE.md` sobe um) e cerca de 110 KB por ano de base.
- Ao abrir depois de atualizar, o programa aplica a base pelas regras da seção 4 e registra quantos dias entraram.
- **Não recomendado agora:** o programa buscar a base na nuvem. Seria integração nova, dependente de internet e de licença, para
  um dado que muda uma vez por mês.
- A base anda no ritmo das versões. Se passar um mês sem versão, a Operação publica uma só com a base (decisão futura).

## 7. Segurança, LGPD e termos

**Posição do dono (23/Dez):** o RADAR é um programa na casa do cliente; o escritório é o controlador dos dados dele e a SolverONE
**não quer** passar a guardar nem tratar dado de cliente. Uma versão em nuvem (SaaS) é assunto futuro, com as obrigações que traz.
Este desenho respeita isso:

- **Nenhum dado de escritório entra na base.** O contador lê só o Diário público. Do escritório para a SolverONE continua não indo
  nada das estatísticas (`historico.py:6-7`). Do servidor para o escritório vão **só totais**. Os termos não mudam.
- **O ponto que precisa de advogado antes da fase 2:** hoje toda leitura do Diário acontece no computador do cliente. Com a base,
  a SolverONE passaria a ler o Diário público **em nome próprio**, num servidor dela. O Diário traz nomes de partes; o contador não
  guarda nomes nem texto (só números de processo e totais), mas a leitura passa por eles. É dado público e nada de cliente, porém é
  uma atividade nova da SolverONE, e não do escritório. Por isso a fase 2 só começa com a opinião de um advogado.
- O servidor guarda números de processo (públicos) e totais; nenhum nome, parte, valor ou texto. Acesso só por chave que fica no
  servidor; nenhum segredo no repositório nem no chat.
- A carga sobre o CNJ **melhora**: 24 pedidos por dia no total, em vez de 24 por escritório.
- Manual, ajuda do AssistONE e Novidades passam a dizer de onde vêm os totais dos tribunais não lidos.

## 8. Fases (cada uma com o seu "pode")

| Fase | O que | Precisa do dono |
|---|---|---|
| 0 | Este desenho | Feito |
| 1 | Prova: comando "contar base" no computador de teste, dois tribunais, um mês; comparar com a contagem do próprio programa | "Pode" (é funcionalidade nova, só para a SolverONE) |
| 2 | Compartimento separado na VPS da Hostinger (Campinas) e **um** pedido de teste ao Diário | "Pode", a opinião do advogado (seção 7) e o aviso na Ponte às conversas que cuidam da VPS |
| 3 | Primeira carga de 12 meses e a conferência da seção 5 | — |
| 4 | Entrega no pacote e a regra da seção 4 no programa, com a folha da Definition of done | "Pode" |
| 5 | Rotina mensal | — |

**O que o RootifyONE, o ArchONE e o EaglePlanONE precisariam saber:** nada muda até a fase 2. Na fase 2 nasce um servidor da
SolverONE (ArchONE: registrar no diagrama); na fase 4, um recurso novo do RADAR (EaglePlanONE: item de roadmap). Nenhum interruptor
por licença é necessário.

## 9. O que não sei

- Se o Diário aceita pedidos de um datacenter no Brasil (fase 2 responde com um pedido).
- O tamanho do erro de fronteira da seção 4 (a fase 1 mede).
- Quanto tempo leva de verdade cada Diário num servidor (a conta usa 30 s).
- Se a memória da VPS dá para o contador junto com o que já roda nela (8 GB; o contador pede cerca de 300 MB).
