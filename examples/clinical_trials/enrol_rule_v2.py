"""Version 2. A rewrite of enrol_rule_v1.py by the same AI tool, meant to be easier to read and maintain.
Long search patterns are replaced by small named steps that walk through the words of one sentence at a time.
Behaviour is meant to be the same: RULE-BEHAVIOUR-rev1.txt. Never sees the registry."""
import re, html

PEOPLE = set("""patient patients participant participants subject subjects adult adults children women men volunteer volunteers
individual individuals people person persons infant infants neonates newborn newborns adolescent adolescents student students cases
veterans smokers mothers families couples pairs dyads eyes females males survivors residents athletes nurses caregivers parturients
girls boys""".split())
ENROL_WORDS = {'enrolled', 'enroled', 'randomized', 'randomised', 'recruited'}
RANDOM_VERBS = {'assigned', 'allocated', 'divided', 'distributed'}
TOOK_PART = {'included', 'participated', 'completed'}
MONTHS = {'jan', 'january', 'feb', 'february', 'mar', 'march', 'apr', 'april', 'may', 'jun', 'june', 'jul', 'july', 'aug', 'august',
          'sep', 'sept', 'september', 'oct', 'october', 'nov', 'november', 'dec', 'december'}
DATE_LEAD = MONTHS | {'in', 'from', 'since', 'between', 'and', 'to', 'until'}
ONES = dict(zip('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(), range(1, 20)))
TENS = dict(zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(), range(20, 100, 10)))
SMALLEST_COUNT = 5


def bare(word):
    return word.lower().strip('()[],;:"\'')


def words_to_digits(text):
    """'One hundred twenty-four patients' becomes '124 patients'."""
    out, value, thousands, held = [], 0, 0, []
    def flush():
        nonlocal value, thousands, held
        if held:
            total = thousands + value
            out.append(str(total) if total >= 10 else ' '.join(held))
        value, thousands, held = 0, 0, []
    for word in text.split():
        parts = bare(word).split('-')
        if all(p in ONES or p in TENS or p in ('hundred', 'thousand') for p in parts):
            for p in parts:
                if p == 'hundred': value = (value or 1) * 100
                elif p == 'thousand': thousands, value = (value or 1) * 1000, 0
                else: value += ONES.get(p) or TENS[p]
            held.append(word)
        elif bare(word) == 'and' and held and value % 100 == 0:
            continue
        else:
            flush(); out.append(word)
    flush()
    return ' '.join(out)


def sentences(abstract):
    text = html.unescape(re.sub(r'<[^>]+>', ' ', abstract))
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    for sentence in re.split(r'(?<=[.;])\s+(?=[A-Z0-9])', text):
        yield words_to_digits(sentence).split()


def count_at(words, i):
    """The whole number at position i, or None if it is a date, percentage, decimal, range or too small."""
    token = bare(words[i])
    if not token.isdigit() or int(token) < SMALLEST_COUNT:
        return None
    if words[i].startswith('/') or '%' in words[i] or (i + 1 < len(words) and words[i + 1].startswith('%')):
        return None
    before = bare(words[i - 1]).rstrip('.') if i else ''
    if len(token) == 4 and token[:2] in ('19', '20') and (before in DATE_LEAD or before.isdigit()):
        return None
    if before in MONTHS or before in ('=', '<', '>'):
        return None
    return int(token)


def next_people_word(words, i, reach):
    for j in range(i + 1, min(i + 2 + reach, len(words))):
        if bare(words[j]).rstrip('.') in PEOPLE:
            return j
        if words[j].endswith((';', ':')):
            return None
    return None


def is_enrolment(words, j):
    w = bare(words[j]).rstrip('.')
    if w in ENROL_WORDS:
        return True
    return w in RANDOM_VERBS and j > 0 and bare(words[j - 1]) == 'randomly'


def enrolled_counts(words):
    for i in range(len(words)):
        n = count_at(words, i)
        if n is None: continue
        j = next_people_word(words, i, 7)
        if j is None: continue
        after = range(j + 1, min(j + 13, len(words)))
        if any(is_enrolment(words, k) and (k == j + 1 or bare(words[k - 1]) in ('were', 'was', 'being', 'randomly', 'then', 'subsequently', 'prospectively')) for k in after):
            yield n, words[i:j + 13]
        elif i and (is_enrolment(words, i - 1) or (bare(words[i - 1]) == 'of' and i >= 4 and is_enrolment(words, i - 4))):
            yield n, words[max(0, i - 4):j + 1]


def included_counts(words):
    for i in range(len(words)):
        n = count_at(words, i)
        if n is None: continue
        j = next_people_word(words, i, 6)
        if j is None: continue
        lead = [bare(w) for w in words[max(0, i - 2):i]]
        after = [bare(w).rstrip('.') for w in words[j + 1:j + 6]]
        if lead == ['total', 'of'] or lead[-1:] == ['included'] or TOOK_PART & set(after) or ('took' in after and 'part' in after):
            yield n, words[max(0, i - 2):j + 6]


def belongs_to_one_arm(words, j):
    after = [bare(w).rstrip('.') for w in words[j + 1:j + 10]]
    return bool({'group', 'arm', 'received'} & set(after)) or 'each' in after[:3] or after[:2] == ['were', 'given']


def plain_counts(words):
    for i in range(len(words)):
        n = count_at(words, i)
        if n is None: continue
        j = next_people_word(words, i, 4)
        if j is None or {'of', 'based'} & {bare(w) for w in words[i + 1:j]} or belongs_to_one_arm(words, j): continue
        yield n, words[i:j + 1]


def n_equals(words):
    for m in re.finditer(r'\bn\s*=\s*(\d{1,6})\b', ' '.join(words), re.I):
        if int(m.group(1)) >= SMALLEST_COUNT:
            yield int(m.group(1)), [m.group()]


KINDS = [('enrolled or randomised', enrolled_counts), ('total or included', included_counts),
         ('only count of people', plain_counts), ('single n =', n_equals)]


def read(abstract):
    body = list(sentences(abstract))
    for name, find in KINDS:
        found = [hit for words in body for hit in find(words)]
        numbers = sorted({n for n, _ in found})
        if len(numbers) == 1:
            return numbers[0], name, ' '.join(found[0][1])
        if numbers:
            return None, 'more than one number: ' + ' / '.join(map(str, numbers)), ' '.join(found[0][1])
    return None, 'no number found', ''
