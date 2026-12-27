"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html

UNITS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
WORD_PATTERNS = '(?:' + '|'.join(list(UNITS)[1:] + list(TENS) + ['hundred', 'thousand']) + ')'
WORDNUM_PATTERN = re.compile(r'\b' + WORD_PATTERNS + r'(?:[\s-]+(?:and\s+)?' + WORD_PATTERNS + r')*\b', re.I)

def word_value(s):
    """Calculates the numerical value of a word string."""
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

MONTH = '(?i)(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'

def clean(text):
    """Cleans and normalizes the input text."""
    text = html.unescape(text)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', text).replace('\u00b7', '.').replace('\u2011', '-')
    text = WORDNUM_PATTERN.sub(lambda m: str(word_value(m.group())) if word_value(m.group()) >= 10 else m.group(), text)
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    text = re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))', r'\1\2', text)
    text = re.sub(r'\b' + MONTH + r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b', 'DATE', text)
    text = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b', 'DATE', text, flags=re.I)
    return re.sub(r'\s+', ' ', text)

NUM_PATTERN = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN_PATTERN = r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL_PATTERN = lambda n: r'(?:[^\s.;:]+\s+){0,%d}?' % n
ACT_PATTERN = r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
ARM_PATTERN = re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each', re.I)

TIERS = [
    ('enrolled or randomised', [NUM_PATTERN + r'\s+' + FILL_PATTERN(7) + NOUN_PATTERN + r'\s+(?:' + FILL_PATTERN(9) + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?' + ACT_PATTERN,
                                 r'\b' + ACT_PATTERN + r'\s+(?:a\s+total\s+of\s+)?' + NUM_PATTERN + r'\s+' + FILL_PATTERN(6) + NOUN_PATTERN]),
    ('total or included', [r'\btotal\s+of\s+' + NUM_PATTERN + r'\s+' + FILL_PATTERN(6) + NOUN_PATTERN,
                            NUM_PATTERN + r'\s+' + FILL_PATTERN(6) + NOUN_PATTERN + r'\s+' + FILL_PATTERN(4) + r'(?:included|participated|completed|took\s+part)',
                            r'\bincluded\s+' + NUM_PATTERN + r'\s+' + FILL_PATTERN(6) + NOUN_PATTERN]),
    ('only count of people', [NUM_PATTERN + r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?' + NOUN_PATTERN]),
    ('single n =', [r'\bn\s*=\s*(\d{1,6})\b'])
]


def read(text):
    """Reads the number of people enrolled or randomised from a trial abstract."""
    text = clean(text)
    for name, patterns in TIERS:
        hits = [(int(m.group(1)), m.group(0)) for p in patterns for m in re.finditer(p, text, re.I) if int(m.group(1)) >= 5 and not ('people' in name and ARM_PATTERN.search(text[m.end():m.end() + 110]))]
        nums = sorted({n for n, _ in hits})
        if len(nums) == 1:
            return nums[0], name, hits[0][1]
        if len(nums) > 1:
            return None, 'more than one number: ' + ' / '.join(map(str, nums)), hits[0][1]
    return None, 'no number found', ''
