// Gera todas as falas possíveis a partir dos dados do app, seguindo os moldes do código.
// Devolve [{ t: texto (ou lista de frases), o: origem, emocao? }]. Rodar na página do app.
window.enumerar = () => {
  const L = [];
  const add = (t, o, extra = {}) => { if (t && (Array.isArray(t) ? t.length : String(t).trim())) L.push({ t, o, ...extra }); };
  const pela = nome => nome.replace(/^(a|o) /, (x, art) => art === 'a' ? 'pela ' : 'pelo ');
  const strings = (obj, o, prof = 0) => {   // todas as frases (texto com letra) dentro de um objeto de dados
    if (prof > 8 || obj == null) return;
    if (typeof obj === 'string') { if (/[a-zà-ú]/i.test(obj) && obj.length > 1 && !/^[a-z-]+$/.test(obj) && !/[<>{}]/.test(obj)) add(obj, o); return; }
    if (Array.isArray(obj)) return obj.forEach(x => strings(x, o, prof + 1));
    if (typeof obj === 'object') for (const [k, v] of Object.entries(obj)) if (!['id', 'icone', 'desenho', 'hex', 'cor', 'fundo', 'slot', 'tipo', 'loja', 'museu', 'livro', 'emocao', 'letra'].includes(k)) strings(v, o, prof + 1);
  };

  // ---------------- telas, janelas e avisos fixos
  ['Oi! Eu sou seu mascote. Vamos jogar?', 'Narração ligada.', 'Assim está bom?', 'Progresso apagado.',
    'Configurações. Aqui você liga ou desliga a música, os sons e a narração.',
    'Como usar. Tocar, arrastar e ouvir.', 'Caderno. Toque num cartão para ouvir.', 'Caderno. Escolha uma matéria.',
    'Abra o app pelo site para ver o vídeo.', 'Compra feita!', 'Essa você já achou!',
    'Você ganhou várias conquistas novas!', 'Veja na tela Conquistas.', 'Você tem mais de mil moedas.',
    'Visual.', 'Progresso.', 'Toque numa coleção para ver as roupas do mascote.', 'Veja as novidades na tela Visual.'
  ].forEach(t => add(t, 'fixo'));
  add('Pular a apresentação? Você pode ver de novo quando quiser, nas Configurações. Toque em Pular ou em Continuar vendo.', 'janela');
  add('Vídeo com Libras? Você precisa do vídeo com tradução em Libras, a Língua Brasileira de Sinais? Toque em Não ou em Sim, com Libras.', 'janela');
  add('Sair do jogo? Se sair agora, você perde o que já fez nesta partida. Toque em Sair ou em Continuar jogando.', 'janela');
  add('Toque em Cancelar ou em Comprar.', 'janela');
  // apresentação
  [['Conheça seu mascote!', 'Ele vai acompanhar você nos jogos e comemorar cada conquista.'], ['Aprenda jogando.', 'Matemática, português, ciências, história, geografia, artes e tecnologia!'],
    ['Ganhe moedas e encha o coração.', 'Jogue todo dia para encher o coração e use as moedas no mascote.']].forEach(([a, b]) => add(`${a} ${b}`, 'apresentacao'));

  // ---------------- tela inicial: saudação, frases do mascote, coração
  ['Bom dia!', 'Boa tarde!', 'Boa noite!'].forEach(t => add(t, 'inicio'));
  Object.values(FRASES_MASCOTE).flat().forEach(t => add(t, 'mascote'));
  for (const [id, j] of Object.entries(JOGOS)) {
    const em = j.artigo === 'a' ? 'na' : 'no';
    add(`Você usou menos tentativas ${em} ${j.nome}! Seu treino funcionou.`, 'inicio');
    add(`${j.artigo.toUpperCase()} ${j.nome} ficou difícil, né? Treinar de novo ajuda!`, 'inicio');
  }
  ['Vamos encher o coração hoje?', 'Falta só 1 vitória para encher o coração!', 'Faltam 2 vitórias para encher o coração!', 'Faltam 3 vitórias para encher o coração!',
    'Coração cheio! Você pode descansar ou treinar mais.'].forEach(t => add(t, 'inicio'));
  for (let v = 0; v <= META_DIARIA; v++) add(`Hoje: ${v} de ${META_DIARIA} vitórias.`, 'coracao');
  [0, 1, 2, 3].forEach(v => add(coracaoDoDia(v).texto, 'coracao'));   // só o texto é falado (a "nota" não)

  // notícias da tela inicial (lidas quando a criança toca na faixa)
  [...NOTICIAS, ...Object.values(NOTICIAS_DO_MES).flat()].forEach(t => add(t, 'noticias'));

  // ---------------- jogos: carrossel, dificuldades, carregando
  add('Jogos. Escolha um jogo com as setas e toque em Jogar.', 'jogos');
  for (const j of Object.values(JOGOS)) { add(j.nome, 'jogos'); add(`Agora: ${j.nome}.`, 'jogos'); add(`Abrindo ${j.nome}.`, 'carregando'); }
  for (const d of Object.values(DIFICULDADES)) add(d.nome, 'dificuldade');
  for (const m of MATERIAS) add(`Abrindo Revisão de ${m.nome}.`, 'carregando');

  // ---------------- como jogar
  for (const [id, d] of Object.entries(COMO_JOGAR)) d.passos.forEach(p => add(p.texto, 'como-jogar', { jogo: id }));

  // ---------------- resultado e nível
  ['Primeira vitória!', 'Novo recorde!', 'Perfeito!', 'Muito bem!'].forEach(t => add(t, 'resultado'));
  for (let n = 1; n <= 150; n++) add(`Você usou ${n} ${n === 1 ? 'tentativa' : 'tentativas'}.`, 'numero-tentativas');
  for (let m = 0; m <= 80; m++) add(`E ganhou ${m} moedas!`, 'numero-ganhou');
  for (let n = 2; n <= 99; n++) add(`Nível ${n}!`, 'numero-nivel');
  for (let n = 1; n <= 99; n++) add(`Você está no nível ${n}.`, 'numero-nivel');
  for (let n = 0; n <= 999; n++) add(`Você tem ${n} ${n === 1 ? 'moeda' : 'moedas'}.`, 'numero-moedas');
  for (let n = 0; n <= CONQUISTAS.length; n++) add(`Você ganhou ${n} de ${CONQUISTAS.length}.`, 'numero-conquistas');
  add('Conquistas.', 'conquistas'); add('Toque numa medalha para ouvir.', 'conquistas');

  // ---------------- conquistas
  for (const c of CONQUISTAS) {
    const nome = String(c.nome).replace(/[.!?]+$/, '');
    add([/[.!?]$/.test(c.nome) ? c.nome : c.nome + '.', c.texto], 'conquista');
    add(`Nova conquista: ${nome}!`, 'conquista');
    add(c.nome, 'conquista');
  }

  // ---------------- visual
  const todosItens = [...CORES, ...ITENS, ...COLECOES.flatMap(c => [...(c.cores || []), ...(c.itens || [])])];
  for (const col of [COLECAO_CLASSICA, ...COLECOES]) { add(col.nome, 'visual-colecao'); }
  const precos = new Set();
  for (const x of todosItens) {
    if (!x || !x.nome) continue;
    add(x.nome, 'visual-item');
    add(/[.!?]$/.test(x.nome) ? x.nome : x.nome + '.', 'visual-item');
    add(`Comprar ${String(x.nome).replace(/[.!?]+$/, '')}?`, 'visual-item');
    precos.add(x.preco);
  }
  for (const p of precos) { add(`Custa ${p} moedas.`, 'visual-preco'); add(`Vai custar ${p} moedas.`, 'visual-preco'); }

  // ---------------- caderno e revisão
  for (const [m, lista] of Object.entries(CONHECIMENTOS)) {
    add(m, 'caderno');
    for (const c of lista) {
      add(c.texto, 'caderno'); add(c.pergunta, 'revisao');
      add(['Isso!', c.texto], 'revisao'); add(['Quase!', c.texto], 'revisao');
    }
  }
  for (let t = 1; t <= 5; t++) for (let a = 0; a <= t; a++) add(`Você lembrou de ${a} de ${t}!`, 'revisao');
  strings(['Hora de revisar! Lembrar faz a memória ficar forte.'], 'revisao');

  // ---------------- minijogos
  // caça-palavras
  for (const f of FASES_CACA) for (const [w, pista] of Object.entries(f.palavras)) {
    add(`Você achou ${w}!`, 'caca'); add(`${w} começa na letra que piscou. A dica vale 1 tentativa.`, 'caca'); add(pista, 'caca');
  }
  for (let k = 1; k <= 8; k++) add(`A pista ${k} começa na letra que piscou. A dica vale 1 tentativa.`, 'caca');
  ['Escolha letras em linha reta.', 'Essa palavra não está na lista.', 'Leia as pistas e ache as palavras na grade.',
    'Arraste o dedo sobre a palavra, ou toque na primeira e na última letra.'].forEach(t => add(t, 'caca'));
  // conexão
  for (const f of FASES_CONEXAO) for (const conj of f.conjuntos) for (const [g, w] of conjuntoConexao(conj)) add(`${w} é ${g.toLowerCase()}!`, 'conexao');
  ['Substantivo', 'Verbo', 'Adjetivo', 'Primeiro, toque em um grupo da esquerda.', 'Não combina. Tente de novo!', 'Cada grupo tem duas palavras. Ligue as duas!',
    'Toque em um grupo e depois na palavra que combina com ele.', 'Antes de jogar, conheça os três grupos de palavras.', FALA_GRUPOS, 'Os grupos de palavras.'].forEach(t => add(t, 'conexao'));
  // memória: nomes das cartas
  for (const f of FIGURAS) add(f.nome, 'memoria');
  for (const s of SOLIDOS) add(s.nome, 'memoria');
  for (const l of [3, 4, 5, 6]) add(`${l} lados`, 'memoria');
  for (let n = 1; n <= 99; n++) { add(String(n), 'memoria'); add(porExtenso(n), 'memoria'); }
  for (let res = 2; res <= 10; res++) for (let a = 1; a < res; a++) add(`${a} mais ${res - a}`, 'memoria');
  for (let res = 11; res <= 20; res++) for (let a = Math.max(2, res - 10); a <= Math.min(10, res - 2); a++) add(`${a} mais ${res - a}`, 'memoria');
  for (let res = 1; res <= 12; res++) for (let b = 2; b <= 9; b++) add(`${res + b} menos ${b}`, 'memoria');
  for (let k = 1; k <= 10; k++) { add(`Dobro de ${k}`, 'memoria'); add(`Metade de ${2 * k}`, 'memoria'); }
  for (let k = 1; k <= 5; k++) add(`Triplo de ${k}`, 'memoria');
  add('Conte as bolinhas', 'memoria');
  for (const f of FASES_MEMORIA) for (const dif of ['facil', 'medio', 'dificil']) add(f.instrucao({ ...JOGOS.memoria.dificuldades[dif], dif }), 'memoria');
  ['Achou um par!', 'Não é par. Tente lembrar onde elas estão!', 'Agora encontre os pares!'].forEach(t => add(t, 'memoria'));
  // mercadinho
  add('Arraste até a mesa o valor da compra.', 'mercadinho'); add('Arraste até a mesa o troco do cliente.', 'mercadinho');
  for (const p of PRODUTOS) { add(`${p.nome}.`, 'mercadinho'); add(`E ${p.nome.toLowerCase()}.`, 'mercadinho'); }
  const somas = new Set();
  for (const loja of FASES_MERCADO.map(f => f.id)) {
    const ps = PRODUTOS.filter(p => p.loja === loja);
    for (let i = 0; i < ps.length; i++) for (let j = i + 1; j < ps.length; j++) somas.add(ps[i].preco + ps[j].preco);
  }
  for (const s of somas) {
    add(`Escolha 2 produtos que custem, juntos, ${reais(s)}.`, 'mercadinho');
    add(['Isso!', `Juntos, custam ${reais(s)}!`], 'mercadinho');
    add(`Deu ${reais(s)}: passou! Troque por algo mais barato.`, 'mercadinho');
    add(`Deu ${reais(s)}: ainda sobra dinheiro. Troque por algo mais caro.`, 'mercadinho');
  }
  ['Valor certo!', 'Troco certo!', 'Tem dinheiro demais na mesa.', 'Ainda falta dinheiro na mesa.', 'Coloque dinheiro na mesa primeiro.', 'Segure e arraste o dinheiro.',
    'A mesa está cheia!', 'Escolha só 2 produtos.', 'Escolha 2 produtos.'].forEach(t => add(t, 'mercadinho'));
  // balança
  for (let n = 1; n <= 15; n++) add(`Equilibrou! Cada peso vale ${n}.`, 'balanca');
  ['Equilibrou!', 'Ficou pesado demais!', 'Ainda está leve!', 'Qual peso falta para equilibrar a balança?',
    'Os dois pesos que faltam são iguais. Quanto vale cada um?', 'Os três pesos que faltam são iguais. Quanto vale cada um?'].forEach(t => add(t, 'balanca'));
  // mundo digital: todas as frases dos dados das tarefas e dos aparelhos
  strings(TAREFAS_DIGITAIS, 'aparelhos'); strings(APARELHOS, 'aparelhos'); strings(NOMES_BOTOES, 'aparelhos');
  // linha do tempo
  for (const l of LINHAS_DO_TEMPO) { l.itens.forEach(it => add(`${it[1]}!`, 'historia')); add(l.fato, 'historia'); }
  ['Agora é ao contrário: procure o mais novo!', 'Esse veio depois! Procure o mais antigo.', 'Agora ao contrário: do mais novo para o mais antigo!',
    'Toque do mais antigo para o mais novo.'].forEach(t => add(t, 'historia'));
  // mapa
  for (const f of FASES_MAPA) {
    for (const lu of f.lugares) {
      add(`Leve o mascote até ${lu.nome}.`, 'mapa'); add(`Use os pontos cardeais para chegar até ${lu.nome}. O Norte fica para cima.`, 'mapa');
      add(`Primeiro passe ${pela(lu.nome)}!`, 'mapa'); add(['Chegou!', lu.fato], 'mapa');
      for (const lu2 of f.lugares) if (lu2 !== lu) {
        add(`Primeiro passe ${pela(lu.nome)}, depois vá até ${lu2.nome}. O Norte fica para cima.`, 'mapa');
        add(`Passou ${pela(lu.nome)}! Agora vá até ${lu2.nome}.`, 'mapa');
      }
    }
    for (const [, nome] of f.obstaculos) add(`${nome} Desvie.`, 'mapa');
  }
  add('Tem uma construção aí! Desvie.', 'mapa'); add('Aí acaba o mapa! Tente outro caminho.', 'mapa');
  for (const d of Object.values(DIRECOES_MAPA)) add(d.cardeal, 'mapa');
  // maestro
  for (const f of FASES_MAESTRO) strings(f, 'maestro');
  ['Agora toque ao contrário: do fim para o começo!', 'Essa nota era outra. Ouça de novo!', 'Bravo! Você tocou igual ao maestro!', 'Bravo! Você tocou ao contrário!'].forEach(t => add(t, 'maestro'));
  // ateliê: misturas em ordem fixa (vermelho, amarelo, azul, branco, preto)
  const ORDEM_TINTAS = Object.keys(TINTAS);
  const comb = (n, de = 0) => n === 0 ? [[]] : ORDEM_TINTAS.slice(de).flatMap((t, i) => comb(n - 1, de + i).map(r => [t, ...r]));
  for (const n of [2, 3]) for (const c of comb(n)) {
    const ns = c.map((t, i) => i ? TINTAS[t].nome.toLowerCase() : TINTAS[t].nome);
    const saiu = misturarTintas(...c);
    const frase = `${ns.length === 3 ? `${ns[0]}, ${ns[1]} e ${ns[2]}` : `${ns[0]} e ${ns[1]}`} ${new Set(c).size === 1 ? 'continua' : 'fazem'} ${CORES_MISTURA[saiu].nome}`;
    add(`${frase}!`, 'atelie'); add(`${frase}.`, 'atelie');
  }
  for (const c of Object.values(CORES_MISTURA)) {
    add(`Misture duas tintas para fazer ${c.nome}.`, 'atelie');
    add(`Essa cor pede três tintas. Misture três para fazer ${c.nome}.`, 'atelie');
    add(`Para ${c.nome}, tente outra mistura.`, 'atelie');
  }
  add('Vermelho, amarelo e azul são as cores primárias. Misturando, a gente faz as outras!', 'atelie');
  // teatro
  for (const c of CENAS_TEATRO) {
    const perg = c.pergunta || 'Como o personagem se sentiu?';
    add(`${c.texto} ${perg}`, 'teatro'); add(c.texto, 'teatro-emocao', { emocao: c.emocao });
  }
  for (const c of CENAS_DUPLAS) {
    add(`${c.texto} ${c.papeis[0][0]}`, 'teatro'); add(c.texto, 'teatro-emocao', { emocao: c.papeis[0][1] });
    c.papeis.forEach(p => add(p[0], 'teatro'));
  }
  for (const e of Object.values(EMOCOES)) { add(`Isso! ${e.nome}!`, 'teatro'); add(e.nome, 'teatro'); }
  add('Hum... leia de novo o que aconteceu na cena. Tente outra!', 'teatro');
  return L;
};
'enumerar carregado'
