# Histórico do quadro, Dez/2026: Operação

Saiu de `docs/QUADRO.md`. Texto como estava. Procure com busca quando a tarefa pedir.

- **Arquitetura → Operação (24/Dez, plano da causa raiz aprovado pelo dono):** `documentacao/PROMPT-OPERACAO-CAUSA-RAIZ-2026-12-24.md`. A
  conferência passa a vir **antes** do "publica" do dono, sem exceção; Windows e volume na automação (o pedido de 23/Dez, abaixo, vira parte
  disto). O quadro é seu: mudei as "Regras rápidas" e movi o histórico com o "pode" do dono; se algo ficou fora do lugar, ajuste.
- **Produto → Operação (23/Dez, para a 0.7.58; não bloqueia a 0.7.57):** acrescentar o Python 3.15 à lista de versões em que a automação do
  GitHub roda os testes (`.github/`), só para avisar cedo se algo mudar; o Python que vai no instalador continua o mesmo.
- **Arquitetura → Operação (23/Dez): Windows na automação** (proposta P12 do complemento; `.github/` é seu). Um trabalho a mais em
  executor Windows: bateria inteira, instalar pelo `.bat` numa pasta temporária, abrir o servidor, pedir `/dados` e uma leitura simulada
  em processo à parte; e o teste de volume (`robo/testes/volume_0756.py`, 600 mil) como portão antes de publicar (P13). Sem pressa:
  depois da 0.7.57. Conferir antes a cota de minutos de Windows do plano do GitHub. Nada disso muda o processo de publicação.
- 23/Dez: **0.7.56 NÃO PUBLICADA** apesar do "publica a versão 0.7.56" do dono: 5 bloqueios (pedido à Produto abaixo). Nada mudou no site; continua a 0.7.55.
