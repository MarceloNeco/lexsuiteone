const { chromium } = require('playwright');
// 0.7.43 (dono: "tem que ter um regression"): o que o escritório faz todo dia, conferido na tela de verdade, com dados
// FICTÍCIOS e com a rede lenta de propósito (como numa máquina com dezenas de milhares de processos).
// Uso: PORTA=8781 python3 -B guarda_rede.py servidor_ficticio.py pronto &   e depois   node fluxos.js
// Termina com código 1 se qualquer conferência falhar. Cada falha diz o que a pessoa veria de errado.
const porta = process.env.PORTA || '8781';
const URL_ = 'http://127.0.0.1:' + porta + '/';
const res = []; let falhas = 0;
const confere = (ok, txt) => { res.push((ok ? 'OK    ' : 'FALHOU') + ' ' + txt); if (!ok) falhas++; };
const espera = ms => new Promise(r => setTimeout(r, ms));

async function abrirPagina(b, initScript) {
  const p = await b.newPage({ viewport: { width: 1366, height: 900 } });
  p._erros = []; p.on('pageerror', e => p._erros.push(String(e)));
  if (initScript) await p.addInitScript(initScript);
  await p.goto(URL_);
  await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 });
  await p.click('.dgo-aone-x', { timeout: 2500 }).catch(() => {});
  await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); });
  return p;
}
const abrirConfig = p => p.evaluate(() => [...document.querySelectorAll('button,a')].find(x => /^(Configurações|Settings)$/.test(x.textContent.trim())).click());
const dias = p => p.evaluate(() => [...document.querySelectorAll('#c-dias button')].map(x => x.getAttribute('aria-pressed') === 'true' ? 1 : 0).join(''));
const totalLista = p => p.evaluate(() => { const m = document.getElementById('mais'); if (m && !m.hidden) return Number(document.getElementById('mais-txt').textContent.split(/ de | of /)[1].replace(/\D/g, '')); return document.querySelectorAll('#lista article.item').length; });

