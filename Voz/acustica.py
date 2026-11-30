"""Mede a voz de cada áudio: altura (F0), variação da entonação, ritmo, pausas e volume,
e desenha o espectrograma com a curva de entonação (para "ver" se a voz é monótona).
Uso: python acustica.py lista.json saida.json pasta_png
"""
import json, re, sys
from pathlib import Path
import numpy as np
import librosa
import pyloudnorm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

VOGAIS = re.compile(r'[aeiouáéíóúâêôãõàü]+', re.I)


def silabas(texto):
    # aproximação do português: cada grupo de vogais conta uma sílaba (ditongos contam 1)
    return sum(len(VOGAIS.findall(p)) for p in re.findall(r'[\wà-ú]+', texto.lower()))


def medir(arq, texto, png=None):
    y, sr = librosa.load(arq, sr=24000, mono=True)
    dur = len(y) / sr
    # fala x silêncio: energia em janelas de 20 ms
    hop = int(sr * 0.01)
    rms = librosa.feature.rms(y=y, frame_length=hop * 2, hop_length=hop)[0]
    db = 20 * np.log10(rms + 1e-9)
    limiar = db.max() - 35
    fala = db > limiar
    # pausas: trechos sem fala de pelo menos 150 ms entre partes com fala
    idx = np.where(fala)[0]
    ini, fim = (idx[0], idx[-1]) if len(idx) else (0, 0)
    pausas = []
    k = ini
    while k <= fim:
        if not fala[k]:
            j = k
            while j <= fim and not fala[j]:
                j += 1
            if (j - k) * 0.01 >= 0.15:
                pausas.append(round((j - k) * 0.01, 2))
            k = j
        else:
            k += 1
    falando = (fim - ini) * 0.01 - sum(pausas)
    f0, voz, prob = librosa.pyin(y, fmin=70, fmax=600, sr=sr, frame_length=1024, hop_length=240)
    f = f0[voz & ~np.isnan(f0)]
    st = 12 * np.log2(f / np.median(f)) if len(f) else np.array([0])
    loud = pyloudnorm.Meter(sr).integrated_loudness(y) if dur > 0.5 else float('nan')
    cent = librosa.feature.spectral_centroid(y=y, sr=sr)[0][fala[:len(librosa.feature.spectral_centroid(y=y, sr=sr)[0])]] if len(idx) else [0]
    r = dict(dur=round(dur, 2), falando=round(falando, 2), silabas=silabas(texto),
             silabas_s=round(silabas(texto) / max(falando, 0.1), 2),
             f0_med=round(float(np.median(f)), 1) if len(f) else 0,
             f0_faixa_st=round(float(np.percentile(st, 90) - np.percentile(st, 10)), 1),
             f0_dp_st=round(float(np.std(st)), 2),
             pausas=pausas, lufs=round(float(loud), 1), brilho_hz=int(np.mean(cent)) if len(cent) else 0,
             inicio_s=round(ini * 0.01, 2), fim_s=round(dur - fim * 0.01, 2))
    if png:
        fig, ax = plt.subplots(2, 1, figsize=(12, 5), sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
        S = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=sr, n_mels=80, hop_length=240, fmax=8000), ref=np.max)
        ax[0].imshow(S, origin='lower', aspect='auto', extent=[0, dur, 0, 80], cmap='magma')
        t = librosa.times_like(f0, sr=sr, hop_length=240)
        ax0b = ax[0].twinx()
        ax0b.plot(t, f0, color='cyan', lw=2)
        ax0b.set_ylim(70, 500); ax0b.set_ylabel('F0 Hz')
        ax[0].set_title(f"{Path(arq).name}  F0 {r['f0_med']} Hz, faixa {r['f0_faixa_st']} st, {r['silabas_s']} síl/s")
        ax[1].plot(np.arange(len(db)) * 0.01, db, lw=.8); ax[1].axhline(limiar, color='r', lw=.5)
        ax[1].set_ylim(limiar - 20, db.max() + 3)
        fig.tight_layout(); fig.savefig(png, dpi=70); plt.close(fig)
    return r


if __name__ == '__main__':
    itens = json.load(open(sys.argv[1]))
    pasta = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    if pasta: pasta.mkdir(exist_ok=True, parents=True)
    for it in itens:
        it['acustica'] = medir(it['arquivo'], it['texto'], pasta / (Path(it['arquivo']).stem + '.png') if pasta else None)
        print(Path(it['arquivo']).name, it['acustica'], flush=True)
    json.dump(itens, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
