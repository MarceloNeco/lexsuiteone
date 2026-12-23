# Pergunta 78: a fila do CNJ no computador de teste, só com contagens (Arquitetura, 23/Dez/2026)

Para o dono rodar no computador de teste (o que leu TRT2 e TRT15 em 23/Dez), **se aceitar**. O comando abre o banco **só para
leitura** (`mode=ro` e `PRAGMA query_only`), não grava nada, não manda nada para fora e mostra **só números, datas e nomes de
tribunal**: nenhum nome de pessoa ou empresa, número de processo, contato ou texto. Foi testado num banco fictício: roda e o arquivo
do banco fica idêntico depois (mesmo resumo MD5). Serve também no computador do escritório.

## Para que serve

Três perguntas do complemento da anamnese (`documentacao/ANAMNESE-RADAR-COMPLEMENTO-2026-12-23.md`) estão como hipótese e esta
consulta responde com fato: qual SQLite vem no programa (decide o WAL), quanto tempo o CNJ leva para ter um processo novo e de que
tamanho é a fila de verdade (regulam a proposta da fila).

| Linha | O que mostra | Para que serve |
|---|---|---|
| 1 | Versão do Python e do SQLite, modo do banco, tamanho em MB, versão do banco | Saber se o SQLite do programa está na faixa do defeito do WAL |
| 2 | Processos guardados por tribunal, e quantos são dos últimos 7 dias | Volume real por tribunal |
| 3 | Fila do CNJ por tribunal e estado (achado, aguardando, não encontrado, falhou, nunca consultado) | Tamanho real da fila |
| 4 | Dos achados no CNJ: quantos dias entre o programa ver o processo e o CNJ responder, por faixa | O atraso real do CNJ |
| 5 | Quantas tentativas cada estado já teve, por faixa | Quanto se pergunta de novo sem resposta |
| 6 | Causas das falhas e quantos saíram da fila por não se aplicar | Ver se o CNJ pediu para esperar |
| 7 | Fila do histórico do Diário por estado | O mesmo para a segunda etapa |
| 8 | As 5 últimas leituras: horário e o resumo das fontes (só contagens) | Quanto cada leitura conseguiu completar |

## Passo a passo

1. No computador de teste, o RADAR pode ficar aberto (o comando só lê).
2. Aperte a tecla **Windows**, digite **cmd** e abra o **Prompt de Comando**.
3. Copie a linha abaixo **inteira** (é uma linha só, comprida), cole na janela preta com o botão direito do mouse e aperte **Enter**.
4. Aparecem 8 linhas numeradas. Selecione tudo com o mouse, aperte **Enter** para copiar e cole na conversa da Arquitetura ou da
   Produto. Se aparecer "O sistema não pode encontrar o caminho", o programa está em outra pasta: avise, que a Arquitetura ajusta
   a linha.

```bat
C:\LexSuiteONE\python\python.exe -c "import sqlite3,sys,os; P='C:/LexSuiteONE/lexsuite.db'; c=sqlite3.connect('file:'+P+'?mode=ro', uri=True); c.execute('PRAGMA query_only=1'); q=lambda s,*p: c.execute(s,p).fetchall(); F='cnj'; print('1 programa (python, sqlite, modo do banco, MB, versao do banco):', sys.version.split()[0], sqlite3.sqlite_version, q('PRAGMA journal_mode')[0][0], os.path.getsize(P)//1048576, q('PRAGMA user_version')[0][0]); print('2 processos guardados que valem (tribunal, quantos, dos ultimos 7 dias):', q('SELECT upper(coalesce(tribunal,?)), count(*), sum(primeira_vez >= date(?,?)) FROM leads WHERE coalesce(fora_criterio,0)=0 GROUP BY 1 ORDER BY 2 DESC','','now','-7 days')); print('3 fila do CNJ (tribunal, estado, quantos):', q('SELECT upper(coalesce(l.tribunal,?)), coalesce(f.estado,?), count(*) FROM leads l LEFT JOIN fontes f ON f.processo=l.processo AND f.fonte=? WHERE coalesce(l.fora_criterio,0)=0 AND l.primeira_vez >= date(?,?) GROUP BY 1,2 ORDER BY 1,3 DESC','','nunca consultado',F,'now','-365 days')); print('4 achados no CNJ: dias entre o programa ver o processo e o CNJ responder (faixa, quantos):', q('SELECT CASE WHEN d<1 THEN ? WHEN d<4 THEN ? WHEN d<8 THEN ? WHEN d<16 THEN ? WHEN d<31 THEN ? WHEN d<61 THEN ? ELSE ? END, count(*) FROM (SELECT julianday(substr(f.ok_em,1,10))-julianday(substr(l.primeira_vez,1,10)) AS d FROM fontes f JOIN leads l ON l.processo=f.processo WHERE f.fonte=? AND f.estado=? AND coalesce(f.causa,?)=? AND f.ok_em<>?) GROUP BY 1 ORDER BY min(d)','a no mesmo dia','b 1 a 3','c 4 a 7','d 8 a 15','e 16 a 30','f 31 a 60','g mais de 60',F,'ok','','','')); print('5 tentativas no CNJ (estado, tentativas, quantos):', q('SELECT estado, CASE WHEN tentativas<=1 THEN ? WHEN tentativas<=3 THEN ? WHEN tentativas<=10 THEN ? ELSE ? END, count(*) FROM fontes WHERE fonte=? GROUP BY 1,2 ORDER BY 1,2','a 0 ou 1','b 2 a 3','c 4 a 10','d mais de 10',F)); print('6 fora da fila por nao se aplicar, e causas das falhas (causa, quantos):', q('SELECT estado, coalesce(causa,?), count(*) FROM fontes WHERE fonte=? AND (estado=? OR coalesce(causa,?)<>?) GROUP BY 1,2 ORDER BY 3 DESC LIMIT 8','',F,'falhou','','')); print('7 historico do Diario (estado, quantos):', q('SELECT estado, count(*) FROM fontes WHERE fonte=? GROUP BY 1','diario_hist')); print('8 ultimas 5 leituras (quando, resumo das fontes):', q('SELECT substr(quando,1,16), json_extract(resumo,?) FROM execucoes WHERE tipo=? ORDER BY quando DESC LIMIT 5','$.fontes','radar'))"
```

## Como ler o resultado

- **Linha 1**, SQLite menor que 3.51.3 (e diferente de 3.44.6 e de 3.50.7 em diante): confirma que o WAL fica desligado
  (`documentacao/DESENHO-GRAVACAO-2026-12-23.md`, seção 1).
- **Linha 4** concentrada em "no mesmo dia" e "1 a 3": o CNJ tem o processo rápido; vale perguntar cedo e desistir cedo. Concentrada
  em "16 a 30" ou mais: perguntar todo dia é desperdício; os prazos de 3, 7, 14 e 28 dias da proposta se confirmam ou alongam.
- **Linha 3** com "nunca consultado" e "aguardando" na casa dos milhares: a fila não está andando, como a conta previa.
- **Linha 5** com "aguardando" em "mais de 10" tentativas: é o custo de perguntar todo dia.
- **Linha 6** com "o CNJ pediu para esperar": o ritmo de hoje já incomoda o CNJ; o teto por dia da proposta desce.
