"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import html, re

VALUE = dict(zip('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety'.split(), [*range(1, 20), *range(20, 100, 10)]))
_W = '|'.join([*VALUE, 'hundred', 'thousand'])
WORDNUM = re.compile(rf'\b(?:{_W})(?:[\s-]+(?:and\s+)?(?:{_W}))*\b', re.I)
NOUN = r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
NUM = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
ACT = r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
ARM = re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each', re.I)
gap = lambda n: rf'(?:[^\s.;:]+\s+){{0,{n}}}?'
TIERS = [
    ('enrolled or randomised', [
        NUM + r'\s+' + gap(7) + NOUN + r'\s+(?:' + gap(9) + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?' + ACT,
        r'\b' + ACT + r'\s+(?:a\s+total\s+of\s+)?' + NUM + r'\s+' + gap(6) + NOUN]),
    ('total or included', [
        r'\btotal\s+of\s+' + NUM + r'\s+' + gap(6) + NOUN,
        NUM + r'\s+' + gap(6) + NOUN + r'\s+' + gap(4) + r'(?:included|participated|completed|took\s+part)',
        r'\bincluded\s+' + NUM + r'\s+' + gap(6) + NOUN]),
    ('only count of people', [NUM + r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?' + NOUN]),
    ('single n =', [r'\bn\s*=\s*(\d{1,6})\b']),
]

def _digits(m):
    total = cur = 0
    for w in re.findall(r'[a-z]+', m.group().lower()):
        if w in VALUE: cur += VALUE[w]
        elif w == 'hundred': cur = (cur or 1) * 100
        elif w == 'thousand': total, cur = total + (cur or 1) * 1000, 0
    v = total + cur
    return str(v) if v >= 10 else m.group()


def clean(t):
    t = re.sub(r'<[^>]+>', ' ', html.unescape(t))
    t = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', t).replace('\u00b7', '.').replace('\u2011', '-')
    t = WORDNUM.sub(_digits, t)
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
    t = re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))', r'\1\2', t)
    t = re.sub(r'\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b', 'DATE', t)
    t = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b', 'DATE', t, flags=re.I)
    return re.sub(r'\s+', ' ', t)

def read(text):
    t = clean(text)
    for name, pats in TIERS:
        h = [(int(m.group(1)), m.group(0)) for p in pats for m in re.finditer(p, t, re.I)
                if int(m.group(1)) >= 5 and not ('people' in name and ARM.search(t[m.end():m.end() + 110]))]
        ns = sorted({n for n, _ in h})
        if len(ns) == 1: return ns[0], name, h[0][1]
        if ns: return None, 'more than one number: ' + ' / '.join(map(str, ns)), h[0][1]
    return None, 'no number found', ''