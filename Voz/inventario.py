"""Junta o levantamento das falas: o que o app pode dizer (enumerar.js, a partir dos dados)
e o que os robôs e o passeio ouviram de verdade (para achar moldes que faltam).

Uso: python inventario.py saida_frases.json [capturas.json ...]
"""
import asyncio, json, sys, collections
from pathlib import Path
from playwright.async_api import async_playwright
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from texto_fala import dividir_frases, chave, para_fala

APP = Path(__file__).resolve().parent.parent / 'index.html'


async def enumerar():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True, args=['--mute-audio'])
        p = await (await b.new_context()).new_page()
        erros = []
        p.on('pageerror', lambda e: erros.append(str(e)))
        await p.goto(APP.as_uri())
        await p.wait_for_timeout(600)
        await p.evaluate((AQUI / 'enumerar.js').read_text())
        lista = await p.evaluate('enumerar()')
        await b.close()
        if erros:
            print('ERROS NA PÁGINA:', erros[:5])
        return lista


def main():
    saida = Path(sys.argv[1])
    lista = asyncio.run(enumerar())
    frases = {}   # chave da frase (com emoção) -> dados
    for it in lista:
        textos = it['t'] if isinstance(it['t'], list) else [it['t']]
        for fr in (f for t in textos for f in dividir_frases(t)):
            emo = it.get('emocao')
            k = chave(fr) + (f'-{emo}' if emo else '')
            frases.setdefault(k, dict(id=k, frase=fr, fala=para_fala(fr), origem=it['o'], **({'emocao': emo} if emo else {}), **({'jogo': it['jogo']} if it.get('jogo') else {})))
    print('frases do levantamento:', len(frases))
    ids = {chave(f['frase']) for f in frases.values()}
    # o que foi ouvido nas capturas e não está no levantamento
    faltam = collections.Counter()
    for arq in sys.argv[2:]:
        d = json.load(open(arq))
        for f in d['falas']:
            if 'calar' in f:
                continue
            for fr in dividir_frases(f['t']):
                if chave(fr) not in ids:
                    faltam[(fr, f.get('ctx', ''))] += 1
    print('ouvidas e fora do levantamento:', len(faltam))
    for (fr, ctx), n in sorted(faltam.items(), key=lambda x: x[0][1]):
        print(f'  [{ctx}] {fr}')
    por_origem = collections.Counter(f['origem'] for f in frases.values())
    print(dict(por_origem))
    saida.write_text(json.dumps(list(frases.values()), ensure_ascii=False, indent=1))


main()
