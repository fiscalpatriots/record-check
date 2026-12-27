"""Reads the number of people enrolled or randomised from a trial abstract.

read(text) returns (number or None, reason, quoted words).

The cleaned text is split into sentences and words. Each "finder" below looks
for one way of stating a count by stepping from word to word.
"""
import html
import re
from collections import namedtuple

# ---------------------------------------------------------------- cleaning

UNITS = {w: i for i, w in enumerate(
    'zero one two three four five six seven eight nine ten eleven twelve '
    'thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * i for i, w in enumerate(
    'twenty thirty forty fifty sixty seventy eighty ninety'.split(), start=2)}
_W = '(?:' + '|'.join(list(UNITS)[1:] + list(TENS) + ['hundred', 'thousand']) + ')'
WORDNUM = re.compile(r'\b' + _W + r'(?:[\s-]+(?:and\s+)?' + _W + r')*\b', re.I)
MONTH = ('(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|'
         'Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)')


def word_value(phrase):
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


def _as_digits(match):
    value = word_value(match.group())
    return str(value) if value >= 10 else match.group()


def clean(t):
    t = re.sub(r'<[^>]+>', ' ', html.unescape(t))
    t = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', t)
    t = t.replace('\u00b7', '.').replace('\u2011', '-')
    t = WORDNUM.sub(_as_digits, t)
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
    t = re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|'
               r'children|women|men|people|individuals))', r'\1\2', t)
    t = re.sub(r'\b' + MONTH + r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b', 'DATE', t)
    t = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b',
               'DATE', t, flags=re.I)
    return re.sub(r'\s+', ' ', t)


# ---------------------------------------------------------------- words

# `text` is lower-cased for comparing; `start` is its position in the cleaned text.
Word = namedtuple('Word', 'start text')

# Letters that count as s, i, i, k when case is ignored. Mapping them one for
# one keeps every position the same as in the cleaned text.
_ODD_LETTERS = str.maketrans('\u017f\u0131\u0130\u212a', 'siik')


def fold(text):
    return text.translate(_ODD_LETTERS).lower()


def split_sentences(t):
    """Sentences (or clauses): each ends with a word ending in . ; or :"""
    sentences, current, start = [], [], 0
    for piece in fold(t).split(' '):
        current.append(Word(start, piece))
        start += len(piece) + 1
        if piece.endswith(('.', ';', ':')):
            sentences.append(current)
            current = []
    if current:
        sentences.append(current)
    return sentences


def is_word_char(c):
    return c.isalnum() or c == '_'


def starts_at_boundary(text, i):
    return i == 0 or not is_word_char(text[i - 1])


# ---------------------------------------------------------------- vocabulary

# A trailing '?' marks an optional final s.
_NOUN_LIST = (
    'patient? participant? subject? adult? children women men volunteer? '
    'individual? people person? infant? neonates newborn? adolescent? student? '
    'cases veterans smokers mothers families couples pairs dyads eyes females '
    'males survivors residents athletes nurses caregivers parturients girls boys'
).split()
NOUNS = {n.rstrip('?') for n in _NOUN_LIST}
NOUNS |= {n[:-1] + 's' for n in _NOUN_LIST if n.endswith('?')}
NOUN_LENGTHS = sorted({len(n) for n in NOUNS}, reverse=True)

ENROL = re.compile(r'enrol+ed')
ONE_WORD_ACTS = ('randomised', 'randomized', 'recruited')
TWO_WORD_ACTS = {
    'randomly': ('assigned', 'allocated', 'divided', 'distributed'),
    'underwent': ('randomisation', 'randomization'),
    'received': ('randomisation', 'randomization'),
}
DONE_WORDS = ('included', 'participated', 'completed')


def noun_length(text):
    """Length of the noun that `text` begins with, or 0."""
    for length in NOUN_LENGTHS:
        if length <= len(text) and text[:length] in NOUNS:
            return length
    return 0


def is_filler(word):
    """A word that may sit between the parts of a phrase."""
    return bool(word.text) and not any(c in word.text for c in '.;:')


def after_filler(words, i, limit, accept=is_filler):
    """Positions reachable from i by skipping 0, 1, ... up to `limit` words."""
    for skipped in range(limit + 1):
        j = i + skipped
        if j >= len(words):
            return
        yield j
        if not accept(words[j]):
            return


def is_exact(words, i, *choices):
    """Word i is one of `choices` and another word follows it."""
    return i + 1 < len(words) and words[i].text in choices


