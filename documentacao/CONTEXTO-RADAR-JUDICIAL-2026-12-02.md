# RADAR JUDICIAL: contexto e conhecimento jurídico (para levar a outra conta do Claude)

Resumo de 02/Dez/2026, feito pela conversa de Operação. Sem senha, chave, token nem dado pessoal.
Repositório: `MarceloNeco/lexsuiteone`. Site: `judicial.solverone.com.br`. Programa na versão 0.7.54. Site novo publicado em 30/Nov.

## 1. O que é

- **Produto:** RADAR JUDICIAL, da suíte LexSuiteONE, da SolverONE. O nome é configuração (`docs/marca.json`).
- **O que faz:** lê todo dia o Diário de Justiça Eletrônico Nacional (DJEN) e lista os **processos novos ajuizados contra empresas**,
  com a ficha cadastral de cada empresa (CNPJ, porte, setor, cidade, telefone e e-mail do cadastro público).
- **Para quem:** escritórios de advocacia que defendem empresas. O uso é prospecção e alerta de cliente atual processado.
- **Frentes:**
  - Trabalhista: pronta, nos 24 TRTs.
  - Tributário (execuções fiscais na Justiça Federal e nas varas estaduais): em preparação.
  - Cível e empresarial (execuções, cobranças, falência): em preparação.
  - Analytics: em preparação. No site: "Jurisprudência predominante, padrões e estatísticas de decisões, prazos e valores por
    juízo, como insumo para defesas mais assertivas". O nome definitivo é surpresa do dono.
- **Primeiro cliente:** KR Law, escritório trabalhista e tributário, que usa o Astrea.
- **Onde roda:** programa no computador do escritório (Windows 10 ou 11, num computador no Brasil). A planilha fica na pasta do
  escritório (Google Drive; OneDrive sob consulta). Versão na nuvem: sob consulta.

## 2. Fontes públicas (confirmadas no código)

1. **DJEN (CNJ), `comunicaapi.pje.jus.br`**, usado de três formas:
   - caderno diário por tribunal;
   - consulta pública, quando o caderno cai;
   - histórico do Diário pelo número do processo.
2. **DataJud (CNJ), API pública**: data de ajuizamento, classe, órgão e movimentos.
   - A chave pública é lida da página oficial do CNJ a cada uso; nunca fica no código.
   - Só entram códigos e nomes tabelados (TPU). Nunca partes nem texto livre.
3. **Cadastro de CNPJ da Receita Federal**, pelos espelhos públicos dos dados abertos: BrasilAPI e Minha Receita (um reserva o outro).

O que não é fonte:
- A pauta pública de audiências do PJe existe no código, mas só como comando técnico de teste.
- A área logada do PJe é feita pelo próprio escritório, com a extensão no navegador dele. O robô nunca faz login.
- Telegram (avisos opcionais) e SolverONE (conferência da licença) também não são fontes.

## 3. Regras jurídicas e de dados (decisões do dono; não se negociam)

- **Pessoas físicas:**
  - Nunca saem do robô os dados de pessoa física que não responde pela empresa: autor da ação, testemunhas, quem não tem CNPJ público.
  - Aparecem, com fonte: quem atua com CNPJ (MEI, empresário individual) e sócios e administradores do cadastro público
    (decisão de 08/Nov; termos 1.1, seção 4).
- **Captcha e login:** nada de contornar captcha nem bloqueio. O robô não pede nem guarda senha, certificado ou login.
- **Contatos:**
  - "Copiar o contato" para outros processos da mesma empresa nunca leva contato de pessoa física, advogado, escritório ou OAB,
    nem o de outra parte do mesmo processo.
  - Cliente atual da carteira processado tem a nota máxima: é o uso que a OAB não questiona.
- **Dados com o escritório:**
  - Os dados ficam no computador e na pasta que o escritório escolhe.
  - À SolverONE vão: a conferência da licença, o cadastro de quem usa, o aceite dos termos, avisos técnicos de erro e totais
    sem nomes nem números de processo.
  - Também vão amostras de formato com todo o conteúdo trocado, só quando a SolverONE ligar o recurso `amostras`. Hoje está
    desligado; os termos 1.2 vão ao advogado antes.
