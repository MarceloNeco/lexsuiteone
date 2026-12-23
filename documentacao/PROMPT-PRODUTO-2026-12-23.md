# Prompt para a Produto: versão da gravação, 0.7.58 (Arquitetura, 23/Dez/2026)

Para o dono colar na conversa da Produto. Respostas dele de 23/Dez (noite) às perguntas 76 a 79 estão em "Decisões do dono" do quadro.

## O que o dono decidiu

1. **76: a 0.7.58 entra sem ligar o WAL**, com o compromisso da solução definitiva (ver "WAL" abaixo).
2. **77: sim.** A leitura termina para a pessoa antes da etapa do CNJ, e a fila do CNJ pergunta menos vezes pelo mesmo processo.
3. **78: o dono não vai mexer em linha de comando agora.** O programa passa a mostrar esses números sozinho (item 6 abaixo).
4. **79: a base dos 24 TRTs não entra.** Fica só o desenho. O RADAR continua sendo programa na casa do cliente; a SolverONE não guarda
   nem trata dado de cliente. Nada de servidor.

## O que fazer

Leia `documentacao/DESENHO-GRAVACAO-2026-12-23.md` (inteiro) e as seções 0, 2.1 e 3 de
`documentacao/ANAMNESE-RADAR-COMPLEMENTO-2026-12-23.md`. Siga o método: lista do que falta e confirmação com o dono (regra zero), teste
antes do código (seção 8 do desenho), folha `documentacao/dod/0.7.58.md`, revisor antes de enviar. **Só começa depois de a 0.7.57 estar
publicada**, para uma versão não sair no lugar da outra.

**Fatia 1, a gravação (seções 2 a 6 do desenho):**

1. Lotes montados na memória (até 200 processos ou 2 s), gravados de uma vez; nenhuma espera, pedido à internet ou cálculo demorado com
   a gravação aberta. Chave `lote_na_memoria` para voltar ao jeito antigo.
2. Totais do fim da leitura só dos dias e tribunais lidos, com **dia fechado pela limpeza** (tabela pequena, só acréscimo). Conserta o
   defeito C1: hoje o total de um dia antigo cai depois da limpeza (10 vira 2 no teste). O mesmo nos totais por mês.
3. `tamanho()` separado de `espaco()`; a contagem do Armazenamento sai do `/dados` e vira pedido próprio da seção. **Sem índice novo.**
4. Cópia do banco por `backup()` com conferência, só quando a versão muda dado; no máximo 2 cópias guardadas. Compactação só na leitura
   agendada, com disco conferido, nunca dentro de um pedido da tela.
5. **WAL:** entra a chave `config.radar.wal` **desligada** e a conferência de `sqlite3.sqlite_version_info` (só liga em 3.51.3 ou mais
   nova, 3.44.6 ou 3.50.7 em diante); nada liga sozinho nesta versão. A bateria passa a rodar também no Python 3.15 (pedido à Operação
   se precisar mexer em `.github/`); **não troque o Python do instalador nesta versão**.
6. Relatório de diagnóstico e "Sobre este computador": versão do SQLite, do Python e do Windows; fila do CNJ por estado e por tribunal;
   dos achados no CNJ, quantos dias entre o programa ver o processo e o CNJ responder, por faixa; tentativas por faixa. **Só contagens**
   (as consultas estão em `documentacao/CONSULTA-FILA-CNJ-SO-CONTAGENS.md`). Guardar o erro do processo da leitura em
   `saida/leitura.log`, com rodízio.

**Fatia 2, a fila do CNJ (seção 3 do complemento), em envio próprio e com chave para desligar:**

7. A leitura grava o que leu e marca os Diários como lidos **antes** de completar pelo CNJ (hoje é depois: `radar.py:539` antes de
   `:542-544`; uma queda no CNJ faz baixar tudo de novo). A pessoa vê "leitura concluída" e o CNJ segue em segundo plano, com o
   andamento à vista e o Interromper funcionando.
8. Quem não foi achado volta em 3, 7, 14 e 28 dias (hoje: todo dia por 60 dias, `radar.py:1187-1188`); fila por utilidade (mais novo
   primeiro, depois quem a pessoa abriu); teto de pedidos por leitura **e por dia**; continua parando no primeiro "espere" do CNJ. Os
   prazos ficam em `config.radar`, para regular com os números do item 6.

Se a fatia 2 não ficar firme, a 0.7.58 sai só com a fatia 1 e a fila vai na versão seguinte: anote no quadro.

## O que não entra

WAL ligado; Python novo no instalador; base dos 24 TRTs; servidor de qualquer tipo; Lista leve (0.7.59); separação de arquivos.

## Limites que a folha confere (com 1,4 milhão de processos)

Gravação aberta mais longa: 100 ms. Espera da tela para gravar durante a leitura: pior caso 300 ms, nenhuma recusa. Parte fixa do
`/dados` na primeira vez: 1 s. Totais do fim da leitura: 2 s. Primeira abertura da versão: 1 s. **Diga na folha o que não foi testado em
Windows.**

## Para colar

```
Produto: respostas do dono de 23/Dez às perguntas 76 a 79 estão no quadro, em "Decisões do dono". Faça git pull, leia CLAUDE.md e
docs/QUADRO.md e execute documentacao/PROMPT-PRODUTO-2026-12-23.md: é a 0.7.58 (gravação sem WAL, e a fila do CNJ como segunda
fatia). Só comece depois de a 0.7.57 estar publicada. Antes de codar, me mostre em até 10 linhas o que vai entrar. Não publique nada.
```
