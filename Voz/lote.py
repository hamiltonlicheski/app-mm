"""Geração em lote para o Chatterbox: várias frases passam juntas pelo T3 (o modelo de linguagem),
o que no CPU custa quase o mesmo que uma frase só, porque o tempo vai em ler os pesos da memória.
Mesma receita do ChatterboxMultilingualTTS.generate (CFG, penalidade de repetição, min_p, top_p),
só que com várias frases alinhadas à esquerda com máscara de atenção."""
import numpy as np
import torch
import torch.nn.functional as F
from transformers.generation.logits_process import MinPLogitsWarper, TopPLogitsWarper, RepetitionPenaltyLogitsProcessor
from chatterbox.mtl_tts import punc_norm
from chatterbox.models.s3tokenizer import S3_SR, S3_TOKEN_RATE, drop_invalid_tokens
from chatterbox.models.s3gen import S3GEN_SR


def acelerar_s3gen(m, passos=None):
    """Decodificador com 6 passos e int8 nas camadas lineares do estimador (o som fica igual no espectrograma)."""
    m.s3gen.flow.decoder.estimator = torch.ao.quantization.quantize_dynamic(
        m.s3gen.flow.decoder.estimator, {torch.nn.Linear}, dtype=torch.qint8)
    import os
    passos = passos or int(os.environ.get('PASSOS', '6'))
    orig = m.s3gen.inference
    def inf(*a, **k):
        k['n_cfm_timesteps'] = passos
        return orig(*a, **k)
    m.s3gen.inference = inf


@torch.inference_mode()
def t3_lote(m, textos, cfg_weight=0.5, temperature=0.8, top_p=1.0, min_p=0.05, repetition_penalty=1.2, limites=None):
    t3, hp, dev = m.t3, m.t3.hp, m.device
    cond = m.conds.t3
    seqs = []
    for txt in textos:
        tt = m.tokenizer.text_to_tokens(punc_norm(txt), language_id='pt').to(dev)
        tt = torch.cat([tt, tt], dim=0)
        tt = F.pad(tt, (1, 0), value=hp.start_text_token)
        tt = F.pad(tt, (0, 1), value=hp.stop_text_token)
        start = hp.start_speech_token * torch.ones_like(tt[:, :1])
        emb, _ = t3.prepare_input_embeds(t3_cond=cond, text_tokens=tt, speech_tokens=start, cfg_weight=cfg_weight)
        bos = t3.speech_emb(torch.tensor([[hp.start_speech_token]], device=dev)) + t3.speech_pos_emb.get_fixed_embedding(0)
        seqs.append(torch.cat([emb, torch.cat([bos, bos])], dim=1))
    B, L, D = len(seqs), max(s.size(1) for s in seqs), seqs[0].size(2)
    x = torch.zeros(2 * B, L, D, dtype=seqs[0].dtype, device=dev)
    mask = torch.zeros(2 * B, L, dtype=torch.long, device=dev)
    for i, s in enumerate(seqs):
        n = s.size(1)
        x[2 * i:2 * i + 2, L - n:] = s
        mask[2 * i:2 * i + 2, L - n:] = 1
    pos = (mask.cumsum(-1) - 1).clamp(min=0)
    out = t3.tfmr(inputs_embeds=x, attention_mask=mask, position_ids=pos, use_cache=True,
                  output_hidden_states=True, return_dict=True)
    past, h = out.past_key_values, out.hidden_states[-1][:, -1, :]
    rep = RepetitionPenaltyLogitsProcessor(penalty=float(repetition_penalty))
    minp, topp = MinPLogitsWarper(min_p=min_p), TopPLogitsWarper(top_p=top_p)
    gerados = torch.full((B, 1), hp.start_speech_token, dtype=torch.long, device=dev)
    preditos = [[] for _ in range(B)]
    feito = [False] * B
    estourou = [False] * B
    limites = limites or [1000] * B
    cfg = torch.tensor(cfg_weight, dtype=h.dtype)
    for passo in range(max(limites)):
        lg = t3.speech_head(h)
        c, u = lg[0::2], lg[1::2]
        lg = c + cfg * (c - u)
        lg = rep(gerados, lg)
        if temperature != 1.0:
            lg = lg / temperature
        lg = minp(gerados, lg)
        lg = topp(gerados, lg)
        prox = torch.multinomial(torch.softmax(lg, dim=-1), num_samples=1)   # (B, 1)
        for i in range(B):
            if feito[i]:
                continue
            preditos[i].append(int(prox[i]))
            if int(prox[i]) == hp.stop_speech_token:
                feito[i] = True
            elif len(preditos[i]) >= limites[i]:
                feito[i] = estourou[i] = True
        if all(feito):
            break
        gerados = torch.cat([gerados, prox], dim=1)
        e = t3.speech_emb(prox) + t3.speech_pos_emb.get_fixed_embedding(passo + 1)
        e = e.repeat_interleave(2, dim=0)
        mask = torch.cat([mask, torch.ones(2 * B, 1, dtype=mask.dtype, device=dev)], dim=1)
        pos = (mask.sum(-1, keepdim=True) - 1)
        out = t3.tfmr(inputs_embeds=e, attention_mask=mask, position_ids=pos, past_key_values=past,
                      use_cache=True, output_hidden_states=True, return_dict=True)
        past, h = out.past_key_values, out.hidden_states[-1][:, -1, :]
    return preditos, estourou


