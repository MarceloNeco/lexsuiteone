# Prompt para a Produto: Lista leve, 0.7.60 (Arquitetura, 24/Dez/2026)

Para o dono colar na conversa da Produto. O desenho é `documentacao/DESENHO-LISTA-LEVE-0.7.60-2026-12-24.md`; as decisões do dono (perguntas
80 e 81) estão em "Decisões do dono" do quadro.

## O que o dono decidiu

1. **80:** a Lista leve segue como no protótipo.
2. **81:** o Arquivo abre com os processos **mais recentes** e traz os mais antigos em "Mostrar mais". Hoje a tela diz isso, mas o
   programa manda os 5.000 de maior valor.

## O que fazer, nesta ordem (cada fatia em envio próprio, com teste antes do código)

**Fatia 1, os tetos (seção 6 do desenho).** Defeito do que está publicado; pode ser publicada sozinha se o resto atrasar.

- `mudar_situacao` e `desfazer_situacao` sem corte, em lotes de 500, uma gravação curta por lote; resposta com `quantos` e `pedidos`;
  parada no meio diz "N de M" e o Desfazer cobre os N; acima de 200.000 num pedido, recusa com mensagem.
- Área logada: o teto de 5.000 fica, com `cortados` na resposta e aviso na tela.
- As funções de apoio (`todos_leads(processos=…)`, `contatos_de`, `desfazer_copia`) deixam de cortar; quem limita é a rota, com mensagem.
- Primeiro teste: 25 mil marcados, os 25 mil mudam e desfazem (hoje mudam 20 mil).

**Fatia 2, a linha pronta (seções 2, 3 e 4.1 a 4.2).**

- A linha é **projeção do item de hoje por uma função só**; nada de segunda montagem. Mesmos nomes de campo; `"ficha": false`.
- Tabela `linhas` e gatilhos de `INSERT`, `UPDATE` (qualquer coluna) e `DELETE` em `leads`, `contatos` e `area_logada`.
- `novo`, excluída, jurídico próprio, mínimo de ações e tribunais marcados são calculados a cada pedido, a partir da marca guardada.
- Montar e guardar **dentro da mesma gravação curta**, em lotes de 100; guardar é oportunista (banco ocupado: responde certo sem guardar).
- Quem monta: o `/dados` (sempre) e o processo da leitura ao terminar. Nenhuma thread nova.
- `/ficha` (um processo) e `/fichas` (até 2.000, para "Baixar a lista" em blocos, com andamento).
- Chave `radar.lista_leve` para voltar ao caminho da 0.7.59.
- Primeiro teste: **lado a lado, campo a campo**, no mesmo banco, em 1, 7, 30 e 90 dias e em cada cenário de critério (seção 8, item 1).

**Fatia 3, o Arquivo (seção 4.3).**

- Sem busca: os 5.000 mais recentes pela ordem de chegada, com cursor; "Mostrar mais 5 mil". Com busca: tabela `busca`, os 1.000 mais
  recentes dos achados. Filtros e ordens continuam na tela. Aviso: "Mostrando os N mais recentes de M. Os filtros valem para os que estão
  na tela."
- Enquanto a tabela `busca` não estiver completa, a busca usa o caminho de hoje.

## Regras

- Regra zero: antes de codar, mostre ao dono em até 10 linhas o que entra em cada fatia.
- Método: teste antes do código (seção 8 do desenho), `robo/testes/volume_0760.py` com os limites da seção 5, folha
  `documentacao/dod/0.7.60.md`, revisor antes de cada envio. **Diga na folha o que não foi testado em Windows.**
- A exceção ao limite de 200 KB por resposta vai declarada na folha, com o orçamento da seção 5.
- Manual, AssistONE, Novidades: "Carregando a ficha…", o Arquivo em blocos, "Baixar a lista" com andamento, a mudança em massa sem teto.
- Não entra: filtro ou ordem em SQL, página no banco para a Lista, mudar o que a busca do Arquivo procura, WAL, separação de arquivos.
- Não publique: a publicação é da Operação, com o "publica a versão 0.7.60" do dono.

## Para colar

```
Produto: o desenho da Lista leve está pronto e o dono respondeu a pergunta 81 ("Sim, pode."). Faça git pull, leia CLAUDE.md e
docs/QUADRO.md e execute documentacao/PROMPT-PRODUTO-0.7.60-2026-12-24.md: é a 0.7.60 em três fatias (tetos, linha pronta, Arquivo),
cada uma em envio próprio e com teste antes do código. Antes de codar, me mostre em até 10 linhas o que entra em cada fatia.
Não publique nada.
```
