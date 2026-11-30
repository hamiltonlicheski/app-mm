"""Gera os áudios de todas as falas do app com o Chatterbox pt-BR e a voz de referência escolhida.

Uso: python producao.py frases.json pasta_wav referencia.wav [--lote 6] [--so prioridade]
- Cada texto falado diferente é gerado uma vez só (pasta_wav/<codigo do texto>.wav), mesmo que várias frases usem.
- Gera por prioridade (telas e jogos primeiro, números grandes por último) e em lotes de frases de tamanho parecido.
- Retoma de onde parou: pula o que já existe.
- Emoções do Teatro: a frase com "emocao" usa outra intensidade (exaggeration) e fica em <codigo>-<emocao>.wav.
"""
import json, os, re, sys, time, hashlib
from pathlib import Path
os.environ.setdefault('TQDM_DISABLE', '1')
import numpy as np
import soundfile as sf
import torch
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from cb import carregar
from lote import gerar_lote, acelerar_s3gen, aparar

args = [a for a in sys.argv[1:] if not a.startswith('--')]
LISTA, PASTA, REF = Path(args[0]), Path(args[1]), Path(args[2])
LOTE = int(os.environ.get('LOTE', '6'))
EXAG = float(os.environ.get('EXAG', '0.5'))
CFG = float(os.environ.get('CFG', '0.5'))
TEMP = float(os.environ.get('TEMP', '0.7'))
SO = os.environ.get('SO', '')            # gera só uma prioridade (ex.: "1")
TENTATIVA = int(os.environ.get('TENTATIVA', '0'))
ALVO = os.environ.get('ALVO', '')        # arquivo com códigos a (re)gerar, um por linha
torch.set_num_threads(int(os.environ.get('THREADS', '12')))
PASTA.mkdir(parents=True, exist_ok=True)

# intensidade da emoção no Teatro (o texto da cena já diz o que aconteceu)
EMOCOES = {'feliz': 0.85, 'triste': 0.35, 'bravo': 0.9, 'assustado': 0.9, 'surpreso': 0.9}


def codigo_fala(fala, emocao=None):
    return hashlib.sha1(fala.encode('utf-8')).hexdigest()[:12] + (f'-{emocao}' if emocao else '')


def entrada_da_voz(fala):
    """O que o Chatterbox recebe de fato: sem pontuação no fim, ele põe um ponto (\"Azul\" = \"Azul.\")."""
    f = fala.strip()
    return f if f[-1:] in '.!?,' else f + '.'


def prioridade(f):
    o, fr = f['origem'], f['frase']
    if o == 'codigo':
        return 4
    m = re.search(r'(\d+)', fr)
    if o.startswith('numero-') and m:
        n = int(m.group(1))
        limite = {'numero-moedas': 300, 'numero-tentativas': 40, 'numero-nivel': 30, 'numero-ganhou': 60}.get(o, 10 ** 9)
        return 3 if n > limite else 2
    return 1


frases = json.loads(LISTA.read_text())
trabalhos = {}
for f in frases:
    emo = f.get('emocao')
    k = codigo_fala(f['fala'], emo)
    if k not in trabalhos:
        trabalhos[k] = dict(cod=k, fala=f['fala'], emocao=emo, pri=prioridade(f))
    else:
        trabalhos[k]['pri'] = min(trabalhos[k]['pri'], prioridade(f))
fila = sorted(trabalhos.values(), key=lambda t: (t['pri'], t['emocao'] or '', len(t['fala'])))
if SO:
    fila = [t for t in fila if str(t['pri']) == SO]
if ALVO:
    alvos = set(Path(ALVO).read_text().split())
    porentrada = {}
    for t in trabalhos.values():
        porentrada.setdefault((entrada_da_voz(t['fala']), t['emocao']), []).append(t['cod'])
    for cods in porentrada.values():   # o áudio de um texto vale para os gêmeos dele: refaz todos juntos
        if alvos & set(cods):
            alvos |= set(cods)
    fila = [t for t in fila if t['cod'] in alvos]
    for c in alvos:
        (PASTA / f'{c}.wav').unlink(missing_ok=True)
