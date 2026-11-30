"""Carrega o Chatterbox Multilingual V3 pt-BR (Resemble AI, MIT) a partir dos arquivos locais, só com safetensors."""
import time
from pathlib import Path
import torch
from safetensors.torch import load_file
from chatterbox.mtl_tts import ChatterboxMultilingualTTS, Conditionals
from chatterbox.models.t3 import T3
from chatterbox.models.t3.modules.t3_config import T3Config
from chatterbox.models.s3gen import S3Gen
from chatterbox.models.tokenizers import MTLTokenizer
from chatterbox.models.voice_encoder import VoiceEncoder

M = Path.home() / '.local/share/educatata-voz/modelos/chatterbox-ptbr'


def carregar(threads=None):
    if threads:
        torch.set_num_threads(threads)
    t0 = time.time()
    ve = VoiceEncoder(); ve.load_state_dict(load_file(M / 've.safetensors')); ve.eval()
    t3 = T3(T3Config.multilingual())
    sd = load_file(M / 't3_pt_br.safetensors')
    t3.load_state_dict(sd); t3.eval()
    s3 = S3Gen()
    faltando, sobrando = s3.load_state_dict(load_file(M / 's3gen_v3.safetensors'), strict=False)
    if faltando or sobrando:
        print('s3gen: faltando', faltando[:5], 'sobrando', sobrando[:5])
    s3.eval()
    tok = MTLTokenizer(str(M / 'grapheme_mtl_merged_expanded_v1.json'))
    conds = Conditionals.load(M / 'conds.pt', map_location='cpu')
    m = ChatterboxMultilingualTTS(t3, s3, ve, tok, 'cpu', conds=conds)
    print(f'carregado em {time.time() - t0:.1f}s, sr={m.sr}', flush=True)
    return m
