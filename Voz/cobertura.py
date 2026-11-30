"""Teste de cobertura da narração: os robôs jogam todas as fases (e o passeio visita as telas) e, a cada
falar(), confere se cada frase tem áudio gravado nos pacotes (CODIGOS_VOZ). Lista as que cairiam na voz do aparelho.
Uso: python cobertura.py   (com o python do venv do vídeo, que tem o Playwright)
"""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright
AQUI = Path(__file__).resolve().parent
APP = AQUI.parent / 'index.html'
GANCHO = """
(() => {
  window.__semAudio = {}; window.__falas = 0; window.__ctx = '';
  const _falar = falar;
  falar = function (texto, voz = {}) {
    if (texto && (estado.voz || voz.forcar)) {
      window.__falas++;
      for (const f of (Array.isArray(texto) ? texto : [texto]).flatMap(dividirFrases)) {
        const c = chaveVoz(f);
        const ok = GRUPO_DA_VOZ.has(c) || (voz.emocao && GRUPO_DA_VOZ.has(c + '-' + voz.emocao));
        if (!ok) __semAudio[f] = __ctx;
      }
    }
    return _falar(texto, voz);
  };
  const st = window.setTimeout;
  window.setTimeout = (f, ms, ...a) => st(f, (ms || 0) / 3, ...a);
  return 'ok';
})()
"""

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
                                     args=['--mute-audio', '--autoplay-policy=no-user-gesture-required'])
        p = await (await b.new_context(viewport={'width': 375, 'height': 812})).new_page()
        erros = []
        p.on('pageerror', lambda e: erros.append(str(e)))
        await p.goto(APP.as_uri()); await p.wait_for_timeout(800)
        await p.evaluate(GANCHO)
        await p.evaluate((AQUI / 'robos.js').read_text())
        await p.evaluate((AQUI / 'tour.js').read_text())
        await p.evaluate("estado.onboarded = true; estado.voz = true; estado.volumes = { ...PADRAO_VOLUME, voz: 0 }; salvar(); ir('inicio'); 'ok'")
        lista = await p.evaluate("Object.keys(JOGOS).flatMap(id => ['facil', 'medio', 'dificil'].flatMap(d => (JOGOS[id].fases || [{id: null}]).map(f => [id, d, f.id])))")
        problemas = []
        for rep in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
            for id_, dif, fase in lista:
                await p.evaluate(f"window.__ctx = {json.dumps(f'{id_}/{dif}/{fase}')}")
                try:
                    await asyncio.wait_for(p.evaluate(f"jogar({json.dumps(id_)}, {json.dumps(dif)}, {json.dumps(fase)})"), 90)
                except Exception as e:
                    problemas.append(f'{id_}/{dif}/{fase}: {str(e)[:120]}'); await p.evaluate("ir('inicio')")
                await p.wait_for_timeout(300)
        await p.evaluate("window.__ctx = 'passeio'")
        r = await asyncio.wait_for(p.evaluate('tour()'), 900)
        sem = await p.evaluate('__semAudio'); n = await p.evaluate('__falas')
        print(f'{n} falas conferidas; {len(sem)} frases sem áudio; erros de página: {erros[:3]}; robôs com problema: {problemas[:5]}')
        for f, c in sorted(sem.items(), key=lambda x: x[1]): print(f'  [{c}] {f}')
        await b.close()

asyncio.run(main())
