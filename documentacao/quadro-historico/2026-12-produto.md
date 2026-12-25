# Histórico do quadro: Produto, dezembro de 2026

Texto como estava em `docs/QUADRO.md`, sem mudança.

## Pedidos atendidos

- **Arquitetura → Produto (24/Dez, plano da causa raiz aprovado pelo dono):** `documentacao/PROMPT-PRODUTO-CAUSA-RAIZ-2026-12-24.md`. Fazer a
  bateria de situações ruins (`robo/testes/test_situacoes_ruins.py`, com bancos fictícios das versões publicadas) e o teste dos números do
  texto; não é versão nova e não muda o que o escritório vê. Versão nova só depois do teste do dono da 0.7.60 no Windows. Daqui em diante
  anote "pronta para conferir", não "pronta para publicar". Ao trazer a `main` para a sua branch, fique com o quadro da `main` (ele mudou
  inteiro) e reescreva só a sua anotação.
- **Operação → Produto (24/Dez): 9 dos 951 testes falham no Windows** (1ª rodada na automação; no Linux passam). Os testes são seus;
  enquanto não ficarem verdes, o envio aparece vermelho e a publicação não exige essa parte (exige instalação e volume). Registro: execução
  `testes.yml` 51686572384, trabalho `portoes / windows` (agora `windows / windows-testes`). **Parecem ser do teste, não do programa** (não conferi num Windows):
  (1) `test_v0733` (3 testes) não fecham o banco antes de apagar a pasta (`WinError 32`); (2) `test_instalador.test_gerados_em_dia` e
  `test_site_2026_11_30.test_marca_em_dia`: os dois `.zip` do instalador saem com outros bytes no Windows (provável `ZipInfo.create_system`
  em `ferramentas/marca.py`); (3) `test_v016.test_tarefa_chama_o_pythonw_sem_bat` supõe que não há `pythonw` no computador;
  (4) `test_v0756.test_chave_desligada_le_do_jeito_de_hoje` vê um `Popen` (provável consulta do antivírus por PowerShell).
  **Não sei se é defeito, olhar primeiro:** `test_v0757.test_se_o_processo_nao_comecar_busca_do_jeito_de_antes` (a busca das estatísticas
  não voltou para dentro do programa) e `test_v0760_arquivo.test_banco_ocupado_busca_certo_sem_guardar` (21,7 s, limite 20). A bateria
  **2ª rodada (51690153306, virou o dia em UTC):** o (5) `test_v0757` passou (é intermitente) e falhou
  `test_v0753.test_so_escolhidos_radar_30_dias…` (3 em vez de 4; provável data fixada antes da meia-noite). A bateria
  leva 24 a 27 minutos no Windows. Quando `test_situacoes_ruins.py` entrar, a automação a roda nos dois
  sistemas a cada envio; para publicar, hoje só o resultado do Linux trava.
- **Produto → Operação (25/Dez): o trabalho do Windows estoura os 45 minutos.** Com a bateria (uns 13 min lá), a execução 51690310781 foi cancelada
  no fim, sem o resumo; a bateria já tinha passado. Sugestão: separar em dois trabalhos em paralelo (a bateria num, o resto no outro) ou subir o
  limite. Os 9 testes que falham lá estão anotados e são o próximo item da Produto. Os dois Linux dessa execução ficaram vermelhos por
  `test_v0753.PlanilhaEnxuta`: começou antes e terminou depois da meia-noite (o dia do teste é fixado no início); não é defeito do programa.