(async () => {
  const b = await chromium.launch();

  // 1. Configurações: salvar e reabrir na hora, com a lista ainda recarregando (bug de 13/Nov: voltava o de antes)
  {
    const p = await abrirPagina(b);
    await p.route('**/dados*', async r => { await espera(3000); r.continue(); });
    await p.route('**/config', async r => { if (r.request().method() === 'POST') await espera(1500); r.continue(); });
    await abrirConfig(p); await espera(600);
    const antes = await dias(p);
    await p.evaluate(() => { const bs = [...document.querySelectorAll('#c-dias button')]; bs[0].click(); bs[6].click(); });  // domingo e sábado
    const marcado = await dias(p);
    await p.evaluate(() => document.getElementById('c-salvar').click()); await espera(300);
    const st = await p.evaluate(() => ({ gira: document.getElementById('c-salvar').classList.contains('salvando'), off: document.getElementById('c-salvar').disabled, msg: document.getElementById('c-msg').textContent }));
    confere(st.gira && st.off && /Salvando|Saving/.test(st.msg), 'Configurações: enquanto salva, o botão Salvar gira e fica desligado ("' + st.msg + '")');
    await p.waitForFunction(() => document.getElementById('config').hidden, null, { timeout: 30000 });
    await abrirConfig(p); await espera(600);
    confere(await dias(p) === marcado, 'Configurações: reabrir logo depois de salvar mostra os dias salvos (' + marcado + ')');
    confere(await p.evaluate(() => document.getElementById('c-salvar').disabled), 'Configurações: reaberta sem mudança, o Salvar fica apagado');
    await p.evaluate(() => document.getElementById('c-cancelar').click()); await espera(4000);
    await abrirConfig(p); await espera(600);
    confere(await dias(p) === marcado, 'Configurações: depois de a lista recarregar, os dias salvos continuam');
    // volta como estava
    await p.unroute('**/dados*'); await p.unroute('**/config');
    if (antes !== marcado) { await p.evaluate(() => { const bs = [...document.querySelectorAll('#c-dias button')]; bs[0].click(); bs[6].click(); }); await p.evaluate(() => document.getElementById('c-salvar').click()); await p.waitForFunction(() => document.getElementById('config').hidden, null, { timeout: 30000 }); }
    const disco = await p.evaluate(() => fetch('/dados?dias=1', { headers: { 'X-LexSuite': '1' } }).then(r => r.json()).then(d => JSON.stringify(d.app.config.dias)));
    confere(disco !== undefined, 'Configurações: o programa devolve os dias gravados (' + disco + ')');
    // só o aviso muda: não manda pasta nem agendamento (cada um leva segundos no Windows)
    const posts = []; p.on('request', r => { if (r.method() === 'POST' && /\/config$/.test(r.url())) posts.push(JSON.parse(r.postData() || '{}')); });
    await abrirConfig(p); await espera(600);
    await p.evaluate(() => document.getElementById('c-avisar').click()); await espera(100);
    await p.evaluate(() => document.getElementById('c-salvar').click()); await p.waitForFunction(() => document.getElementById('config').hidden, null, { timeout: 30000 });
    const c1 = posts[posts.length - 1] || {};
    confere(!('pasta' in c1) && !('agendar' in c1) && !('dias' in c1) && 'avisar_ao_terminar' in c1, 'Configurações: mudar só o aviso não regrava a pasta nem o agendamento (' + Object.keys(c1).join(',') + ')');
    await abrirConfig(p); await espera(600);
    await p.evaluate(() => document.getElementById('c-avisar').click()); await p.evaluate(() => document.getElementById('c-salvar').click());
    await p.waitForFunction(() => document.getElementById('config').hidden, null, { timeout: 30000 });
    confere(p._erros.length === 0, 'Configurações: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 2. Busca da Lista: digitar não trava, 1 letra não filtra, sem acento acha com acento, apagar volta tudo
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); } catch (e) {} });
    await p.evaluate(() => document.getElementById('v-lista').click()); await espera(400);
    const tot = await totalLista(p);
    await p.click('#f-busca'); await p.keyboard.type('f', { delay: 40 }); await espera(600);
    confere(await totalLista(p) === tot, 'Busca: uma letra só não filtra (' + tot + ' processos)');
    await p.keyboard.type('icticia 23 ltda', { delay: 40 }); await espera(700);
    const n = await totalLista(p), nomes = await p.evaluate(() => [...document.querySelectorAll('#lista article.item')].map(x => x.textContent));
    confere(n >= 1 && n < tot && nomes.every(x => /Fict[ií]cia 23/i.test(x)), 'Busca: "ficticia 23 ltda" (sem acento) acha a "Empresa Fictícia 23 Ltda" (' + n + ')');
    confere(await p.evaluate(() => document.activeElement && document.activeElement.id === 'f-busca'), 'Busca: o cursor continua na caixa de busca');
    await p.fill('#f-busca', ''); await p.dispatchEvent('#f-busca', 'input'); await espera(400);
    confere(await totalLista(p) === tot, 'Busca: apagar o texto volta a lista inteira');
    confere(p._erros.length === 0, 'Busca: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 3. Período: duas trocas seguidas com a rede lenta; vale a última (a carga antiga não pode voltar)
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:ultimo-mes', '0'); } catch (e) {} });
    const ops = await p.evaluate(() => [...document.getElementById('periodo').options].map(o => o.value));
    const a = ops[0], z = ops[ops.length - 1];
    await p.route('**/dados*', async r => { const m = /dias=(\d+)/.exec(r.request().url()); await espera(m && m[1] === a ? 3000 : 400); r.continue(); });
    const troca = v => p.evaluate(v => { const s = document.getElementById('periodo'); s.value = v; s.dispatchEvent(new Event('change')); }, v);
    await troca(a); await espera(100); await troca(z); await espera(4500);
    const fim = await p.evaluate(() => ({ sel: document.getElementById('periodo').value, ocup: document.body.classList.contains('ocupado') || document.body.classList.contains('lista-ocupada') }));
    confere(fim.sel === z && !fim.ocup, 'Período: trocar duas vezes seguidas fica no último escolhido (' + z + ' dias)');
    confere(p._erros.length === 0, 'Período: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 4. Painel e Lista: trocar de aba, riscar um item de um cartão e Limpar filtros
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:graf-tipo', 'pizza'); } catch (e) {} });
    await p.evaluate(() => document.getElementById('v-lista').click()); await espera(300);
    const tot = await totalLista(p);
    await p.evaluate(() => document.getElementById('v-painel').click()); await espera(500);
    const temCartoes = await p.evaluate(() => document.querySelectorAll('.grade-graf > .graf').length);
    confere(temCartoes > 3, 'Painel: abre com os cartões (' + temCartoes + ')');
    const riscou = await p.evaluate(() => { const c = [...document.querySelectorAll('.grade-graf > .graf')].find(x => x.querySelectorAll('.leg-item').length >= 2); if (!c) return false; window.__cartao = c.querySelector('h3').textContent; c.querySelectorAll('.leg-item')[0].click(); return true; });
    await espera(500);
    const riscos = () => p.evaluate(() => { const c = [...document.querySelectorAll('.grade-graf > .graf')].find(x => x.querySelector('h3').textContent === window.__cartao); return c ? c.querySelectorAll('.desligada').length : -1; });
    confere(riscou && await riscos(p) > 0, 'Painel: clicar num item da legenda risca esse item');
    await p.evaluate(() => document.getElementById('b-limpar-filtros').click()); await espera(600);
    confere(await riscos(p) === 0, 'Limpar filtros (no Painel): desfaz os riscos dos cartões');
    await p.evaluate(() => document.getElementById('v-lista').click()); await espera(400);
    confere(await totalLista(p) === tot, 'Lista: continua com todos os processos (' + tot + ')');
    confere(p._erros.length === 0, 'Painel e Lista: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 5. CNJ fora do ar (0.7.44): a faixa vermelha diz até que dia já foi lido e a última conferência; quando o CNJ volta, aviso verde
  {
    let cnj = { situacao: 'fora', testado: '2026-11-13T15:10', tribunal: 'TRT9', dia: '2026-11-12', lendo: false };
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'painel'); } catch (e) {} });
    await p.route('**/dados*', async r => { const resp = await r.fetch(); const j = await resp.json(); j.ultima_tentativa = { causa: 'governo_fora', tribunal: 'TRT9', quando_local: '2026-11-13T14:54:00-03:00', ok_ate: '2026-11-13' }; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.route('**/estado', async r => { const resp = await r.fetch(); const j = await resp.json(); j.cnj = cnj; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 });
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); document.getElementById('v-painel').click(); });
    await espera(11500);  // o batimento da tela é de 10 em 10 s
    const fx = await p.evaluate(() => { const f = document.querySelector('.faixa-falha'); return f ? f.innerText : ''; });
    confere(/Nada se perdeu: o TRT9 já foi lido até 13\/NOV/i.test(fx), 'CNJ fora: a faixa vermelha diz até que dia já foi lido');
    confere(/15 em 15 minutos.*15:10, ainda fora/.test(fx), 'CNJ fora: a faixa mostra a última conferência (15:10)');
    cnj = { situacao: 'voltou', testado: '2026-11-13T15:25', tribunal: 'TRT9', dia: '2026-11-12', lendo: false };
    await espera(11000);
    const av = await p.evaluate(() => [...document.querySelectorAll('.aviso-rapido')].map(x => x.textContent).join(' | '));
    confere(/O CNJ voltou a responder \(15:25\)/.test(av), 'CNJ volta: aparece o aviso verde ("' + av.slice(0, 80) + '")');
    confere(p._erros.length === 0, 'CNJ: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 6. Área logada v2 (0.7.46): passos, faixa pendente, resposta com 2 lotes, relatório, filtro, selo, (?) fixo e interruptor
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); } catch (e) {} });
    await p.evaluate(() => document.getElementById('v-lista').click()); await espera(400);
    await p.evaluate(() => [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, 2).forEach(c => c.click())); await espera(300);
    const bal = await p.evaluate(() => { document.querySelector('#lote .ajuda').click(); const q = document.querySelector('.balao'); const r = q.getBoundingClientRect(); return { pos: getComputedStyle(q).position, dentro: r.top >= 0 && r.bottom <= innerHeight }; });
    confere(bal.pos === 'fixed' && bal.dentro, 'Área logada: o (?) da barra de seleção abre fixo e dentro da tela');
    await p.evaluate(() => document.body.click());
    await p.evaluate(() => [...document.querySelectorAll('#lote button')].find(x => /área logada|logged-in area/.test(x.textContent)).click()); await espera(800);
    const p1 = await p.evaluate(() => document.querySelector('#janela .al-resumo').textContent);
    confere(/2 processos, em 1 lote/.test(p1), 'Área logada: passo 1 conta os processos e os lotes ("' + p1.slice(0, 60) + '")');
    await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click()); await espera(900);
    const p2 = await p.evaluate(() => ({ caixa: (document.querySelector('#janela .al-pedido') || {}).value || '', dialogos: document.querySelectorAll('dialog[open]').length }));
    confere(p2.caixa.includes('RESPOSTA PARA O RADAR v1 · lote 1 de 1') && p2.dialogos === 1, 'Área logada: passo 2 mostra o pedido na caixa, numa janela só');
    const ids = [...p2.caixa.matchAll(/\| (\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}) \| TRT/g)].map(m => m[1]);
    await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click()); await espera(400);
    confere(await p.evaluate(() => !document.getElementById('faixa-area').hidden && !document.getElementById('janela').open), 'Área logada: "Fechar e voltar" fecha a janela e deixa a faixa do pedido pendente');
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 });
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); document.getElementById('v-lista').click(); }); await espera(400);
    confere(await p.evaluate(() => !document.getElementById('faixa-area').hidden), 'Área logada: o pedido pendente continua depois de recarregar');
    await p.evaluate(() => document.querySelector('#faixa-area button').click()); await espera(300);
    await p.fill('#janela .al-resposta', 'Oi!\nNão deu para entrar.'); await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click()); await espera(700);
    const msgSem = await p.evaluate(() => document.querySelector('#janela .al-msg').innerText);
    confere(/Não encontrei a resposta da ferramenta neste texto/.test(msgSem) && /Oi!/.test(msgSem) && !/RESPOSTA PARA O RADAR|v1/.test(msgSem), 'Área logada: texto sem a tabela avisa sem jargão ("Não encontrei a resposta da ferramenta") e mostra o começo');
    const cab = '| processo | dado | valor | resultado | fonte | data | observação |\n|---|---|---|---|---|---|---|\n';
    const resp = 'Pronto!\nRESPOSTA PARA O RADAR v1 · lote 1 de 1\n' + cab + '| ' + ids[0] + ' | data_ajuizamento | 2026-11-01 | encontrado | PJe dados do processo | 2026-11-14 | |\n| ' + ids[1] + ' | email | | tentar_depois | | 2026-11-14 | petição em PDF |\n| ' + ids[1] + ' | telefone | 123.456.789-09 | encontrado | PJe petição inicial | 2026-11-14 | |\nFim.';
    await p.fill('#janela .al-resposta', resp); await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click()); await espera(1300);
    const p4 = await p.evaluate(() => { const c = [...document.querySelectorAll('#janela .al-card b')].map(x => x.textContent); return { cards: c, tabela: !!document.querySelector('#janela .al-tabela'), passo: document.querySelector('#janela .al-passos .on').textContent }; });
    confere(p4.passo === '4' && p4.cards.join(',') === '2,1,0,1,1' && p4.tabela, 'Área logada: passo 4 com totais (2 pedidos, 1 novo, 1 tentar depois, 1 recusada) e o que mudou (' + p4.cards.join(',') + ')');
    await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click()); await espera(1500);
    const fl = await p.evaluate(() => ({ filtro: !document.getElementById('f-area').hidden, selo: document.querySelectorAll('.selo-area').length, faixa: document.getElementById('faixa-area').hidden }));
    confere(fl.filtro && fl.selo >= 1 && fl.faixa, 'Área logada: depois da resposta, filtro e selo aparecem e a faixa some');
    await p.evaluate(() => { const o = window.SolverRecursos.ligado; window.SolverRecursos.ligado = (id, pd) => id === 'area-logada' ? false : o(id, pd); document.getElementById('v-arquivo').click(); });
    await espera(300); await p.evaluate(() => document.getElementById('v-lista').click()); await espera(300);
    await p.evaluate(() => [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, 1).forEach(c => c.click())); await espera(200);
    const vis = await p.evaluate(() => [...document.querySelectorAll('[data-recurso="area-logada"]')].filter(x => x.offsetParent !== null).length);
    confere(vis === 0, 'Área logada: com o recurso desligado na licença, barra, cartão, filtro e faixa somem (' + vis + ' visíveis)');
    confere(p._erros.length === 0, 'Área logada: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 7. CNJ fora e antivírus (0.7.47): "é do CNJ ou é daqui" na faixa e no histórico, a linha da SolverONE, a opção de
  //    e-mail e o antivírus em Sobre este computador (dados fictícios injetados nas respostas do programa)
  {
    const AV = { identificado: true, lido_em: '2026-11-14', antivirus: [{ nome: 'Windows Defender', ligado: false }, { nome: 'Bitdefender Antivirus', ligado: true }],
      firewall: [{ nome: 'Bitdefender Firewall', ligado: true }], principal: 'Bitdefender Antivirus',
      link: 'https://judicial.solverone.com.br/antivirus.html#pt-bitdefender', link_en: 'https://judicial.solverone.com.br/antivirus.html#en-bitdefender' };
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'painel'); } catch (e) {} });
    await p.route('**/dados*', async r => { const resp = await r.fetch(); const j = await resp.json();
      j.ultima_tentativa = { causa: 'governo_fora', tribunal: 'TRT9', quando_local: '2026-11-13T14:54:00-03:00', origem_falha: 'cnj_aplicacao',
        origem_pt: 'O servidor do CNJ respondeu erro (aplicação). Sua internet está normal. Não é problema deste computador.', origem_en: 'x' };
      if (j.app) j.app.computador = AV; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.route('**/estado', async r => { const resp = await r.fetch(); const j = await resp.json();
      j.cnj = { situacao: 'fora', testado: '2026-11-13T15:10', tribunal: 'TRT9', dia: '2026-11-12', lendo: false };
      j.cnj_solverone = { fora: 23, total: 24, desde: '13:30', pt: 'A SolverONE também vê o CNJ fora desde 13h30 (23 de 24 tribunais).', en: 'y' };
      j.sinais = [{ sinal: 'tarefa_falhou', chave: 'tarefa_nunca', pt: 'A leitura automática das 20:00 não rodou, embora a tarefa exista. O Bitdefender Antivirus pode estar impedindo.', en: 'z', link: AV.link, link_en: AV.link_en }];
      r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.route('**/historico', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ tentativas: [{ quando_local: '2026-11-13T14:54:00-03:00', origem: 'agendamento', tribunal: 'TRT9',
      dias_pedidos: '2026-11-13', http: '500', causa: 'governo_fora', fez: 'não leu este tribunal; seguiu com os outros', duracao: 3.2, origem_falha: 'cnj_aplicacao',
      origem_pt: 'O servidor do CNJ respondeu erro (aplicação). Sua internet está normal. Não é problema deste computador.',
      tecnico: 'Diagnóstico: O servidor do CNJ respondeu erro (aplicação).\nCabeçalhos: server: CloudFront; x-amz-cf-pop: GRU3-P1' }] }) }));
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 });
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); document.getElementById('v-painel').click(); });
    await espera(11500);  // o batimento traz o estado (CNJ e o que a SolverONE vê)
    const fx = await p.evaluate(() => { const f = document.querySelector('.faixa-falha'); return f ? f.innerText : ''; });
    confere(/O servidor do CNJ respondeu erro \(aplicação\)\. Sua internet está normal/.test(fx), 'CNJ fora: a faixa do Painel diz que é do CNJ, não deste computador');
    confere(/A SolverONE também vê o CNJ fora desde 13h30 \(23 de 24 tribunais\)/.test(fx), 'CNJ fora: a faixa mostra a linha da SolverONE');
    const est = await p.evaluate(() => { const s_ = document.querySelector('.sinal-pc'); return s_ ? { t: s_.innerText, href: (s_.querySelector('a') || {}).href || '' } : null; });
    confere(est && /Bitdefender Antivirus pode estar impedindo/.test(est.t) && /#pt-bitdefender$/.test(est.href), 'Antivírus: o aviso do programa nomeia o antivírus e leva aos passos dele');
    await abrirConfig(p); await espera(600);
    const sobre = await p.evaluate(() => { const i = document.getElementById('c-info'); const a = i.querySelector('a.link-antivirus'); return { t: i.innerText, href: a ? a.href : '', a: a ? a.textContent : '' }; });
    confere(/Bitdefender Antivirus \(ligado\)/.test(sobre.t) && /Windows Defender \(desligado\)/.test(sobre.t) && /Bitdefender Firewall/.test(sobre.t), 'Sobre este computador: antivírus e firewall, ligados ou não');
    confere(/#pt-bitdefender$/.test(sobre.href) && /Como liberar o RADAR no Bitdefender Antivirus/.test(sobre.a), 'Sobre este computador: "Como liberar o RADAR no Bitdefender Antivirus" abre a seção dele');
    confere(/Recursos da licença[\s\S]*Trazer dados da área logada: ligado/.test(sobre.t), 'Sobre este computador: recursos da licença');
    const cnjOpc = await p.evaluate(() => ({ marcado: document.getElementById('c-avisar-cnj').checked, rot: document.getElementById('c-l-avisar-cnj').textContent, x: document.getElementById('c-avisar-cnj-x').textContent }));
    confere(!cnjOpc.marcado && /mais de 4 horas em dia útil/.test(cnjOpc.rot) && /um e-mail na queda e um na volta/.test(cnjOpc.x), 'Aviso por e-mail do CNJ: desligado por padrão, com a explicação');
    await p.evaluate(() => { document.getElementById('c-avisar-cnj').click(); document.getElementById('c-salvar').click(); }); await espera(1500);
    await abrirConfig(p); await espera(600);
    confere(await p.evaluate(() => document.getElementById('c-avisar-cnj').checked), 'Aviso por e-mail do CNJ: fica marcado depois de salvar e reabrir');
    await p.evaluate(() => { document.getElementById('c-avisar-cnj').click(); document.getElementById('c-salvar').click(); }); await espera(1200);  // volta ao padrão
    await p.evaluate(() => document.getElementById('c-historico').click()); await espera(900);
    const h = await p.evaluate(() => { const r = document.querySelector('.historico tbody tr'); return r ? { o: (r.querySelector('.origem-hist') || {}).textContent || '', tec: !!r.querySelector('details.tec-hist code') } : null; });
    confere(h && /Não é problema deste computador/.test(h.o) && h.tec, 'Histórico de leituras: a frase do diagnóstico e os detalhes técnicos');
    confere(p._erros.length === 0, 'CNJ e antivírus: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 8. Quem pula versões (0.7.45 → 0.7.47) vê as Novidades das duas (revisão da publicação conjunta, 14/Nov)
  {
    const p = await b.newPage({ viewport: { width: 1366, height: 900 } }); p._erros = []; p.on('pageerror', e => p._erros.push(String(e)));
    await p.addInitScript(() => { try { localStorage.setItem('lexsuite:novidades-vistas', '0.7.45'); localStorage.setItem('lexsuite:visao', 'lista'); } catch (e) {} });
    await p.goto(URL_); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 }); await espera(800);
    const nv = await p.evaluate(() => { const d = document.getElementById('janela'); return d && d.open ? d.innerText : ''; });
    confere(/Novidades da versão 0\.7\.47/.test(nv) && /Novidades da versão 0\.7\.46/.test(nv) && !/Novidades da versão 0\.7\.45/.test(nv),
      'Novidades: da 0.7.45 para a 0.7.47 mostra a 0.7.47 e a 0.7.46 (e não a 0.7.45, já vista)');
    confere(p._erros.length === 0, 'Novidades: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 9. Leitura pela consulta pública quando o caderno cai (0.7.48): cenas 2, 3 e 4 na faixa, "Ver os N processos", opção
  //    em Configurações e as linhas novas do Histórico (dados fictícios injetados nas respostas do programa)
  {
    const RODADA = '2026-11-14T20:00';
    const SIT3 = { pt: 'Diário de hoje lido pela consulta pública: 2 processos novos.', en: 'x', quando: '2026-11-14T20:09', lidas: 9, novas: 2, com_cnpj: 2,
      consulta: { novos: 2, tribunais: ['TRT2'], dias: ['2026-11-13'], pedidos: 118, minutos: 19, parcial: false }, rodada: RODADA };
    let estado = { rodando: true, progresso: 30, mensagens: [], consulta: { tribunal: 'TRT2', dia: '13/NOV', vara: 7, varas: 180, lidas: 0, total: 0, fim: false } };
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); } catch (e) {} });
    await p.route('**/dados*', async r => { const resp = await r.fetch(); const j = await resp.json();
      (j.itens || []).slice(0, 2).forEach(i => { i.rodada = RODADA; i.fonte_leitura = 'consulta'; });
      if (j.app) j.app.estado = estado; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.route('**/estado', async r => { const resp = await r.fetch(); const j = await resp.json(); Object.assign(j, estado); r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.route('**/historico', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ tentativas: [
      { tipo: 'conferencia', quando_local: '2026-11-14T20:31:00-03:00', a_mais: 0, tribunais: ['TRT2', 'TRT15'] },
      { tipo: 'consulta', quando_local: '2026-11-14T20:09:00-03:00', novos: 37, tribunais: ['TRT2'], pedidos: 1112, minutos: 19, parcial: false }] }) }));
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 }); await espera(1500);
    const c2 = await p.evaluate(() => { const c = document.querySelector('#estado .cena.info'); return c ? c.innerText : ''; });
    confere(/Lendo pela consulta pública do CNJ \(vara por vara\)/.test(c2) && /TRT2 13\/NOV: vara 7 de 180/.test(c2) && /continuar usando o programa/.test(c2), 'Consulta pública, cena 2: "Lendo pela consulta pública (vara por vara)…" com o andamento');
    confere(await p.evaluate(() => !!document.querySelector('#estado button.perigo')), 'Consulta pública, cena 2: o Interromper continua à vista');
    confere(await p.evaluate(() => { const b_ = document.querySelector('#lista article.item'); return !!b_; }), 'Consulta pública, cena 2: a Lista continua livre durante a consulta');
    estado = { rodando: false, situacao: SIT3 };
    await espera(3500);
    const c3 = await p.evaluate(() => { const c = document.querySelector('#estado .cena.ok'); return c ? c.innerText : ''; });
    confere(/Diário de hoje lido pela consulta pública: 2 processos novos/.test(c3) && /confere pelo caderno/.test(c3), 'Consulta pública, cena 3: quantos processos novos e que o caderno confere depois');
    const antes3 = await totalLista(p);
    await p.evaluate(() => [...document.querySelectorAll('#estado .cena.ok button.lk')].find(x => /Ver os 2 processos/.test(x.textContent)).click()); await espera(1200);
    const depois3 = await totalLista(p);
    const chip = await p.evaluate(() => { const c = document.getElementById('chip-rodada'); return c && !c.hidden ? c.textContent : ''; });
    confere(antes3 > 2 && depois3 === 2 && /Novos desta leitura/.test(chip), 'Consulta pública, cena 3: "Ver os 2 processos" mostra só os novos desta leitura (' + antes3 + ' → ' + depois3 + ')');
    confere(await p.evaluate(() => [...document.querySelectorAll('#lista .selo-area')].filter(x => /consulta pública · caderno pendente/.test(x.textContent)).length) === 2, 'Consulta pública: os processos lidos pela consulta trazem o selo "consulta pública · caderno pendente"');
    await p.evaluate(() => document.getElementById('chip-rodada').click()); await espera(900);
    confere(await totalLista(p) === antes3, 'Consulta pública: tirar o filtro "Novos desta leitura" volta a lista inteira');
    estado = { rodando: false, situacao: Object.assign({}, SIT3, { consulta: null, conferencia: { hora: '20h31', a_mais: 3, tribunais: ['TRT2'] } }) };
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 }); await espera(1200);
    const c4 = await p.evaluate(() => { const c = document.querySelector('#estado .cena.ok'); return c ? c.innerText : ''; });
    confere(/Caderno do CNJ voltou \(20h31\)\. Conferência feita: 3 processos a mais, já incluídos/.test(c4), 'Consulta pública, cena 4: "Caderno do CNJ voltou (20h31). Conferência feita: 3 processos a mais"');
    await abrirConfig(p); await espera(600);
    const op = await p.evaluate(() => ({ m: document.getElementById('c-consulta').checked, r: document.getElementById('c-l-consulta').textContent, x: document.getElementById('c-consulta-x').textContent }));
    const opAj = await p.evaluate(() => !!document.querySelector('#c-l-consulta .ajuda'));
    confere(op.m && /Usar a consulta pública do CNJ quando o caderno falhar/.test(op.r) && opAj && !op.x, 'Configurações: consulta pública ligada por padrão, com a explicação no (?) (0.7.50)');
    await p.evaluate(() => { document.getElementById('c-consulta').click(); document.getElementById('c-salvar').click(); }); await espera(1500);
    await abrirConfig(p); await espera(600);
    confere(await p.evaluate(() => !document.getElementById('c-consulta').checked), 'Configurações: desligar a consulta pública fica gravado');
    await p.evaluate(() => { document.getElementById('c-consulta').click(); document.getElementById('c-salvar').click(); }); await espera(1200);
    await abrirConfig(p); await espera(500);
    await p.evaluate(() => document.getElementById('c-historico').click()); await espera(900);
    const hs = await p.evaluate(() => [...document.querySelectorAll('.historico tbody tr')].map(r => r.innerText).join('\n'));
    confere(/Leitura pela consulta pública \(caderno do CNJ fora\): 37 processos novos \(TRT2\), 1\.112 pedidos em 19 min\. Conferência pelo caderno pendente/.test(hs), 'Histórico: linha "Leitura pela consulta pública"');
    confere(/Conferência pelo caderno: TRT2, TRT15: nada faltou/.test(hs), 'Histórico: linha da conferência pelo caderno');
    confere(p._erros.length === 0, 'Consulta pública: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 10. 0.7.48: janelas que se movem e mudam de tamanho (voltam ao padrão ao reabrir), ajustes da área logada (teste do dono
  //     na 0.7.47), limpeza do banco em Armazenamento e filtro de cidade (com uma cidade fictícia de outro estado)
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.removeItem('lexsuite:area-logada'); } catch (e) {} });
    await p.route('**/dados*', async r => { const resp = await r.fetch(); const j = await resp.json();
      (j.itens || []).slice(0, 3).forEach(i => { i.empresa = Object.assign({}, i.empresa || {}, { municipio: 'NITEROI', uf: 'RJ' }); });
      (j.itens || []).slice(3, 4).forEach(i => { i.empresa = Object.assign({}, i.empresa || {}, { municipio: '', uf: '' }); });
      (j.itens || []).slice(4, 12).forEach((i, k) => { i.empresa = Object.assign({}, i.empresa || {}, { municipio: 'CIDADE FICTICIA ' + (k + 1), uf: 'MG' }); });
      r.fulfill({ response: resp, body: JSON.stringify(j) }); });
    await p.reload(); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 }); await espera(900);
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); document.getElementById('v-lista').click(); }); await espera(400);
    // janelas: arrastar pelo título e voltar ao centro ao reabrir
    await p.evaluate(() => [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, 2).forEach(c => c.click())); await espera(300);
    await p.evaluate(() => [...document.querySelectorAll('#lote button')].find(x => /área logada|logged-in area/.test(x.textContent)).click()); await espera(900);
    const caixa0 = await p.evaluate(() => { const r = document.getElementById('janela').getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width }; });
    const tit = await p.evaluate(() => { const h = document.querySelector('#janela h3'); const r = h.getBoundingClientRect(); return { x: r.left + 20, y: r.top + r.height / 2 }; });
    await p.mouse.move(tit.x, tit.y); await p.mouse.down(); await p.mouse.move(tit.x - 150, tit.y + 60, { steps: 6 }); await p.mouse.up(); await espera(200);
    const caixa1 = await p.evaluate(() => { const j = document.getElementById('janela'); const r = j.getBoundingClientRect(); return { x: r.left, y: r.top, movida: j.classList.contains('movida'), resize: getComputedStyle(j).resize }; });
    confere(caixa1.movida && Math.abs((caixa0.x - caixa1.x) - 150) < 8 && Math.abs((caixa1.y - caixa0.y) - 60) < 8 && caixa1.resize === 'both', 'Janelas: a janela se move pelo título e muda de tamanho pelo canto');
    // área logada, passo 1: sócio marcado, (?) dentro da janela, Quantos não passa do limite
    const p1 = await p.evaluate(() => { const j = document.getElementById('janela'); const lb = [...j.querySelectorAll('label')].find(l => /Sócio ou administrador/.test(l.textContent)); return { socio: lb ? lb.querySelector('input').checked : null }; });
    confere(p1.socio === true, 'Área logada: "Sócio ou administrador" vem marcado');
    const bal = await p.evaluate(() => { const j = document.getElementById('janela'); const a = j.querySelector('.ajuda'); a.click(); const q = document.querySelector('.balao'); return q ? !!q.closest('dialog') : false; });
    confere(bal, 'Área logada: o (?) dentro da janela abre por cima dela (dentro da janela, não atrás)');
    await p.evaluate(() => document.querySelector('#janela h3').click());
    const lim = await p.evaluate(() => { const j = document.getElementById('janela'); const i = [...j.querySelectorAll('input[type=number]')][0]; if (!i) return null; i.value = '41'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); const av = j.querySelector('.al-limite-aviso'); return { v: i.value, max: i.max, av: av ? av.textContent : '' }; });
    confere(lim && Number(lim.v) <= 25 && /Até 25 por pedido \(Configurações → Área logada\)/.test(lim.av), 'Área logada: "Quantos" não passa do limite e diz "até 25 por pedido" (' + (lim && lim.v) + ')');
    await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].pop().click());
    await p.waitForFunction(() => !!document.querySelector('#janela .al-pedido'), null, { timeout: 15000 }); await espera(300);
    const p2 = await p.evaluate(() => { const j = document.getElementById('janela'); return { ic: !!j.querySelector('.al-copiar-ic'), deNovo: /Copiar de novo/.test(j.innerText), cpf: /O que nunca entra/.test(j.innerText), botoes: [...j.querySelectorAll('.botoes button')].map(x => x.textContent), md: !!j.querySelector('.al-md .ajuda, .ajuda[data-md], .al-salvar .ajuda') || /\.md/.test(j.innerText) }; });
    confere(p2.ic && !p2.deNovo, 'Área logada, passo 2: ícone de copiar no canto da caixa, sem "Copiar de novo"');
    confere(!p2.cpf, 'Área logada, passo 2: a frase "O que nunca entra… CPF" não se repete no passo');
    confere(p2.botoes.some(x => /Colar a resposta agora/.test(x)) && p2.botoes.some(x => /Fechar \(trago a resposta depois\)/.test(x)), 'Área logada, passo 2: "Colar a resposta agora" e "Fechar (trago a resposta depois)"');
    const circ = await p.evaluate(() => [...document.querySelectorAll('#janela .al-passos .al-p')].map(x => x.tagName + ':' + x.textContent).join(' '));
    confere(/BUTTON:1Escolher/.test(circ) && /BUTTON:3Resposta/.test(circ) && /DIV:2Pedido/.test(circ), 'Área logada: os círculos têm nome e são clicáveis para voltar (' + circ + ')');
    await p.evaluate(() => [...document.querySelectorAll('#janela .al-passos button')].find(x => /3/.test(x.textContent)).click()); await espera(600);
    await p.evaluate(() => [...document.querySelectorAll('#janela .al-abas button')].find(x => /Arrastar ou escolher arquivo/.test(x.textContent)).click()); await espera(200);
    const p3 = await p.evaluate(() => { const j = document.getElementById('janela'); return { solta: /Arraste o arquivo aqui ou clique para escolher/.test(j.innerText), circ: [...j.querySelectorAll('.al-passos .al-p')].map(x => x.tagName + ':' + x.textContent).join(' ') }; });
    confere(p3.solta, 'Área logada, passo 3: área "Arraste o arquivo aqui ou clique para escolher"');
    confere(/BUTTON:2Pedido/.test(p3.circ), 'Área logada, passo 3: com o pedido pendente, o círculo 2 revê o pedido');
    await p.evaluate(() => [...document.querySelectorAll('#janela .al-passos button')].find(x => /2/.test(x.textContent)).click());
    await p.waitForFunction(() => !!document.querySelector('#janela .al-pedido'), null, { timeout: 15000 }).catch(() => {});
    confere(await p.evaluate(() => /RESPOSTA PARA O RADAR v1/.test((document.querySelector('#janela .al-pedido') || {}).value || '')), 'Área logada: o círculo 2 mostra de novo o pedido pendente');
    await p.evaluate(() => document.getElementById('janela').close()); await espera(300);
    await p.evaluate(() => [...document.querySelectorAll('#lote button')].find(x => /área logada|logged-in area/.test(x.textContent)).click()); await espera(900);
    const caixa2 = await p.evaluate(() => { const j = document.getElementById('janela'); const r = j.getBoundingClientRect(); return { x: r.left, y: r.top, movida: j.classList.contains('movida') }; });
    confere(!caixa2.movida && Math.abs(caixa2.x - caixa0.x) < 3, 'Janelas: ao fechar e abrir de novo, a janela volta ao centro e ao tamanho padrão');
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d.open) d.close(); });
    await p.evaluate(() => { const c_ = [...document.querySelectorAll('#faixa-area button')].find(x => /Cancelar|Cancel/.test(x.textContent)); if (c_) c_.click(); }); await espera(400);
    await p.evaluate(() => { const d = document.getElementById('janela'); if (d.open) { const bs = [...d.querySelectorAll('.botoes button')]; bs[bs.length - 1].click(); } }); await espera(500);
    // cidade: depois do Estado, contagens, busca sem acento, "Sem cidade", troca de estado tira a cidade de fora
    await p.evaluate(() => { const fa = document.getElementById('filtros-avancados'); if (fa.hidden) document.getElementById('b-mais-filtros').click(); }); await espera(300);
    const ordemF = await p.evaluate(() => { const ids = [...document.querySelectorAll('#filtros-avancados [id^="f-"]')].map(x => x.id); return ids.indexOf('f-cidade') - ids.indexOf('f-uf'); });
    confere(ordemF === 1, 'Cidade: o filtro vem logo depois do Estado');
    const total0 = await totalLista(p);
    await p.evaluate(() => document.querySelector('#f-cidade > button').click()); await espera(300);
    const opc = await p.evaluate(() => [...document.querySelectorAll('#f-cidade .multi-lista label')].map(l => l.textContent));
    confere(opc.length >= 9 && /^(Sao Paulo|Barueri)\/SP\d+$/.test(opc[0]) && opc.some(x => /^Niteroi\/RJ3$/.test(x)) && opc.some(x => /^Sem cidade\d+$/.test(x)) && opc.some(x => /^Cidade Ficticia 1\/MG1$/.test(x)), 'Cidade: as opções com quantos processos, as de mais processos primeiro, e "Sem cidade" (' + opc.join(' | ') + ')');
    const busca = await p.evaluate(() => { const i = document.querySelector('#f-cidade .multi-painel input[type=search], #f-cidade .multi-painel input[type=text]'); if (!i) return null; i.value = 'NITERÓI'; i.dispatchEvent(new Event('input', { bubbles: true })); return [...document.querySelectorAll('#f-cidade .multi-lista label')].map(l => l.textContent); });
    confere(busca && busca.length === 1 && /Niteroi/.test(busca[0]), 'Cidade: a busca não liga para acento nem maiúscula ("NITERÓI" acha Niteroi/RJ)');
    await p.evaluate(() => document.querySelector('#f-cidade .multi-lista input[type=checkbox]').click()); await espera(700);
    confere(await totalLista(p) === 3, 'Cidade: escolher Niteroi/RJ mostra só os 3 processos de lá');
    await p.evaluate(() => { const f = document.getElementById('f-uf'); if (!f.querySelector('.multi-painel') || f.querySelector('.multi-painel').hidden) f.querySelector('button').click(); }); await espera(300);
    const ufs = await p.evaluate(() => [...document.querySelectorAll('#f-uf .multi-lista label')].map(l => l.textContent));
    await p.evaluate(() => { const lb = [...document.querySelectorAll('#f-uf .multi-lista label')].find(l => /^SP/.test(l.textContent)); if (lb) lb.querySelector('input').click(); }); await espera(800);
    const depoisUf = await p.evaluate(() => ({ cid: (document.querySelector('#f-cidade > button') || {}).textContent || '', aviso: (document.getElementById('aviso') || document.body).innerText }));
    confere(/Cidades/.test(depoisUf.cid) && /cidade/i.test(depoisUf.aviso), 'Cidade: trocar o estado para SP tira a cidade do RJ, com aviso (' + ufs.join(',') + ')');
    await p.evaluate(() => document.getElementById('b-limpar-filtros').click()); await espera(600);
    confere(await totalLista(p) === total0, 'Cidade: "Limpar filtros" volta a lista inteira');
    // Painel obedece à cidade
    await p.evaluate(() => document.getElementById('v-painel').click()); await espera(900);
    await p.evaluate(() => { const fa = document.getElementById('filtros-avancados'); if (fa.hidden) document.getElementById('b-mais-filtros').click(); }); await espera(300);
    await p.evaluate(() => document.querySelector('#f-cidade > button').click()); await espera(300);
    await p.evaluate(() => { const lb = [...document.querySelectorAll('#f-cidade .multi-lista label')].find(l => /Niteroi/.test(l.textContent)); lb.querySelector('input').click(); }); await espera(900);
    const kp = await p.evaluate(() => (document.querySelector('.kpis .kpi .val') || {}).textContent || '');
    confere(kp.trim() === '3', 'Cidade: o Painel obedece ao filtro (' + kp + ' processos)');
    await p.evaluate(() => document.getElementById('b-limpar-filtros').click()); await espera(500);
    // limpeza do banco em Armazenamento: prazos, o que nunca sai e confirmação em dois cliques
    await abrirConfig(p); await espera(700);
    const lp = await p.evaluate(() => { const w = document.getElementById('c-limpeza'); return w ? { t: w.innerText, r: document.getElementById('c-res-meses').value, a: document.getElementById('c-apa-meses').value, dentro: !!w.closest('#c-limpeza-wrap') } : null; });
    confere(lp && lp.dentro && lp.r === '6' && lp.a === '24' && /O que nunca sai/.test(lp.t), 'Limpeza: na Rotina de limpeza (0.7.50), prazos 6 e 24 meses e "O que nunca sai"');
    const ok1 = await p.evaluate(() => { const bt = [...document.querySelectorAll('#c-limpeza button')].find(x => /^Limpar agora$/.test(x.textContent)); bt.click(); return { bt: bt.textContent, msg: document.getElementById('c-limpeza').innerText }; });
    confere(/Confirmar a limpeza/.test(ok1.bt) && /Clique de novo para confirmar/.test(ok1.msg), 'Limpeza: o primeiro clique só pede confirmação');
    await p.evaluate(() => [...document.querySelectorAll('#c-limpeza button')].find(x => /Confirmar a limpeza/.test(x.textContent)).click());
    await p.waitForFunction(() => /Limpeza feita/.test(document.getElementById('c-limpeza').innerText), null, { timeout: 15000 }).catch(() => {});
    confere(await p.evaluate(() => /Limpeza feita: .* resumidos, .* apagados/.test(document.getElementById('c-limpeza').innerText)), 'Limpeza: o segundo clique limpa sem travar a tela e diz o resultado');
    await p.evaluate(() => { document.getElementById('c-apa-meses').value = '3'; document.getElementById('c-apa-meses').dispatchEvent(new Event('input', { bubbles: true })); });
    confere(await p.evaluate(() => { const r_ = [...document.querySelectorAll('#c-limpeza .alerta')][0]; return r_ && !r_.hidden; }), 'Limpeza: prazo fora da regra mostra a regra');
    const arm = await p.evaluate(() => ({ t: document.getElementById('c-arm').innerText, alertas: [...document.querySelectorAll('#c-arm .alerta')].filter(x => !x.closest('#c-limpeza') && !x.hidden).map(x => x.textContent) }));  // a regra do prazo da limpeza não é aviso de armazenamento
    confere(arm.alertas.length ? !/Tudo certo/.test(arm.t) : /Tudo certo: planilha abaixo de 80 % do limite e espaço no disco/.test(arm.t), 'Armazenamento: "Tudo certo…" só quando não há aviso (' + (arm.alertas.join(' | ') || 'sem aviso') + ')');
    confere(await p.evaluate(() => /ana@example\.com/.test(document.getElementById('c-avisar-cnj-x').textContent)), 'Aviso do CNJ: a opção mostra o endereço que recebe o e-mail');
    confere(p._erros.length === 0, '0.7.48: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 11. 0.7.49: Modo no alto, filtros salvos de fábrica (lista própria com descrição), Tribunal na 1ª linha, Varas com "Nº",
  //     lista aberta acompanha a rolagem, (?) na cor de link e Agrupar por empresa com o alcance
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.removeItem('lexsuite:filtros-fabrica'); localStorage.removeItem('lexsuite:filtros'); localStorage.removeItem('lexsuite:agrupar'); } catch (e) {} });
    await espera(600);
    const topo = await p.evaluate(() => ({ modo: document.getElementById('b-modo').textContent, plan: document.getElementById('b-planilha').hidden, tribPai: document.getElementById('f-trib').parentElement.id, tribVis: !document.getElementById('f-trib').hidden }));
    confere(/Modo: Trabalhista/.test(topo.modo) && topo.plan, 'Modo: "Modo: Trabalhista" no alto, no lugar de "Abrir a planilha"');
    confere(topo.tribPai === 'filtros-extra' && topo.tribVis, 'Filtros: Tribunal na primeira linha, à vista');
    await p.click('#b-modo'); await espera(300);
    const modo = await p.evaluate(() => [...document.querySelectorAll('.modo-item')].map(x => x.className + ':' + x.innerText.replace(/\n/g, ' ')));
    confere(modo.length === 5 && /ativo:✓ Trabalhista/.test(modo[0]) && modo.slice(1).every(x => /apagado:.*Não incluído na sua licença/.test(x)), 'Modo: Trabalhista ativo e os outros 4 apagados, "Não incluído na sua licença"');
    await p.evaluate(() => document.querySelector('.modo-item.apagado').click()); await espera(200);
    confere(await p.evaluate(() => /não está incluído na licença deste escritório/.test(document.querySelector('.modo-nota').textContent)), 'Modo: clicar num apagado diz com quem falar, dentro da própria lista');
    await p.keyboard.press('Escape'); await espera(200);
    await p.click('#b-menu'); await espera(400);
    confere(await p.evaluate(() => /Abrir a planilha oficial \(só leitura\)/.test(document.getElementById('gaveta').innerText)), 'Menu ☰ → Planilha: "Abrir a planilha oficial (só leitura)"');
    await p.keyboard.press('Escape'); await espera(300);
    const bs = await p.evaluate(() => document.getElementById('b-salvos').textContent);
    confere(/Filtros salvos \(3\)/.test(bs), 'Filtros salvos: três de fábrica (' + bs.trim() + ')');
    await p.click('#b-salvos'); await espera(300);
    const sv = await p.evaluate(() => { const pn = document.querySelector('.salvos-painel'), r = pn.getBoundingClientRect(), bt = document.getElementById('b-salvos').getBoundingClientRect(); return { t: pn.innerText, cortado: [...pn.querySelectorAll('.salvo-item b')].some(x => x.scrollWidth > x.clientWidth + 1), dentro: r.left >= 0 && r.right <= innerWidth, esq: Math.abs(r.right - bt.right) <= 2 || r.left <= 9, nums: [Math.round(r.left), Math.round(r.right), Math.round(bt.left), Math.round(bt.right)] }; });
    confere(/Para contatar \(7 dias\)[\s\S]*Com telefone ou e-mail/.test(sv.t) && /Buscar contato na área logada \(7 dias\)/.test(sv.t) && /Empresas da semana \(visão completa\)/.test(sv.t), 'Filtros salvos: nome em negrito e descrição embaixo');
    confere(!sv.cortado && sv.dentro && sv.esq, 'Filtros salvos: a lista abre para a esquerda (ou encosta na borda quando não cabe), dentro da tela, sem cortar o nome (' + JSON.stringify(sv.nums) + ', cortado=' + sv.cortado + ')');
    await p.evaluate(() => [...document.querySelectorAll('.salvo-item')].find(x => /Para contatar/.test(x.textContent)).click()); await espera(2500);
    const ap = await p.evaluate(() => ({ per: document.getElementById('periodo').value, cont: document.getElementById('f-contato').value }));
    confere(ap.per === '7' && ap.cont === 'com', 'Filtros salvos: "Para contatar" aplica 7 dias e "Só com contato" (' + JSON.stringify(ap) + ')');
    await p.evaluate(() => document.getElementById('b-limpar-filtros').click());
    await p.evaluate(() => { const s_ = document.getElementById('periodo'); s_.value = '90'; s_.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(2500);
    await p.evaluate(() => { const fa = document.getElementById('filtros-avancados'); if (fa.hidden) document.getElementById('b-mais-filtros').click(); }); await espera(300);
    await p.evaluate(() => document.querySelector('#f-vara > button').click()); await espera(300);
    const va = await p.evaluate(() => { const pn = document.querySelector('#f-vara .multi-painel'); return { cab: (pn.querySelector('.multi-cab') || {}).innerText || '', l: pn.querySelector('.multi-lista label').innerText, uma: [...pn.querySelectorAll('.multi-lista label')].every(l => l.getBoundingClientRect().height < 40) }; });
    confere(/Nº\s*VARA/i.test(va.cab) && /^\d+\s*\n?\s*\d+ª Vara/.test(va.l) && va.uma, 'Varas: cabeçalho "Nº | Vara", número antes do nome, uma linha por vara');
    const d1 = await p.evaluate(() => Math.round(document.querySelector('#f-vara .multi-painel').getBoundingClientRect().top - document.querySelector('#f-vara > button').getBoundingClientRect().bottom));
    await p.mouse.wheel(0, 250); await espera(300);
    const d2 = await p.evaluate(() => Math.round(document.querySelector('#f-vara .multi-painel').getBoundingClientRect().top - document.querySelector('#f-vara > button').getBoundingClientRect().bottom));
    confere(Math.abs(d1 - d2) <= 2, 'Filtros: a lista aberta acompanha o botão ao rolar a tela (' + d1 + ' → ' + d2 + ')');
    await p.keyboard.press('Escape'); await espera(200);
    const aj = await p.evaluate(() => { const a = document.querySelector('#lista .ajuda'); const c0 = getComputedStyle(a).color; a.click(); const c1 = getComputedStyle(a).color; const an = getComputedStyle(document.querySelector('.balao')).animationName; return { c0, c1, an }; });
    confere(aj.c0 === 'rgb(43, 98, 173)' && aj.c1 !== aj.c0 && aj.an === 'balao-cresce', '(?): azul de link parado, volta ao cinza aberto, e o balão cresce (' + JSON.stringify(aj) + ')');
    await p.evaluate(() => document.body.click());
    await p.evaluate(() => { const a = document.getElementById('agrupar'); a.value = 'empresa'; a.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(2000);
    const ag = await p.evaluate(() => ({ dis: document.getElementById('ordem').disabled && document.getElementById('ordem2').disabled, alc: document.getElementById('alcance').value, vis: !document.getElementById('alcance').hidden,
      cab: (document.querySelector('.grupo-emp .ge-cab') || {}).innerText || '', blocos: document.querySelectorAll('.grupo-emp').length, mais: document.getElementById('mais-txt').textContent }));
    confere(ag.dis && ag.vis && ag.alc === 'hibrido', 'Agrupar por empresa: "Ordenar por" apagado e o alcance "Até 50 dos últimos 6 meses"');
    confere(ag.blocos > 0 && /no período · \d+ de \d+ da empresa/.test(ag.cab) && /empresas/.test(ag.mais), 'Agrupar por empresa: blocos com "N no período · X de Y da empresa" (' + ag.cab.replace(/\n/g, ' | ') + ')');
    await p.evaluate(() => document.querySelector('#ordem-ajuda .ajuda').click()); await espera(300);
    confere(await p.evaluate(() => /Agrupar por empresa[\s\S]*até 50 dos últimos 6 meses/i.test(document.querySelector('.balao').innerText)), '(?) de Ordenar explica ordenar × agrupar e o alcance');
    await p.evaluate(() => { document.body.click(); const a = document.getElementById('agrupar'); a.value = ''; a.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(800);
    confere(await p.evaluate(() => !document.getElementById('ordem').disabled && !document.querySelector('.grupo-emp')), 'Agrupar: desligar volta a lista e os "Ordenar por"');
    confere(p._erros.length === 0, '0.7.49: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 12. 0.7.50 (dono, 16/Nov): agrupamento (alcance no bloco, setinha, caixinha da empresa, triângulo, etiqueta na linha, excluir pelo
  // nome), notebook (filtros numa linha, rótulos curtos com dica, barra compacta), barra de seleção com Aplicar, Configurações (Rotina de
  // limpeza, Não confirmar, frase do Salvar, rodapé largo, volta do Histórico no mesmo ponto), registro com "Enviar ao suporte"
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.setItem('lexsuite:agrupar', JSON.stringify({ a: 'empresa', l: '10' })); } catch (e) {} });
    await p.waitForFunction(() => document.querySelectorAll('.grupo-emp').length > 0, null, { timeout: 20000 }).catch(() => {}); await espera(2500);
    await p.evaluate(() => [...document.querySelectorAll('#selecionar-todos .sel-dir button')][0].click()); await espera(700);
    const g1 = await p.evaluate(() => [...document.querySelectorAll('.grupo-emp')].map(g => g.querySelectorAll('article.item').length));
    confere(g1.length > 0 && Math.max(...g1) <= 10, 'Agrupar: "Últimos 10 processos" vale para o bloco inteiro (no máximo 10 por empresa: ' + g1.slice(0, 6).join(',') + ')');
    const g2 = await p.evaluate(() => { const g = document.querySelector('.grupo-emp'); const et = document.querySelector('.grupo-emp .etq-anterior'); return { ch: !!g.querySelector('.ge-chevron'), cb: !!g.querySelector('.ge-cb'), tri: document.querySelectorAll('.tri-aviso').length, etq: et ? et.parentElement.className : 'sem etiqueta', prim: et ? et.closest('article').firstElementChild.className : '' }; });
    confere(g2.ch && g2.cb, 'Agrupar: setinha e caixinha no cabeçalho de cada empresa');
    confere(g2.etq === 'sem etiqueta' || (g2.etq === 'meta' && g2.prim === 'sel'), 'Agrupar: a etiqueta "anterior"/"fora dos filtros" fica na linha da data, sem mudar a grade do cartão (' + g2.etq + ')');
    confere(g2.tri > 0, 'Agrupar: empresa sem CNPJ traz o triângulo de aviso (' + g2.tri + ')');
    await p.evaluate(() => document.querySelector('.grupo-emp .ge-cb').click()); await espera(500);
    const lt = await p.evaluate(() => { const g = document.querySelector('.grupo-emp'); const l = document.getElementById('lote'); return { n: g.querySelectorAll('article.item').length, sel: (l.querySelector('b') || {}).textContent, bts: [...l.querySelectorAll('button')].map(x => x.textContent + (x.disabled ? '(apagado)' : '')) }; });
    confere(String(lt.n) === lt.sel, 'Agrupar: a caixinha da empresa marca todos os processos dela (' + lt.sel + ' de ' + lt.n + ')');
    confere(lt.bts.includes('Aplicar(apagado)') && lt.bts.includes('Arquivar'), 'Barra de seleção: "Aplicar" apagado até escolher e "Arquivar" sem número (' + lt.bts.join(' | ') + ')');
    await p.evaluate(() => { const s = document.querySelector('#lote select'); s.value = 'visto'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(200);
    confere(await p.evaluate(() => document.querySelector('#lote select').value === 'visto' && !document.querySelector('#lote .forte').disabled), 'Barra de seleção: a escolha fica à vista e acende o "Aplicar"');
    await p.evaluate(() => document.getElementById('lote').querySelectorAll('button')[[...document.getElementById('lote').querySelectorAll('button')].findIndex(x => /Limpar seleção/.test(x.textContent))].click()); await espera(300);
    // excluir pelo nome (item 33): a empresa sem CNPJ some do agrupamento
    const nomeSem = await p.evaluate(() => { const t_ = document.querySelector('.tri-aviso'); return t_ ? t_.closest('.grupo-emp').querySelector('.ge-nome').textContent : ''; });
    if (nomeSem) {
      await p.evaluate(n => { const g = [...document.querySelectorAll('.grupo-emp')].find(x => x.querySelector('.ge-nome').textContent === n); [...g.querySelectorAll('.ge-acoes button')].find(x => /Excluir esta empresa/.test(x.textContent)).click(); }, nomeSem); await espera(300);
      await p.evaluate(() => [...document.querySelectorAll('#janela .botoes button')].find(x => x.textContent === 'Excluir').click());
      await p.waitForFunction(n => ![...document.querySelectorAll('.ge-nome')].some(x => x.textContent === n), nomeSem, { timeout: 15000 }).catch(() => {});
      confere(await p.evaluate(n => ![...document.querySelectorAll('.ge-nome')].some(x => x.textContent === n), nomeSem), 'Excluir esta empresa: a empresa sem CNPJ, excluída pelo nome, some do agrupamento (' + nomeSem + ')');
    } else confere(false, 'Excluir esta empresa: não achei empresa sem CNPJ nos dados fictícios');
    // rótulos curtos e dica com os marcados
    await p.evaluate(() => { const b_ = document.querySelector('#f-sit > button'); b_.click(); }); await espera(300);
    for (let k = 0; k < 2; k++) { await p.evaluate(() => { const x = [...document.querySelectorAll('#f-sit .multi-lista input')].find(y => !y.checked); if (x) x.click(); }); await espera(500); }  // a lista se redesenha a cada clique
    const rot = await p.evaluate(() => ({ trib: document.querySelector('#f-trib > button').textContent, sit: document.querySelector('#f-sit > button').textContent, dica: document.querySelector('#f-sit > button').title }));
    confere(rot.trib === 'Tribunais' && /^Situação \(2\)$/.test(rot.sit) && /^Situações selecionadas:\n.+ \(\d+\)\n.+ \(\d+\)/.test(rot.dica), 'Filtros: rótulo curto ("Tribunais", "Situação (2)") e a dica com os marcados, um por linha com a quantidade (0.7.51) (' + rot.dica + ')');
    await p.evaluate(() => document.getElementById('b-limpar-filtros').click()); await espera(500);
    await p.close();
  }
  {  // notebook com 125 % (~1093 px): a 1ª linha dos filtros numa linha só e a barra compacta ao rolar
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.removeItem('lexsuite:agrupar'); } catch (e) {} });
    await p.setViewportSize({ width: 1093, height: 760 }); await espera(800);
    const linha = await p.evaluate(() => { const fx = document.getElementById('filtros-extra'); const rs = [...fx.children].filter(c => !c.hidden && c.offsetParent && c.getBoundingClientRect().width && !c.classList.contains('espaco')).map(c => c.getBoundingClientRect()); return rs.every(r => r.top < rs[0].bottom - 4); });
    confere(linha, 'Notebook (1093 px): a primeira linha dos filtros cabe numa linha só');
    await p.evaluate(() => window.scrollTo(0, 1500)); await espera(500);
    const cp = await p.evaluate(() => { const b_ = document.getElementById('barra-lista'); return { c: b_.classList.contains('compacta'), ord: getComputedStyle(document.getElementById('ordenacao')).display }; });
    await p.evaluate(() => window.scrollTo(0, 0)); await espera(500);
    const volta = await p.evaluate(() => !document.getElementById('barra-lista').classList.contains('compacta'));
    confere(cp.c && cp.ord === 'none' && volta, 'Ao rolar, a barra dos filtros fica numa linha (sem "Ordenar por") e volta inteira ao subir');
    await p.setViewportSize({ width: 1366, height: 900 }); await espera(400);
    // Configurações
    await abrirConfig(p); await espera(900);
    const cf = await p.evaluate(() => { const c = document.getElementById('config'), r = c.getBoundingClientRect(), f = c.querySelector('.painel-rodape').getBoundingClientRect(); const ids = [...c.querySelectorAll('fieldset')].map(x => x.id); const i = ids.indexOf('c-agendar-wrap'); return { larg: Math.abs(f.left - r.left) <= 2 && Math.abs(r.right - f.right) <= 2, ordem: ids.slice(i, i + 3).join(','), aj: !!document.querySelector('#c-l-consulta .ajuda'), x: document.getElementById('c-consulta-x').hidden }; });
    confere(cf.ordem === 'c-agendar-wrap,c-limpeza-wrap,c-arm-wrap', 'Configurações: Rotina de limpeza entre Rotina de leitura e Armazenamento (' + cf.ordem + ')');
    confere(cf.larg, 'Configurações: o rodapé ocupa a largura toda da janela');
    confere(cf.aj && cf.x, 'Configurações: a consulta pública com (?) e sem a frase embaixo');
    await p.evaluate(() => { const i = document.getElementById('c-res-meses'); i.value = '8'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(300);
    confere(await p.evaluate(() => document.getElementById('c-msg').textContent === 'As alterações desta janela passam a valer depois de Salvar.'), 'Configurações: qualquer alteração mostra "As alterações desta janela passam a valer depois de Salvar."');
    await p.evaluate(() => [...document.querySelectorAll('#c-limpeza button')].find(x => /^Limpar agora$/.test(x.textContent)).click()); await espera(300);
    const cc = await p.evaluate(() => { const bt = [...document.querySelectorAll('#c-limpeza button')].filter(x => !x.hidden); const c_ = bt.find(x => /Confirmar a limpeza/.test(x.textContent)); return { tem: !!c_ && bt.some(x => x.textContent === 'Não confirmar'), cor: c_ && getComputedStyle(c_).backgroundColor, msg: document.getElementById('c-limpeza').innerText }; });
    confere(cc.tem && cc.cor === 'rgb(179, 38, 30)' && /Os prazos de 8 e 24 meses passam a valer também nas próximas limpezas/.test(cc.msg), 'Limpeza: "Confirmar a limpeza" em vermelho, "Não confirmar" ao lado e o aviso dos prazos novos');
    await p.evaluate(() => [...document.querySelectorAll('#c-limpeza button')].find(x => x.textContent === 'Não confirmar').click()); await espera(200);
    confere(await p.evaluate(() => [...document.querySelectorAll('#c-limpeza button')].some(x => x.textContent === 'Limpar agora') && ![...document.querySelectorAll('#c-limpeza button')].some(x => !x.hidden && x.textContent === 'Não confirmar')), 'Limpeza: "Não confirmar" desiste sem sair da tela');
    await p.evaluate(() => { const i = document.getElementById('c-res-meses'); i.value = '6'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(200);
    const y0 = await p.evaluate(() => { document.getElementById('c-limpeza').scrollIntoView({ block: 'center' }); return document.getElementById('config').scrollTop; });
    await p.evaluate(() => [...document.querySelectorAll('#c-limpeza button')].find(x => /Ver no Histórico/.test(x.textContent)).click()); await espera(700);
    const fim = await p.evaluate(() => !!document.querySelector('#c-hist .c-voltar-fim'));
    await p.evaluate(() => document.getElementById('c-hist-voltar').click()); await espera(500);
    const y1 = await p.evaluate(() => document.getElementById('config').scrollTop);
    confere(fim && Math.abs(y1 - y0) <= 2, 'Histórico: "← Configurações" também no fim, e a volta é para o mesmo ponto (' + y0 + ' → ' + y1 + ')');
    await p.evaluate(() => document.getElementById('c-registro').click()); await espera(800);
    confere(await p.evaluate(() => !!document.querySelector('#janela .reg-copiar') && [...document.querySelectorAll('#janela .botoes button')].some(x => x.textContent === 'Abrir no Gmail') && [...document.querySelectorAll('#janela .botoes button')].some(x => x.textContent === 'Abrir no e-mail do Windows')), 'Registro técnico: "Copiar o registro" embaixo da caixa, "Abrir no Gmail" e "Abrir no e-mail do Windows" (0.7.51)');
    confere(p._erros.length === 0, '0.7.50: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 13. 0.7.54 (dono, 26/Nov): agrupar por empresa, expandir, esperar os anteriores, clicar num processo de baixo: o bloco fica
  // aberto e no mesmo lugar, sem buscar as empresas de novo; trocar para um período menor (os fictícios andam com o dia de hoje, uma a duas semanas atrás: 90 → 30
  // dias) usa o que já está na memória
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.setItem('lexsuite:ultimo-mes', '0'); localStorage.setItem('lexsuite:agrupar', JSON.stringify({ a: 'empresa', l: 'hibrido' })); } catch (e) {} });
    const pedidos = []; p.on('request', r => { const u = r.url(); if (/\/empresas\/processos|\/dados/.test(u)) pedidos.push(u.replace(/^.*\/\/[^/]+/, '')); });
    await p.route('**/empresas/processos', async r => { await espera(1500); r.continue(); });  // os anteriores demoram, como com muitos processos
    await p.waitForFunction(() => document.querySelectorAll('.grupo-emp').length > 2, null, { timeout: 20000 }).catch(() => {});
    await p.waitForFunction(() => !document.querySelector('.ge-busc'), null, { timeout: 20000 }).catch(() => {}); await espera(500);
    await p.evaluate(() => [...document.querySelectorAll('#selecionar-todos .sel-dir button')][0].click()); await espera(800);  // Expandir todas
    await p.waitForFunction(() => !document.querySelector('.ge-busc'), null, { timeout: 20000 }).catch(() => {}); await espera(500);
    const alvo = await p.evaluate(() => {
      const bs = [...document.querySelectorAll('.grupo-emp')].filter(g => g.querySelectorAll('article.item').length);
      const g = bs[Math.min(bs.length - 1, 3)]; if (!g) return null;
      const its = [...g.querySelectorAll('article.item')], a = its[its.length - 1];
      a.scrollIntoView({ block: 'center' });
      return { k: g.getAttribute('data-k'), n: its.length, idx: its.length - 1 };
    });
    if (alvo) {
      await espera(400);
      const antes = await p.evaluate(k => { const g = [...document.querySelectorAll('.grupo-emp')].find(x => x.getAttribute('data-k') === k); return Math.round(g.getBoundingClientRect().top); }, alvo.k);
      const n0 = pedidos.filter(u => /empresas/.test(u)).length;
      await p.evaluate(a => { const g = [...document.querySelectorAll('.grupo-emp')].find(x => x.getAttribute('data-k') === a.k); g.querySelectorAll('article.item')[a.idx].querySelector('.cab').click(); }, alvo);
      await espera(2500);
      const depois = await p.evaluate(a => { const g = [...document.querySelectorAll('.grupo-emp')].find(x => x.getAttribute('data-k') === a.k); if (!g) return null; const it = g.querySelectorAll('article.item')[a.idx]; return { top: Math.round(g.getBoundingClientRect().top), aberto: g.querySelector('.ge-chevron').getAttribute('aria-expanded') === 'true', n: g.querySelectorAll('article.item').length, ficha: !!(it && it.querySelector('.cab').getAttribute('aria-expanded') === 'true') }; }, alvo);
      const n1 = pedidos.filter(u => /empresas/.test(u)).length;
      confere(depois && depois.aberto && depois.n === alvo.n && depois.ficha, 'Agrupar: abrir um processo de baixo deixa o bloco aberto, com os mesmos processos e a ficha aberta (' + JSON.stringify(depois) + ')');
      confere(depois && Math.abs(depois.top - antes) <= 2, 'Agrupar: o bloco fica no mesmo lugar depois de abrir o processo (' + antes + ' → ' + (depois && depois.top) + ')');
      confere(n1 === n0, 'Agrupar: abrir o processo não busca as empresas de novo (' + (n1 - n0) + ' pedidos)');
    } else confere(false, 'Agrupar: não achei bloco com processos nos dados fictícios');
    await p.unroute('**/empresas/processos');
    // período: 90 dias e depois 30, sem pedir ao programa
    await p.evaluate(() => { const a = document.getElementById('agrupar'); a.value = ''; a.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(600);
    await p.evaluate(() => { const s = document.getElementById('periodo'); s.value = '90'; s.dispatchEvent(new Event('change', { bubbles: true })); });
    await p.waitForFunction(() => !document.getElementById('estado').textContent || !/Carregando|Loading/.test(document.getElementById('estado').textContent), null, { timeout: 20000 }).catch(() => {}); await espera(1500);
    const t90 = await totalLista(p), d0 = pedidos.filter(u => /\/dados/.test(u)).length;
    await p.evaluate(() => { const s = document.getElementById('periodo'); s.value = '30'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(1200);
    const d1 = pedidos.filter(u => /\/dados/.test(u)).length, t30 = await totalLista(p);
    confere(d1 === d0, 'Período: de 90 para 30 dias não pede ao programa (' + (d1 - d0) + ' pedidos)');
    confere(await p.evaluate(() => document.getElementById('periodo').value === '30'), 'Período: a tela fica em 30 dias');
    confere(p._erros.length === 0, '0.7.54: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
    // a mesma tela aberta de novo (30 dias vindos do programa) mostra a mesma quantidade que o recorte na memória
    const p2 = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.removeItem('lexsuite:agrupar'); localStorage.setItem('lexsuite:ultimo-mes', '0'); } catch (e) {} });
    await espera(1500);
    const t30b = await totalLista(p2), per2 = await p2.evaluate(() => document.getElementById('periodo').value);
    confere(per2 === '30' && t30b === t30 && t30 > 0 && t30 <= t90, 'Período: os 30 dias filtrados na tela são os mesmos que o programa daria (memória ' + t30 + ' × programa ' + t30b + '; 90 dias: ' + t90 + ')');
    // ordem nova: "Mais antigos primeiro (ajuizados)" logo abaixo de "Mais novos primeiro (ajuizados)", sem erro na página
    const ops = await p2.evaluate(() => [...document.querySelectorAll('#ordem option')].map(o => o.value).slice(0, 2).join(','));
    await p2.evaluate(() => { const s = document.getElementById('ordem'); s.value = 'ajuizado_asc'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(600);
    const nAsc = await totalLista(p2);
    confere(ops === 'ajuizado,ajuizado_asc' && nAsc === t30b && p2._erros.length === 0, 'Ordenar: "Mais antigos primeiro (ajuizados)" logo abaixo do padrão, mesma quantidade e sem erro (' + ops + '; ' + nAsc + ') ' + p2._erros.join(' | '));
    await p2.evaluate(() => { const s = document.getElementById('ordem'); s.value = 'ajuizado'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(300);
    await p2.evaluate(() => { const s = document.getElementById('periodo'); s.value = '90'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(2500);  // volta aos 90 dias do servidor fictício (os roteiros seguintes contam com eles)
    await p2.close();
  }

  // 14. 0.7.55 (dono, 20/Dez): "último dia útil" sem processo não some com os botões do período; dá para voltar
  {
    const p = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'painel'); localStorage.setItem('lexsuite:ultimo-mes', '0'); localStorage.removeItem('lexsuite:filtro-painel'); } catch (e) {} });
    await espera(1200);
    const clicar = async rot => p.evaluate(r => { const bt = [...document.querySelectorAll('.painel-periodo .pp-seg button')].find(x => x.textContent.trim().startsWith(r)); if (bt) bt.click(); return !!bt; }, rot);
    confere(await clicar('último dia útil'), 'Painel: botão "último dia útil" existe');
    await p.waitForFunction(() => /Nenhum processo com data no Diário do último dia útil/.test(document.getElementById('graficos').innerText), null, { timeout: 20000 }).catch(() => {});
    const v = await p.evaluate(() => ({ txt: (document.querySelector('#graficos .vazio-lista') || {}).textContent || '', bts: document.querySelectorAll('.painel-periodo .pp-seg button').length }));
    confere(/Nenhum processo com data no Diário do último dia útil \(\d{2}\/[A-Z]{3}/.test(v.txt) && !/guardado ainda/.test(v.txt), 'Painel vazio diz o período, não "nenhum guardado" (' + v.txt + ')');
    confere(v.bts >= 7, 'Painel vazio: os botões do período continuam à vista (' + v.bts + ')');
    await clicar('90 dias');
    await p.waitForFunction(() => document.querySelectorAll('#graficos .kpis').length > 0, null, { timeout: 20000 }).catch(() => {});
    confere(await p.evaluate(() => document.querySelectorAll('#graficos .kpis').length > 0), 'Painel: volta para 90 dias e os números aparecem de novo');
    confere(p._erros.length === 0, '0.7.55: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
  }

  // 15. 0.7.56 (Operação, 23/Dez, B3): com o banco ocupado, a tela mantém o que mostrava, diz o motivo e tenta de novo; "Desfazer" não finge
  {
    const ocupado = { status: 503, contentType: 'application/json', body: JSON.stringify({ ok: false, ocupado: true, motivo: 'A leitura está gravando; tente de novo em instantes. / The reading is saving; try again in a moment.' }) };
    const p = await b.newPage({ viewport: { width: 1366, height: 900 } }); p._erros = []; p.on('pageerror', e => p._erros.push(String(e)));
    await p.addInitScript(() => { try { localStorage.setItem('lexsuite:visao', 'lista'); localStorage.removeItem('lexsuite:filtro-atual'); localStorage.removeItem('lexsuite:agrupar'); localStorage.setItem('lexsuite:ultimo-mes', '1'); } catch (e) {} });
    let cheio = true, n = 0;
    await p.route('**/dados*', r => { n++; return cheio ? r.fulfill(ocupado) : r.continue(); });
    await p.goto(URL_); await espera(1500);
    const abre = await p.evaluate(() => ({ txt: document.getElementById('carregando-txt').textContent, some: document.getElementById('carregando').hidden, corpo: document.body.innerText }));
    confere(!abre.some && /A leitura está gravando/.test(abre.txt) && !/\b0 processos/.test(abre.corpo), 'Banco ocupado ao abrir: diz o motivo, sem "0 processos" (' + abre.txt + ')');
    cheio = false;
    await p.waitForFunction(() => document.getElementById('carregando').hidden && document.querySelectorAll('#lista article.item').length > 0, null, { timeout: 15000 }).catch(() => {});
    const t30 = await totalLista(p);
    confere(n >= 2 && t30 > 0, 'Banco ocupado ao abrir: a tela tenta de novo sozinha e abre (' + n + ' pedidos, ' + t30 + ' processos)');
    await p.click('.dgo-aone-x', { timeout: 2500 }).catch(() => {}); await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); });
    cheio = true;
    await p.evaluate(() => { const s = document.getElementById('periodo'); s.value = '90'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(1500);
    const oc = await p.evaluate(() => document.getElementById('estado').textContent);
    confere(/A leitura está gravando/.test(oc) && await totalLista(p) > 0, 'Banco ocupado ao trocar o período: a Lista continua e o motivo aparece (' + oc.slice(0, 80) + ')');
    confere(await p.evaluate(() => !document.getElementById('lista-carregando').hidden), 'Banco ocupado ao trocar o período: o aviso de "carregando" fica até os 90 dias chegarem (não mostra 30 dias como se fossem 90)');
    cheio = false;
    await p.waitForFunction(() => !/está gravando|Carregando/.test(document.getElementById('estado').textContent), null, { timeout: 15000 }).catch(() => {}); await espera(800);
    confere(await totalLista(p) >= t30 && await p.evaluate(() => document.getElementById('periodo').value === '90'), 'Banco ocupado: a resposta com erro não fica na memória; os 90 dias chegam sozinhos (' + await totalLista(p) + ')');
    // Desfazer com o banco ocupado
    const sit = () => p.evaluate(() => { const s = document.querySelector('#lista article.item select.sit'); return s ? s.value : null; });
    await p.evaluate(() => { const a = document.querySelector('#lista article.item .cab'); if (a) a.click(); }); await espera(1200);
    const s0 = await sit(), alvo = s0 === 'visto' ? 'em_contato' : 'visto';
    await p.evaluate(v => { const s = document.querySelector('#lista article.item select.sit'); s.value = v; s.dispatchEvent(new Event('change', { bubbles: true })); }, alvo);
    await p.waitForSelector('.aviso-desfazer button', { timeout: 10000 }).catch(() => {});
    const s1 = await sit();
    await p.route('**/desfazer', r => r.fulfill(Object.assign({}, ocupado, { status: 200 })));
    await p.click('.aviso-desfazer button').catch(() => {}); await espera(800);
    const s2 = await sit(), txt = await p.evaluate(() => document.body.innerText);
    confere(s1 === alvo && s2 === alvo && /A leitura está gravando/.test(txt) && await p.evaluate(() => !!document.querySelector('.aviso-desfazer button')), 'Desfazer com o banco ocupado: nada muda na tela, o motivo aparece e o botão continua (' + [s0, s1, s2].join(' → ') + ')');
    await p.unroute('**/desfazer');
    await p.click('.aviso-desfazer button').catch(() => {}); await espera(1500);
    confere(await sit() === s0, 'Desfazer de novo, com o banco livre: volta para ' + s0);
    confere(p._erros.length === 0, '0.7.56: nenhum erro na página ' + p._erros.join(' | '));
    await p.close();
    // Arquivo: uma busca que falhou não volta por cima da seguinte
    const pa = await abrirPagina(b, () => { try { localStorage.setItem('lexsuite:visao', 'arquivo'); } catch (e) {}
      const f0 = window.fetch; window.fetch = function (u) { return f0.apply(this, arguments).then(r => /visao=arquivo/.test(String(u)) && r.ok ? r.json().then(j => new Response(JSON.stringify(Object.assign(j, { arquivo_total: 99999 })))) : r); }; });  // Arquivo grande: a busca vai ao programa
    await espera(800); const buscas = [];
    await pa.route('**/dados?visao=arquivo*', r => { const q = new URL(r.request().url()).searchParams.get('q') || ''; buscas.push(q); return q === 'abc' ? r.fulfill(ocupado) : r.continue(); });
    const busca = async v => { await pa.evaluate(x => { const c = document.getElementById('f-busca'); c.value = x; c.dispatchEvent(new Event('input', { bubbles: true })); }, v); await espera(1100); };
    await busca('abc'); await busca('xyz'); await espera(5000);
    confere(buscas.join(',') === 'abc,xyz', 'Arquivo com o banco ocupado: a busca antiga não volta por cima da nova (' + buscas.join(',') + ')');
    await pa.close();
    // 1ª abertura da versão: "Preparando o banco…"
    const p3 = await b.newPage(); await p3.route('**/dados*', async r => { await espera(5000); r.continue(); });
    await p3.route('**/estado', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ rodando: false, preparando: true }) }));
    await p3.goto(URL_); await espera(3500);
    confere(/Preparando o banco/.test(await p3.evaluate(() => document.getElementById('carregando-txt').textContent)), 'Primeira abertura: "Preparando o banco…" enquanto o banco é preparado');
    await p3.close();
  }

  // 0.7.57 (diagnóstico de 23/Dez): trocar de tribunal durante a leitura, tela vazia com o motivo, fila, etapas e Interromper alinhado
  {
    let estado = null, mudar = null; const pedidos = [];
    const abrir = async (ini, larg) => {
      const p = await b.newPage({ viewport: { width: larg || 1366, height: 900 } }); p._erros = []; p.on('pageerror', e => p._erros.push(String(e)));
      if (ini) await p.addInitScript(ini);
      await p.route('**/dados*', async r => { const resp = await r.fetch(); const j = await resp.json(); if (mudar) mudar(j); if (j.app && estado) j.app.estado = estado; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
      await p.route('**/estado', async r => { const resp = await r.fetch(); const j = await resp.json(); r.fulfill({ response: resp, body: JSON.stringify(estado ? Object.assign(j, estado) : j) }); });
      for (const c of ['rodar', 'fila/cancelar', 'estatisticas/pedir', 'estatisticas/ler', 'config'])
        await p.route('**/' + c, r => { if (r.request().method() !== 'POST') return r.continue(); pedidos.push([c, JSON.parse(r.request().postData() || '{}')]); r.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, na_fila: c === 'estatisticas/pedir' ? 5 : true }) }); });
      await p.goto(URL_); await p.waitForFunction(() => document.getElementById('carregando').hidden, null, { timeout: 30000 });
      await p.click('.dgo-aone-x', { timeout: 2500 }).catch(() => {}); await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); }); await espera(500);
      return p;
    };
    const texto = (p, s) => p.evaluate(x => { const e = document.querySelector(x); return e ? e.innerText : ''; }, s);

    // a) o filtro guardado de um tribunal que saiu da leitura não esconde a Lista; o filtro mostra os escolhidos
    mudar = j => { j.itens = (j.itens || []).filter(i => i.tribunal === 'TRT2'); j.app.config.tribunais = ['TRT2', 'TRT15']; };
    let p = await abrir(() => { try { if (sessionStorage.getItem('x')) return; sessionStorage.setItem('x', '1'); localStorage.setItem('lexsuite:visao', 'lista'); localStorage.setItem('lexsuite:filtro-atual', JSON.stringify({ F: { trib: ['TRT9'], uf: ['SP'] } })); localStorage.setItem('lexsuite:filtros', JSON.stringify({ 'Meu TRT9': { F: { trib: ['TRT9'] } } })); } catch (e) {} });
    confere(await p.evaluate(() => document.querySelectorAll('#lista article.item').length > 0), '0.7.57: o tribunal que saiu da leitura sai do filtro (a Lista não fica vazia)');
    confere(!/TRT9/.test(await texto(p, '#f-trib > button')), '0.7.57: filtro Tribunais sem o TRT9 ("' + await texto(p, '#f-trib > button') + '")');
    confere(await p.evaluate(() => /TRT9/.test(localStorage.getItem('lexsuite:filtros'))), '0.7.57: filtro salvo com nome não muda');
    confere(await p.evaluate(() => /SP/.test(localStorage.getItem('lexsuite:filtro-atual'))), '0.7.57: os outros filtros continuam');
    await p.click('#f-trib > button'); await espera(300);
    const ops = await p.evaluate(() => [...document.querySelectorAll('#f-trib .multi-lista label')].map(x => x.innerText.replace(/\s+/g, ' ').trim()));
    confere(ops.length === 2 && /TRT2 /.test(ops[0]) && /TRT15 0/.test(ops[1]), '0.7.57: o filtro mostra os tribunais escolhidos, mesmo com 0 (' + ops.join(' | ') + ')');
    await p.evaluate(() => { document.body.click(); [...document.querySelectorAll('button')].find(x => x.offsetParent && x.textContent.trim() === 'Painel').click(); }); await espera(700);
    const pt = await p.evaluate(() => [...document.querySelectorAll('.pp-trib button')].map(x => x.textContent));
    confere(pt.join(' ') === 'Todos TRT2 TRT15', '0.7.57: no Painel, os tribunais escolhidos ficam à vista mesmo sem processo no período (' + pt.join(' ') + ')');
    confere(p._erros.length === 0, '0.7.57 a: nenhum erro ' + p._erros.join(' | ')); await p.close();

    // b) tela vazia: diz quais tribunais ainda não foram lidos e deixa ler
    mudar = j => { j.itens = []; j.nunca_lidos = ['TRT2', 'TRT15']; j.app.config.tribunais = ['TRT2', 'TRT15']; };
    estado = { rodando: true, progresso: 20, etapa: 'diarios', tribunais: ['TRT9'], gravados: 0, inicio: '2026-12-23T10:00:00', mensagens: [], fila: {} };
    p = await abrir(() => { try { localStorage.setItem('lexsuite:visao', 'lista'); } catch (e) {} }); await espera(1800);
    const vazio1 = await texto(p, '.vazio-lista'); estado = Object.assign({}, estado, { fila: { leitura: { tribunais: ['TRT2', 'TRT15'] } } }); await espera(2600);
    const vazio2 = await texto(p, '.vazio-lista'); estado = Object.assign({}, estado, { fila: {} }); await espera(2600);
    confere(/Ler em seguida/.test(vazio1) && !/Ler em seguida/.test(vazio2) && /Ler em seguida/.test(await texto(p, '.vazio-lista')), '0.7.57: a tela vazia acompanha a fila (' + [vazio1, vazio2].join(' / ').replace(/\n+/g, ' ') + ')');
    confere(p._erros.length === 0, '0.7.57 b: nenhum erro ' + p._erros.join(' | ')); await p.close(); estado = null;
    for (const v of ['painel', 'lista']) {
      p = await abrir('try { localStorage.setItem("lexsuite:visao", "' + v + '"); } catch (e) {}');
      const vz = await p.evaluate(() => { const x = [...document.querySelectorAll('.vazio-lista')].find(e => e.offsetParent); return x ? { t: x.innerText, b: [...x.querySelectorAll('button')].map(y => y.textContent) } : { t: '', b: [] }; });
      confere(/TRT2 e TRT15 ainda não foram lidos neste computador/.test(vz.t) && vz.b.length === 1, '0.7.57: ' + v + ' vazio diz os tribunais nunca lidos e tem o botão (' + vz.t + ')');
      confere(await p.evaluate(() => !document.getElementById('f-trib').hidden), '0.7.57: ' + v + ' vazio: o filtro Tribunais continua à vista');
      await p.close();
    }

    // c) durante a leitura: o que ELA cobre, etapa, tempo, processos já gravados, e a próxima na fila
    mudar = j => { j.app.config.tribunais = ['TRT2', 'TRT15']; };
    estado = { rodando: true, progresso: 62, etapa: 'cnj', faltam_min: 4, tribunais: ['TRT9'], gravados: 16081, inicio: '2026-12-23T10:00:00', mensagens: [{ hora: '10:01', texto: 'Consultando o CNJ: 40 de 600…' }], fila: {} };
    p = await abrir(() => { try { localStorage.setItem('lexsuite:visao', 'lista'); } catch (e) {} }); await espera(1800);
    let es = await texto(p, '#estado');
    confere(/TRT9/.test(es) && /Etapa 3 de 5/.test(es) && /aprox\. 4 min/.test(es), '0.7.57: a faixa diz o tribunal desta leitura, a etapa e o tempo (' + es.replace(/\n/g, ' ') + ')');
    confere(/16\.081 processos novos/.test(es), '0.7.57: os processos já gravados aparecem antes do fim');
    confere(/TRT2 e TRT15/.test(es) && /próxima leitura/.test(es), '0.7.57: a faixa diz que TRT2 e TRT15 ficam para a próxima leitura');
    const cargas = []; p.on('request', r => { if (/\/dados/.test(r.url())) cargas.push(r.url()); });
    await espera(4500); confere(cargas.length === 0, '0.7.57: a tela não muda sozinha durante a leitura');
    confere(!/Mostrar/.test(es), '0.7.57: sem "Mostrar" quando a Lista não mostra os tribunais desta leitura');
    estado = Object.assign({}, estado, { tribunais: ['TRT9', 'TRT2'] }); await espera(2600);
    await p.evaluate(() => [...document.querySelectorAll('#estado button')].find(x => x.textContent === 'Mostrar').click()); await espera(1500);
    confere(cargas.length === 1, '0.7.57: "Mostrar" traz os processos novos'); estado = Object.assign({}, estado, { tribunais: ['TRT9'] }); await espera(2600);
    await p.evaluate(() => [...document.querySelectorAll('#estado button')].find(x => /Ler em seguida/.test(x.textContent)).click()); await espera(400);
    confere(pedidos.some(x => x[0] === 'rodar' && x[1].em_seguida === true), '0.7.57: "Ler em seguida" põe a próxima leitura na fila');
    estado = Object.assign({}, estado, { fila: { leitura: { tribunais: ['TRT2', 'TRT15'] }, estatisticas: { quando: 'x' } }, faltam_min: null }); await espera(2600);
    es = await texto(p, '#estado');
    confere(/Na fila: TRT2, TRT15/.test(es) && /Na fila: estatísticas/.test(es) && !/aprox/.test(es), '0.7.57: a faixa mostra a fila; sem tempo calculado, não mostra tempo');
    await p.evaluate(() => [...document.querySelectorAll('#estado button')].find(x => /Cancelar/.test(x.textContent)).click()); await espera(300);
    confere(pedidos.some(x => x[0] === 'fila/cancelar' && x[1].item === 'leitura'), '0.7.57: dá para cancelar o que está na fila');
    await p.click('#b-trib'); await espera(500);
    const sr = await p.evaluate(() => ({ t: document.getElementById('b-salvar-rodar').textContent, d: document.getElementById('b-salvar-rodar').disabled }));
    confere(sr.t === 'Salvar e ler em seguida' && !sr.d, '0.7.57: durante a leitura, o botão é "Salvar e ler em seguida" (' + sr.t + ')');
    const cab = await p.evaluate(() => [...document.querySelectorAll('#estado .linha-leitura')].filter(x => /Etapa|aprox/.test(x.innerText)).length + '|' + document.querySelector('#estado .andando').innerText);
    confere(!/Etapa|aprox/.test(cab.split('|')[1]), '0.7.57: a etapa e o tempo não ficam na linha que corta o texto (' + cab + ')');
    confere(p._erros.length === 0, '0.7.57 c: nenhum erro ' + p._erros.join(' | ')); await p.close();

    // d) Interromper na mesma linha e altura dos outros botões
    for (const w of [1366, 1920]) {
      p = await abrir(null, w); await espera(1800);
      const q = await p.evaluate(() => ['#estado button.perigo', '#b-trib', '#b-rodar'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.top + r.height / 2), Math.round(r.height)]; }));
      confere(q.every(x => Math.abs(x[0] - q[1][0]) <= 1 && Math.abs(x[1] - q[1][1]) <= 1), '0.7.57: Interromper alinhado em ' + w + ' px (' + JSON.stringify(q) + ')');
      await p.close();
    }

    // e) "Buscar estatísticas" durante a leitura entra na fila
    p = await abrir(() => { try { localStorage.setItem('lexsuite:visao', 'painel'); } catch (e) {} }); await espera(1800); pedidos.length = 0;
    await p.evaluate(() => [...document.querySelectorAll('#graficos button')].find(x => x.textContent === 'Buscar estatísticas').click()); await espera(1200);
    confere(pedidos.some(x => x[0] === 'estatisticas/pedir' && x[1].em_seguida) && pedidos.some(x => x[0] === 'estatisticas/ler' && x[1].em_seguida), '0.7.57: "Buscar estatísticas" durante a leitura entra na fila');
    confere(/começa quando a leitura do Diário terminar/.test(await p.evaluate(() => document.getElementById('graficos').innerText)), '0.7.57: o cartão diz quando a busca começa');
    confere(p._erros.length === 0, '0.7.57 e: nenhum erro ' + p._erros.join(' | ')); await p.close();

    // f) Sazonalidade (dono, 23/Dez): mês encerrado que não foi lido até o fim, com tracejado vermelho só no tribunal que falta
    estado = null;
    const mes = (m, a2, a15) => ({ mes: m, novas: 90, por_tribunal: { TRT2: 50, TRT15: 40 }, dias_uteis: 20, dias_por_tribunal: { TRT2: 19, TRT15: 19 }, ultimo_util: m + '-28', ate_por_tribunal: { TRT2: m + a2, TRT15: m + a15 } });
    mudar = j => { j.app.config.tribunais = ['TRT2', 'TRT15']; j.historico = Object.assign(j.historico || {}, { por_mes: [mes('2026-08', '-28', '-28'), mes('2026-09', '-17', '-28'), mes('2026-10', '-17', '-18')] }); };
    for (const sep of ['trib', 'nada']) {
      p = await abrir('try { localStorage.setItem("lexsuite:visao", "painel"); localStorage.setItem("lexsuite:saz-separar", "' + sep + '"); } catch (e) {}');
      const sz = await p.evaluate(() => { const g = [...document.querySelectorAll('#graficos .graf')].find(x => /sazonalidade/i.test(x.innerText)); return { cols: [...g.querySelectorAll('.colunas .col')].map(c => [c.classList.contains('incompleto') ? 1 : 0, c.querySelectorAll('.pe i.incompleto').length]), d: [...g.querySelectorAll('.colunas .col')].map(c => c.getAttribute('data-dica')), txt: g.innerText }; });
      confere(JSON.stringify(sz.cols) === (sep === 'trib' ? '[[0,0],[0,1],[1,0]]' : '[[0,0],[1,0],[1,0]]'), '0.7.57: tracejado vermelho no mês incompleto, separar por ' + sep + ' ' + JSON.stringify(sz.cols));
      confere(/TRT2 lido até 17\/SET\/2026/.test(sz.d[1]) && !/TRT15 lido/.test(sz.d[1]) && !/lido até/.test(sz.d[0]), '0.7.57: a etiqueta diz qual tribunal e até quando (' + sz.d[1].replace(/\n/g, ' / ') + ')');
      confere(/Tracejado vermelho: .*recomenda-se buscar a estatística retroativamente/.test(sz.txt), '0.7.57: a legenda explica o tracejado vermelho');
      confere(p._erros.length === 0, '0.7.57 f: nenhum erro ' + p._erros.join(' | ')); await p.close();
    }
    mudar = j => { j.app.config.tribunais = ['TRT2', 'TRT15']; j.historico = Object.assign(j.historico || {}, { por_mes: [mes('2026-08', '-28', '-28')] }); };
    p = await abrir(() => { try { localStorage.setItem('lexsuite:visao', 'painel'); } catch (e) {} });
    confere(!/Tracejado vermelho/.test(await texto(p, '#graficos')), '0.7.57: sem mês incompleto, a legenda não fala do vermelho'); await p.close();
    // f, com 12 meses: colunas até a borda (print do dono, 23/Dez): o tracejado da última e da primeira coluna aparece inteiro
    mudar = j => { j.app.config.tribunais = ['TRT2', 'TRT15']; j.historico = Object.assign(j.historico || {}, { por_mes: [...Array(12)].map((_, i) => mes('2025-' + String(i + 1).padStart(2, '0'), '-17', '-18')) }); };
    p = await abrir(() => { try { localStorage.setItem('lexsuite:visao', 'painel'); localStorage.setItem('lexsuite:saz-separar', 'nada'); } catch (e) {} });
    const folga = await p.evaluate(() => { const g = [...document.querySelectorAll('#graficos .graf')].find(x => /sazonalidade/i.test(x.innerText)), q = g.querySelector('.colunas').getBoundingClientRect(), r = [...g.querySelectorAll('.col.incompleto .pe')].map(x => x.getBoundingClientRect()); return [r.length, Math.round(r[0].left - q.left - 4), Math.round(q.right - r[r.length - 1].right - 4)]; });
    confere(folga[0] === 12 && folga[1] >= 0 && folga[2] >= 0, '0.7.57: o tracejado da primeira e da última coluna não é cortado (colunas, folga à esquerda e à direita: ' + folga.join(', ') + ')'); await p.close();

    // g) 0.7.58: a contagem dos processos guardados só é pedida quando a pessoa abre o Armazenamento ou o Arquivo
    mudar = null; estado = null;
    { p = await abrir(); const ped = []; p.on('request', r => { if (/\/armazenamento$/.test(r.url())) ped.push(1); }); await espera(600);
      confere(ped.length === 0, '0.7.58: a Lista abre sem contar os processos guardados');
      await p.click('#b-config'); await p.waitForFunction(() => /\d+ processos guardados/.test(document.getElementById('c-arm').innerText), null, { timeout: 5000 }).catch(() => {});
      confere(/Dados do programa \(\d+ processos guardados\)/.test(await p.evaluate(() => document.getElementById('c-arm').innerText)) && ped.length === 1, '0.7.58: o Armazenamento conta ao abrir, uma vez só (' + ped.length + ')');
      const pc = await p.evaluate(() => document.getElementById('c-info').innerText);
      confere(/SQLite \d+\.\d+/.test(pc) && /Python \d+\.\d+/.test(pc), '0.7.58: Sobre este computador mostra as versões');
      await p.evaluate(() => { const d = document.getElementById('cnj-numeros'); d.open = true; }); await espera(900);
      const nq = await p.evaluate(() => document.getElementById('cnj-numeros').innerText);
      confere(/nunca consultado|achado|aguardando/.test(nq) && !/\d{7}-\d{2}/.test(nq), '0.7.58: números do CNJ sem nenhum processo (' + nq.replace(/\n/g, ' / ').slice(0, 200) + ')');
      await p.keyboard.press('Escape'); await espera(400); await p.evaluate(() => { const d = document.getElementById('janela'); if (d && d.open) d.close(); });
      await p.evaluate(() => [...document.querySelectorAll('button')].find(x => /^Arquivo/.test(x.innerText.trim()) && x.offsetParent).click()); await p.waitForFunction(() => /^\d[\d.]* processos guardados desde/.test(document.getElementById('arquivo-info').innerText), null, { timeout: 6000 }).catch(() => {});
      confere(/^\d[\d.]* processos guardados desde \d/.test(await texto(p, '#arquivo-info')), '0.7.58: o Arquivo mostra a contagem (' + (await texto(p, '#arquivo-info')).slice(0, 90) + ')');
      // redesenhar não volta a contagem para "…" enquanto a nova não chega
      await p.route('**/armazenamento', async r => { await espera(1500); await r.continue().catch(() => {}); });
      for (const v of [/^Lista/, /^Arquivo/]) { await p.evaluate(x => [...document.querySelectorAll('button')].find(b => new RegExp(x).test(b.innerText.trim()) && b.offsetParent).click(), v.source); await espera(300); }
      confere(/^\d[\d.]* processos guardados desde \d/.test(await texto(p, '#arquivo-info')), '0.7.58: a contagem não some ao voltar para o Arquivo');
      confere(p._erros.length === 0, '0.7.58 g: nenhum erro ' + p._erros.join(' | ')); await p.close(); }

    // h) 0.7.58: o CNJ segue depois da leitura: linha com andamento e Interromper, "Ler o Diário agora" livre, e no fim o "Mostrar"
    for (const en of [false, true]) {
      const fontes = f => ({ rodando: false, erro: null, fila: null, fontes: f });
      estado = fontes({ rodando: true, etapa: 'cnj', feitos: 400, total: 2300, completados: 0, inicio: '2026-12-23T09:05:00' });
      p = await abrir(en ? () => { try { localStorage.setItem('lexsuite:idioma', 'en'); } catch (e) {} } : null); let parou = 0;
      await p.route('**/interromper', r => { parou++; estado = fontes(Object.assign({}, estado.fontes, { parando: true })); r.fulfill({ contentType: 'application/json', body: '{"ok": true}' }); });
      let lf = await texto(p, '#fontes-linha');
      confere((en ? /Completing with the CNJ: 400 of 2,300/ : /Completando com o CNJ: 400 de 2\.300/).test(lf), '0.7.58: a faixa mostra a etapa do CNJ (' + lf.replace(/\n/g, ' ') + ')');
      confere(await p.evaluate(() => !document.getElementById('b-rodar').disabled && !document.querySelector('#estado .progresso')), '0.7.58: com o CNJ andando, "Ler o Diário agora" fica livre e não há barra de leitura');
      estado = fontes(Object.assign({}, estado.fontes, { feitos: 800 })); await espera(3800);
      lf = await texto(p, '#fontes-linha'); confere(/800/.test(lf), '0.7.58: o andamento do CNJ anda sozinho (' + lf.replace(/\n/g, ' ') + ')');
      await p.click('#fontes-linha button'); await espera(700); lf = await texto(p, '#fontes-linha');
      confere(parou === 1 && (en ? /Stopping/ : /Parando/).test(lf), '0.7.58: Interromper para só a etapa do CNJ (' + lf.replace(/\n/g, ' ') + ')');
      estado = fontes({ rodando: false, etapa: 'gravacao', feitos: 840, total: 2300, completados: 320, inicio: '2026-12-23T09:05:00', fim: '2026-12-23T09:12:00' }); await espera(3800);
      lf = await texto(p, '#fontes-linha'); confere((en ? /320 cases completed/ : /320 processos completados/).test(lf), '0.7.58: no fim, a faixa diz quantos foram completados (' + lf.replace(/\n/g, ' ') + ')');
      let ped = 0; p.on('request', r => { if (/\/dados/.test(r.url())) ped++; });
      await p.click('#fontes-linha button'); await espera(1500);
      confere(ped > 0 && !(await texto(p, '#fontes-linha')), '0.7.58: "Mostrar" traz os processos completados e a linha sai');
      confere(p._erros.length === 0, '0.7.58 h: nenhum erro ' + p._erros.join(' | ')); await p.close();
    }
    for (const en of [false, true]) {  // "Tentar de novo" com o CNJ em pausa: o cartão diz quando volta, em vez de "Conferindo…"
      estado = null; p = await abrir(en ? () => { try { localStorage.setItem('lexsuite:idioma', 'en'); } catch (e) {} } : null);
      await p.route('**/completar', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, comecou: true, espera: 'O CNJ pediu para esperar até 23/12 às 15:30.', espera_en: 'The CNJ asked to wait until 12/23 at 15:30.' }) }));
      await p.evaluate(() => document.getElementById('v-lista').click()); await espera(500); await p.fill('#f-busca', 'Empresa Fictícia 7 '); await espera(1500);
      const ft = await p.evaluate(async () => { const it = document.querySelector('article.item'); if (!it) return 'sem o processo'; it.querySelector('.cab').click(); await new Promise(r => setTimeout(r, 300)); const b = document.querySelector('.fs-tentar'); if (!b) return null; const l = b.closest('.fs-linha'); b.click(); await new Promise(r => setTimeout(r, 500)); return { txt: l.innerText || l.textContent, bt: !!l.querySelector('.fs-tentar') }; });
      confere(ft && !ft.bt && (en ? /asked to wait until 12\/23/ : /pediu para esperar até 23\/12/).test(ft.txt), '0.7.58: "Tentar de novo" em pausa diz quando o CNJ volta (' + JSON.stringify(ft) + ')'); await p.close();
    }
    { const en = false;  // na linha do histórico do Diário, a consulta é feita na hora: o aviso do CNJ não entra
      estado = null; p = await abrir(en ? () => { try { localStorage.setItem('lexsuite:idioma', 'en'); } catch (e) {} } : null);
      await p.route('**/dados*', async r => { const x = await r.fetch(), j = await x.json(); (j.itens || []).forEach(i => { i.fontes = { diario_hist: { estado: 'falhou', causa: 'sem resposta (rede ou servidor fora)' } }; }); await r.fulfill({ response: x, body: JSON.stringify(j) }); }); await p.reload(); await espera(1500);
      await p.route('**/completar', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, comecou: true, espera: 'O CNJ pediu para esperar até 23/12 às 15:30.', espera_en: 'The CNJ asked to wait until 12/23 at 15:30.' }) }));
      await p.evaluate(() => document.getElementById('v-lista').click()); await espera(500); await p.fill('#f-busca', 'Empresa Fictícia 7 '); await espera(1500);
      const ft = await p.evaluate(async () => { const it = document.querySelector('article.item'); if (!it) return 'sem o processo'; it.querySelector('.cab').click(); await new Promise(r => setTimeout(r, 300)); const b = document.querySelector('.fs-tentar'); if (!b) return null; const l = b.closest('.fs-linha'); b.click(); await new Promise(r => setTimeout(r, 500)); return { txt: l.innerText || l.textContent, bt: !!l.querySelector('.fs-tentar') }; });
      confere(ft && /Conferindo/.test(ft.txt) && !/pediu para esperar/.test(ft.txt), '0.7.58: "Tentar de novo" do histórico do Diário não mostra a pausa do CNJ (' + JSON.stringify(ft) + ')'); await p.close();
    }
    { estado = { rodando: true, inicio: '2026-12-23T09:00:00', progresso: 90, tribunais: ['TRT2'], etapa: 'gravacao', etapas: ['diarios', 'receita', 'gravacao'], mensagens: [], origem: 'botão' };
      p = await abrir(); await espera(1800); const eb = await texto(p, '#estado');
      confere(/Etapa 3 de 3: gravação/.test(eb), '0.7.58: sem o CNJ dentro dela, a leitura tem 3 etapas (' + eb.replace(/\n/g, ' ').slice(0, 160) + ')'); await p.close(); estado = null; }

    // i) 0.7.59: depois de uma leitura interrompida, a faixa diz o dia de onde a próxima recomeça, em qualquer período, se o tribunal que ficou devendo está escolhido
    { const d = new Date(); d.setDate(d.getDate() - 11); while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() - 1);
      const n2 = x => ('0' + x).slice(-2), iso = d.getFullYear() + '-' + n2(d.getMonth() + 1) + '-' + n2(d.getDate()), dm = n2(d.getDate()) + '/' + n2(d.getMonth() + 1);
      for (const [de, tem] of [[{ TRT2: iso }, true], [{ TRT9: iso }, false], [{}, false]]) {
        estado = null; mudar = j => { j.app.config.tribunais = ['TRT2', 'TRT15']; j.app.config.periodo_botao = 'ultimo_util'; j.app.config.retomar_de = de; }; p = await abrir();
        const tp = await p.evaluate(() => document.getElementById('p-per-txt').textContent + ' | ' + document.getElementById('rodar-criterio').textContent);
        confere((tp.split(dm).length === 3) === tem, '0.7.59: a faixa ' + (tem ? 'recomeça em ' : 'sem interrupção não volta a ') + dm + ' (' + tp + ')');
        confere(p._erros.length === 0, '0.7.59 i: nenhum erro ' + p._erros.join(' | ')); await p.close();
      }
      mudar = null; }

    // j) 0.7.60: mudança em massa sem corte calado: quando para no meio, a tela diz quantos de quantos; na área logada, o teto aparece
    { estado = null; mudar = null; p = await abrir(); await p.evaluate(() => document.getElementById('v-lista').click()); await espera(900);
      const marcar = n => p.evaluate(k => { [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, k).forEach(c => c.click()); }, n);
      const sits = () => p.evaluate(() => [...document.querySelectorAll('#lista article.item')].slice(0, 3).map(a => (a.querySelector('.st') || a.querySelector('select.sit') || {}).textContent || ''));
      await marcar(3); await espera(500);
      let ids = []; await p.route('**/situacao', r => { ids = JSON.parse(r.request().postData()).processos; return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, quantos: 2, pedidos: 3, parou: true, antes: { [ids[0]]: 'novo', [ids[1]]: 'novo' } }) }); });
      await p.evaluate(() => { const s = document.querySelector('#lote select'); s.value = 'arquivado'; s.dispatchEvent(new Event('change', { bubbles: true })); document.querySelector('#lote button.forte').click(); }); await espera(400);
      await p.evaluate(() => document.querySelector('#janela .botoes .primario').click()); await espera(900);
      const av = await texto(p, '.aviso-desfazer'), sobra = await p.evaluate(() => (document.querySelector('#lote b') || {}).textContent);
      confere(ids.length === 3 && /^2 de 3 processos agora em/.test(av), '0.7.60: parou no meio, a tela diz 2 de 3 (' + av.slice(0, 120) + ')');
      confere(sobra === '1', '0.7.60: o que não mudou continua marcado para repetir (' + sobra + ')');
      // repetir para o que faltou: o Desfazer passa a cobrir os três, com a situação de antes do primeiro
      await p.unroute('**/situacao'); await p.route('**/situacao', r => { const x = JSON.parse(r.request().postData()).processos; return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, quantos: 1, pedidos: x.length, parou: true, antes: { [ids[2]]: 'visto', [ids[1]]: 'arquivado' } }) }); });
      confere(await p.evaluate(() => !!document.querySelector('.aviso-desfazer .fecha')), '0.7.60: o aviso de "2 de 3" fica até a pessoa fechar');
      await p.evaluate(() => { const s = document.querySelector('#lote select'); s.value = 'arquivado'; s.dispatchEvent(new Event('change', { bubbles: true })); document.querySelector('#lote button.forte').click(); }); await espera(400);
      await p.evaluate(() => document.querySelector('#janela .botoes .primario').click()); await espera(900);
      let outro = null; { const q = await abrir(); await q.evaluate(() => document.getElementById('v-lista').click()); await espera(700); let vez = 0;  // outro processo mudado depois da parada: o Desfazer é só dele
        await q.route('**/situacao', r => { const x = JSON.parse(r.request().postData()).processos; vez++; return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(vez === 1 ? { ok: true, quantos: 1, pedidos: 2, parou: true, antes: { [x[0]]: 'novo' } } : { ok: true, quantos: 1, pedidos: 1, parou: false, antes: { [x[0]]: 'novo' } }) }); });
        await q.route('**/desfazer', r => { outro = Object.keys(JSON.parse(r.request().postData()).antes); return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok": true, "quantos": 1, "pedidos": 1}' }); });
        await q.evaluate(() => { [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, 2).forEach(c => c.click()); }); await espera(400);
        await q.evaluate(() => { const s = document.querySelector('#lote select'); s.value = 'em_contato'; s.dispatchEvent(new Event('change', { bubbles: true })); document.querySelector('#lote button.forte').click(); }); await espera(400);
        await q.evaluate(() => document.querySelector('#janela .botoes .primario').click()); await espera(700);
        await q.evaluate(() => { const s = [...document.querySelectorAll('#lista article.item')].map(a => a.querySelector('select.sit')).filter(x => x.value !== 'em_contato')[3]; s.value = 'em_contato'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(700);
        await q.click('.aviso-desfazer button'); await espera(500); await q.close(); }
      let mesma = null; { const q = await abrir(); await q.evaluate(() => document.getElementById('v-lista').click()); await espera(700); let vez = 0;  // parou e a pessoa clica Aplicar de novo com a mesma seleção
        await q.route('**/situacao', r => { const x = JSON.parse(r.request().postData()).processos; vez++; return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(vez === 1 ? { ok: true, quantos: 1, pedidos: 2, parou: true, antes: { [x[0]]: 'novo' } } : { ok: true, quantos: 2, pedidos: 2, parou: false, antes: { [x[0]]: 'em_contato', [x[1]]: 'novo' } }) }); });
        await q.route('**/desfazer', r => { mesma = Object.values(JSON.parse(r.request().postData()).antes); return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok": true, "quantos": 2, "pedidos": 2}' }); });
        await q.evaluate(() => { [...document.querySelectorAll('#lista article.item input[type=checkbox]')].slice(0, 2).forEach(c => c.click()); }); await espera(400);
        for (let v = 0; v < 2; v++) { await q.evaluate(() => { const s = document.querySelector('#lote select'); s.value = 'em_contato'; s.dispatchEvent(new Event('change', { bubbles: true })); document.querySelector('#lote button.forte').click(); }); await espera(400);
          await q.evaluate(() => document.querySelector('#janela .botoes .primario').click()); await espera(700); }
        await q.click('.aviso-desfazer button'); await espera(500); await q.close(); }
      confere(mesma && mesma.join() === 'novo,novo', '0.7.60: repetir com a mesma seleção: o Desfazer volta todos ao que eram (' + JSON.stringify(mesma) + ')');
      confere(outro && outro.length === 1, '0.7.60: mudar outro processo depois da parada não mistura os dois Desfazer (' + JSON.stringify(outro) + ')');
      let pedido = null; await p.route('**/desfazer', r => { pedido = JSON.parse(r.request().postData()).antes; const k = Object.keys(pedido); return r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(k.length === 3 ? { ok: true, quantos: 2, pedidos: 3, parou: true, restam: { [ids[1]]: 'novo' } } : { ok: true, quantos: 1, pedidos: 1, parou: false, restam: {} }) }); });
      await p.click('.aviso-desfazer button'); await espera(700); const dv = await texto(p, '.aviso-desfazer');
      confere(Object.keys(pedido).length === 3 && pedido[ids[1]] === 'novo' && pedido[ids[2]] === 'visto' && /^2 de 3 processos voltaram/.test(dv), '0.7.60: o Desfazer cobre os que mudaram nas duas vezes e diz 2 de 3 (' + dv.slice(0, 120) + ')');
      await p.click('.aviso-desfazer button'); await espera(700);
      confere(Object.keys(pedido).join() === ids[1] && await p.evaluate(() => !document.querySelector('.aviso-desfazer')), '0.7.60: Desfazer de novo pede só o que faltava');
      await p.route('**/area-logada/simular', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, quantos: 25, lotes: 1, limite: 25, com_falta: 4000, fora_do_limite: 3975, minutos: 8, pedidos: 25000, na_conta: 5000, cortados: 20000 }) }));
      await p.evaluate(() => { const c = document.querySelector('#lista article.item input[type=checkbox]'); if (!c.checked) c.click(); }); await espera(400);
      await p.evaluate(() => { [...document.querySelectorAll('#lote button')].find(b => /área logada|Preparar|Trazer/i.test(b.textContent)).click(); }); await espera(1200);
      const al = await texto(p, '.al-resumo');
      confere(/Você marcou 25\.000; entram na conta os 5\.000 primeiros\./.test(al), '0.7.60: a área logada diz o teto (' + al.replace(/\n/g, ' ').slice(0, 160) + ')');
      await p.unroute('**/area-logada/simular'); await p.route('**/area-logada/simular', r => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, quantos: 0, lotes: 0, limite: 25, com_falta: 0, fora_do_limite: 0, minutos: 0, pedidos: 25000, na_conta: 5000, cortados: 20000 }) }));
      await p.evaluate(() => { const c = document.querySelector('.al-dados input'); c.click(); }); await espera(900); const an = await texto(p, '.al-resumo');
      confere(/5\.000 primeiros/.test(an) && /Nenhum processo com dado faltando/.test(an), '0.7.60: o teto aparece também quando nada falta nos primeiros (' + an.replace(/\n/g, ' ').slice(0, 160) + ')');
      await p.evaluate(() => { const j = document.getElementById('janela'); if (j.open) j.close(); });
      confere(p._erros.length === 0, '0.7.60 j: nenhum erro ' + p._erros.join(' | ')); await p.close(); }

    // k) 0.7.60: agrupar por empresa com mais de 40 empresas à vista: pede em blocos de 40, sem deixar nenhuma de fora
    { estado = null; mudar = null;
      const letras = n => String.fromCharCode(65 + n % 26) + String.fromCharCode(65 + Math.floor(n / 26) % 26) + 'ora';
      mudar = j => { const m0 = j.itens || []; j.itens = m0.length ? Array.from({ length: 120 }, (_, n) => Object.assign({}, m0[n % m0.length], { id: m0[n % m0.length].id + '-' + n })) : m0; j.itens.forEach((i, n) => { i.empresas = ['Loja ' + letras(n) + ' Fictícia']; i.cnpj_inferido = ''; i.empresa = Object.assign({}, i.empresa, { cnpj: '', razao_social: i.empresas[0], nome_fantasia: '' }); }); }; p = await abrir();
      const blocos = [], pedidas = new Set(); await p.route('**/empresas/processos', r => { const e = JSON.parse(r.request().postData()).empresas; blocos.push(e.length); e.forEach(x => pedidas.add(x.chave)); return r.continue(); });
      await p.evaluate(() => { document.getElementById('v-lista').click(); const s = document.getElementById('agrupar'); s.value = 'empresa'; s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(1500);
      await p.evaluate(() => document.getElementById('b-mais50').click()); await espera(3500);
      const vistas = await p.evaluate(() => [...document.querySelectorAll('section.grupo-emp')].map(x => x.getAttribute('data-k')));
      confere(vistas.length > 50 && blocos.every(n => n <= 40) && vistas.every(k => pedidas.has(k)), '0.7.60: ' + vistas.length + ' empresas à vista, todas pedidas, em blocos de até 40 (' + blocos.join(' + ') + ')');
      confere(blocos.length <= 6, '0.7.60: a pergunta do CNPJ provável não faz a tela pedir as mesmas empresas de novo (' + blocos.length + ' pedidos)'); mudar = null;
      confere(p._erros.length === 0, '0.7.60 j: nenhum erro ' + p._erros.join(' | ')); await p.close(); }

    // l) 0.7.60, linha pronta: a ficha chega ao abrir o cartão, uma vez; falha tem "Tentar de novo"; apagado sai da Lista; nada fora da
    // ficha lê campo que a linha não tem (vigia: qualquer leitura de campo só da ficha, enquanto ela não chegou, é anotada)
    { estado = null; mudar = null;
      const vigia = () => { window._faltou = {}; const j0 = Response.prototype.json; let campos = null;
        const olhar = (o, soFicha, dono) => new Proxy(o, { get(x, k) { if (typeof k === 'string' && soFicha.has(k) && !(k in x)) window._faltou[dono + '.' + k] = (new Error().stack || '').split('\n').slice(2, 5).join(' < ').slice(0, 300); return x[k]; } });
        Response.prototype.json = async function () { const d = await j0.call(this);
          if (d && d.formato === 2 && d.itens.length) {
            if (!campos) { const f = (await j0.call(await fetch('/ficha?processo=' + encodeURIComponent(d.itens[0].id), { headers: { 'X-LexSuite': '1' } }))).item, l = d.itens[0]; const so = (a, b) => new Set(Object.keys(a).filter(k => !(k in b)));
              campos = { i: so(f, l), e: so(f.empresa, l.empresa), c: new Set(['ajuizado', 'classe', 'assuntos', 'orgao', 'marcos', 'pub1', 'pubN', 'dias_publicacao', 'atualizado_em']) }; window._campos = campos.i.size + campos.e.size; }
            d.itens = d.itens.map(i => { i.empresa = olhar(i.empresa, campos.e, 'empresa'); i.cnj = olhar(i.cnj, campos.c, 'cnj'); return olhar(i, campos.i, 'item'); });
          }
          return d; }; };
      p = await abrir(vigia); const pedidas = []; let modo = 'ok';
      await p.route('**/ficha?*', async r => { if (r.request().url().includes('processo=')) pedidas.push(decodeURIComponent(r.request().url().split('processo=')[1]));
        if (modo === 'erro') return r.fulfill({ status: 503, contentType: 'application/json', body: '{"ok": false, "ocupado": true}' });
        if (modo === 'apagado') return r.fulfill({ status: 200, contentType: 'application/json', body: '{"ok": false, "motivo": "apagado"}' });
        await espera(700); return r.continue(); });
      await p.evaluate(() => document.getElementById('v-lista').click()); await espera(900);
      // passeio por tudo o que usa a Lista sem abrir ficha: filtros, ordens, agrupar, busca geral, seleção, Painel
      const mexer = (id, v) => p.evaluate(([i, x]) => { const s = document.getElementById(i); if (!s) return; s.value = x; s.dispatchEvent(new Event('change', { bubbles: true })); s.dispatchEvent(new Event('input', { bubbles: true })); }, [id, v]);
      for (const o of ['ajuizado', 'ajuizado_asc', 'valor', 'recentes', 'porte', 'empresa', 'vara', 'situacao', 'hora']) { await mexer('ordem', o); await espera(60); }
      await p.evaluate(() => document.getElementById('b-mais-filtros').click()); await espera(300);
      const selects = await p.evaluate(() => ['f-valor-sel', 'f-idade', 'f-andamento', 'f-contato'].map(i => [i, [...document.getElementById(i).options].map(o => o.value)]));
      const varias = await p.evaluate(async () => { let n = 0; for (const k of ['trib', 'sit', 'area', 'frente', 'data', 'vara', 'setor', 'porte', 'uf', 'cidade', 'sinal']) { const cx = () => document.querySelector('#f-' + k + ' .multi-painel input[type=checkbox]'); if (!cx()) continue; n++; for (let v = 0; v < 2; v++) { cx().click(); await new Promise(r => setTimeout(r, 40)); } } for (const i of ['f-gig', 'f-exc', 'f-cnpj', 'f-valor']) for (let v = 0; v < 2; v++) { document.getElementById(i).click(); await new Promise(r => setTimeout(r, 40)); } return n; });
      for (const [id, vals] of selects) { for (const v of vals) { await mexer(id, v); await espera(40); } await mexer(id, vals[0]); }
      await mexer('agrupar', 'empresa'); await espera(500); await mexer('agrupar', ''); await espera(200);
      await p.evaluate(() => { const b = document.getElementById('f-busca'); { b.value = 'fict'; b.dispatchEvent(new Event('input', { bubbles: true })); } }); await espera(500);
      await p.evaluate(() => { const b = document.getElementById('f-busca'); { b.value = ''; b.dispatchEvent(new Event('input', { bubbles: true })); } }); await espera(400);
      await p.evaluate(() => document.getElementById('v-painel').click()); await espera(900); await p.evaluate(() => document.getElementById('v-lista').click()); await espera(700);
      const f0 = await p.evaluate(() => [window._campos, window._faltou]);
      confere(f0[0] > 15 && varias > 5 && Object.keys(f0[1]).length === 0, '0.7.60: ' + (selects.length + varias + 4) + ' filtros, 9 ordens, agrupar, busca e Painel não leem nenhum dos ' + f0[0] + ' campos que só a ficha tem ' + JSON.stringify(f0[1]).slice(0, 600));
      confere(pedidas.length === 0, '0.7.60: sem abrir cartão, nenhuma ficha é pedida');
      const abrirCartao = n => p.evaluate(k => document.querySelectorAll('#lista article.item .cab')[k].click(), n), ficha = n => p.evaluate(k => document.querySelectorAll('#lista article.item .ficha')[k].innerText, n);
      await abrirCartao(0); await espera(150); const f1 = await ficha(0); await espera(1500); const f2 = await ficha(0);
      confere(/Carregando a ficha/.test(f1) && !/Razão social/i.test(f1), '0.7.60: ao abrir, "Carregando a ficha…" (' + f1.slice(0, 60) + ')');
      confere(/Razão social/i.test(f2) && /Abrir consulta no PJe/i.test(f2) && !/Carregando a ficha/.test(f2) && pedidas.length === 1, '0.7.60: a ficha chega inteira, com um pedido só (' + pedidas.length + ')');
      await abrirCartao(0); await espera(200); await abrirCartao(0); await espera(300);
      confere(pedidas.length === 1 && /Razão social/i.test(await ficha(0)), '0.7.60: fechar e abrir de novo não pede outra vez');
      modo = 'erro'; await abrirCartao(1); await espera(500); const f3 = await ficha(1); modo = 'ok';
      confere(/Não foi possível abrir esta ficha agora/.test(f3) && /Tentar de novo/.test(f3), '0.7.60: falhou, a ficha diz e oferece "Tentar de novo" (' + f3.slice(0, 90).replace(/\n/g, ' ') + ')');
      await p.evaluate(() => [...document.querySelectorAll('#lista article.item')][1].querySelector('.ficha button').click()); await espera(1500);
      confere(/Razão social/i.test(await ficha(1)), '0.7.60: "Tentar de novo" traz a ficha');
      modo = 'apagado'; const n0 = await p.evaluate(() => document.querySelectorAll('#lista article.item').length), t2 = await p.evaluate(() => document.querySelectorAll('#lista article.item .nome')[2].closest('article').querySelector('.num-proc').textContent);
      await abrirCartao(2); await espera(700); const resta = await p.evaluate(x => [document.querySelectorAll('#lista article.item').length, [...document.querySelectorAll('#lista .num-proc')].some(e => e.textContent === x)], t2);
      confere(!resta[1], '0.7.60: processo que não existe mais sai da Lista (' + n0 + ' para ' + resta[0] + ')');
      modo = 'erro'; await p.evaluate(() => { const s = document.getElementById('periodo'); s.value = '90'; if (s.value !== '90') throw new Error('sem 90 dias'); s.dispatchEvent(new Event('change', { bubbles: true })); }); await espera(2500);
      const f5 = await p.evaluate(() => ([...document.querySelectorAll('#lista article.item .ficha')].find(f => !f.hidden) || {}).innerText || '');
      confere(/pode estar desatualizada/.test(f5) && /Razão social/i.test(f5) && /Tentar de novo/.test(f5), '0.7.60: recarregou e a ficha nova não veio: a antiga fica e diz que pode estar desatualizada (' + f5.slice(0, 110).replace(/\n/g, ' ') + ')');
      confere(p._erros.filter(e => !/503/.test(e)).length === 0, '0.7.60 l: nenhum erro ' + p._erros.join(' | ')); await p.close();
      p = await abrir(() => { try { localStorage.setItem('lexsuite:idioma', 'en'); } catch (e) {} }); await p.route('**/ficha?*', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{}' }));
      await p.evaluate(() => document.getElementById('v-lista').click()); await espera(700); await p.evaluate(() => document.querySelector('#lista article.item .cab').click()); await espera(500);
      const en = await p.evaluate(() => document.querySelector('#lista article.item .ficha').innerText); confere(/This profile could not be opened right now/.test(en) && /Try again/.test(en), '0.7.60: em inglês (' + en.slice(0, 90).replace(/\n/g, ' ') + ')'); await p.close(); }

    // m) 0.7.60: "Baixar a lista" com as linhas prontas dá o mesmo arquivo do caminho antigo, em blocos, com o andamento no botão
    { estado = null; mudar = null;
      const guardarCsv = () => { const c = URL.createObjectURL; window._csv = []; URL.createObjectURL = b => { b.text().then(x => window._csv.push(x)); return c.call(URL, b); }; };
      const baixar = async () => { p = await abrir(guardarCsv); await p.evaluate(() => document.getElementById('v-lista').click()); await espera(700); };
      await baixar(); const blocos = [], botao = []; await p.route('**/fichas', async r => { blocos.push(JSON.parse(r.request().postData()).processos.length); botao.push(await p.evaluate(() => [document.getElementById('exportar').textContent, document.getElementById('exportar').disabled])); await espera(200); return r.continue(); });
      await p.evaluate(() => document.getElementById('exportar').click()); await espera(1800); const novo = await p.evaluate(() => window._csv[0] || ''), depois = await p.evaluate(() => [document.getElementById('exportar').textContent, document.getElementById('exportar').disabled]);
      confere(blocos.length === 1 && /^Preparando a lista… \d+ %$/.test(botao[0][0]) && botao[0][1] === true && /Baixar a lista/.test(depois[0]) && !depois[1], '0.7.60: Baixar a lista pede as fichas e mostra o andamento (' + JSON.stringify(botao[0]) + ' depois ' + depois[0] + ')');
      await p.unroute('**/fichas'); await p.route('**/fichas', async r => { const resp = await r.fetch(), j = await resp.json(); j.itens.pop(); r.fulfill({ response: resp, body: JSON.stringify(j) }); }); await p.evaluate(() => document.getElementById('exportar').click()); await espera(1200);
      const semUm = await p.evaluate(() => [window._csv.pop().split('\r\n').length, document.body.innerText.match(/1 processo não está mais neste computador[^\n]*/)]);
      confere(semUm[0] === novo.split('\r\n').length - 1 && semUm[1], '0.7.60: processo apagado no meio fica fora do arquivo, e a tela avisa (' + JSON.stringify(semUm) + ')');
      await p.unroute('**/fichas'); await p.route('**/fichas', r => r.fulfill({ status: 503, contentType: 'application/json', body: '{}' })); await p.evaluate(() => document.getElementById('exportar').click()); await espera(700);
      confere(await p.evaluate(() => window._csv.length === 1 && !document.getElementById('exportar').disabled && /Baixar a lista/.test(document.getElementById('exportar').textContent)), '0.7.60: se falhar, não baixa arquivo pela metade e o botão volta'); await p.close();
      p = await abrir(guardarCsv); await p.unroute('**/dados*');  // o caminho antigo: a mesma resposta com os itens inteiros
      await p.route('**/dados*', async r => { const resp = await r.fetch(), j = await resp.json(); const f = await (await p.request.post(new URL('/fichas', r.request().url()).href, { headers: { 'X-LexSuite': '1' }, data: { processos: j.itens.map(i => i.id) } })).json(); const exc = Object.fromEntries(j.itens.map(i => [i.id, i.excluida])); j.itens = f.itens; j.itens.forEach(i => { delete i.ficha; i.excluida = exc[i.id]; }); delete j.formato; r.fulfill({ response: resp, body: JSON.stringify(j) }); });
      await p.reload(); await espera(2000); await p.evaluate(() => document.getElementById('v-lista').click()); await espera(700); await p.evaluate(() => document.getElementById('exportar').click()); await espera(700);
      const antigo = await p.evaluate(() => window._csv[0] || ''); const n = antigo.split('\r\n').length;
      confere(n > 5 && novo === antigo, '0.7.60: o arquivo baixado é igual ao do caminho antigo (' + n + ' linhas, ' + novo.length + ' e ' + antigo.length + ' caracteres)'); await p.close(); }

    // n) 0.7.60: Arquivo por blocos: diz quantos de quantos, "Mostrar mais" acrescenta sem repetir, a busca vem em blocos e a ficha abre
    for (const en of [false, true]) { estado = null; mudar = null; p = await abrir(en ? () => { try { localStorage.setItem('lexsuite:idioma', 'en'); } catch (e) {} } : null); await p.unroute('**/dados*');
      const pedidos = []; let falha = false, demora = 0, preparando = false, semTotal = false;
      await p.route('**/dados*', async r => { const u = new URL(r.request().url()); if (u.searchParams.get('visao') !== 'arquivo') return r.continue();
        const c = u.searchParams.get('cursor') || '', q = u.searchParams.get('q') || ''; pedidos.push([q, c]);
        if (falha && c) return r.fulfill({ status: 503, contentType: 'application/json', body: '{"ok": false}' });
        u.searchParams.delete('cursor'); const resp = await r.fetch({ url: u.href }), j = await resp.json(), t0 = j.itens; if (demora && (c || q === 'ltda')) await espera(demora);
        j.itens = c ? t0.slice(11) : t0.slice(0, 12); j.arquivo_total = c ? null : t0.length; j.cursor = c || t0.length <= 12 ? '' : '["2026-12-01 a+b",12]'; j.arquivo_busca = q; j.formato = 2; if (semTotal) j.arquivo_total = null; if (preparando) { delete j.formato; j.cursor = ''; j.arquivo_total = 9000; j.arquivo_preparando = true; } r.fulfill({ response: resp, body: JSON.stringify(j) }).catch(() => {}); });
      await p.evaluate(() => document.getElementById('v-arquivo').click()); await espera(1200);
      const info = () => texto(p, '#arquivo-info'), mais = () => p.evaluate(() => { const b = document.getElementById('b-arq-mais'); return b ? [b.textContent, b.disabled] : null; }), clicar = () => p.evaluate(() => document.getElementById('b-arq-mais').click());
      const i1 = await info(), m1 = await mais(), tot = Number((i1.match(/(?:recentes de|recent out of) ([\d.,]+)/) || [])[1]);
      confere(en ? /Showing the 12 most recent out of \d+\. The filters apply to what is on the screen; the search covers everything\./.test(i1) && m1[0] === 'Show 5 thousand more' : /Mostrando os 12 mais recentes de \d+\. Os filtros valem para os que estão na tela; a busca procura em tudo\./.test(i1) && m1[0] === 'Mostrar mais 5 mil', '0.7.60: o Arquivo diz quantos de quantos (' + i1.slice(-170).replace(/\n/g, ' ') + ' ' + m1 + ')');
      // sem os textos da busca prontos (logo depois de atualizar, ou disco cheio): a tela diz que cortou e quando muda; a busca vale com 2 letras
      const procura = async v => { await p.evaluate(x => { const b = document.getElementById('f-busca'); b.value = x; b.dispatchEvent(new Event('input', { bubbles: true })); }, v); await espera(1500); return (await info()).replace(/\n/g, ' '); };
      preparando = true; const i7 = await procura('em'); preparando = false;
      confere(pedidos.slice(-1)[0][0] === 'em' && !(await mais()) && (en ? /9,000 case\(s\) with "em"\. Showing 12 of them\. "Show more" appears once the next reading finishes/ : /9\.000 processo\(s\) com "em"\. Mostrando 12 deles\. "Mostrar mais" aparece quando a próxima leitura terminar/).test(i7), '0.7.60: busca ainda sendo preparada: diz quantos mostra e quando muda (' + i7.slice(-200) + ')');
      semTotal = true; const i8 = await procura(''); semTotal = false;
      confere((en ? /Showing the 12 most recent\. The filters apply/ : /Mostrando os 12 mais recentes\. Os filtros valem/).test(i8) && !/null|NaN/.test(i8), '0.7.60: sem o total certo, não inventa um (' + i8.slice(-120) + ')');
      if (en) { await p.close(); continue; }
      await procura('em'); await procura('');  // volta ao começo, com total
      falha = true; await clicar(); await espera(700); const m2 = await mais();
      confere(m2 && m2[0] === 'Mostrar mais 5 mil' && !m2[1] && /mais recentes de/.test(await info()), '0.7.60: falhou, o que já estava na tela fica e o botão volta (' + m2 + ')'); falha = false;
      demora = 900; await clicar(); await espera(250); const m3 = await mais(); await espera(1500); demora = 0;
      confere(m3[1] && /Carregando/.test(m3[0]), '0.7.60: enquanto carrega, o botão diz e não aceita outro clique (' + m3 + ')');
      const ids = await p.evaluate(() => { const n = document.getElementById('b-mais50') || null; for (let k = 0; k < 9 && document.getElementById('b-mais50') && document.getElementById('b-mais50').offsetParent; k++) document.getElementById('b-mais50').click(); return [...document.querySelectorAll('#lista article.item .num-proc')].map(e => e.textContent); });
      confere(pedidos.filter(x => x[1]).slice(-1)[0][1] === '["2026-12-01 a+b",12]' && !(await mais()) && !/mais recentes de/.test(await info()), '0.7.60: o cursor volta inteiro; no fim, não há mais aviso nem botão');
      confere(ids.length >= 12 && new Set(ids).size === ids.length && (ids.length === tot || ids.length >= 38), '0.7.60: os blocos se somam sem repetir (' + ids.length + ' de ' + tot + ')');
      await p.evaluate(() => document.querySelector('#lista article.item .cab').click()); await espera(900);
      confere(/Razão social/i.test(await p.evaluate(() => document.querySelector('#lista article.item .ficha').innerText)), '0.7.60: a ficha abre também no Arquivo');
      const buscar = v => p.evaluate(x => { const b = document.getElementById('f-busca'); b.value = x; b.dispatchEvent(new Event('input', { bubbles: true })); }, v);
      await p.evaluate(() => { document.getElementById('v-painel').click(); }); await espera(300); await p.reload(); await espera(1800); await p.evaluate(() => document.getElementById('v-arquivo').click()); await espera(1000);
      await buscar('empresa'); await espera(1600); const i4 = await info(), m4 = await mais();
      confere(/Busca no programa: \d+ processo\(s\) com "empresa"\. Mostrando os 12 mais recentes\./.test(i4) && m4 && m4[0] === 'Mostrar mais mil', '0.7.60: a busca diz o total e mostra os mais recentes (' + i4.slice(-120).replace(/\n/g, ' ') + ' ' + m4 + ')');
      demora = 1500; await clicar(); await espera(200); await buscar(''); await espera(3000); demora = 0;
      confere(/Mostrando os 12 mais recentes de/.test(await info()), '0.7.60: o bloco de uma busca que a pessoa já largou não entra na tela (' + (await info()).slice(-120).replace(/\n/g, ' ') + ')');
      demora = 1500; await buscar('ltda'); await espera(1000); await p.evaluate(() => { const b = document.getElementById('b-arq-mais'); if (b) b.click(); }); await espera(3200); demora = 0;
      confere(/Busca no programa: \d+ processo\(s\) com "ltda"/.test(await info()), '0.7.60: "Mostrar mais" com uma busca a caminho não descarta a busca (' + (await info()).slice(-120).replace(/\n/g, ' ') + ')');
      confere(p._erros.filter(e => !/503/.test(e)).length === 0, '0.7.60 n: nenhum erro ' + p._erros.join(' | ')); await p.close(); }
  }

  await b.close();
  console.log(res.join('\n'));
  console.log(falhas ? `\n${falhas} FALHA(S)` : '\nTUDO OK');
  process.exit(falhas ? 1 : 0);
})().catch(e => { console.log(res.join('\n')); console.log('ERRO NO ROTEIRO:', e.message); process.exit(1); });