- **Termos:**
  - Versão 1.0 (o PT prevalece; o EN é tradução ainda não revisada por advogado).
  - Mudam só por necessidade jurídica real: finalidade, dados, compartilhamento, retenção, controlador.
  - Citar o DataJud no próximo texto é pendência com o advogado.
- **Retenção no computador ("Rotina de limpeza"):**
  - Resume o processo com 6 meses e apaga com 24 meses.
  - Processo trabalhado nunca é apagado: situação diferente de Novo ou Visto, contato, dado digitado ou pedido da área logada.
  - As estatísticas ficam. O escritório pode mudar os prazos.
- **Idiomas:** PT do Brasil e EN dos EUA. O ES só entra com tradução 100 % revisada; texto jurídico em ES passa por advogado.
  Traduzir pelo contexto jurídico brasileiro: "Receita Federal" é "federal tax registry", não "Revenue".

## 4. Como o robô reconhece uma ação nova (trabalhista)

- **Sinal de ação nova**, só em vara de 1º grau:
  - lista de distribuição, o sinal mais forte, conferida pelo tipo da comunicação e pelo texto "processo distribuído" ou
    "lista de distribuição";
  - audiência inicial, una ou de conciliação;
  - notificação inicial;
  - "notifique-se a reclamada";
  - citação inicial.
- **O que não serve como sinal:** "distribuído" ou "citação" soltos. Aparecem em quase toda intimação e já geraram 20 mil
  "novos" em dois TRTs.
- **Segundo grau fica fora:** turma, gabinete, desembargador, SDI e SDC.
- **Empresa:** reconhecida pelo nome (LTDA, S.A., EIRELI, ME, EPP…) e pelo CNPJ válido no texto.
  - A chave da empresa é o CNPJ.
  - Sem CNPJ, a empresa é agrupada pelo nome e marcada "confira".
  - "X Ltda" e "X S.A." não são a mesma empresa.
- **Data do processo novo:**
  - É a data de ajuizamento, por ordem de prioridade: digitada ou da área logada; DataJud; lista de distribuição do Diário;
    1ª publicação conhecida (aproximada).
  - "Novo" é ajuizado há até 30 dias (ajustável). O antigo fica na Lista marcado "PROCESSO ANTIGO".
- **Cumprimento de sentença:** não entra como processo novo.
- **Valor da causa:** "valor da causa R$ …" no texto. Quando o DJEN não informa, aparece "a conferir".
- **Rito:** Ordinário (acima de 40 salários mínimos) ou Sumaríssimo.
- **Nota de 0 a 100** (pesos ajustáveis pelo escritório):
  - ré é empresa: +30;
  - várias empresas no polo passivo (possível terceirização): +10;
  - rito ordinário: +15;
  - valor da causa: +5 a +15;
  - assuntos de maior impacto: até +20;
  - porte médio ou grande: +10;
  - dois ou mais processos contra a mesma empresa em 30 dias: +10.
- **Desfechos que o DataJud reconhece (TPU/CNJ):**
  - 466 acordo homologado;
  - 219 procedente; 221 procedente em parte; 220 improcedente;
  - 473 arquivado (reclamante faltou);
  - 463 desistência;
  - 454 inicial indeferida;
  - 459, 460, 461 e 472 extinto sem julgar o mérito;
  - 371 e 941 enviado a outro juízo.
- **Marcos da jornada do processo:**
  - 26 distribuição; 36 redistribuição;
  - audiências: 12747 inicial, 12740 conciliação, 12749 instrução, 12751 julgamento, 12752 una, 970 audiência;
  - 785 tutela; 848 trânsito; 11384 liquidação; 11385 execução;
  - 196 execução extinta; 246 arquivado; 245 arquivado provisoriamente; 22 baixa.
  - Esses códigos são a base do futuro Analytics (tempo até a sentença, índice de acordos e procedência por vara).

## 5. O que se aprendeu com as fontes (operação real)

