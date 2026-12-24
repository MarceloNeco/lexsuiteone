# Prompt para a Operação: conferir antes do "publica" e Windows na automação (Arquitetura, 24/Dez/2026)

**Só vale depois de o dono aprovar o plano de `documentacao/CAUSA-RAIZ-2026-12-24.md` (perguntas 82 a 84 do quadro).**

## O que muda no seu trabalho

1. **A conferência vem antes.** Quando a Produto anotar "pronta para conferir", confira logo, sem esperar o dono: diff, folha e a lista
   de situações ruins de `robo/testes/test_situacoes_ruins.py` na mão, tentando quebrar. Aprovou: anote "conferida, pode publicar" e só
   então o dono é avisado. Achou bloqueio: pedido à Produto, como hoje; o dono não precisa entrar. O "publica a versão X" do dono continua
   sendo o que dispara a automação.
2. **Sem exceção:** nenhuma versão é publicada sem a sua conferência, por nenhuma conversa.
3. **A cada publicação**, gere e guarde o banco da versão publicada em `robo/testes/bancos/` (processos FICTÍCIOS, pequeno), para a
   bateria da versão seguinte.
4. **Automação (`.github/` é seu):** um trabalho em Windows rodando a bateria de sempre e a de situações ruins, e a instalação pelo
   `.bat` numa pasta temporária com o servidor respondendo `/dados` (P12); o teste de volume como portão antes de publicar (P13). Confira
   antes a cota de minutos de Windows do plano do GitHub e diga o custo ao dono.
5. Se o dono aprovar a pergunta 84: recuse começar a publicação de uma versão enquanto o teste do dono da anterior não estiver anotado.

Não muda: quem publica, a assinatura, as regras do `CLAUDE.md` que a Arquitetura não tiver alterado.

## Para colar

```
Operação: o dono aprovou o plano da causa raiz. Faça git pull e execute documentacao/PROMPT-OPERACAO-CAUSA-RAIZ-2026-12-24.md: a
conferência passa a vir antes do meu "publica", sem exceção, e entra o trabalho em Windows na automação. Me diga em até 10 linhas o
que mudou e quanto custa o Windows no GitHub. Não publique nada.
```
