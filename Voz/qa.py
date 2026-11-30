"""Revisão automática dos áudios gerados: transcreve cada um com o Whisper large-v3-turbo (local)
e compara com o texto; também mede duração, silêncios no meio e volume.

Uso: python qa.py frases.json pasta_wav saida_qa.json
Para ir rápido no processador, junta ~8 áudios curtos num trecho só (com 1,2 s de silêncio entre eles),
transcreve de uma vez e separa as palavras de cada áudio pelo tempo.
Retoma: só confere os arquivos novos ou que mudaram. Marca "ok": false nos suspeitos.
"""
import hashlib, json, os, re, subprocess, sys, unicodedata
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
sys.path.insert(0, str(Path(__file__).resolve().parent))
from texto_fala import extenso

LISTA, PASTA, SAIDA = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
THREADS = int(os.environ.get('THREADS', '3'))
SR = 16000
VAO = 1.2           # silêncio entre os áudios juntados
MAX_JUNTO = 26.0    # segundos por trecho (o Whisper olha 30 s de cada vez)


def codigo_fala(fala, emocao=None):
    return hashlib.sha1(fala.encode('utf-8')).hexdigest()[:12] + (f'-{emocao}' if emocao else '')


def norm(s):
    s = unicodedata.normalize('NFC', s.lower())
    s = re.sub(r'\d+', lambda m: ' ' + extenso(int(m.group(0))) + ' ', s)
    s = s.replace('-', ' ')
    s = re.sub(r"[^\wà-úç\s]", ' ', s)
    return ' '.join(s.split())


def lev(a, b):
    ant = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(ant[j] + 1, cur[j - 1] + 1, ant[j - 1] + (x != y)))
        ant = cur
    return ant[-1]


def ler16k(arq):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(arq), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def medidas(w):
    jan = int(SR * 0.01)
    n = max(1, len(w) // jan)
    rms = np.sqrt(np.mean(w[:n * jan].reshape(n, jan) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    fala = db > db.max() - 40
    idx = np.where(fala)[0]
    maior = float((np.diff(idx) - 1).max() * 0.01) if len(idx) > 1 else 0.0
    return dict(dur=round(len(w) / SR, 2), silencio_max=round(maior, 2), pico=round(float(np.abs(w).max()), 3))


frases = json.loads(LISTA.read_text())
textos = {}
for f in frases:
    textos.setdefault(codigo_fala(f['fala'], f.get('emocao')), f['fala'])
feitos = json.loads(SAIDA.read_text()) if SAIDA.exists() else {}
pendentes = []
vistos_inode = {}
for arq in sorted(PASTA.glob('*.wav')):
    cod = arq.stem
    if cod not in textos:
        continue
    st = arq.stat()
    if cod in feitos and feitos[cod].get('mtime') == st.st_mtime:
        continue
    # áudios ligados ao mesmo arquivo (textos iguais para a voz): confere uma vez e copia o resultado
    if st.st_ino in vistos_inode:
        vistos_inode[st.st_ino].append(cod); continue
    vistos_inode[st.st_ino] = [cod]
    pendentes.append((cod, arq, st.st_mtime))
print(f'{len(pendentes)} áudios para conferir', flush=True)
modelo = WhisperModel('large-v3-turbo', device='cpu', compute_type='int8', cpu_threads=THREADS)


def conferir(grupo):
    partes, marcas, t = [], [], 0.0
    for cod, arq, mt in grupo:
        w = ler16k(arq)
        partes += [w, np.zeros(int(VAO * SR), np.float32)]
        marcas.append((t, t + len(w) / SR))
        t += len(w) / SR + VAO
    tudo = np.concatenate(partes)
    segs, _ = modelo.transcribe(tudo, language='pt', beam_size=5, word_timestamps=True, vad_filter=False,
                                condition_on_previous_text=False)
    palavras = [(p.word, p.start, p.end) for s in segs for p in (s.words or [])]
    for k, (cod, arq, mt) in enumerate(grupo):
        a, b = marcas[k]
        ouvido = ''.join(p[0] for p in palavras if a - 0.35 <= (p[1] + p[2]) / 2 <= b + 0.35).strip()
        w = partes[2 * k]
        e, o = norm(textos[cod]), norm(ouvido)
        cer = lev(e.replace(' ', ''), o.replace(' ', '')) / max(1, len(e.replace(' ', '')))
        r = dict(texto=textos[cod], ouvido=ouvido, cer=round(cer, 3), mtime=mt, **medidas(w))
        letras = len(e.replace(' ', ''))
        r['letras_s'] = round(letras / max(r['dur'] - 0.15, 0.2), 1)
        # suspeito: palavra errada/faltando, fala que "disparou" (muito longa para o texto) ou buraco no meio
        r['ok'] = bool(cer <= 0.12 and (r['letras_s'] >= 5 or letras <= 4) and r['silencio_max'] <= 0.9)
        for c in vistos_inode[os.stat(arq).st_ino]:
            feitos[c] = dict(r, texto=textos[c])


grupo, dur = [], 0.0
for n, item in enumerate(pendentes, 1):
    d = os.path.getsize(item[1]) / (24000 * 2)   # duração aproximada (WAV 24 kHz, 16 bits)
    if grupo and (dur + d + VAO > MAX_JUNTO or len(grupo) >= 10):
        conferir(grupo); grupo, dur = [], 0.0
        SAIDA.write_text(json.dumps(feitos, ensure_ascii=False, indent=0))
        print(f'{n}/{len(pendentes)} conferidos', flush=True)
    grupo.append(item); dur += d + VAO
if grupo:
    conferir(grupo)
SAIDA.write_text(json.dumps(feitos, ensure_ascii=False, indent=0))

# segunda olhada: cada suspeito é transcrito sozinho (juntar áudios curtos às vezes confunde a separação das palavras)
suspeitos = [k for k, v in feitos.items() if not v['ok'] and not v.get('sozinho')]
for k in suspeitos:
    arq = PASTA / f'{k}.wav'
    if not arq.exists():
        continue
    w = ler16k(arq)
    pad = np.zeros(int(0.5 * SR), np.float32)
    segs, _ = modelo.transcribe(np.concatenate([pad, w, pad]), language='pt', beam_size=5, vad_filter=False,
                                condition_on_previous_text=False, without_timestamps=True)
    ouvido = ' '.join(s.text.strip() for s in segs).strip()
    e, o = norm(feitos[k]['texto']), norm(ouvido)
    cer = lev(e.replace(' ', ''), o.replace(' ', '')) / max(1, len(e.replace(' ', '')))
    v = feitos[k]
    v.update(ouvido=ouvido, cer=round(cer, 3), sozinho=True)
    curto = len(e.split()) <= 2
    if curto and not o and 0.25 <= v['dur'] <= 2.0 and v['silencio_max'] <= 0.5:
        v['ok'], v['nota'] = True, 'palavra curta que o reconhecedor não transcreveu; duração normal'
    else:
        v['ok'] = bool(cer <= 0.12 and (v['letras_s'] >= 5 or len(e.replace(' ', '')) <= 4) and v['silencio_max'] <= 0.9)
SAIDA.write_text(json.dumps(feitos, ensure_ascii=False, indent=0))
ruins = [k for k, v in feitos.items() if not v['ok']]
print('FIM', len(feitos), 'conferidos;', len(ruins), 'suspeitos', flush=True)