@torch.inference_mode()
def gerar_lote(m, textos, exaggeration=0.5, **kw):
    """Devolve [(onda numpy float32, estourou)] para cada texto, com a voz em m.conds."""
    if float(exaggeration) != float(m.conds.t3.emotion_adv[0, 0, 0].item()):
        from chatterbox.models.t3.modules.cond_enc import T3Cond
        c = m.conds.t3
        m.conds.t3 = T3Cond(speaker_emb=c.speaker_emb, cond_prompt_speech_tokens=c.cond_prompt_speech_tokens,
                            emotion_adv=exaggeration * torch.ones(1, 1, 1)).to(device=m.device)
    preditos, estourou = t3_lote(m, textos, **kw)
    saidas = []
    for toks, est in zip(preditos, estourou):
        st = drop_invalid_tokens(torch.tensor(toks, dtype=torch.long)).to(m.device)
        if st.numel() < 2:
            saidas.append((None, True)); continue
        wav, _ = m.s3gen.inference(speech_tokens=st, ref_dict=m.conds.gen)
        wav = wav.squeeze(0).detach().cpu().numpy()
        n = int(st.shape[-1])
        wav = wav[: max(1, n - 1) * (S3GEN_SR // S3_TOKEN_RATE)]
        wav = m.watermarker.apply_watermark(wav, sample_rate=m.sr)
        saidas.append((wav.astype('float32'), est))
    return saidas


def aparar(w, sr, antes=0.05, depois=0.12, limiar_db=-42):
    """Corta o silêncio do começo e do fim, deixando uma folga curta."""
    if not len(w):
        return w
    jan = int(sr * 0.01)
    n = len(w) // jan
    if n < 3:
        return w
    rms = np.sqrt(np.mean(w[:n * jan].reshape(n, jan) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    vivo = np.where(db > max(db.max() - 45, limiar_db))[0]
    if not len(vivo):
        return w
    a = max(0, vivo[0] * jan - int(antes * sr))
    b = min(len(w), (vivo[-1] + 1) * jan + int(depois * sr))
    out = w[a:b].copy()
    f = int(sr * 0.01)
    out[:f] *= np.linspace(0, 1, f)
    out[-f:] *= np.linspace(1, 0, f)
    return out



@torch.inference_mode()
def s3_lote(m, lista_tokens, passos=6):
    """Decodifica várias frases juntas no S3Gen (tokens alinhados à direita, com o comprimento de cada uma).
    Mesmo caminho do S3Gen.inference (flow + HiFT + fade inicial), só que em lote."""
    lens = torch.tensor([t.numel() for t in lista_tokens], dtype=torch.long)
    T = int(lens.max())
    toks = torch.zeros(len(lista_tokens), T, dtype=torch.long)
    for i, t in enumerate(lista_tokens):
        toks[i, :t.numel()] = t
    mels = m.s3gen.flow_inference(toks, speech_token_lens=lens, ref_dict=m.conds.gen, n_cfm_timesteps=passos, finalize=True)
    mels = mels.to(dtype=m.s3gen.dtype)
    ondas = []
    razao = m.s3gen.flow.token_mel_ratio if hasattr(m.s3gen.flow, 'token_mel_ratio') else 2
    for i in range(len(lista_tokens)):
        mel = mels[i:i + 1, :, :int(lens[i]) * razao]
        w, _ = m.s3gen.hift_inference(mel, None)
        w[:, :len(m.s3gen.trim_fade)] *= m.s3gen.trim_fade
        ondas.append(w.squeeze(0).detach().cpu().numpy())
    return ondas
