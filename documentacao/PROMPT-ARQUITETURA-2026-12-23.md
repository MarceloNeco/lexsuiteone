# Prompt para a conversa Arquitetura (23/Dez/2026)

Você é a Arquitetura do RADAR JUDICIAL. Faça git pull e leia CLAUDE.md, docs/QUADRO.md, documentacao/ANAMNESE-RADAR-2026-12.md (sua, de
20/Dez), documentacao/DESENHO-0.7.56-2026-12-20.md, documentacao/dod/0.7.56.md e documentacao/DIAGNOSTICO-RADAR-2026-12-23.md.

Tarefa: complementar a anamnese de 20/Dez, sem refazê-la. Só leitura e documento: não mude código, banco, nuvem nem site, e não publique.
A Produto trabalha em paralelo nas telas; não mexa em robo/ nem em paginas/.

1. Boas práticas de programa instalado no computador do cliente (on-premises, Windows, sem servidor nosso). Compare o RADAR com o método
   metodo-projeto-solverone (0.8 ou mais novo), adaptado: o que vale, o que não se aplica e por quê, e o que falta ao método para esse tipo
   de programa. Cubra: instalação e atualização, volta à versão anterior, cópia e restauração do banco, queda no meio da leitura,
   antivírus, uso por vários computadores, registro técnico para suporte, LGPD no computador do cliente e testes no Windows.
   Consulte documentação oficial (SQLite, Python, Microsoft) e cite a fonte.
2. Código: o que revisar no que mudou na 0.7.56, onde há regra repetida ou arquivo grande demais (app.py, radar.py, radar_modelo.html) e a
   ordem mais segura de separar, uma fatia por vez. Diga também o que NÃO vale a pena mexer.
3. Volume real de São Paulo: em 23/Dez, TRT2 e TRT15 em 7 dias deram 207.848 publicações e 16.081 processos novos. O CNJ completa até 600
   por leitura (e até 240 s), cerca de 27 leituras para dar conta. Proponha como a fila anda sem segurar a tela nem abusar do CNJ, e se a
   leitura deve terminar para a pessoa antes dessa etapa.
4. Desenho da gravação (WAL, lotes, cópia por backup(), totais só dos dias lidos), com os três limites que a Produto registrou em 21/Dez no
   quadro. Se o dono aprovar a pergunta 74, essa versão passa a ser a 0.7.58.
5. Base histórica dos 24 TRTs (pergunta 75 do quadro; números no fim do diagnóstico de 23/Dez): compare cada escritório baixar cerca de
   6.000 Diários por ano com a SolverONE contar uma vez e entregar só os totais por dia e tribunal na atualização. Onde rodaria (tem de ser
   no Brasil), custo, conferência dos números e como não contar duas vezes. Só desenho; nenhuma integração nova sem o "pode" do dono.

Entregue documentacao/ANAMNESE-RADAR-COMPLEMENTO-2026-12-23.md: achados com arquivo e linha, medido separado de hipótese, e propostas
numeradas (como é hoje, proposta, ganho, risco, recomendação). O desenho da gravação vai em arquivo próprio. Atualize sua seção do quadro,
ponha as perguntas ao dono na lista única e envie só esses documentos. Resposta ao dono em até 10 linhas, em português simples.
