"""Reads the number of people enrolled or randomised from a trial abstract.

read(text) returns (number or None, reason, quoted words).
"""
import html
import re

# ---------------------------------------------------------------- number words
ONES = ('zero one two three four five six seven eight nine ten eleven twelve '
        'thirteen fourteen fifteen sixteen seventeen eighteen nineteen').split()
TENS_WORDS = ('twenty thirty forty fifty sixty seventy eighty ninety').split()

UNITS = {w: i for i, w in enumerate(ONES)}
TENS = {w: 10 * (i + 2) for i, w in enumerate(TENS_WORDS)}
_ANY_NUMBER_WORD = '|'.join(list(UNITS)[1:] + list(TENS) + ['hundred', 'thousand'])
NUMBER_WORDS = re.compile(
    r'\b(?:' + _ANY_NUMBER_WORD + r')(?:[\s-]+(?:and\s+)?(?:' + _ANY_NUMBER_WORD + r'))*\b',
    re.I)


def word_value(phrase):
    """Turn a spelled-out number such as 'two hundred and six' into 206."""
    total = current = 0
    for word in re.findall(r'[a-z]+', phrase.lower()):
        if word in UNITS:
            current += UNITS[word]
        elif word in TENS:
            current += TENS[word]
        elif word == 'hundred':
            current = (current or 1) * 100
        elif word == 'thousand':
            total += (current or 1) * 1000
            current = 0
    return total + current


# ---------------------------------------------------------------- cleaning
MONTH = ('(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|'
         'Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)')
THIN_SPACES = r'[\u2009\u202f\u00a0\u2002\u2003]'
DATE_AFTER_MONTH = re.compile(r'\b' + MONTH + r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b')
DATE_AFTER_PREP = re.compile(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b', re.I)
THOUSANDS_COMMA = re.compile(r'(?<=\d),(?=\d{3}\b)')
THOUSANDS_SPACE = re.compile(
    r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))')


def _spell_out_to_digits(match):
    phrase = match.group()
    value = word_value(phrase)
    return str(value) if value >= 10 else phrase


def clean(text):
    """Unescape HTML, normalise spaces and dashes, turn words into digits,
    and replace year-only dates with the token DATE."""
    text = re.sub(r'<[^>]+>', ' ', html.unescape(text))
    text = re.sub(THIN_SPACES, ' ', text).replace('\u00b7', '.').replace('\u2011', '-')
    text = NUMBER_WORDS.sub(_spell_out_to_digits, text)
    text = THOUSANDS_COMMA.sub('', text)
    text = THOUSANDS_SPACE.sub(r'\1\2', text)
    text = DATE_AFTER_MONTH.sub('DATE', text)
    text = DATE_AFTER_PREP.sub('DATE', text)
    return re.sub(r'\s+', ' ', text)


# ---------------------------------------------------------------- patterns
# A number not glued to other digits, decimals, fractions, percentages or ranges.
NUM = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN = (r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|'
        r'individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|'
        r'cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|'
        r'survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)')
ACT = (r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|'
       r'recruited|(?:underwent|received)\s+randomi[sz]ation)')


def gap(max_words):
    """Up to max_words loosely matched words, none crossing a sentence break."""
    return r'(?:[^\s.;:]+\s+){0,%d}?' % max_words


# A count that belongs to one treatment arm is not the trial total:
# 'N women in the placebo group', 'N patients received ...'.
ARM = re.compile(
    r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|'
    r'(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b'
    r'|^\s*(?:in|to)\s+(?:the\s+)?each',
    re.I)

# Each tier is (reason, [patterns]). Tiers are tried in order; the first tier
# that names exactly one number wins.
TIERS = [
    ('enrolled or randomised', [
        NUM + r'\s+' + gap(7) + NOUN + r'\s+(?:' + gap(9)
        + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?' + ACT,
        r'\b' + ACT + r'\s+(?:a\s+total\s+of\s+)?' + NUM + r'\s+' + gap(6) + NOUN,
    ]),
    ('total or included', [
        r'\btotal\s+of\s+' + NUM + r'\s+' + gap(6) + NOUN,
        NUM + r'\s+' + gap(6) + NOUN + r'\s+' + gap(4)
        + r'(?:included|participated|completed|took\s+part)',
        r'\bincluded\s+' + NUM + r'\s+' + gap(6) + NOUN,
    ]),
    ('only count of people', [
        NUM + r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?' + NOUN,
    ]),
    ('single n =', [
        r'\bn\s*=\s*(\d{1,6})\b',
    ]),
]
COMPILED_TIERS = [(name, [re.compile(p, re.I) for p in pats]) for name, pats in TIERS]


def read(text):
    """Return (number or None, reason, quoted words) for a trial abstract."""
    cleaned = clean(text)
    for name, patterns in COMPILED_TIERS:
        hits = []
        for pattern in patterns:
            for m in pattern.finditer(cleaned):
                value = int(m.group(1))
                if value < 5:
                    continue
                if 'people' in name and ARM.search(cleaned[m.end():m.end() + 110]):
                    continue
                hits.append((value, m.group(0)))
        numbers = sorted({value for value, _ in hits})
        if len(numbers) == 1:
            return numbers[0], name, hits[0][1]
        if len(numbers) > 1:
            return None, 'more than one number: ' + ' / '.join(map(str, numbers)), hits[0][1]
    return None, 'no number found', ''
