"""Monta os pacotes de voz do app a partir dos áudios gerados.

Uso: python finalizar.py frases.json pasta_wav qa.json pasta_saida index.html
- Cada pacote é um arquivo midia/voz/voz-<grupo>.js com os MP3 em base64 (abre também sem servidor,
  direto do index.html baixado). São poucos arquivos, então dá para enviar pelo site do GitHub.
- Áudio: volume igualado entre as frases, fade curto nas pontas e MP3 mono 24 kHz a 40 kbps.
- Escreve no index.html a lista "grupo:códigos" (CODIGOS_VOZ), entre as marcas VOZ_GRAVADA.
- Frases reprovadas na revisão (qa.json com "ok": false) ficam de fora (o app usa a voz do aparelho nelas).
"""
import base64, hashlib, json, os, re, subprocess, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import soundfile as sf

LISTA, PASTA, QA, SAIDA, INDEX = map(Path, sys.argv[1:6])
# Velocidade da fala (rubberband, sem mudar o tom): > 1 acelera, < 1 deixa mais calma.
# 1,0925 = 15% mais rápida que a primeira versão (0,95); a equipe escolheu ouvindo amostras em 28/11/2026 (~5,5 sílabas/s).
VELOCIDADE = float(os.environ.get('VELOCIDADE', '1.0925'))


def velocidade_da(fala):
    """Palavra solta ("Dez", "Azul", "Isso!") toca como foi gerada: nela a velocidade quase não se nota, e o
    rubberband borra a consoante do começo (no teste, "Dez" acelerado virou "É isso" no reconhecedor)."""
    return 1.0 if len(re.findall(r'[\wà-ú]+', fala.lower())) <= 1 else VELOCIDADE
ALVO_DB = -20.0
SAIDA.mkdir(parents=True, exist_ok=True)


def codigo_fala(fala, emocao=None):
    return hashlib.sha1(fala.encode('utf-8')).hexdigest()[:12] + (f'-{emocao}' if emocao else '')


GRUPO_DA_ORIGEM = {
    'fixo': 'telas', 'janela': 'telas', 'apresentacao': 'telas', 'jogos': 'telas', 'carregando': 'telas', 'dificuldade': 'telas',
    'fase': 'telas', 'conquistas': 'telas', 'inicio': 'inicio', 'mascote': 'inicio', 'coracao': 'inicio', 'noticias': 'inicio',
    'resultado': 'resultado', 'numero-ganhou': 'resultado', 'numero-nivel': 'nivel', 'numero-conquistas': 'telas',
    'conquista': 'conquistas', 'visual-colecao': 'visual', 'visual-item': 'visual', 'visual-preco': 'visual',
    'caderno': 'caderno', 'revisao': 'caderno', 'caca': 'caca', 'conexao': 'conexao', 'memoria': 'memoria',
    'mercadinho': 'mercadinho', 'balanca': 'balanca', 'aparelhos': 'aparelhos', 'historia': 'historia', 'mapa': 'geografia',
    'maestro': 'maestro', 'atelie': 'atelie', 'teatro': 'teatro', 'teatro-emocao': 'teatro', 'codigo': 'aparelhos',
}


def grupo(f):
    o = f['origem']
    if o == 'numero-moedas':
        n = int(re.search(r'\d+', f['frase']).group())
        return f'moedas{n // 100}'
    if o == 'numero-tentativas':
        n = int(re.search(r'\d+', f['frase']).group())
        return 'resultado' if n <= 40 else 'tentativas'
    if o == 'como-jogar':
        return f.get('jogo', 'telas')
    return GRUPO_DA_ORIGEM.get(o, 'telas')


