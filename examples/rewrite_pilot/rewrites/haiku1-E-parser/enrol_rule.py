"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words).

Parsing style: split the text into sentences, split each sentence into words,
then walk the words with ordinary loops. There are no large regular expressions.
"""
import html
import re

SENTENCE_BREAK = re.compile(r'(?<!\d)\.|\.(?!\d)|[;:!?]')   # a '.' inside 1.5 does not end a sentence
WORD = re.compile(r'[A-Za-z]+|\d+')

ONES = dict(zip('one two three four five six seven eight nine ten eleven twelve '
                'thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(), range(1, 20)))
TENS = dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(), range(20, 100, 10)))
SPELLED = {**ONES, **TENS, 'hundred': 100, 'thousand': 1000}

MONTHS = set('jan january feb february mar march apr april may jun june jul july '
             'aug august sep sept september oct october nov november dec december'.split())
PREPOSITIONS = {'in', 'from', 'since', 'between', 'and', 'to', 'until'}
NOUNS = set('''patient patients participant participants subject subjects adult adults children women men
volunteer volunteers individual individuals people person persons infant infants neonate neonates
newborn newborns adolescent adolescents student students case cases veteran veterans smoker smokers
mother mothers family families couple couples pair pairs dyad dyads eye eyes female females male males
survivor survivors resident residents athlete athletes nurse nurses caregiver caregivers parturient
parturients girl girls boy boys'''.split())
RANDOMISED = {'enrolled', 'enroled', 'randomised', 'randomized', 'recruited'}
ASSIGNED = {'assigned', 'allocated', 'divided', 'distributed'}
ARM_WORDS = {'group', 'arm', 'received'}
ARM_VERBS = {'assigned', 'allocated', 'randomised', 'randomized'}
TIME_ADVERBS = {'subsequently', 'then', 'prospectively'}


# ---------------------------------------------------------------- text cleaning
def clean(text):
    """Remove markup and odd characters, and close up thousands separators."""
    text = re.sub(r'<[^>]+>', ' ', html.unescape(text))
    text = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', text).replace('\u00b7', '.').replace('\u2011', '-')
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    text = re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))',
                  r'\1\2', text)
    return re.sub(r'\s+', ' ', text)


# ---------------------------------------------------------------- word walk
def spelled_number(sentence, toks, i):
    """Value and token index of the spelled-out number that starts at token i."""
    total = current = 0
    last = i
    j = i
    while j < len(toks):
        if j > i and not re.fullmatch(r'[\s-]+', sentence[toks[j - 1].end():toks[j].start()]):
            break
        word = toks[j].group().lower()
        if word == 'and':
            if j + 1 < len(toks) and toks[j + 1].group().lower() in SPELLED:
                j += 1
                continue
            break
        if word not in SPELLED:
            break
        if word in ONES or word in TENS:
            current += SPELLED[word]
        elif word == 'hundred':
            current = (current or 1) * 100
        else:
            total += (current or 1) * 1000
            current = 0
        last = j
        j += 1
    return total + current, last


def digit_ok(sentence, start, end):
    """False when the number is part of a decimal, fraction, percentage or range."""
    before = sentence[start - 1] if start > 0 else ''
    after = sentence[end:end + 12]
    if before and before in '.,/=<>-':
        return False
    if after[:1] in ('%', '-') or after.startswith('.') and after[1:2].isdigit():
        return False
    if after.lstrip(' ').startswith('%'):
        return False
    return True


def span(sentence, items, first, last):
    """The quoted text from item first to item last, with spelled-out numbers shown as digits."""
    out = []
    for idx in range(first, last + 1):
        if idx > first:
            out.append(sentence[items[idx - 1]['end']:items[idx]['start']])
        out.append(items[idx]['text'])
    return ''.join(out)


def spaced(sentence, item):
    """True when a word or number is followed by a space (the original patterns need one)."""
    return sentence[item['end']:item['end'] + 1].isspace()


def make_number(sentence, start, end, value):
    text = sentence[start:end]
    return {'low': '#', 'value': value, 'digits': text.isdigit(), 'text': text if text.isdigit() else str(value),
            'count': len(str(value)) <= 6 and digit_ok(sentence, start, end)
            and sentence[end:end + 1].isspace(),
            'start': start, 'end': end}


def is_date_context(items):
    """A year after 'in', 'from', 'between'..., or after a month name, is a date, not a count."""
    if not items:
        return False
    if items[-1]['low'] in PREPOSITIONS or items[-1]['low'] in MONTHS:
        return True
    return len(items) >= 2 and items[-2]['low'] in MONTHS and items[-1]['value'] is not None


def words_of(sentence):
    """The words and numbers of one sentence, in order."""
    toks = list(WORD.finditer(sentence))
    items = []
    i = 0
    while i < len(toks):
        tok = toks[i]
        word = tok.group().lower()
        if word in SPELLED:
            value, last = spelled_number(sentence, toks, i)
            if value >= 10:
                items.append(make_number(sentence, tok.start(), toks[last].end(), value))
                i = last + 1
                continue
        if tok.group().isdigit():
            value = int(tok.group())
            if len(tok.group()) == 4 and 1900 <= value <= 2099 and is_date_context(items):
                items.append({'low': 'date', 'value': None, 'count': False, 'text': 'DATE',
                              'start': tok.start(), 'end': tok.end()})
            else:
                items.append(make_number(sentence, tok.start(), tok.end(), value))
        else:
            items.append({'low': word, 'value': None, 'count': False, 'text': tok.group(),
                          'start': tok.start(), 'end': tok.end()})
        i += 1
    return items


def act_length(items, i):
    """Number of words in an enrolment or randomisation phrase starting at item i (0 if none)."""
    if i >= len(items):
        return 0
    low = items[i]['low']
    nxt = items[i + 1]['low'] if i + 1 < len(items) else ''
    if low in RANDOMISED:
        return 1
    if low == 'randomly' and nxt in ASSIGNED:
        return 2
    if low in ('underwent', 'received') and nxt in ('randomisation', 'randomization'):
        return 2
    return 0


def enrolment_after_noun(items, k):
    """Index just past an enrolment phrase after the noun at k, or 0.
    Allows up to nine words, then 'were/was/being', then the phrase."""
    n = act_length(items, k + 1)
    if n:
        return k + 1 + n
    for g in range(k + 1, min(k + 11, len(items))):
        if items[g]['low'] in ('were', 'was', 'being'):
            m = g + 1
            while m < len(items) and items[m]['low'] in TIME_ADVERBS:
                m += 1
            n = act_length(items, m)
            if n:
                return m + n
    return 0


def arm_follows(sentence, items, k):
    """True when the words after the count at noun k show it belongs to one treatment arm:
    'N women in the placebo group', 'N patients received ...', 'assigned to X, and 60'."""
    end = items[k]['end']
    head = [m.group().lower() for m in WORD.finditer(sentence[end:end + 60])]
    if ARM_WORDS & set(head):
        return True
    if any(a == 'were' and b == 'given' for a, b in zip(head, head[1:])):
        return True
    if head[:2] in (['in', 'each'], ['to', 'each']) or head[:3] in (['in', 'the', 'each'], ['to', 'the', 'each']):
        return True
    for idx in range(k + 1, min(k + 12, len(items))):
        if items[idx]['low'] in ARM_VERBS and idx + 2 < len(items) and items[idx + 1]['low'] == 'to':
            j = idx + 2
            if items[j]['low'] == 'the':
                j += 1
            for m in range(j, min(j + 8, len(items))):
                joined = sentence[items[m - 1]['end']:items[m]['start']]
                if items[m]['count'] and (items[m - 1]['low'] == 'and' or ',' in joined):
                    return True
    return False


# ---------------------------------------------------------------- tiers
def tier_enrolled(sentence, items):
    """'120 patients were randomised', 'enrolled a total of 120 adults'."""
    hits = []
    n = len(items)
    for c in range(n):
        if not items[c]['count']:
            continue
        for k in range(c + 1, min(c + 9, n)):          # up to seven words between count and noun
            if items[k]['low'] in NOUNS and spaced(sentence, items[k]):
                end = enrolment_after_noun(items, k)
                if end:
                    hits.append((items[c]['value'], span(sentence, items, c, end - 1)))
    for a in range(n):
        length = act_length(items, a)
        if not length:
            continue
        j = a + length
        starts = [j]
        if [x['low'] for x in items[j:j + 3]] == ['a', 'total', 'of']:
            starts.append(j + 3)
        for c in starts:
            if c >= n or not items[c]['count']:
                continue
            for k in range(c + 1, min(c + 8, n)):      # up to six words between count and noun
                if items[k]['low'] in NOUNS:
                    hits.append((items[c]['value'], span(sentence, items, a, k)))
                    break
    return hits


def tier_total(sentence, items):
    """'a total of 120 patients', '120 patients ... were included/completed'."""
    hits = []
    n = len(items)
    for a in range(n - 2):
        if items[a]['low'] == 'total' and items[a + 1]['low'] == 'of' and items[a + 2]['count']:
            c = a + 2
            for k in range(c + 1, min(c + 8, n)):
                if items[k]['low'] in NOUNS:
                    hits.append((items[c]['value'], span(sentence, items, a, k)))
                    break
    for c in range(n):
        if not items[c]['count']:
            continue
        for k in range(c + 1, min(c + 8, n)):
            if items[k]['low'] not in NOUNS:
                continue
            found = False
            if not spaced(sentence, items[k]):
                continue
            for v in range(k + 1, min(k + 6, n)):      # up to four words between noun and verb
                if items[v]['low'] in ('included', 'participated', 'completed'):
                    hits.append((items[c]['value'], span(sentence, items, c, v)))
                    found = True
                    break
                if items[v]['low'] == 'took' and v + 1 < n and items[v + 1]['low'] == 'part':
                    hits.append((items[c]['value'], span(sentence, items, c, v + 1)))
                    found = True
                    break
            if found:
                break
    for a in range(n - 1):
        c = a + 1
        if items[a]['low'] == 'included' and items[c]['count']:
            for k in range(c + 1, min(c + 8, n)):
                if items[k]['low'] in NOUNS:
                    hits.append((items[c]['value'], span(sentence, items, a, k)))
                    break
    return hits


def tier_people(sentence, items):
    """'120 adults', skipping counts that belong to one treatment arm."""
    hits = []
    n = len(items)
    for c in range(n):
        if not items[c]['count']:
            continue
        for k in range(c + 1, min(c + 6, n)):         # up to four words between count and noun
            if items[k]['low'] in NOUNS:
                if not arm_follows(sentence, items, k):
                    hits.append((items[c]['value'], span(sentence, items, c, k)))
                break
            if items[k]['low'] in ('of', 'based'):
                break
    return hits


def tier_n(sentence, items):
    """'n = 120' with digits only."""
    hits = []
    for i in range(len(items) - 1):
        a, b = items[i], items[i + 1]
        if a['low'] == 'n' and b['digits'] and b['end'] - b['start'] <= 6 and sentence[a['end']:b['start']].strip() == '=':
            hits.append((b['value'], span(sentence, items, i, i + 1)))
    return hits


TIERS = [
    ('enrolled or randomised', tier_enrolled),
    ('total or included', tier_total),
    ('only count of people', tier_people),
    ('single n =', tier_n),
]


def read(text):
    """Return (number or None, reason, quoted words) for a trial abstract."""
    sentences = [(s, words_of(s)) for s in SENTENCE_BREAK.split(clean(text))]
    for name, finder in TIERS:
        hits = []
        for sentence, items in sentences:
            hits.extend(finder(sentence, items))
        hits = [(value, quote) for value, quote in hits if value >= 5]
        numbers = sorted({value for value, _ in hits})
        if len(numbers) == 1:
            return numbers[0], name, hits[0][1]
        if numbers:
            return None, 'more than one number: ' + ' / '.join(map(str, numbers)), hits[0][1]
    return None, 'no number found', ''
