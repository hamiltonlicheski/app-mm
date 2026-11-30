"""Cria vozes originais (de ninguém real) com o Qwen3-TTS VoiceDesign, a partir de uma descrição.
Uso: python desenhar_voz.py [ids...]   (sem ids: todas as descrições)
"""
import sys, time
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

M = Path.home() / '.local/share/educatata-voz/modelos/qwen-voicedesign'
SAIDA = Path(__file__).resolve().parent / 'amostras'
SAIDA.mkdir(exist_ok=True)
torch.set_num_threads(12)

TEXTO = ('Oi! Que bom que você chegou. Vamos jogar? Errar faz parte de aprender, tá bom? '
         'Hoje tem matemática, ciências e muita diversão. Toque no botão quando estiver pronto.')

DESCRICOES = {
    'professora': ("A warm, gentle young Brazilian woman, around 25 years old, like a kind preschool teacher "
                   "talking to a 7-year-old child. Sweet and affectionate, soft smiling voice, calm and unhurried, "
                   "very clear diction, natural Brazilian Portuguese accent from São Paulo."),
    'apresentadora': ("A cheerful, cute and friendly young female voice, like the host of a Brazilian children's TV show. "
                      "Bright, slightly high-pitched timbre, smiling while speaking, lively but gentle intonation, "
                      "moderate pace, native Brazilian Portuguese."),
    'aconchego': ("A soft, cozy and comforting young female voice speaking Brazilian Portuguese to a child with warmth "
                  "and patience. Light breathiness, tender and reassuring, relaxed slow pace, smiling, never shouting."),
    'pt': ("Voz feminina jovem brasileira, doce e acolhedora, de uma professora de crianças pequenas. "
           "Fala sorrindo, com carinho e calma, ritmo tranquilo, dicção bem clara, sotaque paulistano natural."),
    'adulta': ("Adult Brazilian woman, about 30 years old, with a warm, gentle and sweet voice. Medium pitch: a natural "
               "adult female voice, not a child's voice and not cartoonish. She speaks calmly and clearly, smiling, like a kind "
               "elementary school teacher reading to her students. Native Brazilian Portuguese accent."),
    'adulta_pt': ("Mulher brasileira adulta, com cerca de 30 anos, voz quente, suave e carinhosa, de tom médio: uma voz adulta "
                  "natural, nada infantil. Fala devagar e com clareza, sorrindo, como uma professora gentil lendo para as crianças. "
                  "Sotaque brasileiro natural."),
}

ids = sys.argv[1:] or list(DESCRICOES)
t0 = time.time()
modelo = Qwen3TTSModel.from_pretrained(str(M), device_map='cpu', dtype=torch.bfloat16)
print(f'carregado em {time.time() - t0:.1f}s', flush=True)
for semente in (7,):
    for k in ids:
        torch.manual_seed(semente)
        t0 = time.time()
        wavs, sr = modelo.generate_voice_design(text=TEXTO, language='Portuguese', instruct=DESCRICOES[k],
                                                max_new_tokens=600)
        w = np.asarray(wavs[0], dtype=np.float32)
        dur = len(w) / sr
        sf.write(SAIDA / f'qd_{k}_{semente}.wav', w, sr)
        print(f'{k} semente {semente}: {dur:.2f}s de áudio em {time.time() - t0:.1f}s, sr={sr}', flush=True)
