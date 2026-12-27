"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re, html

UNITS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
W = '(?:' + '|'.join(list(UNITS)[1:] + list(TENS) + ['hundred', 'thousand']) + ')'
WORDNUM = re.compile(r'\b' + W + r'(?:[\s-]+(?:and\s+)?' + W + r')*\b', re.I)

def word_value(s):
    total = cur = 0
    for w in re.findall(r'[a-z]+', s.lower()):
        if w in UNITS:
            cur += UNITS[w]
        elif w in TENS:
            cur += TENS[w]
        elif w == 'hundred':
            cur = (cur or 1) * 100
        elif w == 'thousand':
            total += (cur or 1) * 1000
            cur = 0
    return total + cur

MONTH = '(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
def clean(t):
    t = re.sub(r'<[^>]+>', ' ', html.unescape(t))
    t = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', t)
    t = t.replace('\u00b7', '.').replace('\u2011', '-')
    t = WORDNUM.sub(lambda m: str(word_value(m.group())) if word_value(m.group()) >= 10 else m.group(), t)
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
    t = re.sub(r'\b(\d{1,3}) (\d{3})(?=\s+(?:patients|participants|subjects|adults|children|women|men|people|individuals))', r'\1\2', t)
    t = re.sub(r'\b' + MONTH + r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b', 'DATE', t)
    t = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b', 'DATE', t, flags=re.I)
    return re.sub(r'\s+', ' ', t)

NUM = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN = r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL = lambda n: r'(?:[^\s.;:]+\s+){0,%d}' % n
ACT = r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'

ARM = re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each', re.I)

TIERS = [
    ('enrolled or randomised', [
        r'\b' + NUM + r'\s+' + FILL(7) + NOUN + r'\s+(?:' + FILL(9) + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?' + ACT,
        r'\b' + ACT + r'\s+(?:a\s+total\s+of\s+)?' + NUM + r'\s+' + FILL(6) + NOUN
    ]),
    ('total or included', [
        r'\btotal\s+of\s+' + NUM + r'\s+' + FILL(6) + NOUN,
        r'\b' + NUM + r'\s+' + FILL(6) + NOUN + r'\s+' + FILL(4) + r'(?:included|participated|completed|took\s+part)',
        r'\bincluded\s+' + NUM + r'\s+' + FILL(6) + NOUN
    ]),
    ('only count of people', [
        r'\b' + NUM + r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'
        r'(?:patients|participants|subjects|adults|children|women|men|volunteers|individuals|people)'
    ]),
    ('single n =', [
        r'\bn\s*=\s*(\d{1,6})\b'
    ]),
    ('number after verb', [
        r'\b' + ACT + r'\s+' + NUM + r'\s+' + FILL(5) + r'(?:patients|participants|subjects|adults|children|women|men|volunteers|individuals|people)'
    ])
]

def read(text):
    t = clean(text)
    for name, pats in TIERS:
        hits = []
        for pat in pats:
            for m in re.finditer(pat, t, re.I):
                try:
                    num = int(m.group(1))
                    if num >= 5 and not ('people' in name and ARM.search(t[m.end():m.end() + 110])):
                        hits.append((num, m.group(0)))
                except (IndexError, AttributeError):
                    continue
        if hits:
            nums = sorted({n for n, _ in hits})
            if len(nums) == 1:
                return nums[0], name, hits[0][1]
            if len(nums) > 1:
                return None, f'more than one number: {"/ ".join(map(str, nums))}', hits[0][1]
    return None, 'no number found', ''
