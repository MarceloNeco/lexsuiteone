# Diagnóstico do teste do dono na 0.7.55 (Produto, 23/Dez/2026)

Origem: prints e áudio do dono de 23/Dez, das 00:55 à 01h e pouco, com a troca de TRT9 para TRT2 e TRT15 no meio de uma leitura.
Nada foi mudado no programa. "Reproduzido" = visto na `main` (0.7.56) com dados fictícios; "código" = lido no arquivo citado.

## O que aconteceu, na ordem

1. A leitura que já rodava era do **TRT9** (configuração antiga). Os tribunais são fixados no começo (`radar.py`, `executar`), então salvar
   TRT2 e TRT15 no meio só vale para a leitura seguinte. A faixa mostrava "Lê TRT2, TRT15" ao lado da barra do TRT9, sem avisar.
2. A Lista e o Painel passaram na hora a mostrar só TRT2 e TRT15, ainda sem nenhum processo guardado: por isso o zero. Os do TRT9
   não foram apagados; continuam no Arquivo e voltam se o TRT9 for marcado de novo.
3. A leitura do TRT9 terminou sem novidade. Só a seguinte ("7 dias") leu TRT2 e TRT15: **16.081 processos novos** de 207.848 publicações.

## Achados

| # | Achado | Prova |
|---|---|---|
| 1 | O filtro lembrado "TRT9" fica ligado depois de o TRT9 sair da leitura e zera a tela, mesmo com processos do TRT2 guardados | Reproduzido: "TRT9 (0)", 0 processos |
| 2 | A tela vazia diz "Nenhum processo nos últimos 30 dias. Escolha outro período" quando o motivo é outro: tribunal ainda não lido. O filtro Tribunais também some | Reproduzido com o TRT15 |
| 3 | Salvar durante uma leitura não diz que a troca só vale na próxima, e não há como deixar a próxima na fila | Código (`salvarTribunais`) |
| 4 | A barra só conhece Diário e Receita. "Consultando o CNJ" (até 600) e "Histórico do Diário" (até 120) não a movem | Reproduzido: 32, 60, 70, 81, 91 % e para, como nos prints; sem processo novo, para em 60 % |
| 5 | O aviso "uns 2 minutos" conta só 4 s por tribunal e dia (`avisoLonga`): não conta o tamanho do Diário de SP, a Receita, o CNJ e o histórico | Código |
| 6 | O aviso promete "A Lista vai se completando", mas a tela só recarrega no fim. Os processos já estão gravados antes da etapa do CNJ | Código (`vigiar`; `guardar_lead` antes de `completar_fontes`) |
| 7 | "Interromper" fica 11 a 12 px acima dos outros dois botões | Medido a 1366 e 1920 px |
| 8 | 21 e 22/12 do TRT2 e do TRT15 aparecem como "vazios ou incompletos". Em 20/12 começa o recesso forense (até 06/01), que `prazos.py` já conhece e `monitor.caderno_suspeito` não consulta. O recesso como causa é **provável, não confirmado** | Print e código |
| 9 | O CNJ completa até 600 processos por leitura. Com 16.081 novos, são cerca de 27 leituras, e com SP a fila pode crescer mais rápido do que anda | Conta sobre `candidatos_fonte(limite=600)` e teto de 240 s |

O 18/12 do TRT9 foi relido e veio vazio ou incompleto de novo. Essa sexta é anterior ao recesso, que não a explica. Só será relido se
o TRT9 voltar à leitura. A pergunta 69 continua aberta.

## Proposta para a 0.7.57 (telas e textos; sem mexer no modo de gravar)

1. Ao trocar os tribunais, tirar do filtro atual os que saíram da leitura (filtros salvos com nome não mudam). Filtro Tribunais sempre à
   vista, com os tribunais escolhidos.
2. Tela vazia com o motivo certo: "TRT2 e TRT15 ainda não foram lidos neste computador", com o botão para ler.
3. Durante uma leitura: a faixa diz quais tribunais **ela** está lendo, e "Salvar e ler em seguida" deixa a próxima na fila. "Buscar
   estatísticas" usa a mesma fila (proposta 4 de 20/Dez).
4. Barra com todas as etapas e "aprox. X min", calculado pelas leituras anteriores do próprio computador. Sem histórico suficiente, não mostra tempo.
5. Processos aparecem antes do fim: "16.081 processos novos. Mostrar", sem mexer na tela sozinho; CNJ e histórico seguem depois.
6. "Interromper" na mesma linha e altura de "Alterar configuração" e "Ler o Diário agora".
7. No recesso, texto próprio ("Recesso forense: poucas ou nenhuma publicação") em vez de "vazio ou incompleto".

Navegar sem travar durante a leitura já está na **0.7.56**, pronta e ainda não publicada. O achado 9 vai à Arquitetura.
Numeração: a gravação (WAL) passa de 0.7.57 para 0.7.58 e a Lista leve de 0.7.58 para 0.7.59, na mesma ordem.

## Complemento: "Buscar estatísticas" (pergunta do dono, 23/Dez)

- **Hoje busca só os tribunais marcados** (`app.py`, `/estatisticas/pedir`), do Diário mais novo para o mais antigo. O que já foi lido de outros fica guardado.
- **Roda numa thread do programa da tela** (`app.py`, "estatisticas-antigas"). A 0.7.56 separou só a leitura do Diário, então a busca ainda
  pode deixar a tela lenta (mesma causa do achado G1 da anamnese; não medido para esta busca). Entra na proposta 3: processo à parte.
- **Espaço para os 24 TRTs, 12 meses: cerca de 260 MB** (medido com dados fictícios: 2,5 milhões de números de processo, 169 MB, e 500 mil
  linhas de totais, 94 MB). As duas quantidades são estimativas, a partir de 10 mil processos por dia e 250 dias úteis.
- **O peso é baixar**: 24 × 250 = cerca de 6.000 Diários de 5 a 150 MB (ao menos 30 GB de download, descartado depois de contar). À noite, no máximo 3 h.
- Cada lote de 30 carrega na memória todos os números já contados: com 2,5 milhões, pico de cerca de 300 MB. A rever se a base crescer assim.
- **Proposta (pergunta 75)**: a SolverONE conta uma vez os meses fechados dos 24 TRTs e entrega só os totais por dia e tribunal (cerca de
  6.000 linhas por ano, sem processo, empresa ou pessoa) junto com a atualização. O escritório busca só o que falta dos marcados. A
  leitura precisa sair do Brasil. Desenho da Arquitetura antes.
