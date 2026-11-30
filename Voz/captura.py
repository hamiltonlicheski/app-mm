"""Levanta o que a narração do Educatata fala: roda o app no Chrome sem janela (perfil temporário),
grava cada chamada de falar()/calar() e joga todos os jogos com os robôs.

Uso: python captura.py SAIDA.json [repeticoes] [aceleracao]
"""
import asyncio, json, sys, time
from pathlib import Path
from playwright.async_api import async_playwright

APP = Path(__file__).resolve().parent.parent / 'index.html'
AQUI = Path(__file__).resolve().parent
SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / 'falas.json'
REPETICOES = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 1
ACELERA = float(sys.argv[3]) if len(sys.argv) > 3 else 3

GANCHO = """
(() => {
  window.__falas = []; window.__ctx = '';
  const _falar = falar, _calar = calar;
  falar = function (texto, voz = {}) {
    __falas.push({ t: texto, v: JSON.stringify(voz), ctx: __ctx, tela: document.querySelector('#conteudo')?.firstElementChild?.className || '' });
    return _falar(texto, voz);
  };
  calar = function () { __falas.push({ calar: true, ctx: __ctx }); return _calar(); };
  // deixa os tempos do app mais curtos (a lógica é a mesma)
  const st = window.setTimeout;
  window.setTimeout = (f, ms, ...a) => st(f, (ms || 0) / %ACELERA%, ...a);
  return 'ok';
})()
"""

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
                                     args=['--mute-audio', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={'width': 375, 'height': 812}, device_scale_factor=1)
        p = await ctx.new_page()
        erros = []
        p.on('pageerror', lambda e: erros.append(str(e)))
        await p.goto(APP.as_uri())
        await p.wait_for_timeout(800)
        await p.evaluate(GANCHO.replace('%ACELERA%', str(ACELERA)))
        await p.evaluate((AQUI / 'robos.js').read_text())
        # estado de uma criança que já viu a apresentação, com a narração ligada
        await p.evaluate("estado.onboarded = true; estado.voz = true; salvar(); ir('inicio'); 'ok'")
        await p.wait_for_timeout(300)
        lista = await p.evaluate("Object.keys(JOGOS).flatMap(id => ['facil', 'medio', 'dificil'].flatMap(d => (JOGOS[id].fases || [{id: null}]).map(f => [id, d, f.id])))")
        print(len(lista), 'partidas por repetição', flush=True)
        resultados = []
        for rep in range(REPETICOES):
            for id_, dif, fase in lista:
                await p.evaluate(f"window.__ctx = {json.dumps(f'{id_}/{dif}/{fase}')}")
                t0 = time.time()
                try:
                    r = await asyncio.wait_for(p.evaluate(f"jogar({json.dumps(id_)}, {json.dumps(dif)}, {json.dumps(fase)})"), 90)
                except Exception as e:
                    r = 'ERRO ' + str(e)[:200]
                    await p.evaluate("ir('inicio')")
                resultados.append(f'{rep} {id_}/{dif}/{fase}: {r} ({time.time() - t0:.1f}s)')
                print(resultados[-1], flush=True)
                # a tela de resultado também fala: espera um pouco e volta
                await p.wait_for_timeout(400)
        falas = await p.evaluate('__falas')
        SAIDA.write_text(json.dumps({'falas': falas, 'resultados': resultados, 'erros': erros}, ensure_ascii=False, indent=1))
        print('falas:', len(falas), 'erros de página:', len(erros), erros[:5])
        await b.close()

if __name__ == '__main__':
    asyncio.run(main())
