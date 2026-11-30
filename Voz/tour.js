// Passeio por todas as telas fora dos jogos, para gravar o que a narração fala.
window.tour = async () => {
  const q = s => document.querySelector(s), qq = s => [...document.querySelectorAll(s)];
  const clicar = async (el, ms = 120) => { if (el) { el.click(); await espera(ms); } };
  const fecharJanela = async () => { const b = q('.modal-fundo [data-resp="sim"]'); if (b) await clicar(b); };
  const ctx = c => { window.__ctx = 'tour/' + c; };

  // 1. apresentação (primeira vez)
  ctx('onboarding'); ir('onboarding'); await espera(300);
  await clicar(q('#pular'), 200); await clicar(q('.modal-fundo [data-resp="sim"]'), 200);   // "Continuar vendo"
  for (let i = 0; i < 3; i++) await clicar(q('#avancar'), 250);
  ctx('ajuda'); await espera(300);
  await clicar(q('.modal-fundo [data-resp="nao"]'), 300);
  await clicar(q('#troca-video'), 300);
  ir('ajuda', {}); await espera(200); await clicar(q('.modal-fundo [data-resp="sim"]'), 300);
  ir('inicio'); await espera(300);

  // 2. início: mascote (todas as frases), coração
  ctx('inicio');
  for (let i = 0; i < 260; i++) { await clicar(q('#mascote'), 15); }
  await clicar(q('#coracao'), 200);

  // 3. jogos: carrossel e dificuldades
  ctx('jogos'); ir('jogos'); await espera(300);
  for (let i = 0; i < 12; i++) await clicar(q('#proximo'), 120);
  for (const b of qq('[data-dif]')) await clicar(b, 120);

  // 4. visual: cada coleção e cada item
  ctx('visual'); estado.moedas = 37; ir('visual'); await espera(300);
  const colecoes = qq('[data-col]').map(b => b.dataset.col);
  for (const col of colecoes) {
    await clicar(q(`[data-col="${col}"]`), 150);
    const itens = qq('[data-loja]').map(b => [b.dataset.loja, b.dataset.tipo]);
    for (const [id] of itens) { await clicar(q(`[data-loja="${id}"]`), 40); }
    await clicar(q('#voltar-colecoes'), 120);
  }
  // compra (janela de confirmação)
  estado.moedas = 900;
  ir('visual'); await espera(200);
  await clicar(q('[data-col]'), 150);
  const naoTem = qq('[data-loja]').find(b => !estado.comprados.includes(b.dataset.loja));
  if (naoTem) { await clicar(naoTem, 100); await clicar(q('#comprar'), 200); await clicar(q('.modal-fundo [data-resp="sim"]'), 400); }

  // 5. progresso
  ctx('progresso'); ir('progresso'); await espera(300);
  for (const b of qq('[data-dif]')) await clicar(b, 120);
  for (const b of qq('[data-abrir]')) { await clicar(b, 200); await fecharJanela(); }

  // 6. conquistas
  ctx('conquistas'); ir('conquistas'); await espera(300);
  for (const id of qq('[data-c]').map(b => b.dataset.c)) { await clicar(q(`[data-c="${id}"]`), 60); await fecharJanela(); }

  // 7. caderno, cartões e revisão (abre todos os cartões antes)
  ctx('caderno');
  for (const m of MATERIAS) for (const c of CONHECIMENTOS[m.nome]) if (c.fase) { const [j, f] = c.fase.split(':'); estado.historico.push({ jogo: j, fase: f, data: Date.now() - 1000, tentativas: 3, estrelas: 3, vitoria: true, dificuldade: 'medio' }); }
  ir('caderno'); await espera(300);
  for (const m of MATERIAS) {
    ir('caderno', m.nome); await espera(200);
    for (const k of qq('[data-k]').map(b => b.dataset.k)) await clicar(q(`[data-k="${k}"]`), 30);
    for (let rodada = 0; rodada < 6; rodada++) {
      ir('revisao', m.nome); await espera(200);
      for (let p = 0; p < 6; p++) {
        const ops = qq('[data-o]'); if (!ops.length) break;
        await clicar(ops[rodada % ops.length], 120);
        await clicar(q('#proxima'), 200);
      }
      await espera(200);
    }
  }

  // 8. configurações
  ctx('config'); ir('inicio'); await espera(200);
  abrirConfig(); await espera(300);
  for (const b of qq('[data-t]')) { await clicar(b, 150); await clicar(b, 150); }
  for (const b of qq('[data-vol]')) await clicar(b, 120);
  await clicar(q('#apagar'), 200);
  { const s = q('.modal-fundo:last-child [data-resp="nao"]'); if (s) await clicar(s, 200); }
  q('.modal-fundo')?.remove();

  // 9. "Como jogar", ouvir e sair de cada jogo
  for (const id of Object.keys(JOGOS)) {
    ctx('como-jogar/' + id);
    estado.dificuldade = 'medio';
    ir('jogo', id); await espera(400);
    await clicar(q('#como-jogar'), 200);
    await ateQue(() => !q('#entendi') || q('.pontos-demo i:last-child.on'), 30000).catch(() => {});
    await espera(1500);
    await clicar(q('#entendi'), 200);
    await clicar(q('#ouvir'), 200);
    await clicar(q('#sair'), 250);
    await clicar(q('.modal-fundo [data-resp="sim"]'), 200);   // continuar jogando
  }
  ir('inicio');
  return 'tour ok';
};
'tour carregado'