def act_end(words, i, offset=0):
    """If an enrolling verb starts word i (at `offset`), return where it ends."""
    if i >= len(words):
        return None
    start, text = words[i].start + offset, words[i].text[offset:]
    enrolled = ENROL.match(text)
    if enrolled:
        return start + enrolled.end()
    for verb in ONE_WORD_ACTS:
        if text.startswith(verb):
            return start + len(verb)
    if i + 1 < len(words):
        for second in TWO_WORD_ACTS.get(text, ()):
            if words[i + 1].text.startswith(second):
                return words[i + 1].start + len(second)
    return None


# ---------------------------------------------------------------- numbers

# Every finder yields (start, end, number) for the stretch of text it matched.

def trailing_number(words, i):
    """A count at the end of word i: (start, number), or None.

    It may be up to 6 digits, must have a word after it, and must not be part of
    a decimal, range, ratio or percentage.
    """
    if i + 1 >= len(words) or words[i + 1].text.startswith('%'):
        return None
    text = words[i].text
    first = len(text)
    while first and text[first - 1].isdecimal():
        first -= 1
    if not 1 <= len(text) - first <= 6:
        return None
    if first and text[first - 1] in '.,/=<>-':
        return None
    return words[i].start + first, int(text[first:])


def numbers(words):
    """(position of the word, start, number) for each count in a sentence."""
    for i in range(len(words)):
        found = trailing_number(words, i)
        if found:
            yield (i,) + found


def first_noun(words, i, limit, accept=is_filler):
    """End of the first noun within `limit` words of position i, or None."""
    for j in after_filler(words, i, limit, accept):
        length = noun_length(words[j].text)
        if length:
            return words[j].start + length
    return None


def count_at(words, i):
    """Word i is exactly a number, then up to 6 words and a noun."""
    if i < len(words):
        found = trailing_number(words, i)
        if found and found[0] == words[i].start:
            end = first_noun(words, i + 1, 6)
            if end is not None:
                return end, found[1]
    return None


# ---------------------------------------------------------------- finders

def number_noun_verb(words):
    """'120 patients (... were) randomised'"""
    for i, start, number in numbers(words):
        for j in after_filler(words, i + 1, 7):
            if not is_exact(words, j, *NOUNS):
                continue
            end = _verb_after_noun(words, j + 1)
            if end is not None:
                yield start, end, number
                break


def _verb_after_noun(words, i):
    # First choice: up to 9 words, then 'were/was/being', then the verb.
    for k in after_filler(words, i, 9):
        if is_exact(words, k, 'were', 'was', 'being'):
            v = k + 1
            end = None
            if is_exact(words, v, 'subsequently', 'then', 'prospectively'):
                end = act_end(words, v + 1)
            if end is None:
                end = act_end(words, v)
            if end is not None:
                return end
    # Otherwise the verb comes straight after the noun.
    return act_end(words, i)


def verb_number_noun(words):
    """'enrolled (a total of) 120 patients'"""
    for i, word in enumerate(words[:-1]):
        for offset in range(len(word.text)):
            if not starts_at_boundary(word.text, offset):
                continue
            verb = word.text[offset:]
            # Where the word after the whole verb is.
            if ENROL.fullmatch(verb) or verb in ONE_WORD_ACTS:
                j = i + 1
            elif is_exact(words, i + 1, *TWO_WORD_ACTS.get(verb, ())):
                j = i + 2
            else:
                continue
            if (is_exact(words, j, 'a') and is_exact(words, j + 1, 'total')
                    and is_exact(words, j + 2, 'of')):
                j += 3
            found = count_at(words, j)
            if found:
                yield word.start + offset, found[0], found[1]


def _ends_with_at_boundary(text, ending):
    return text.endswith(ending) and starts_at_boundary(text, len(text) - len(ending))


def total_of(words):
    """'total of 120 patients'"""
    for i, word in enumerate(words[:-1]):
        if _ends_with_at_boundary(word.text, 'total') and is_exact(words, i + 1, 'of'):
            found = count_at(words, i + 2)
            if found:
                yield word.start + len(word.text) - 5, found[0], found[1]


def number_noun_completed(words):
    """'120 patients ... completed' (or included, participated, took part)"""
    for i, start, number in numbers(words):
        for j in after_filler(words, i + 1, 6):
            if not is_exact(words, j, *NOUNS):
                continue
            end = _completion_after(words, j + 1)
            if end is not None:
                yield start, end, number
                break


