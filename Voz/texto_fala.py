"""Texto da narração: divide em frases (igual ao app), gera a chave de cada frase e
prepara o texto que vai para a voz (números por extenso, reais, siglas)."""
import re, unicodedata

# ---------------------------------------------------------------- frases e chaves (iguais ao JavaScript do app)
FIM_FRASE = re.compile(r'(?<=[.!?…])["”)]?\s+')


def limpar(texto):
    return ' '.join(unicodedata.normalize('NFC', str(texto)).split())


def dividir_frases(texto):
    """Divide depois de . ! ? seguidos de espaço; reticências não dividem. Igual a dividirFrases() no app."""
    t = limpar(texto)
    frases, ini, n = [], 0, len(t)
    for i, ch in enumerate(t):
        if ch not in '.!?':
            continue
        if (i + 1 < n and t[i + 1] == '.') or (ch == '.' and i > 0 and t[i - 1] == '.'):
            continue
        j = i + 1
        if j < n and t[j] in '"”)':
            j += 1
        if j >= n or t[j] != ' ':
            continue
        frases.append(t[ini:j].strip())
        ini = j + 1
    frases.append(t[ini:].strip())
    return [f for f in frases if f]


def chave(frase):
    """FNV-1a de 32 bits sobre os bytes UTF-8 da frase limpa, em 8 dígitos hexadecimais (igual a chaveVoz() no app)."""
    h = 0x811c9dc5
    for b in limpar(frase).encode('utf-8'):
        h ^= b
        h = (h * 0x01000193) & 0xffffffff
    return f'{h:08x}'


# ---------------------------------------------------------------- números por extenso
UNIDADES = ['zero', 'um', 'dois', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove', 'dez', 'onze', 'doze',
            'treze', 'catorze', 'quinze', 'dezesseis', 'dezessete', 'dezoito', 'dezenove']
DEZENAS = ['', '', 'vinte', 'trinta', 'quarenta', 'cinquenta', 'sessenta', 'setenta', 'oitenta', 'noventa']
CENTENAS = ['', 'cento', 'duzentos', 'trezentos', 'quatrocentos', 'quinhentos', 'seiscentos', 'setecentos', 'oitocentos', 'novecentos']


def _fem(p):
    return {'um': 'uma', 'dois': 'duas'}.get(p, p.replace('entos', 'entas'))


def extenso(n, feminino=False):
    n = int(n)
    if n < 0:
        return 'menos ' + extenso(-n, feminino)
    if n < 20:
        p = UNIDADES[n]
        return _fem(p) if feminino else p
    if n < 100:
        d, u = divmod(n, 10)
        return DEZENAS[d] + (' e ' + extenso(u, feminino) if u else '')
    if n == 100:
        return 'cem'
    if n < 1000:
        c, r = divmod(n, 100)
        p = CENTENAS[c]
        if feminino:
            p = _fem(p)
        return p + (' e ' + extenso(r, feminino) if r else '')
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        pm = 'mil' if m == 1 else extenso(m, feminino) + ' mil'
        if not r:
            return pm
        # "mil e cem", "mil e vinte", mas "mil duzentos e trinta"
        liga = ' e ' if (r < 100 or r % 100 == 0) else ' '
        return pm + liga + extenso(r, feminino)
    return str(n)


# palavras femininas que vêm depois de um número (para "uma moeda", "duas tentativas")
FEMININAS = r'(?:moedas?|tentativas?|vitórias?|estrelas?|medalhas?|conquistas?|cartas?|palavras?|vezes|horas?|pistas?|rodadas?|fases?|partidas?|figuras?|tintas?|notas?|letras?|frutas?|maçãs?|bananas?|laranjas?|bolas?|casas?|páginas?|semanas?|coisas?|cores?|cenas?|tarefas?|pessoas?|crianças?|caixas?|mil)'


def reais_por_extenso(m):
    inteiro, cent = int(m.group(1).replace('.', '')), int((m.group(2) or '0').ljust(2, '0'))
    partes = []
    if inteiro:
        partes.append(extenso(inteiro) + (' real' if inteiro == 1 else ' reais'))
    if cent:
        partes.append(extenso(cent) + (' centavo' if cent == 1 else ' centavos'))
    return ' e '.join(partes) or 'zero real'