- **Caderno fora do ar:** o caderno do DJEN às vezes responde 500 (como em 13/Nov).
  - O dia com erro é pulado e guardado como pendente. A leitura volta até 10 dias úteis e lê o pendente sozinha depois.
  - Três erros seguidos encerram o tribunal.
  - Quando o caderno cai, a leitura vai pela consulta pública, vara por vara quando passa de 10 mil publicações. Ao voltar,
    confere pelo caderno sem duplicar.
- **Bloqueio fora do Brasil:** o caderno e o histórico do DJEN recusam pedidos de fora do Brasil (403 do CloudFront).
- **DataJud:** às vezes responde 429 (sobrecarga) ou fica sem resposta. O lote vira "falhou" e o programa tenta de novo
  (30 min, 2 h, 6 h, 24 h). No máximo 4 min por leitura.
- **Antivírus:** o Bitdefender (Defesa Avançada contra Ameaças) já barrou a tarefa agendada.
  - A exceção é a pasta `C:\LexSuiteONE\`, sem asterisco.
  - Regra do dono: detectar e orientar, nunca contornar.
  - Há a página `antivirus.html`, com a orientação de 13 antivírus.
- **Desempenho:**
  - Nunca recalcular o sinal relendo o texto inteiro do Diário de cada processo. Essa falha deixava a limpeza da planilha em
    10 min; na 0.7.54, com 53 mil processos fictícios, caiu de 74 s para 11 s.
  - Trocar de período deve reaproveitar o que já está na tela.

## 6. Como se trabalha no repositório (resumo do CLAUDE.md)

- **Robô:** só biblioteca padrão do Python, sem IA no caminho principal. As páginas não fazem nenhum pedido externo.
- **Três conversas coordenadas por `docs/QUADRO.md`:**
  - Operação revisa e publica.
  - Produto codifica o programa e o site.
  - Arquitetura cuida de nuvem, banco e Supabase; o SQL só roda com revisão dela.
- **Publicação:**
  - Só a Operação publica, com o "publica a versão X" do dono, pela automação "Publicar versão assinada" (`publicar.yml`).
  - A automação assina, cria a tag e põe no site. Nunca se cria tag à mão.
- **Definition of done:**
  - Folha `documentacao/dod/<versão>.md`, com 13 pontos: manual, AssistONE, Wizard, Novidades, termos, e-mails, site,
    integrações, retrocompatibilidade, segurança/LGPD, qualidade e registro.
  - Ponto falso, vago ou em branco é bloqueio.
- **Testes:** `cd robo && python -m unittest discover -s testes` e `bash robo/testes/tela/rodar_tudo.sh` (tem de dar TUDO OK).
  O dono pede "testar tudo".
- **Commits:** autor "Marcelo Freitas", com o e-mail anônimo do GitHub. Sem linha de ferramenta de IA nem nome de modelo.
  Nunca force push.
- **Com o dono:**
  - Respostas em até 10 linhas, em português simples.
  - Toda pergunta vai para a lista única do quadro.
  - Prompts para outras conversas vão num bloco copiável (ele usa o celular).
- **AssistONE:** é da conversa ASSISTONE (conta nova). Pedir na Ponte antes de mexer.

## 7. Estado em 02/Dez/2026 e o que vem

- **No ar:** programa 0.7.54 e o site novo (radar girando na capa, carrossel com aproximação, faixas, quatro frentes).
- **Testes do dono:** em `documentacao/ESTADO-ATUAL-RADAR.md`, seção 12 (0.7.54).
- **Pendências principais:**
  - termos 1.2 (amostras e DataJud) e revisão do EN com o advogado;
  - ligar o recurso `amostras` só depois disso;
  - frentes Tributário, Cível/empresarial e Analytics;
  - copiar nome e CNPJ no celular;
  - testes dos instaladores num Windows real.
- **Documentos para retomar:** `docs/NOVA-SESSAO.md`, `docs/QUADRO.md`, `documentacao/ESTADO-ATUAL-RADAR.md`,
  `robo/ARQUITETURA.md`, `robo/PENDENCIAS.md`.
