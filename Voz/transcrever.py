"""Transcreve áudios com o Whisper large-v3-turbo (faster-whisper, local) e compara com o texto esperado.
Uso: python transcrever.py lista.json saida.json
  lista.json: [{"arquivo": "...wav", "texto": "texto esperado"}, ...]
Saída: a mesma lista com "ouvido", "wer", "cer" e as palavras com tempo.
"""
import json, re, subprocess, sys, unicodedata
import numpy as np
from faster_whisper import WhisperModel


def carregar16k(arq):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', arq, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def normalizar(s):
    s = unicodedata.normalize('NFC', s.lower())
    s = re.sub(r"[^\wà-úç\s]", ' ', s)
    return ' '.join(s.split())


def distancia(a, b):
    # Levenshtein entre duas listas
    ant = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(ant[j] + 1, cur[j - 1] + 1, ant[j - 1] + (x != y)))
        ant = cur
    return ant[-1]


def comparar(esperado, ouvido):
    e, o = normalizar(esperado), normalizar(ouvido)
    we, wo = e.split(), o.split()
    return (distancia(we, wo) / max(1, len(we)), distancia(list(e.replace(' ', '')), list(o.replace(' ', ''))) / max(1, len(e.replace(' ', ''))))


if __name__ == '__main__':
    itens = json.load(open(sys.argv[1]))
    m = WhisperModel('large-v3-turbo', device='cpu', compute_type='int8', cpu_threads=6)
    for it in itens:
        segs, info = m.transcribe(carregar16k(it['arquivo']), language='pt', beam_size=5, word_timestamps=True,
                                  condition_on_previous_text=False, vad_filter=False)
        segs = list(segs)
        it['ouvido'] = ' '.join(s.text.strip() for s in segs).strip()
        it['palavras'] = [(w.word.strip(), round(w.start, 2), round(w.end, 2), round(w.probability, 2)) for s in segs for w in (s.words or [])]
        it['wer'], it['cer'] = comparar(it['texto'], it['ouvido'])
        print(f"{it['wer']:.2f} {it['cer']:.3f} | {it['arquivo'].split('/')[-1]} | {it['ouvido']}", flush=True)
    json.dump(itens, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