LETRAS = {'B': 'bê', 'C': 'cê', 'D': 'dê', 'G': 'gê', 'H': 'agá', 'P': 'pê', 'T': 'tê', 'V': 'vê', 'X': 'xis', 'Z': 'zê'}
# palavras que a voz poderia ler errado: escritas como se falam (ajustadas depois de ouvir/conferir)
PRONUNCIA = {
    'RPG': 'érre pê gê', '3D': 'três dê', '14-bis': 'catorze-bis', 'Milk-shake': 'milque-xeique',
}
TELEFONES = {'190': 'um, nove, zero', '192': 'um, nove, dois', '193': 'um, nove, três'}
# frases inteiras que a voz lê melhor com pausas (o texto da tela não muda)
FALA_ESPECIAL = {
    'Trava-língua: a aranha arranha a rã, a rã arranha a aranha.': 'Trava-língua! A aranha... arranha a rã. A rã... arranha a aranha.',
}


def para_fala(frase):
    """O que a voz deve ler (o texto mostrado na tela continua igual)."""
    t = limpar(frase)
    if t in FALA_ESPECIAL:
        return FALA_ESPECIAL[t]
    for a, b in PRONUNCIA.items():
        t = re.sub(r'(?<![\wÀ-ú])' + re.escape(a) + r'(?![\wÀ-ú])', b, t)
    t = re.sub(r'^\.\.\.\s*', '', t)                                     # "...e depois na última." continua a frase anterior
    t = re.sub(r'\b([A-ZÀ-Ú]{3,})\b', lambda m: m.group(1).lower(), t)    # ADUBO → adubo (senão a voz soletra)
    t = re.sub(r'\b([BCDGHPTVXZ])\.(?=\s|$)', lambda m: LETRAS[m.group(1)] + '.', t)   # Pedro B. → Pedro bê.
    t = re.sub(r'\bum ([BCDGHPTVXZ])\b', lambda m: 'um ' + LETRAS[m.group(1)], t)      # com um H → com um agá
    t = re.sub(r'(telefone[^.]*?é )(19[0-3])', lambda m: m.group(1) + TELEFONES.get(m.group(2), m.group(2)), t)
    t = t.replace('"', '').replace('“', '').replace('”', '')
    t = re.sub(r'\s*\(\s*', ', ', t)
    t = re.sub(r'\s*\)\s*', ', ', t)
    t = re.sub(r'\s*\+\s*\?(?=\s*$)', ' mais quanto?', t)
    t = re.sub(r'\s*\+\s*\?', ' mais quanto', t)
    t = re.sub(r'\s*=\s*\?', ' é igual a quê?', t).replace('?.', '?').replace('??', '?')
    t = re.sub(r'(\d)\s*-\s*(\d)', r'\1 menos \2', t)
    t = re.sub(r'\s*=\s*', ' é igual a ', t)
    t = re.sub(r'R\$\s*(\d[\d.]*)(?:,(\d{1,2}))?', reais_por_extenso, t)
    t = re.sub(r'(\d+)\s*/\s*(\d+)', lambda m: f'{extenso(int(m.group(1)))} de {extenso(int(m.group(2)))}', t)   # 2/5 → dois de cinco
    t = re.sub(r'(\d+)º', lambda m: {1: 'primeiro', 2: 'segundo', 3: 'terceiro', 4: 'quarto', 5: 'quinto'}.get(int(m.group(1)), m.group(0)), t)
    t = re.sub(r'(\d+)ª', lambda m: {1: 'primeira', 2: 'segunda', 3: 'terceira', 4: 'quarta', 5: 'quinta'}.get(int(m.group(1)), m.group(0)), t)
    # número seguido de palavra feminina: "1 tentativa" → "uma tentativa"
    t = re.sub(r'\b(\d+)(\s+(?:de\s+)?' + FEMININAS + r')\b', lambda m: extenso(int(m.group(1)), True) + m.group(2), t, flags=re.I)
    t = re.sub(r'\b(\d+)\b', lambda m: extenso(int(m.group(1))), t)
    t = t.replace('&', ' e ').replace('%', ' por cento').replace('+', ' mais ').replace('=', ' igual a ')
    t = re.sub(r'\s+,', ',', t)
    t = re.sub(r',(\s*,)+', ',', t)
    t = re.sub(r',\s*([.!?])', r'\1', t)
    t = ' '.join(t.split())
    return t[:1].upper() + t[1:]


if __name__ == '__main__':
    for x in ['Você usou 1 tentativas e ganhou 21 moedas.', 'Pague R$ 7,50 com notas.', 'Custa 200 moedas.', 'Nível 1001!',
              'Você ganhou 12 de 43.', 'A pista 3 começa na letra que piscou. A dica vale 1 tentativa.', 'R$ 0,25', 'R$ 1,00', '2/5']:
        print(x, '→', para_fala(x), dividir_frases(x), [chave(f) for f in dividir_frases(x)])