def _completion_after(words, i):
    for k in after_filler(words, i, 4):
        for done in DONE_WORDS:
            if words[k].text.startswith(done):
                return words[k].start + len(done)
        if is_exact(words, k, 'took') and words[k + 1].text.startswith('part'):
            return words[k + 1].start + 4
    return None


def included_number_noun(words):
    """'included 120 patients'"""
    for i, word in enumerate(words[:-1]):
        if _ends_with_at_boundary(word.text, 'included'):
            found = count_at(words, i + 1)
            if found:
                yield word.start + len(word.text) - 8, found[0], found[1]


def _not_of_or_based(word):
    for stop in ('of', 'based'):
        rest = word.text[len(stop):]
        if word.text.startswith(stop) and not (rest and is_word_char(rest[0])):
            return False
    return is_filler(word)


def number_noun(words):
    """'120 adults', with up to 4 words between, but not across 'of'/'based'."""
    for i, start, number in numbers(words):
        end = first_noun(words, i + 1, 4, _not_of_or_based)
        if end is not None:
            yield start, end, number


# 'n = 120' is short enough to stay a regular expression.
N_EQUALS = re.compile(r'\bn\s*=\s*(\d{1,6})\b')


def n_equals(words):
    sentence = ' '.join(w.text for w in words)
    for m in N_EQUALS.finditer(sentence):
        yield words[0].start + m.start(), words[0].start + m.end(), int(m.group(1))


# ---------------------------------------------------------------- arm counts

def is_one_arm(after):
    """Do the words following a count show that it is one treatment arm?

    `after` is the folded text that follows the count.
    """
    # '... in each', 'to the each ...'
    words = after.lstrip(' ').split(' ')
    if words[0] in ('in', 'to'):
        rest = words[1:]
        if rest[:1] == ['the']:
            rest = rest[1:]
        if rest and rest[0].startswith('each'):
            return True
    # A tell-tale word starting within 60 characters, in the same sentence.
    for i in range(min(len(after), 61)):
        if starts_at_boundary(after, i):
            here = after[i:]
            if any(_whole(here, w) for w in ('group', 'arm', 'received', 'were given')):
                return True
            if _assigned_to_several(here):
                return True
        if after[i] in '.;':
            break
    return False


def _whole(text, phrase):
    return text.startswith(phrase) and not (
        len(text) > len(phrase) and is_word_char(text[len(phrase)]))


def _assigned_to_several(text):
    """'randomised to (the) X, 3 ...' or '... to X and 3 ...' (a single digit)."""
    for verb in ('assigned to ', 'allocated to ', 'randomised to ', 'randomized to '):
        if text.startswith(verb):
            rest = text[len(verb):]
            break
    else:
        return False
    if rest.startswith('the '):
        rest = rest[4:]
    for i in range(min(len(rest), 41)):
        for joiner in (',', 'and'):
            if rest.startswith(joiner, i):
                digit = rest[i + len(joiner):].lstrip(' ')
                if digit[:1].isdecimal() and not (
                        len(digit) > 1 and is_word_char(digit[1])):
                    return True
        if rest[i] in '.;,':
            break
    return False


# ---------------------------------------------------------------- reading

ONLY_COUNT = 'only count of people'
TIERS = [
    ('enrolled or randomised', [number_noun_verb, verb_number_noun]),
    ('total or included', [total_of, number_noun_completed, included_number_noun]),
    (ONLY_COUNT, [number_noun]),
    ('single n =', [n_equals]),
]


def find_all(finder, sentences):
    """Run a finder over every sentence, skipping overlapping matches."""
    last_end = 0
    for words in sentences:
        for start, end, number in finder(words):
            if start >= last_end:
                last_end = end
                yield start, end, number


def read(text):
    t = clean(text)
    folded = fold(t)
    sentences = split_sentences(t)
    # 'n =' is matched over the whole text, not sentence by sentence.
    everything = [[w for sentence in sentences for w in sentence]]
    for name, finders in TIERS:
        hits = []
        for finder in finders:
            source = everything if finder is n_equals else sentences
            for start, end, number in find_all(finder, source):
                if number < 5:
                    continue
                if name == ONLY_COUNT and is_one_arm(folded[end:end + 110]):
                    continue
                hits.append((number, t[start:end]))
        found = sorted({n for n, _ in hits})
        if len(found) == 1:
            return found[0], name, hits[0][1]
        if found:
            listed = ' / '.join(map(str, found))
            return None, 'more than one number: ' + listed, hits[0][1]
    return None, 'no number found', ''
