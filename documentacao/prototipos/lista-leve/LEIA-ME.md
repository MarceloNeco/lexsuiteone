# Protótipo da Lista leve (0.7.60)

Abrir `prototipo.html` no navegador (arquivo único, dados FICTÍCIOS, sem pedido à internet). **Não é o programa**: nada daqui vai no
pacote. O código da 0.7.60 só começa com o desenho da Arquitetura.
**Aprovado pelo dono em 24/Dez/2026** (pergunta 80, "Sim"). A proposta técnica, com um ensaio que corrige a suposição de página e
totais no programa, está em `documentacao/PROPOSTA-LISTA-LEVE-2026-12-24.md`; onde os dois divergirem, vale a proposta.

## O que muda para quem usa

| Onde | Hoje (0.7.59) | Lista leve |
|---|---|---|
| Abrir, trocar o período | O programa monta todos os processos do período antes de mostrar 10 | A tela abre com os totais e os 10 primeiros, sem essa espera |
| Abrir um processo | A ficha já está na tela | A ficha chega ao clicar; "Carregando a ficha…" por um instante |
| Filtros, busca, ordem e totais | Contam o período inteiro | Iguais: contam o período inteiro |
| "Selecionar todos" e mudar a situação | Marca a lista inteira, mas só os 20 mil primeiros mudam | Mudam todos os marcados |
| Arquivo | 5 mil mais recentes; a busca procura em todos | Todos, aos poucos |

O desenho da tela não muda. Ficam fora do modelo (e iguais ao programa): "Mais filtros", agrupar por empresa, filtros salvos, baixar a
lista, configuração, AssistONE e o inglês.

## Medição de hoje (24/Dez/2026, 0.7.59, 59.840 processos fictícios de 22 dias úteis, 3 tribunais, computador de teste Linux)

| O que | Tempo | Tamanho |
|---|---|---|
| Abrir até o 1º cartão, 30 dias (1 medida) | 17,6 s | 105 MB |
| `/dados`, 7 dias (3 medidas) | 2,6 a 3,2 s | 24 MB |
| `/dados`, 15 dias (3 medidas) | 6,0 a 8,1 s | 53 MB |
| `/dados`, 30 dias (2 medidas) | 14,1 e 15,4 s | 105 MB |
| Arquivo (2 medidas) | 12,2 e 13,8 s | 8,8 MB |
| Busca no Arquivo (2 medidas) | 11,9 e 15,7 s | 1,2 MB |
| Marcar um filtro, já carregado | 0,25 s | |

**Onde o tempo vai:** montar os itens em Python (`radar.item_de_lead`), cerca de 10 s dos 30 dias. Receber (0,2 s) e abrir na tela
(0,3 s) pesam pouco. Mandar menos campos, sozinho, não resolve: o ganho vem de **não montar o que não aparece**.

**Ensaio no mesmo banco** (consulta direta, fora do programa, 30 dias): linha leve lida do JSON 0,48 s; com a linha leve já em colunas,
0,13 s; números de 8 filtros 0,12 s; 50 primeiros por valor 8 ms; montar 50 itens completos 15 ms (84 KB). A linha leve de todos os
60 mil ainda daria 15 MB: por isso o modelo supõe página e totais calculados no programa, não na tela.

Os tempos da Lista leve no protótipo (1 s para abrir, 0,2 a 0,4 s no resto) e os tamanhos são **meta**, não medida.

## Para o desenho da Arquitetura

1. `/dados` novo: totais, contagem de cada filtro (cada um considerando os outros, como hoje) e uma página; rota da ficha por processo.
2. O que hoje é calculado item a item e entra em filtro ou total (novo ou antigo, excluída, jurídico próprio, sinal, porte, faixa de
   valor, setor, cidade) precisa estar em coluna ou tabela auxiliar; só o que a Lista provar necessário (complemento da anamnese, linha 126).
3. "Selecionar todos", ações em lote, "Baixar a lista" e agrupar por empresa trabalham pelo filtro, não pelo que está na tela.
   **Defeito da 0.7.59, reproduzido**: `banco.mudar_situacao` corta em 20 mil sem dizer que cortou (25 mil marcados: 20 mil mudam, 5 mil
   ficam); `desfazer_situacao` tem o mesmo teto e a área logada, 5 mil (`app.py`, `/area-logada/preparar`). Tirar o teto da situação e
   do desfazer (em lotes curtos); na área logada, se o teto ficar, a tela avisa.
4. Processo que chega no meio da navegação não pode repetir nem pular linha ao "Mostrar mais".
5. P7 (de 7 para 15 dias) perde o sentido se a página vier do programa: a troca de período já fica curta.
6. Critério: em cada filtro e período, **mesmos números e mesma ordem** da 0.7.59, conferidos lado a lado antes de trocar.

## Textos novos

| PT | EN |
|---|---|
| Carregando a ficha… | Loading the case file… |
| Não foi possível abrir esta ficha agora. | This case file could not be opened right now. |
| Tentar de novo | Try again |
