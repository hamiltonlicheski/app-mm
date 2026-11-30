"""Passeio pelas telas (tour.js) gravando as falas, mais os dados de texto que a narração pode ler.
Uso: python captura_tour.py SAIDA.json
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent))
from captura import APP, GANCHO, AQUI

SAIDA = Path(sys.argv[1])

DADOS = """
(() => ({
  frases_mascote: Object.values(FRASES_MASCOTE).flat(),
  noticias: noticiasDeHoje(),
  conquistas: CONQUISTAS.map(c => ({ nome: c.nome, texto: c.texto })),
  conhecimentos: Object.fromEntries(Object.entries(CONHECIMENTOS).map(([m, l]) => [m, l.map(c => ({ texto: c.texto, pergunta: c.pergunta, opcoes: c.opcoes, fase: c.fase }))])),
  como_jogar: Object.fromEntries(Object.entries(COMO_JOGAR).map(([id, d]) => [id, d.passos.map(p => p.texto)])),
  jogos: Object.fromEntries(Object.entries(JOGOS).map(([id, j]) => [id, { nome: j.nome, artigo: j.artigo, dica: j.dica, fases: (j.fases || []).map(f => f.nome) }])),
  dificuldades: Object.fromEntries(Object.entries(DIFICULDADES).map(([k, d]) => [k, d.nome])),
  emocoes: EMOCOES,
  cenas: CENAS_TEATRO.map(c => ({ texto: c.texto, pergunta: c.pergunta, emocao: c.emocao, historia: c.historia })),
  duplas: CENAS_DUPLAS.map(c => ({ texto: c.texto, papeis: c.papeis, historia: c.historia })),
  materias: MATERIAS.map(m => m.nome)
}))()
"""


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True, args=['--mute-audio'])
        ctx = await b.new_context(viewport={'width': 375, 'height': 812})
        p = await ctx.new_page()
        erros = []
        p.on('pageerror', lambda e: erros.append(str(e)))
        await p.goto(APP.as_uri())
        await p.wait_for_timeout(800)
        await p.evaluate(GANCHO.replace('%ACELERA%', '3'))
        await p.evaluate((AQUI / 'robos.js').read_text())
        await p.evaluate((AQUI / 'tour.js').read_text())
        await p.evaluate("estado.voz = true; salvar(); 'ok'")
        dados = await p.evaluate(DADOS)
        r = await asyncio.wait_for(p.evaluate('tour()'), 900)
        print(r, flush=True)
        falas = await p.evaluate('__falas')
        SAIDA.write_text(json.dumps({'falas': falas, 'dados': dados, 'erros': erros}, ensure_ascii=False, indent=1))
        print('falas:', len(falas), 'erros:', erros[:5])
        await b.close()

asyncio.run(main())
