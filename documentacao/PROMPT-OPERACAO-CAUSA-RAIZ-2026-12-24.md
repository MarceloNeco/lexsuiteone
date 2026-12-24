# Prompt para a Operação: conferir antes do "publica" e Windows na automação (Arquitetura, 24/Dez/2026)

**Plano aprovado pelo dono em 24/Dez/2026 ("Pode"; perguntas 82 a 84, em `documentacao/DECISOES-DO-DONO.md`).** As regras novas estão no
`CLAUDE.md`, seção "Trabalho em três sessões": leia essa seção de novo. O quadro ficou curto (regra 4 do próprio quadro); o histórico
está em `documentacao/quadro-historico/`.

## O que muda no seu trabalho

1. **A conferência vem antes.** Quando a Produto anotar "pronta para conferir", confira logo, sem esperar o dono: diff, folha e a lista
   de situações ruins de `robo/testes/test_situacoes_ruins.py` na mão, tentando quebrar. Aprovou: anote "conferida, pode publicar" e só
   então o dono é avisado. Achou bloqueio: pedido à Produto, como hoje; o dono não precisa entrar. O "publica a versão X" do dono continua
   sendo o que dispara a automação.
2. **Sem exceção:** nenhuma versão é publicada sem a sua conferência, por nenhuma conversa.
3. **Bateria de situações ruins:** a Produto está criando `robo/testes/test_situacoes_ruins.py` e os bancos fictícios das versões
   publicadas (`robo/testes/bancos/`, pasta dela). Todo bloqueio que você achar vira um pedido para entrar nessa bateria. Enquanto ela
   não existir, confira à mão: disco cheio, banco ocupado, versão pulada, queda no meio, banco recriado, duas coisas ao mesmo tempo.
4. **Automação (`.github/` é seu):** um trabalho em Windows rodando a bateria de sempre e a de situações ruins, e a instalação pelo
   `.bat` numa pasta temporária com o servidor respondendo `/dados` (P12); o teste de volume como portão antes de publicar (P13). Confira
   antes a cota de minutos de Windows do plano do GitHub e diga o custo ao dono.
5. **Uma versão por vez (pergunta 84, aprovada):** se chegar "pronta para conferir" de uma versão sem o resultado do teste do dono da
   anterior anotado, avise a Produto e o dono em vez de conferir. Hoje falta o teste da 0.7.60.
6. O quadro é seu: a Arquitetura mudou as "Regras rápidas" e moveu o histórico com o "pode" do dono. Se algo ficou fora do lugar, ajuste.
   Pendente seu, de 23/Dez: Python 3.15 na lista de versões da automação (pedido da Produto, no quadro).

Não muda: quem publica, a assinatura, as regras do `CLAUDE.md` que a Arquitetura não tiver alterado.

## Para colar

```
Operação: o dono aprovou o plano da causa raiz. Faça git pull e execute documentacao/PROMPT-OPERACAO-CAUSA-RAIZ-2026-12-24.md: a
conferência passa a vir antes do meu "publica", sem exceção, e entra o trabalho em Windows na automação. Me diga em até 10 linhas o
que mudou e quanto custa o Windows no GitHub. Não publique nada.
```
