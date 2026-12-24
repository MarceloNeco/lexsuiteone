# Como publicar uma versão do robô

Quem publica não precisa de chave, senha, tag ou computador especial. Basta pedir.

## O jeito normal: pedir ao Claude

Ordem (decisão do dono, 24/Dez/2026):

1. A Produto (ou a Arquitetura) prepara a versão, anota **"pronta para conferir"** no quadro e para.
2. A **Operação confere antes**, sem esperar o dono: diff, folha da Definition of done, a bateria de situações ruins e os
   portões (abaixo), tentando quebrar. Aprovou: anota **"conferida, pode publicar"** e avisa o dono. Achou bloqueio: pedido à Produto.
3. O dono escreve "publica a versão X" na conversa da Operação, e ela dispara a automação "Publicar versão assinada".

**Nenhuma versão sai sem a conferência da Operação, sem exceção**, por nenhuma conversa. A automação:

0. passa pelos portões (instalação num Windows e volume; uns 4 minutos; reprovou, não publica);
1. roda os testes;
2. monta os dois pacotes (download completo e pacote de atualização);
3. pede a assinatura ao serviço `assinatura.solverone.com.br`, provando que é esta automação, deste repositório,
   deste workflow (identidade OIDC do GitHub); a chave privada fica só no Cloudflare;
4. confere a assinatura com o próprio código do robô;
5. grava no site (`docs/downloads/`, `docs/atualizacao/`, `releases/`) e cria a tag `v0.7.6` para registro.

Em um ou dois minutos o GitHub Pages republica e os robôs instalados passam a ver a versão nova em
`https://judicial.solverone.com.br/atualizacao/versao.json`. Eles só instalam se a assinatura bater com a
`chave_publica.txt` que está no pacote deles.

## O que a Operação confere

- Folha `documentacao/dod/<versão>.md` contra o que o programa faz (manual, AssistONE, Wizard, instalador, Novidades, termos,
  e-mails e site, em PT e EN). Lacuna ou ponto falso é bloqueio. A regra é da Arquitetura (`CLAUDE.md`).
- `robo/testes/test_situacoes_ruins.py` (da Produto). Enquanto não existir, à mão: disco cheio, banco ocupado, versão pulada,
  queda no meio, banco recriado, duas coisas ao mesmo tempo. Todo bloqueio achado vira pedido para entrar nessa bateria.
- Portões da automação (`.github/workflows/portoes.yml`, rodam a cada envio e travam a publicação): instalação pelo `.bat` num
  Windows, com leitura simulada e `/dados`; volume com 600 mil processos.
- Testes no Windows (`testes-windows.yml`, a cada envio): **ainda não travam a publicação**, até os 9 que falham serem corrigidos.
- Uma versão por vez: sem o resultado do teste do dono da anterior, não se confere a seguinte; avisa-se a Produto e o dono.

## À mão, pelo site do GitHub (se um dia precisar)

Actions, "Publicar versão assinada", "Run workflow", digite a versão, deixe "Publicar de verdade" marcado, "Run workflow".
Desmarcando "Publicar de verdade", a automação só testa a assinatura e não grava nada.

Criar uma tag `vX.Y.Z` pela tela de Releases também dispara a publicação, mas não é necessário.

## Conferir

Em Actions, a execução "Publicar versão assinada" deve estar verde, e
`https://judicial.solverone.com.br/atualizacao/versao.json` deve mostrar a versão.

## Segurança

A chave privada é gerada e guardada dentro do Cloudflare (Durable Object do Worker `assinatura-lexsuite`) e não pode
ser lida nem pela API. O serviço só assina a pedido do workflow `publicar.yml` deste repositório, por tag `vX.Y.Z` ou
por disparo manual a partir da `main`. Trocar a chave exige publicar um pacote novo com a nova `chave_publica.txt`, por
isso só se faz em caso de incidente, com todos os clientes avisados.
