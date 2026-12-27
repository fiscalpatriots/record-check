"""Reads the number of people enrolled or randomised from a trial abstract.

read(text) returns (number or None, reason, quoted words).
"""
import html
import re

# ---------------------------------------------------------------- number words

UNITS = {word: value for value, word in enumerate(
    'zero one two three four five six seven eight nine ten eleven twelve '
    'thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {word: 10 * tens for tens, word in enumerate(
    'twenty thirty forty fifty sixty seventy eighty ninety'.split(), start=2)}

# 'zero' is left out: it never starts or continues a written number here.
_NUMBER_WORDS = list(UNITS)[1:] + list(TENS) + ['hundred', 'thousand']
_NUMBER_WORD = '(?:' + '|'.join(_NUMBER_WORDS) + ')'
WRITTEN_NUMBER = re.compile(
    rf'\b{_NUMBER_WORD}(?:[\s-]+(?:and\s+)?{_NUMBER_WORD})*\b', re.I)


def word_value(phrase):
    """Value of a written number such as 'one hundred and twenty-five'."""
    thousands = current = 0
    for word in re.findall(r'[a-z]+', phrase.lower()):
        if word in UNITS:
            current += UNITS[word]
        elif word in TENS:
            current += TENS[word]
        elif word == 'hundred':
            current = (current or 1) * 100
        elif word == 'thousand':
            thousands += (current or 1) * 1000
            current = 0
    return thousands + current


def _as_digits(match):
    """Digits for a written number of 10 or more; smaller ones stay as words."""
    value = word_value(match.group())
    return str(value) if value >= 10 else match.group()


# ---------------------------------------------------------------- cleaning

MONTH = ('(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|'
         'Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)')
YEAR = r'(?:19|20)\d\d'


def clean(text):
    """Normalise markup, spacing and numbers, and mask dates."""
    text = re.sub(r'<[^>]+>', ' ', html.unescape(text))
    text = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', text)
    text = text.replace('\u00b7', '.').replace('\u2011', '-')
    text = WRITTEN_NUMBER.sub(_as_digits, text)
    # Join thousands written as '1,200' or '1 200'.
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    text = re.sub(
        r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|'
        r'children|women|men|people|individuals))', r'\1\2', text)
    # Mask dates so that years are not read as counts.
    text = re.sub(rf'\b{MONTH}\.?\s+(?:\d{{1,2}},?\s+)?{YEAR}\b', 'DATE', text)
    text = re.sub(rf'\b(?:in|from|since|between|and|to|until)\s+{YEAR}\b',
                  'DATE', text, flags=re.I)
    return re.sub(r'\s+', ' ', text)


# ---------------------------------------------------------------- patterns

# A stand-alone count: not part of a decimal, range, ratio or percentage.
NUM = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN = (r'(?:patients?|participants?|subjects?|adults?|children|women|men|'
        r'volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|'
        r'adolescents?|students?|cases|veterans|smokers|mothers|families|'
        r'couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|'
        r'nurses|caregivers|parturients|girls|boys)')
ACT = (r'(?:enrol+ed|randomi[sz]ed|'
       r'randomly\s+(?:assigned|allocated|divided|distributed)|recruited|'
       r'(?:underwent|received)\s+randomi[sz]ation)')


def _words(limit):
    """Up to `limit` words within the same clause, as few as possible."""
    return r'(?:[^\s.;:]+\s+){0,%d}?' % limit


def _compile(*patterns):
    return [re.compile(pattern, re.I) for pattern in patterns]


ENROLLED = 'enrolled or randomised'
TOTAL = 'total or included'
ONLY_COUNT = 'only count of people'
SINGLE_N = 'single n ='

# Tried in order; the first tier that finds any number decides the answer.
TIERS = [
    (ENROLLED, _compile(
        # '120 patients (... were) randomised'
        NUM + r'\s+' + _words(7) + NOUN + r'\s+(?:' + _words(9)
        + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?'
        + ACT,
        # 'enrolled (a total of) 120 patients'
        r'\b' + ACT + r'\s+(?:a\s+total\s+of\s+)?' + NUM + r'\s+'
        + _words(6) + NOUN)),
    (TOTAL, _compile(
        r'\btotal\s+of\s+' + NUM + r'\s+' + _words(6) + NOUN,
        NUM + r'\s+' + _words(6) + NOUN + r'\s+' + _words(4)
        + r'(?:included|participated|completed|took\s+part)',
        r'\bincluded\s+' + NUM + r'\s+' + _words(6) + NOUN)),
    (ONLY_COUNT, _compile(
        NUM + r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?' + NOUN)),
    (SINGLE_N, _compile(r'\bn\s*=\s*(\d{1,6})\b')),
]

# A count that belongs to one treatment arm ('N women in the placebo group',
# 'N patients received ...') is recognised by the words that follow it.
ARM = re.compile(
    r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|'
    r'(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?'
    r'[^.;,]{0,40}?(?:,|and)\s*\d)\b'
    r'|^\s*(?:in|to)\s+(?:the\s+)?each', re.I)
ARM_WINDOW = 110

# Smaller numbers are not believed to be enrolment figures.
MINIMUM = 5


# ---------------------------------------------------------------- reading

def _find_counts(text, tier, patterns):
    """All (number, quoted words) that one tier finds, in pattern order."""
    hits = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            number = int(match.group(1))
            if number < MINIMUM:
                continue
            # Arm counts are only screened out where nothing else vouches
            # for the number.
            if tier == ONLY_COUNT and ARM.search(
                    text[match.end():match.end() + ARM_WINDOW]):
                continue
            hits.append((number, match.group(0)))
    return hits


def read(text):
    """Return (number or None, reason, quoted words)."""
    cleaned = clean(text)
    for tier, patterns in TIERS:
        hits = _find_counts(cleaned, tier, patterns)
        if not hits:
            continue
        numbers = sorted({number for number, _ in hits})
        quote = hits[0][1]
        if len(numbers) == 1:
            return numbers[0], tier, quote
        listed = ' / '.join(map(str, numbers))
        return None, f'more than one number: {listed}', quote
    return None, 'no number found', ''