def preparar(arq, velocidade):
    """Lê o WAV, iguala o volume, ajusta a velocidade e devolve MP3 (bytes)."""
    w, sr = sf.read(arq, dtype='float32')
    jan = int(sr * 0.02)
    n = max(1, len(w) // jan)
    rms = np.sqrt(np.mean(w[:n * jan].reshape(n, jan) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    voz = rms[db > db.max() - 25]
    nivel = 20 * np.log10(np.sqrt(np.mean(voz ** 2)) + 1e-9) if len(voz) else -30
    ganho = 10 ** ((ALVO_DB - nivel) / 20)
    w = w * ganho
    pico = np.abs(w).max()
    if pico > 0.89:   # não deixa estourar
        w = w * (0.89 / pico)
    f = int(sr * 0.008)
    w[:f] *= np.linspace(0, 1, f); w[-f:] *= np.linspace(1, 0, f)
    if abs(velocidade - 1) > 0.005:
        # O filtro rubberband do ffmpeg às vezes descarta o último pedaço (70 a 85 ms, conforme o tamanho):
        # o áudio entra com 0,3 s de silêncio a mais e sai cortado no tamanho exato.
        tamanho = round(len(w) / velocidade)
        entrada = np.concatenate([w, np.zeros(int(sr * 0.3), np.float32)]).astype('<f4')
        r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-',
                            '-af', f'rubberband=tempo={velocidade}:pitch=1:transients=smooth:formant=preserved',
                            '-f', 'f32le', '-'], input=entrada.tobytes(), capture_output=True, check=True)
        w = np.frombuffer(r.stdout, np.float32)[:tamanho].copy()
        w[-f:] *= np.linspace(1, 0, f)
    pcm = (np.clip(w, -1, 1) * 32767).astype('<i2').tobytes()
    r = subprocess.run(['ffmpeg', '-v', 'error', '-f', 's16le', '-ar', str(sr), '-ac', '1', '-i', '-', '-af', 'aresample=24000',
                        '-c:a', 'libmp3lame', '-b:a', '40k', '-ac', '1', '-ar', '24000', '-f', 'mp3', '-'],
                       input=pcm, capture_output=True, check=True)
    return r.stdout


frases = json.loads(LISTA.read_text())
qa = json.loads(QA.read_text()) if QA.exists() else {}
pacotes = defaultdict(lambda: {'audios': [], 'indice': {}, 'chaves': {}})
faltando, reprovados = [], []
cache_mp3 = {}
for f in frases:
    cod = codigo_fala(f['fala'], f.get('emocao'))
    arq = PASTA / f'{cod}.wav'
    if not arq.exists():
        faltando.append(f['frase']); continue
    if qa.get(cod, {}).get('ok') is False:
        reprovados.append(f['frase']); continue
    g = grupo(f)
    p = pacotes[g]
    if cod not in p['indice']:
        if cod not in cache_mp3:
            cache_mp3[cod] = base64.b64encode(preparar(arq, velocidade_da(f['fala']))).decode('ascii')
        p['indice'][cod] = len(p['audios'])
        p['audios'].append(cache_mp3[cod])
    p['chaves'][f['id']] = p['indice'][cod]

for velho in SAIDA.glob('voz-*.js'):
    velho.unlink()
total = 0
linhas = []
for g, p in sorted(pacotes.items()):
    corpo = ('// Narração do Educatata: áudios do grupo "' + g + '" (MP3 em base64). Gerado por finalizar.py, não editar.\n'
             f'VOZ_PACOTE({json.dumps(g)}, {json.dumps(p["chaves"], separators=(",", ":"))}, [\n'
             + ',\n'.join(f'"{a}"' for a in p['audios']) + '\n]);\n')
    (SAIDA / f'voz-{g}.js').write_text(corpo, encoding='utf-8')
    total += len(corpo)
    linhas.append(f'{g}:' + ','.join(sorted(p['chaves'])))
    print(f'voz-{g}.js: {len(p["chaves"])} frases, {len(p["audios"])} áudios, {len(corpo) / 1e6:.2f} MB')
codigos = ';'.join(linhas)
src = INDEX.read_text(encoding='utf-8')
novo = re.sub(r"(// VOZ_GRAVADA: começo\n)const CODIGOS_VOZ = '[^'\n]*';(\n// VOZ_GRAVADA: fim)",
              lambda m: m.group(1) + f"const CODIGOS_VOZ = '{codigos}';" + m.group(2), src)
assert novo != src or f"const CODIGOS_VOZ = '{codigos}';" in src, 'marcas VOZ_GRAVADA não encontradas'
INDEX.write_text(novo, encoding='utf-8')
print(f'TOTAL {total / 1e6:.1f} MB em {len(pacotes)} pacotes; faltando {len(faltando)}, reprovados {len(reprovados)}')
(QA.parent / 'voz-pendentes.txt').write_text('\n'.join(['# sem áudio (voz do aparelho):'] + faltando + ['# reprovados:'] + reprovados), encoding='utf-8')
