"""Frases fixas escritas direto no código do app (mensagens de erro, dicas...), para nenhuma ficar sem áudio."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from texto_fala import dividir_frases, chave, para_fala
src = (Path(__file__).resolve().parent.parent / 'index.html').read_text(encoding='utf-8')
a = src.index('   MUNDO DIGITAL: aparelhos e tarefas'); b = src.index('/* =====', src.index('function regraVolume'))
c = src.index('/* ---------- MUNDO DIGITAL (tecnologia)'); d = src.index('/* ----------', c + 10)
js = src[a:b] + '\n' + src[c:d]
achadas = set()
for linha in js.split('\n'):
    if re.search(r'aria-label|alt:|alt=|title=|console\.|//\s|data-|class=', linha) and not re.search(r'ctl\.(msg|acerto|erro|instrucao)|falar\(|aviso\(|texto:|instrucao:|fato:|dica:|msg:', linha):
        continue
    for m in re.finditer(r"'((?:[^'\\]|\\.){3,}?)'|`([^`$]{3,}?)`|`([^`]*\$\{aparelho\}[^`]*)`", linha):
        t = m.group(1) or m.group(2) or m.group(3)
        if t and (re.fullmatch(r'[.A-Za-z]+', t) or '..' in t.strip('.') or not re.search(r'[a-zà-ú]{3}', t)):
            continue
        if not t or not re.search(r'[A-Za-zÀ-ú]{2}', t) or not re.search(r'[.!?]$', t.strip()) or re.search(r'[<>{}=]|\\n', t.replace('${aparelho}', '')):
            continue
        if '${aparelho}' in t:
            for ap in ('celular', 'tablet', 'computador'): achadas.add(t.replace('${aparelho}', ap))
        else:
            achadas.add(t.replace("\\'", "'"))
base = json.load(open(sys.argv[1]))
ids = {f['id'] for f in base}
novas = 0
for t in sorted(achadas):
    for fr in dividir_frases(t):
        k = chave(fr)
        if k not in ids:
            ids.add(k); novas += 1
            base.append(dict(id=k, frase=fr, fala=para_fala(fr), origem='codigo'))
json.dump(base, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
print('literais:', len(achadas), 'frases novas:', novas, 'total:', len(base))
