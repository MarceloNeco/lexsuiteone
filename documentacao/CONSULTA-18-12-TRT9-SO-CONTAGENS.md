# Pergunta 69: conferir o dia 18/12 do TRT9 no banco do escritório, só com contagens (Arquitetura, 20/Dez/2026)

Para o dono rodar no computador do escritório (KR Law), **se aceitar**. O comando abre o banco **só para leitura** (`mode=ro` e
`PRAGMA query_only`), não grava nada, não manda nada para fora e mostra **só números e datas**: nenhum nome, número de processo,
empresa, contato ou texto. Foi testado num banco fictício: roda e o arquivo do banco fica idêntico depois (mesmo resumo MD5).

## O que ele mostra

| Linha | O que é | Para que serve |
|---|---|---|
| 1 | Cadernos do TRT9 dados como lidos de 14 a 18/12: dia, quantos, se tem versão, quando foi lido | Ver se o de 18/12 foi baixado no próprio dia, cedo demais |
| 2 | Cadernos do TRT9 marcados para ler de novo | Ver se a 0.7.55 já marcou o 18/12 |
| 3 | Processos do TRT9 por dia do Diário, de 14 a 18/12 | Confirmar o "18/12 vazio" e comparar com os outros dias |
| 4 | Processos do TRT9 por dia em que o programa leu, de 14 a 20/12 | Ver se o 18/12 entrou depois, numa leitura de outro dia |
| 5 | Registros de leitura do TRT9 por dia, tipo e causa, de 14 a 20/12 | Ver quantas tentativas houve e com que resultado |
| 6 | Publicações contadas em cada caderno do TRT9: dia, tipo, vezes, menor e maior | Ver se o caderno de 18/12 veio vazio ou pequeno |
| 7 | Leitura pela consulta pública nesses dias | Ver se algum dia foi lido pela consulta |
| 8 | Versão do banco e total de processos | Conferir que é o banco certo |

## Passo a passo

1. No computador do escritório, feche o RADAR se estiver no meio de uma leitura (não é obrigatório; o comando só lê).
2. Aperte a tecla **Windows**, digite **cmd** e abra o **Prompt de Comando**.
3. Copie a linha abaixo **inteira** (é uma linha só, comprida), cole na janela preta com o botão direito do mouse e aperte **Enter**.
4. Aparecem 8 linhas numeradas. Selecione tudo com o mouse, aperte **Enter** para copiar e cole na conversa da Operação ou da
   Arquitetura. Se aparecer "O sistema não pode encontrar o caminho", o programa está em outra pasta: avise, que a
   Arquitetura ajusta a linha para a pasta certa.

```bat
C:\LexSuiteONE\python\python.exe -c "import sqlite3; c=sqlite3.connect('file:C:/LexSuiteONE/lexsuite.db?mode=ro', uri=True); c.execute('PRAGMA query_only=1'); T='TRT9'; A='2026-12-14'; B='2026-12-18'; q=lambda s,*p: c.execute(s,p).fetchall(); print('1 cadernos lidos (dia, quantos, tem versao, lido em):', q('SELECT data, count(*), sum(versao<>?), max(quando) FROM cadernos WHERE upper(tribunal)=? AND data BETWEEN ? AND ? GROUP BY data ORDER BY data','',T,A,B)); print('2 cadernos a ler de novo:', q('SELECT data, count(*) FROM cadernos_pendentes WHERE upper(tribunal)=? AND data BETWEEN ? AND ? GROUP BY data',T,A,B)); print('3 processos por dia do Diario:', q('SELECT substr(data,1,10), count(*) FROM leads WHERE upper(tribunal)=? AND substr(data,1,10) BETWEEN ? AND ? GROUP BY 1 ORDER BY 1',T,A,B)); print('4 processos por dia em que o programa leu:', q('SELECT substr(primeira_vez,1,10), count(*) FROM leads WHERE upper(tribunal)=? AND substr(primeira_vez,1,10) BETWEEN ? AND ? GROUP BY 1 ORDER BY 1',T,A,'2026-12-21')); print('5 registros de leitura (dia, tipo, causa, quantos):', q('SELECT substr(quando,1,10), tipo, coalesce(json_extract(resumo,?),?), count(*) FROM execucoes WHERE tipo IN (?,?,?,?,?) AND quando>=? AND quando<? AND instr(upper(resumo),?)>0 GROUP BY 1,2,3 ORDER BY 1,2','$.causa','',  'tentativa','caderno_lido','caderno_a_conferir','reconferir_0755','consulta',A,'2026-12-21',T)); print('6 publicacoes contadas nos cadernos (dia do caderno, tipo, vezes, menor, maior):', q('SELECT json_extract(resumo,?), tipo, count(*), min(json_extract(resumo,?)), max(json_extract(resumo,?)) FROM execucoes WHERE tipo IN (?,?) AND instr(upper(resumo),?)>0 AND json_extract(resumo,?) BETWEEN ? AND ? GROUP BY 1,2 ORDER BY 1,2','$.data','$.publicacoes','$.publicacoes','caderno_lido','caderno_a_conferir',T,'$.data',A,B)); print('7 leitura pela consulta publica (dia, publicacoes, parcial):', q('SELECT data, publicacoes, parcial FROM consultas_dia WHERE upper(tribunal)=? AND data BETWEEN ? AND ?',T,A,B)); print('8 versao do banco e total de processos:', q('PRAGMA user_version'), q('SELECT count(*) FROM leads'))"
```

## Como ler o resultado

- Linha 3 sem o dia 18/12 e linha 6 com 18/12 e "maior" igual a 0 ou muito abaixo dos outros dias: o caderno veio vazio ou
  incompleto e foi dado como lido (a hipótese do diagnóstico). A 0.7.55 corrige: relê esse dia.
- Linha 1 com o caderno de 18/12 lido no próprio dia 18, de manhã: reforça a hipótese (baixado antes de estar completo).
- Linha 3 com o dia 18/12 e números parecidos com os outros dias: o defeito não é este; a Arquitetura olha a linha 5.
- Linha 4 com processos lidos em 19 ou 20/12: a reconferência da 0.7.55 já trouxe o que faltava.
