window.espera = ms => new Promise(r => setTimeout(r, ms));
window.ateQue = async (c, max = 20000) => { const t = Date.now(); while (!c()) { if (Date.now() - t > max) throw new Error('tempo'); await espera(70); } };
const fim = () => document.querySelector('.resultado');
const centavos = s => Math.round(parseFloat(s.replace('R$', '').replace(',', '.').trim()) * 100);
const pressionar = async (sel, ms) => { const b = document.querySelector(sel); b.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); await espera(ms); b.dispatchEvent(new PointerEvent('pointerup', { bubbles: true })); await espera(80); };
const arrastarPara = (el, alvo, dy = 1) => { const a = el.getBoundingClientRect(), m = alvo.getBoundingClientRect();
  el.dispatchEvent(new PointerEvent('pointerdown', { clientX: a.left + a.width / 2, clientY: a.top + dy, bubbles: true, pointerId: 1 }));
  document.dispatchEvent(new PointerEvent('pointermove', { clientX: m.left + m.width / 2, clientY: m.top + m.height / 2, bubbles: true, pointerId: 1 }));
  document.dispatchEvent(new PointerEvent('pointerup', { clientX: m.left + m.width / 2, clientY: m.top + m.height / 2, bubbles: true, pointerId: 1 })); };
const notas = []; const orig = tocarSino; tocarSino = m => { notas.push(m); orig(m); };
window.robo = {
  async caca() {
    const letras = [...document.querySelectorAll('.letra')], N = Math.round(Math.sqrt(letras.length));
    const G = (r, c) => (r >= 0 && r < N && c >= 0 && c < N) ? letras[r * N + c] : null;
    const toque = el => { const b = el.getBoundingClientRect(); const o = { clientX: b.left + b.width / 2, clientY: b.top + b.height / 2, bubbles: true, pointerId: 1 };
      const g = document.querySelector('#grade'); g.dispatchEvent(new PointerEvent('pointerdown', o)); g.dispatchEvent(new PointerEvent('pointerup', o)); };
    const dirs = [[0,1],[1,0],[1,1],[-1,1],[0,-1],[-1,0],[-1,-1],[1,-1]];
    for (const p of [...document.querySelectorAll('[data-p]')].map(s => s.dataset.p)) {
      const w = semAcento(p); let par = null;
      for (let r = 0; r < N && !par; r++) for (let c = 0; c < N && !par; c++) for (const [dr, dc] of dirs)
        if ([...w].every((ch, i) => G(r + dr*i, c + dc*i)?.querySelector('img').alt === ch)) { par = [G(r, c), G(r + dr*(w.length-1), c + dc*(w.length-1))]; break; }
      toque(par[0]); toque(par[1]); await espera(100);
    }
  },
  async conexao() {
    document.querySelector('#comecar').click();
    while (!fim()) {
      await ateQue(() => fim() || document.querySelector('[data-r]:not(.ok)'));
      if (fim()) break;
      for (const w of [...document.querySelectorAll('[data-r]')]) {
        const grupo = FASES_CONEXAO.flatMap(f => f.conjuntos.map(conjuntoConexao)).flat().find(p => p[1] === w.dataset.r)[0];
        document.querySelector(`[data-l="${grupo}"]`).click(); w.click(); await espera(40);
      }
      await ateQue(() => fim() || !document.querySelector('[data-r].ok'), 5000).catch(() => {});
    }
  },
  async memoria() {
    const cartas = [...document.querySelectorAll('.carta')];
    await ateQue(() => cartas.every(c => c.getAttribute('aria-label') !== 'Carta virada'));
    const pont = new Map(Array.from({ length: 20 }, (_, k) => [arteURL(desenhoPontinhos(k + 1)), k + 1]));
    const chave = c => {
      const l = c.getAttribute('aria-label'), img = c.querySelector('.frente img');
      if (img && pont.has(img.getAttribute('src'))) return 'n' + pont.get(img.getAttribute('src'));
      let m;
      if ((m = l.match(/^(\d+) lados$/))) return FIGURAS.find(f => f.lados === +m[1] && ['triangulo', 'quadrado', 'pentagono', 'hexagono'].includes(f.id)).nome;
      if ((m = l.match(/^(\d+) mais (\d+)$/))) return 'n' + (+m[1] + +m[2]);
      if ((m = l.match(/^(\d+) menos (\d+)$/))) return 'n' + (+m[1] - +m[2]);
      if ((m = l.match(/^Dobro de (\d+)$/))) return 'n' + 2 * m[1];
      if ((m = l.match(/^Triplo de (\d+)$/))) return 'n' + 3 * m[1];
      if ((m = l.match(/^Metade de (\d+)$/))) return 'n' + m[1] / 2;
      if (/^\d+$/.test(l)) return 'n' + l;
      for (let n = 1; n < 100; n++) if (porExtenso(n) === l) return 'n' + n;
      return l;
    };
    const grupos = {};
    cartas.forEach(c => (grupos[chave(c)] = grupos[chave(c)] || []).push(c));
    if (Object.values(grupos).some(g => g.length !== 2)) throw new Error('par errado: ' + JSON.stringify(Object.keys(grupos)));
    await ateQue(() => !document.querySelector('#aviso-mem'));
    for (const [a, b] of Object.values(grupos)) { a.click(); await espera(60); b.click(); await espera(220); }
  },
  async mercadinho() {
    while (!fim()) {
      await ateQue(() => fim() || (document.querySelector('#conferir') && !document.querySelector('#conferir').disabled));
      if (fim()) break;
      const escolher = document.querySelectorAll('.produto.escolher');
      if (escolher.length) {
        const alvo = centavos(document.querySelector('.pedido-txt img').alt);
        const precos = [...escolher].map(b => centavos(b.getAttribute('aria-label').split(', ')[1]));
        let par; for (let i = 0; i < precos.length && !par; i++) for (let j = i + 1; j < precos.length; j++) if (precos[i] + precos[j] === alvo) { par = [i, j]; break; }
        escolher[par[0]].click(); escolher[par[1]].click();
      } else {
        const linhas = [...document.querySelectorAll('.pedido-linha')];
        let alvo;
        if (linhas.length === 1) alvo = [...document.querySelectorAll('.produto.pedido > img:last-child')].reduce((s, i) => s + centavos(i.alt), 0);
        else alvo = centavos(linhas[1].querySelectorAll('img')[0].alt) - centavos(linhas[0].querySelector('img:last-child').alt);
        for (const d of DINHEIRO) while (alvo >= d.v) { arrastarPara(document.querySelector(`.carteira [data-v="${d.v}"]`), document.querySelector('#mesa'), 5); alvo -= d.v; }
      }
      document.querySelector('#conferir').click();
      await espera(1500);
    }
  },
  async balanca() {
    while (!fim()) {
      await ateQue(() => fim() || (document.querySelector('.opcao') && !document.querySelector('.opcao.certa')));
      if (fim()) break;
      const alt = document.querySelector('.equacao img').alt;
      const nums = alt.match(/\d+/g).map(Number), rep = (alt.match(/peso que falta/g) || []).length;
      document.querySelector(`[data-o="${(nums[0] - nums.slice(1).reduce((a, b) => a + b, 0)) / rep}"]`).click();
      await espera(200);
    }
  },
  async aparelhos() {
    const nomeFase = document.querySelector('.fase-nome b').textContent; const lista = JOGOS.aparelhos.fases.find(f => f.nome === nomeFase).tarefas[estado.dificuldade];
    const passos = {
      ligar: async () => { await pressionar('[data-b="energia"]', 1350); },
      'ligar-tablet': async () => { await pressionar('[data-b="energia"]', 1350); },
      bloquear: async () => { await pressionar('[data-b="energia"]', 100); },
      'bloquear-tablet': async () => { await pressionar('[data-b="energia"]', 100); },
      carregar: async () => { arrastarPara(document.querySelector('#cabo'), document.querySelector('#entrada')); },
      desligar: async () => { await pressionar('[data-b="energia"]', 1350); document.querySelector('[data-a="desligar"]').click(); },
      reiniciar: async () => { await pressionar('[data-b="energia"]', 1350); document.querySelector('[data-a="reiniciar"]').click(); },
      'reiniciar-tablet': async () => { await pressionar('[data-b="energia"]', 1350); document.querySelector('[data-a="reiniciar"]').click(); },
      'volume-baixar': async () => { for (let k = 0; k < 3; k++) { document.querySelector('[data-b="menos"]').click(); await espera(50); } },
      'volume-aumentar': async () => { for (let k = 0; k < 4; k++) { document.querySelector('[data-b="mais"]').click(); await espera(50); } },
      'desligar-tablet': async () => { await pressionar('[data-b="energia"]', 1350); document.querySelector('[data-a="desligar"]').click(); },
      'volume-meio': async () => { for (let k = 0; k < 2; k++) { document.querySelector('[data-b="menos"]').click(); await espera(50); } },
      'carregar-e-ligar': async () => { arrastarPara(document.querySelector('#cabo'), document.querySelector('#entrada')); await espera(150); await pressionar('[data-b="energia"]', 1350); },
      'abrir-pasta': async () => { document.querySelector('[data-a="pasta"]').click(); await espera(40); document.querySelector('[data-a="pasta"]').click(); },
      'desligar-computador': async () => { document.querySelector('[data-a="menu-pc"]').click(); await espera(40); document.querySelector('[data-a="desligar"]').click(); }
    };
    for (let k = 0; k < lista.length; k++) { await ateQue(() => document.querySelector('#prog')?.textContent === `${k + 1}/${lista.length}`); await espera(150); await passos[lista[k]](); }
  },
  async historia() {
    while (!fim()) {
      await ateQue(() => fim() || [...document.querySelectorAll('.carta-tempo')].some(b => !b.disabled));
      if (fim()) break;
      const n = document.querySelectorAll('.carta-tempo').length, contrario = !!document.querySelector('.ao-contrario');
      for (let i = 0; i < n; i++) { document.querySelector(`.carta-tempo[data-k="${contrario ? n - 1 - i : i}"]`).click(); await espera(50); }
      await ateQue(() => fim() || [...document.querySelectorAll('.carta-tempo')].some(b => !b.disabled), 9000);
    }
  },
  async geografia() {
    while (!fim()) {
      await ateQue(() => fim() || document.querySelector('.mapa'));
      if (fim()) break;
      const cols = +document.querySelector('.mapa').style.gridTemplateColumns.match(/repeat\((\d+)/)[1];
      const tipoDe = new Map(Object.keys(ARTE).filter(k => k.startsWith('mapa-')).map(k => [arteURL(ARTE[k]), k]));
      const tipo = [...document.querySelectorAll('.mapa > img')].map(i => tipoDe.get(i.getAttribute('src'))); const chao = tipo.includes('mapa-calcada') ? 'mapa-calcada' : 'mapa-grama';
      const icones = [...document.querySelectorAll('#destino-mapa img')].map(i => tipoDe.get(i.getAttribute('src'))).filter(Boolean);
      const destinoId = icones[icones.length - 1], paradaId = icones.length > 1 ? icones[0] : null;
      const lado = parseInt(document.querySelector('#mascote-mapa').style.width);
      const mt = document.querySelector('#mascote-mapa').style.transform.match(/translate\((\d+)px, (\d+)px\)/);
      let pos = (+mt[2] / lado) * cols + (+mt[1] / lado);
      const bfs = (de, ate, pode) => { const prev = new Map([[de, null]]), fila = [de]; const dirs = { cima: -cols, baixo: cols, esquerda: -1, direita: 1 };
        while (fila.length) { const p = fila.shift(); if (p === ate) break; for (const [nome, d] of Object.entries(dirs)) { const q = p + d;
          if (q < 0 || q >= tipo.length || prev.has(q)) continue; if ((nome === 'esquerda' && p % cols === 0) || (nome === 'direita' && p % cols === cols - 1)) continue;
          if (!pode(q)) continue; prev.set(q, [p, nome]); fila.push(q); } }
        const cam = []; let c = ate; while (prev.get(c)) { cam.unshift(prev.get(c)[1]); c = prev.get(c)[0]; } return cam; };
      const fimIdx = tipo.indexOf(destinoId), parIdx = paradaId ? tipo.indexOf(paradaId) : -1;
      const cams = parIdx >= 0 ? [bfs(pos, parIdx, q => tipo[q] === chao || q === parIdx), bfs(parIdx, fimIdx, q => tipo[q] === chao || q === parIdx || q === fimIdx)] : [bfs(pos, fimIdx, q => tipo[q] === chao || q === fimIdx)];
      for (const cam of cams) for (const d of cam) { document.querySelector(`[data-dir="${d}"]`).click(); await espera(30); }
      await espera(1800);
    }
  },
  async maestro() {
    while (!fim()) {
      await ateQue(() => fim() || document.querySelector('#vez')?.textContent === 'Ouça o maestro...');
      if (fim()) break;
      notas.length = 0;
      await ateQue(() => document.querySelector('#vez').textContent.startsWith('Sua vez'));
      let seq = [...notas]; if (document.querySelector('#vez').textContent.includes('fim')) seq.reverse();
      for (const m of seq) { document.querySelector(`[data-sino="${NOTAS_MAESTRO.findIndex(n => n.midi === m)}"]`).dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); await espera(60); }
      await espera(1700);
    }
  },
  async atelie() {
    while (!fim()) {
      await ateQue(() => fim() || document.querySelector('.pedido-cor'));
      if (fim()) break;
      const nome = document.querySelector('.pedido-cor b').textContent.split(' de ').pop();
      const alvo = Object.keys(CORES_MISTURA).find(k => CORES_MISTURA[k].nome === nome);
      const chave = Object.keys({ ...MISTURAS, ...MISTURAS_3 }).find(k => ({ ...MISTURAS, ...MISTURAS_3 })[k] === alvo);
      for (const p of chave.split('+')) { document.querySelector(`[data-tinta="${p}"]`).click(); await espera(50); }
      await ateQue(() => fim() || document.querySelector('.pedido-cor b')?.textContent.split(' de ').pop() !== nome, 9000).catch(() => {});
    }
  },
  async teatro() {
    while (!fim()) {
      await ateQue(() => fim() || document.querySelector('.fala-cena'));
      if (fim()) break;
      const texto = document.querySelector('.fala-cena').textContent, pergunta = document.querySelector('#pergunta-papel').textContent;
      const dupla = CENAS_DUPLAS.find(c => c.texto === texto && c.papeis.some(p => p[0] === pergunta));
      const emocao = dupla ? dupla.papeis.find(p => p[0] === pergunta)[1] : CENAS_TEATRO.find(c => c.texto === texto).emocao;
      document.querySelector(`[data-emocao="${emocao}"]`).click();
      await espera(2700);
    }
  }
};
window.minimoDe = h => h;
window.jogar = async (id, dif, fase) => {
  estado.dificuldade = dif; const antes = estado.historico.length;
  if (fase) estado.fases[id] = { saco: [fase], vistas: estado.fases[id]?.vistas || [] };
  ir('jogo', id); await espera(250);
  await robo[id]();
  await ateQue(() => estado.historico.length > antes, 15000);
  const h = estado.historico.at(-1); return `${h.fase} ${h.tentativas}t ${h.estrelas}★`;
};
'pronto'
window.bateria = async (lista) => { window.resultados = []; for (const [id, dif, fase] of lista) { let r; try { r = await jogar(id, dif, fase); } catch (e) { r = 'ERRO ' + e.message + ' | ' + (document.querySelector('#msg')?.textContent || ''); } resultados.push(`${id}/${dif}/${fase}: ${r}`); } resultados.push('FIM'); };
'pronto'