# textos que dão a mesma entrada para a voz: um só é gerado; os outros ganham um link para o mesmo áudio
import os as _os
gemeos = {}
for t in sorted(trabalhos.values(), key=lambda t: (t['pri'], t['cod'])):   # o primeiro de cada grupo (o de maior prioridade) é o gerado
    gemeos.setdefault((entrada_da_voz(t['fala']), t['emocao']), []).append(t)
for grupo_ in gemeos.values():
    feito = next((t for t in grupo_ if (PASTA / f"{t['cod']}.wav").exists()), None)
    if feito:
        for t in grupo_:
            alvo = PASTA / f"{t['cod']}.wav"
            if not alvo.exists():
                _os.link(PASTA / f"{feito['cod']}.wav", alvo)
repetidos = {t['cod'] for g in gemeos.values() for t in g[1:]}
fila = [t for t in fila if not (PASTA / f"{t['cod']}.wav").exists() and t['cod'] not in repetidos]
print(f'{len(trabalhos)} textos diferentes; faltam {len(fila)}', flush=True)

m = carregar()
acelerar_s3gen(m)
# só os primeiros 6 s da referência vão para o decodificador: a voz fica igual e ele fica 2,6 vezes mais rápido
from chatterbox.models.s3gen import S3GEN_SR
m.DEC_COND_LEN = int(float(os.environ.get('REF_SEG', '6')) * S3GEN_SR)
# o T3 (que decide a entonação) ouve o começo da referência; ele deve terminar num silêncio, no fim de uma frase,
# senão às vezes o modelo "completa" a referência com uma sílaba solta antes da frase (ENC_SEG=4: "Oi! Que bom que você chegou. Vamos jogar?")
from chatterbox.models.s3tokenizer import S3_SR
m.ENC_COND_LEN = int(float(os.environ.get('ENC_SEG', '6')) * S3_SR)
m.prepare_conditionals(str(REF), exaggeration=EXAG)
t_ini, feitos, seg = time.time(), 0, 0.0
i = 0
while i < len(fila):
    emo = fila[i]['emocao']
    lote = [fila[i]]
    while len(lote) < LOTE and i + len(lote) < len(fila) and fila[i + len(lote)]['emocao'] == emo:
        lote.append(fila[i + len(lote)])
    i += len(lote)
    textos = [t['fala'] for t in lote]
    # limite de passos pelo tamanho do texto (25 passos = 1 s), para uma geração que "dispara" não travar o lote
    limites = [int(25 * (2.5 + len(x) / 9)) for x in textos]
    torch.manual_seed(1234 + TENTATIVA * 7919 + i)
    t0 = time.time()
    try:
        saidas = gerar_lote(m, textos, exaggeration=EMOCOES.get(emo, EXAG), cfg_weight=CFG, temperature=TEMP, limites=limites)
    except Exception as e:
        print('ERRO no lote', [t['cod'] for t in lote], e, flush=True)
        continue
    for t, (w, estourou) in zip(lote, saidas):
        if w is None or estourou:
            print('FALHOU', t['cod'], t['fala'][:60], flush=True)
            continue
        w = aparar(w, m.sr)
        sf.write(PASTA / f"{t['cod']}.wav", w, m.sr)
        for g in gemeos.get((entrada_da_voz(t['fala']), t['emocao']), []):
            if g['cod'] != t['cod'] and not (PASTA / f"{g['cod']}.wav").exists():
                _os.link(PASTA / f"{t['cod']}.wav", PASTA / f"{g['cod']}.wav")
        feitos += 1
        seg += len(w) / m.sr
    dt = time.time() - t0
    passado = time.time() - t_ini
    print(f'[{i}/{len(fila)}] lote {len(lote)} em {dt:.0f}s | {feitos} feitos, {seg / 60:.1f} min de fala em {passado / 60:.1f} min'
          f' | ~{(len(fila) - i) * passado / max(i, 1) / 60:.0f} min restantes', flush=True)
print('FIM', feitos, flush=True)
